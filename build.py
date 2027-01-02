#!/usr/bin/env python3
"""Сборка сайта DriveJeepKZ из таблицы.

Данные берутся из Google Таблицы (sheet_id в config.json, таблица открыта «по ссылке для просмотра»).
Таблица не скачалась или в ней нет нужного листа — сборка останавливается с ошибкой, сайт остаётся прежним.
Папка data/ (те же листы в CSV) — только для --local и если sheet_id не указан: она старее таблицы.
Результат — готовые страницы в папке dist/. Только стандартная библиотека Python.

Запуск:  python3 build.py            — собрать
         python3 build.py --local    — собрать только из data/, без интернета
"""
import copy, csv, datetime as dt, hashlib, html, io, json, os, random, re, shutil, sys, time, urllib.parse, urllib.request, zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).parent
DIST = ROOT / "dist"
CFG = json.loads((ROOT / "config.json").read_text(encoding="utf-8")) if (ROOT / "config.json").exists() else {}
LISTY = ["Настройки", "Туры", "Программа", "Выезды", "Аренда", "Отзывы", "Команда", "Форматы", "Вопросы"]
SEGODNYA = dt.date.today()
MES = ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября", "декабря"]
MES_IM = ["Январь", "Февраль", "Март", "Апрель", "Май", "Июнь", "Июль", "Август", "Сентябрь", "Октябрь", "Ноябрь", "Декабрь"]
preduprezhdeniya = []


# ---------- языки ----------
# Русский — основной: всё пишется по-русски, остальное ищется в словарях.
# Порядок: «свои переводы» из таблицы → perevody.json (выверенные) → автоперевод из листа «Переводы» → русский текст.
YAZYKI = {"ru": ("Рус", "ru_RU"), "kk": ("Қаз", "kk_KZ"), "en": ("Eng", "en_US")}
YAZ = "ru"
SLOVAR = json.loads((ROOT / "perevody.json").read_text(encoding="utf-8")) if (ROOT / "perevody.json").exists() else {}
SVOI, AVTO, NET_PEREVODA = {}, {}, {}
KIR = re.compile(r"[А-Яа-яЁё]")
MES_YAZ = {"kk": ["қаңтар", "ақпан", "наурыз", "сәуір", "мамыр", "маусым", "шілде", "тамыз", "қыркүйек", "қазан", "қараша", "желтоқсан"],
           "en": ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]}


def norm(v):
    return re.sub(r"[ \t\u00a0]+", " ", (v or "").replace("\r", "")).strip()


def chistka(v):
    """Рабочие пометки для своих посетителям не показываем."""
    if v.strip().lower() in ("уточнить", "(уточнить)"):
        return ""
    v = re.sub(r"(?m)^\s*ПРИМЕР ПРОГРАММЫ.*$", "", v)
    return re.sub(r"\(уточнить\)", "(уточняется)", v, flags=re.I).strip()


def tr0(v):
    k, i = norm(v), 0 if YAZ == "kk" else 1
    for sl in (SVOI, SLOVAR):
        p = sl.get(k)
        if p and p[i]:
            return p[i]
    return None


def tr(v, otmetit=True):
    """Перевод строки на язык страницы. Сначала целиком, потом по абзацам и по пунктам списка."""
    if YAZ == "ru" or not v or not KIR.search(v) or v.startswith("Сәлеметсіз"):
        return v
    p = tr0(v)
    if p is not None:
        return p
    for razd, skleyka in ((r"\n\s*\n", "\n\n"), (r"\s*;\s*", "; ")):
        ch = [x for x in re.split(razd, v) if x.strip()]
        if len(ch) > 1:
            pp = [tr0(x) if KIR.search(x) else x for x in ch]
            if all(x is not None for x in pp):
                return skleyka.join(pp)
    a = AVTO.get(norm(v))
    if a and a[0 if YAZ == "kk" else 1]:
        return a[0 if YAZ == "kk" else 1]
    if otmetit:
        NET_PEREVODA.setdefault(norm(v), set()).add(YAZ)
    return v


def t_(shablon, **kw):
    """Фраза с подстановками: t_("Дата: {d}", d=…)."""
    return tr(shablon).format(**kw)


def slovari_iz_tablicy(setka):
    """Лист «Переводы»: A–C автоперевод (формулы), E–G свои переводы, они главнее."""
    for r in setka[1:]:
        r = [norm(x) if isinstance(x, str) else "" for x in (list(r) + [""] * 7)[:7]]
        plohoy = lambda x: x.startswith("#") or x.lower().startswith(("loading", "загрузка"))
        if r[0] and not re.search(r"ПРИМЕР ПРОГРАММЫ", r[0]):
            AVTO[norm(chistka(r[0]))] = ["" if plohoy(x) else x for x in r[1:3]]
        if r[4]:
            SVOI[norm(chistka(r[4]))] = r[5:7]


NE_PEREVODIT = {"id", "id тура", "тип", "показывать", "черновик", "фото", "галерея", "цена", "порядок", "раздел", "страница", "дата начала",
                "дата окончания", "свободных мест", "можно на своём авто", "параметр", "название сайта", "программа"}


def na_yazyk(S0):
    """Копия данных сайта с переведёнными текстами. Служебные поля остаются русскими — по ним работает логика."""
    if YAZ == "ru":
        return S0
    S = copy.deepcopy(S0)
    S["nastr"] = {k: tr(v) for k, v in S["nastr"].items()}
    stroki = S["tury"] + [r for x in S["programma"].values() for r in x] + S["vse_vyezdy"]
    for l in ("arenda", "otzyvy", "komanda", "formaty", "voprosy"):
        stroki += S[l]
    for r in stroki:
        for k, v in r.items():
            if isinstance(v, str) and not k.startswith("_") and k not in NE_PEREVODIT and not (k == "имя"):
                r[k] = tr(v)
    return S


# ---------- данные ----------
def klyuch(zagolovok):
    """«цена, ₸» → «цена»; «id (адрес страницы)» → «id». Заголовки можно дополнять пояснениями в скобках."""
    k = zagolovok.strip().lower().split(" (")[0].split(",")[0].split(":")[0]
    return re.sub(r"\s+", " ", k).strip()


def chitat_csv(tekst):
    r = csv.reader(io.StringIO(tekst))
    stroki = [s for s in r]
    if not stroki:
        return []
    zag = [klyuch(z) for z in stroki[0]]
    out = []
    for s in stroki[1:]:
        if not any(x.strip() for x in s):
            continue
        out.append({zag[i]: (s[i].strip() if i < len(s) else "") for i in range(len(zag))})
    return out


NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
      "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships"}


def xlsx_listy(b):
    """Вся таблица одним файлом (экспорт xlsx): {лист: [[ячейки]]}. Даты → дд.мм.гггг, числа без «.0».
    Не gviz: gviz угадывает тип колонки и теряет «от 20000» среди чисел (замер прошлой версии сайта)."""
    z = zipfile.ZipFile(io.BytesIO(b))
    ss = []
    if "xl/sharedStrings.xml" in z.namelist():
        for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", NS):
            ss.append("".join(t.text or "" for t in si.iter(f"{{{NS['m']}}}t")))
    daty_stil = set()
    if "xl/styles.xml" in z.namelist():
        st = ET.fromstring(z.read("xl/styles.xml"))
        svoi = {int(n.get("numFmtId")): n.get("formatCode", "").lower() for n in st.findall("m:numFmts/m:numFmt", NS)}
        for i, xf in enumerate(st.findall("m:cellXfs/m:xf", NS)):
            fid = int(xf.get("numFmtId", "0"))
            kod = re.sub(r'"[^"]*"|\[[^\]]*\]', "", svoi.get(fid, ""))
            if 14 <= fid <= 22 or (fid in svoi and re.search(r"[dy]", kod)):
                daty_stil.add(i)
    rels = {r.get("Id"): r.get("Target") for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))}
    out = {}
    for sh in ET.fromstring(z.read("xl/workbook.xml")).findall("m:sheets/m:sheet", NS):
        cel = rels[sh.get(f"{{{NS['r']}}}id")].lstrip("/")
        cel = cel if cel.startswith("xl/") else "xl/" + cel
        stroki = []
        for row in ET.fromstring(z.read(cel)).iter(f"{{{NS['m']}}}row"):
            r = {}
            for c in row.findall("m:c", NS):
                ref = re.match(r"([A-Z]+)", c.get("r")).group(1)
                col = 0
                for ch in ref:
                    col = col * 26 + ord(ch) - 64
                t, v = c.get("t"), c.find("m:v", NS)
                if t == "s":
                    val = ss[int(v.text)] if v is not None else ""
                elif t == "inlineStr":
                    val = "".join(x.text or "" for x in c.iter(f"{{{NS['m']}}}t"))
                else:
                    val = v.text if v is not None else ""
                    if t in (None, "n") and val and int(c.get("s", "0")) in daty_stil:
                        try:
                            val = (dt.date(1899, 12, 30) + dt.timedelta(days=float(val))).strftime("%d.%m.%Y")
                        except ValueError:
                            pass
                    elif t in (None, "n") and re.fullmatch(r"-?\d+\.0", val or ""):
                        val = val[:-2]
                r[col - 1] = val
            if r:
                stroki.append([r.get(i, "") for i in range(max(r) + 1)])
        out[sh.get("name").strip()] = stroki
    return out


def v_csv(stroki):
    buf = io.StringIO()
    csv.writer(buf).writerows(stroki)
    return buf.getvalue()


def skachat_tablicu(sid, popytok=4):
    """Google иногда обрывает соединение — пробуем несколько раз с паузой."""
    for n in range(1, popytok + 1):
        try:
            req = urllib.request.Request(f"https://docs.google.com/spreadsheets/d/{sid}/export?format=xlsx",
                                         headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                b = r.read()
            if b[:2] != b"PK":
                raise ValueError("пришёл не файл таблицы — таблица закрыта? Нужен доступ «Все, у кого есть ссылка: читатель»")
            return xlsx_listy(b)
        except Exception as ex:
            oshibka = ex
            if n < popytok:
                time.sleep(5 * n)
    # Не подменять старыми файлами data/: 01.01.2027 так с сайта пропал тур, добавленный в таблицу.
    sys.exit(f"СТОП: таблица не скачалась за {popytok} попытки ({oshibka}); сайт остаётся прежним")


def zagruzit(lokalno):
    sid = CFG.get("sheet_id", "").strip()
    iz_tablicy = skachat_tablicu(sid) if sid and not lokalno else {}
    if iz_tablicy:
        net = [l for l in LISTY if l not in iz_tablicy]
        if net:
            sys.exit(f"СТОП: в таблице нет листов: {', '.join(net)} (переименовали?); сайт остаётся прежним")
    dannye = {}
    if "Переводы" in iz_tablicy:
        slovari_iz_tablicy(iz_tablicy["Переводы"])
    for l in LISTY:
        if l in iz_tablicy:
            tekst = v_csv(iz_tablicy[l])
        else:
            f = ROOT / "data" / f"{l}.csv"
            tekst = f.read_text(encoding="utf-8") if f.exists() else ""
        dannye[l] = chitat_csv(tekst)
    return dannye


def da(v):
    return (v or "").strip().lower() in ("да", "yes", "1", "+", "true")


def spisok(v):
    """Пункты через «;» или с новой строки. Значки «*», «-», «•» в начале пункта убираем: сайт рисует свои."""
    punkty = (re.sub(r"^\s*[*•·–—-]\s+", "", x).strip() for x in re.split(r"[;\n]", v or ""))
    return [x for x in punkty if x]


def abzacy(v):
    return [p.strip() for p in re.split(r"\n\s*\n", v or "") if p.strip()]


def data_(v):
    v = (v or "").strip()
    for f in ("%d.%m.%Y", "%d.%m.%y", "%Y-%m-%d"):
        try:
            return dt.datetime.strptime(v, f).date()
        except ValueError:
            pass
    return None


def den(d):
    if YAZ == "en":
        return f"{MES_YAZ['en'][d.month - 1]} {d.day}"
    return f"{d.day} {(MES_YAZ.get(YAZ) or MES)[d.month - 1]}"


def dengi(v):
    cif = re.sub(r"[^\d]", "", v or "")
    if not cif:
        return ""
    pre = "от " if re.match(r"\s*от\b", v or "", re.I) else ("до " if re.match(r"\s*до\b", v or "", re.I) else "")
    s = f"{int(cif):,} ₸"
    if YAZ == "en":
        return {"от ": "from ", "до ": "up to "}.get(pre, "") + s
    s = s.replace(",", " ")
    if YAZ == "kk":
        return s + {"от ": "-ден бастап", "до ": "-ге дейін"}.get(pre, "")
    return pre + s


TRANSLIT = dict(zip("абвгдеёжзийклмнопрстуфхцчшщъыьэюяәғқңөұүһі",
                    ["a", "b", "v", "g", "d", "e", "e", "zh", "z", "i", "y", "k", "l", "m", "n", "o", "p", "r", "s", "t", "u", "f", "h", "ts", "ch", "sh", "sch", "", "y", "", "e", "yu", "ya", "a", "g", "k", "n", "o", "u", "u", "h", "i"]))


def slug(v, zapas):
    v = (v or "").strip().lower()
    if not re.fullmatch(r"[a-z0-9-]+", v):
        v = "".join(TRANSLIT.get(c, c) for c in (v or zapas).lower())
        v = re.sub(r"[^a-z0-9]+", "-", v).strip("-")
    return v or "tur"


# ---------- картинки ----------
def foto(v):
    """Имя файла из assets/img или ссылка (в т.ч. на Google Диск). Ссылки скачиваются в dist/img."""
    v = (v or "").strip()
    if not v:
        return ""
    if not v.startswith("http"):
        if (ROOT / "assets" / "img" / v).exists():
            return f"/img/{v}"
        preduprezhdeniya.append(f"нет файла фото «{v}» в assets/img")
        return ""
    m = re.search(r"/d/([A-Za-z0-9_-]{20,})|[?&]id=([A-Za-z0-9_-]{20,})", v)
    if m and "drive.google" in v:
        fid = m.group(1) or m.group(2)
        imya = f"drive-{fid}.jpg"
        cel = DIST / "img" / imya
        if not cel.exists():
            try:
                req = urllib.request.Request(f"https://drive.google.com/thumbnail?id={fid}&sz=w1800",
                                             headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=40) as r:
                    b = r.read()
                if b[:3] != b"\xff\xd8\xff" and b[:8] != b"\x89PNG\r\n\x1a\n":
                    raise ValueError("не картинка — файл на Диске закрыт? Нужен доступ «Все, у кого есть ссылка»")
                cel.write_bytes(b)
            except Exception as e:
                preduprezhdeniya.append(f"фото с Диска не скачалось ({e}): {v}")
                return ""
        return f"/img/{imya}"
    return v


# ---------- разметка ----------
e = lambda s: html.escape(s or "", quote=True)


def wa(nastr, tekst):
    num = re.sub(r"\D", "", nastr.get("whatsapp", ""))
    return f"https://wa.me/{num}?text={urllib.parse.quote(tr(tekst))}"


def tel_ssylka(N):
    return "tel:" + re.sub(r"[^0-9+]", "", N.get("телефон", ""))


MN = {"маршрут": ("маршрут", "route", "routes"), "место": ("орын", "seat", "seats"), "путешествие": ("саяхат", "journey", "journeys")}


def mnozh(n, odin, dva, pyat):
    if YAZ == "kk":
        return f"{n} {MN[odin][0]}"
    if YAZ == "en":
        return f"{n} {MN[odin][1 if n == 1 else 2]}"
    if n % 10 == 1 and n % 100 != 11:
        return f"{n} {odin}"
    return f"{n} {dva if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14) else pyat}"


def json_v_html(o):
    """JSON внутри <script>: «<» экранируется, чтобы текст из таблицы не закрыл тег."""
    return json.dumps(o, ensure_ascii=False).replace("<", "\\u003c")


IK = {
    "strelka": '<path d="M4 12h15M13 6l6 6-6 6"/>',
    "nazad": '<path d="M20 12H5M11 6l-6 6 6 6"/>',
    "galka": '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
    "plyus": '<path d="M12 5v14M5 12h14"/>',
    "kubok": '<path d="M8 4h8v5a4 4 0 0 1-8 0zM8 6H4.5c0 3 1.5 4.5 3.7 4.7M16 6h3.5c0 3-1.5 4.5-3.7 4.7M12 13v4M8.5 20h7M10 17h4v3h-4z"/>',
    "tel": '<path d="M6.5 4h3l1.5 4-2 1.5a11 11 0 0 0 5.5 5.5l1.5-2 4 1.5v3a2 2 0 0 1-2.2 2A16 16 0 0 1 4.5 6.200A2 2 0 0 1 6.500 4z"/>',
    "karta": '<path d="M12 21s-6.500-6-6.500-11a6.500 6.500 0 0 1 13 0c0 5-6.500 11-6.500 11z"/><circle cx="12" cy="10" r="2.300"/>',
    "insta": '<rect x="4" y="4" width="16" height="16" rx="4.500"/><circle cx="12" cy="12" r="3.600"/><path d="M16.500 7.500h.01"/>',
}


def ik(n, cls=""):
    return f'<svg class="ik {cls}" viewBox="0 0 24 24" aria-hidden="true">{IK[n]}</svg>'


WA_IK = '<svg class="ik-wa" viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M12 2a10 10 0 0 0-8.6 15.1L2 22l5-1.3A10 10 0 1 0 12 2zm0 18.2a8.2 8.2 0 0 1-4.2-1.200l-.3-.2-3 .8.8-2.900-.2-.3A8.200 8.200 0 1 1 12 20.200zm4.500-6.100c-.2-.1-1.500-.7-1.700-.8-.2-.1-.4-.1-.6.1l-.8 1c-.1.2-.3.2-.5.1a6.700 6.700 0 0 1-3.300-2.900c-.3-.4.2-.4.7-1.300.1-.2 0-.3 0-.4l-.8-1.800c-.2-.5-.4-.4-.6-.4h-.5c-.2 0-.4.1-.7.3-.2.3-.9.9-.9 2.200s.9 2.500 1 2.700c.1.2 1.800 2.800 4.400 3.900 1.600.7 2.300.8 3.100.6.5-.1 1.500-.6 1.700-1.200.2-.6.2-1.100.2-1.200-.1-.1-.3-.2-.5-.3z"/></svg>'

# джип сбоку — для дороги на главной (колёса крутит site.js)
KOLESO = '<circle r="8" fill="#0d1e2d" stroke="#13283a" stroke-width="3"/><circle r="3.200" fill="#c9f3ee"/><path d="M0-5.500V5.500M-5.500 0H5.500" stroke="#c9f3ee" stroke-width="1.300"/>'
JEEP_BOK = f'''<svg viewBox="0 0 84 45" aria-hidden="true"><path d="M20 4.500h26l3 3H17z" fill="#f3b43a"/><path d="M14 8.500h38" stroke="#13283a" stroke-width="2.400" stroke-linecap="round"/><path d="M8 30V19l8-1.500 6.500-8h29l9.500 8h12c4 0 5.500 2.600 5.500 5.400V30z" fill="#38bcc0"/><path d="M25 11h10v7H20zM39 11h10l7 7H39z" fill="#0d1e2d" opacity=".85"/><path d="M8 24h70" stroke="#0a6b73" stroke-width="2"/><rect x="3" y="21" width="7" height="6" rx="1.500" fill="#13283a"/><path d="M73 17v-8" stroke="#13283a" stroke-width="2"/><circle cx="79" cy="22" r="2.200" fill="#fff6c9"/><g transform="translate(23 33)"><g class="koleso">{KOLESO}</g></g><g transform="translate(62 33)"><g class="koleso">{KOLESO}</g></g></svg>'''
# джип сверху — едет по нарисованному маршруту на странице тура (нос вправо, центр в 0,0)
JEEP_VERH = '''<g class="jeep-verh"><ellipse cx="0" cy="3" rx="23" ry="13" fill="#0d1e2d" opacity=".22"/><g fill="#0d1e2d"><rect x="-17" y="-13" width="9" height="5" rx="2"/><rect x="8" y="-13" width="9" height="5" rx="2"/><rect x="-17" y="8" width="9" height="5" rx="2"/><rect x="8" y="8" width="9" height="5" rx="2"/></g><rect x="-21" y="-10.500" width="42" height="21" rx="5" fill="#38bcc0"/><path d="M7-8.500 12.500-7v14L7 8.500z" fill="#0d1e2d"/><rect x="-14" y="-7" width="18" height="14" rx="2.500" fill="#f3b43a"/><path d="M-14-2.300h18M-14 2.300h18" stroke="#b97f12" stroke-width="1"/><circle cx="20" cy="-6.500" r="1.900" fill="#fff6c9"/><circle cx="20" cy="6.500" r="1.900" fill="#fff6c9"/></g>'''


def hrebet(rnd, w, verh, niz, shag):
    """Ломаная линия гор: случайная, но одинаковая при каждой сборке (зерно — id тура)."""
    t, x, vverh = [], -shag, True
    while x < w + shag * 2:
        t.append((round(x), round(rnd.uniform(verh, verh + (niz - verh) * .35) if vverh else rnd.uniform(verh + (niz - verh) * .55, niz))))
        x += shag * rnd.uniform(.55, 1.3)
        vverh = not vverh
    return t


def gory(zerno, w=640, h=800, cls="noimg"):
    """Рисунок гор вместо недостающего фото: у каждого тура свой."""
    rnd = random.Random(zerno)
    out = f'<rect width="{w}" height="{h}" fill="#17394c"/><circle cx="{rnd.randint(int(w * .2), int(w * .8))}" cy="{int(h * .2)}" r="{int(w * .075)}" fill="#f3b43a"/>'
    for i, (c, v, n) in enumerate([("#2b6473", .26, .50), ("#1d4d5e", .40, .62), ("#123446", .54, .76), ("#0d1e2d", .72, .90)]):
        t = hrebet(rnd, w, h * v, h * n, w * (.17 - i * .012))
        d = "M" + " L".join(f"{x} {y}" for x, y in t)
        out += f'<path d="{d} L{w + 200} {h} L-200 {h}z" fill="{c}"/>'
        if i < 2:  # снег на вершинах
            for (x0, y0), (x1, y1), (x2, y2) in zip(t, t[1:], t[2:]):
                if y1 < y0 and y1 < y2:
                    k = .3
                    ax, ay, bx, by = x1 + (x0 - x1) * k, y1 + (y0 - y1) * k, x1 + (x2 - x1) * k, y1 + (y2 - y1) * k
                    m = (ax + bx) / 2
                    out += f'<path d="M{x1} {y1}L{bx:.0f} {by:.0f}L{(m + bx) / 2:.0f} {by - 8:.0f}L{m:.0f} {max(ay, by) + 6:.0f}L{(m + ax) / 2:.0f} {ay - 8:.0f}L{ax:.0f} {ay:.0f}z" fill="#c9f3ee" opacity="{.9 - i * .35:.2f}"/>'
    return f'<svg class="{cls}" viewBox="0 0 {w} {h}" preserveAspectRatio="xMidYMax slice" aria-hidden="true">{out}</svg>'


def kromka(zerno, cls=""):
    """Кромка гор на стыке тёмного и светлого блоков."""
    t = hrebet(random.Random(zerno), 1440, 8, 84, 74)
    d = "M" + " L".join(f"{x} {y}" for x, y in t)
    return f'<svg class="kromka {cls}" viewBox="0 0 1440 90" preserveAspectRatio="none" aria-hidden="true"><path d="{d} L1700 91 L-200 91z"/></svg>'


def razmer(put):
    """Ширина и высота картинки — чтобы страница не прыгала при загрузке."""
    try:
        b = (DIST / put.lstrip("/")).read_bytes()
        if b[:8] == b"\x89PNG\r\n\x1a\n":
            return int.from_bytes(b[16:20], "big"), int.from_bytes(b[20:24], "big")
        i = 2
        while i < len(b) - 9:
            if b[i] != 0xFF:
                i += 1
                continue
            if b[i + 1] in (0xC0, 0xC1, 0xC2):
                return int.from_bytes(b[i + 7:i + 9], "big"), int.from_bytes(b[i + 5:i + 7], "big")
            if b[i + 1] == 0xFF:
                i += 1
                continue
            i += 2 + int.from_bytes(b[i + 2:i + 4], "big")
    except OSError:
        pass
    return None


def img(put, alt="", lenivo=True, dop=""):
    r = razmer(put) if put.startswith("/") else None
    wh = f' width="{r[0]}" height="{r[1]}"' if r else ""
    return f'<img src="{e(put)}" alt="{e(alt)}"{wh}{" loading=lazy decoding=async" if lenivo else " fetchpriority=high"}{dop}>'


MENU = [("/odnodnevnye/", "Однодневные"), ("/mnogodnevnye/", "Многодневные"), ("/raspisanie/", "Расписание"),
        ("/individualnye/", "Индивидуальные"), ("/korporativnye/", "Корпоративные"), ("/arenda/", "Аренда"), ("/o-nas/", "О нас"),
        ("/kontakty/", "Контакты")]


def stranitsa(S, put, zagolovok, opisanie, telo, og="", glavnaya=False, dannye=None):
    N = S["nastr"]
    sayt = CFG.get("site_url", "").rstrip("/")
    menu = "".join(f'<a href="{h}"{" aria-current=page" if put.startswith(h) else ""}>{e(t)}</a>' for h, t in MENU)
    og = og or "/img/og.jpg"
    og_img = (sayt + og) if og.startswith("/") else og
    kanon = f'<link rel="canonical" href="{sayt}{PREF()}{put}">' if sayt else ""
    est = put != "/404"
    if sayt and est:
        kanon += "".join(f'<link rel="alternate" hreflang="{k}" href="{sayt}{PREF(k)}{put}">' for k in YAZYKI) + f'<link rel="alternate" hreflang="x-default" href="{sayt}{put}">'
    yazyki = "".join(f'<a href="@{PREF(k)}{put if est else "/"}" lang="{k}" hreflang="{k}">{v[0]}</a>' for k, v in YAZYKI.items() if k != YAZ)
    slova = f'<script type="application/json" id="slova">{json_v_html({k: tr(k) for k in SLOVA_JS})}</script>' if YAZ != "ru" else ""
    ld = "".join(f'<script type="application/ld+json">{json_v_html(x)}</script>' for x in (dannye or []))
    return f"""<!doctype html>
<html lang="{YAZ}"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{e(zagolovok)}</title>
<meta name="description" content="{e(opisanie)}">
<meta name="theme-color" content="#0d1e2d">
{kanon}
<meta property="og:type" content="website"><meta property="og:locale" content="{YAZYKI[YAZ][1]}"><meta property="og:title" content="{e(zagolovok)}">
<meta property="og:description" content="{e(opisanie)}"><meta property="og:image" content="{e(og_img)}">
<link rel="icon" href="/img/logo.jpg">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Oswald:wght@500;600;700&family=Onest:wght@400;500;600;700&display=swap">
<link rel="stylesheet" href="/site.css?v={VERSIYA}">
{ld}</head><body class="{'home' if glavnaya else 'inner'}">
<a class="k-tekstu" href="#main">К содержанию</a>
<header class="top">
 <div class="wrap top-in">
  <a class="logo" href="/"><img src="/img/logo.jpg" alt="" width="40" height="40"><span>{e(N.get('название', 'DriveJeepKZ'))}</span></a>
  <nav class="menu" id="menu" aria-label="Разделы">{menu}<a class="menu-tel" href="{e(tel_ssylka(N))}">{e(N.get('телефон'))}</a></nav>
  <a class="btn btn-wa btn-sm top-wa" href="{e(wa(N, 'Здравствуйте! Хочу узнать о турах.'))}" target="_blank" rel="noopener">WhatsApp</a>
  <nav class="yaz" aria-label="Язык">{yazyki}</nav>
  <button class="burger" aria-label="Открыть меню" aria-controls="menu" aria-expanded="false"><span></span></button>
 </div>
</header>
<main id="main">{telo}</main>
<footer class="foot">
 <div class="wrap foot-in">
  <div><a class="logo" href="/"><img src="/img/logo.jpg" alt="" width="40" height="40"><span>{e(N.get('название', 'DriveJeepKZ'))}</span></a>
   <p>{e(tr("Джип-туры по Алтаю и Восточному Казахстану."))} {e(N.get('город', ''))}.</p></div>
  <nav class="foot-links" aria-label="Разделы внизу">{"".join(f'<a href="{h}">{e(t)}</a>' for h, t in MENU)}</nav>
  <div class="foot-contacts">
   <a class="foot-tel" href="{e(tel_ssylka(N))}">{e(N.get('телефон', ''))}</a>
   <a href="{e(wa(N, 'Здравствуйте!'))}" target="_blank" rel="noopener">WhatsApp</a>
   {f'<a href="{e(N["instagram"])}" target="_blank" rel="noopener">Instagram</a>' if N.get('instagram') else ''}
   {f'<a href="{e(N["2гис"])}" target="_blank" rel="noopener">2ГИС</a>' if N.get('2гис') else ''}
  </div>
 </div>
</footer>
<a class="wa-float" href="{e(wa(N, 'Здравствуйте! Хочу узнать о турах.'))}" target="_blank" rel="noopener" aria-label="Написать в WhatsApp">{WA_IK}</a>
{slova}<script src="/site.js?v={VERSIYA}" defer></script>
</body></html>"""


def shapka(h1, lead, dop="", put=None):
    kr = f'<nav class="crumbs" aria-label="Где вы"><a href="/">Главная</a><span>/</span>{"".join(f"""<a href="{a}">{e(b)}</a><span>/</span>""" for a, b in (put or []))}<span aria-current="page">{e(h1)}</span></nav>'
    return f'<section class="page-head"><div class="wrap">{kr}<h1>{e(h1)}</h1><p class="lead">{e(lead)}</p>{dop}</div>{kromka(h1)}</section>'.replace('<section class="page-head">', '<section class="page-head">' + gory(h1, 900, 460, 'cta-gory'), 1)


def tsena_html(t, krupno=False):
    p = dengi(t.get("цена"))
    cls = "price big" if krupno else "price"
    if not p:
        return f'<span class="{cls}">Цена по запросу<small>подскажем в WhatsApp</small></span>'
    return f'<span class="{cls}">{e(p)}<small>{e(t.get("к цене") or "с человека")}</small></span>'


def blizh_vyezd(S, t):
    vs = S["vyezdy"].get(t["_id"], [])
    return vs[0] if vs else None


def daty_str(v):
    a, b = v["_s"], v["_e"] or v["_s"]
    if a == b:
        s = den(a)
    elif a.month != b.month:
        s = f"{den(a)} – {den(b)}"
    else:
        s = f"{den(a)}–{b.day}" if YAZ == "en" else f"{a.day}–{den(b)}"
    if b.year != SEGODNYA.year:  # выезд в другом году — показываем год, чтобы не спутали
        s += f", {b.year}" if YAZ == "en" else f" {b.year}"
    return s


DNI_NED = ["пн", "вт", "ср", "чт", "пт", "сб", "вс"]


DNI_YAZ = {"kk": ["дс", "сс", "ср", "бс", "жм", "сб", "жс"], "en": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]}


def dni_ned(v):
    dn = DNI_YAZ.get(YAZ, DNI_NED)
    a = dn[v["_s"].weekday()]
    return a if v["_e"] == v["_s"] else f"{a} – {dn[v['_e'].weekday()]}"


def mesta(v):
    m = v.get("свободных мест")
    if not m:
        return ""
    n = re.sub(r"\D", "", m)
    if n and int(n) == 0:
        return '<span class="mesta malo">мест нет</span>'
    if n and int(n) <= 3:
        return f'<span class="mesta malo">{e(t_("осталось {m}", m=mnozh(int(n), "место", "места", "мест")))}</span>'
    return f'<span class="mesta">{mnozh(int(n), "место", "места", "мест") if n else e(m)}</span>'


def knopka_vyezda(N, t, v, vid, tekst):
    if "мест нет" in mesta(v):
        return f'<a class="btn btn-sm btn-ghost" href="{e(wa(N, t_("Здравствуйте! На тур «{n}» {d} мест нет. Подскажите другую дату.", n=t.get("название"), d=daty_str(v))))}" target="_blank" rel="noopener">Другая дата</a>'
    return f'<a class="btn btn-sm {vid}" href="{e(wa(N, t_("Здравствуйте! Хочу записаться на тур «{n}», дата: {d}.", n=t.get("название"), d=daty_str(v))))}" target="_blank" rel="noopener">{tekst}</a>'


def foto_tura(t, lenivo=True, perehod=True, w=640, h=800):
    st = f' style="view-transition-name:foto-{t["_id"]}"' if perehod else ""
    if t["_foto"]:
        return img(t["_foto"], t.get("название"), lenivo, st)
    return gory(t["_id"], w, h).replace("<svg ", f"<svg{st} ", 1)


def kartochka(S, t):
    v = blizh_vyezd(S, t)
    meta = [x for x in (t.get("длительность"), t.get("направление")) if x]
    return f"""<a class="tcard" href="/tury/{t['_id']}/" data-tip="{e(t['_tip'])}" data-napr="{e(t.get('направление'))}">
 {foto_tura(t)}
 {f'<span class="tdate">{e(daty_str(v))}</span>' if v else ''}
 <span class="tbody"><span class="tmeta">{e(', '.join(meta))}</span>
  <span class="tname">{e(t.get('название'))}</span>
  <span class="tanons">{e(t.get('короткий анонс'))}</span>
  <span class="tfoot">{tsena_html(t)}<span class="tgo">{ik('strelka')}</span></span></span>
</a>"""


# ---------- страницы ----------
def doroga(S):
    odno = [t for t in S["tury"] if t["_tip"] == "однодневный"]
    mnogo = [t for t in S["tury"] if t["_tip"] == "многодневный"]
    filtr = ('<div class="filtr" role="group" aria-label="Какие туры показать"><button class="on" data-f="" aria-pressed="true">Все</button>'
             '<button data-f="однодневный" aria-pressed="false">На один день</button><button data-f="многодневный" aria-pressed="false">На несколько дней</button></div>') if odno and mnogo else ""
    return f"""<section class="marshruty" id="vybor">
 <div class="wrap head row"><h2>Куда поедем</h2>{filtr}</div>
 <div class="lenta" id="lenta" tabindex="-1">{"".join(kartochka(S, t) for t in odno + mnogo)}</div>
 <div class="wrap doroga-w"><div class="doroga" id="doroga" hidden>
   <div class="polotno"><i id="proehali"></i></div>
   <div class="jeep" id="jeep" role="slider" tabindex="0" aria-label="Листать маршруты машинкой" aria-valuemin="1" aria-valuenow="1"><span class="podskazka" id="podskazka">Потяните машинку</span>{JEEP_BOK}</div>
  </div>
  <p class="vse"><a href="/odnodnevnye/">Все однодневные туры {ik('strelka')}</a><a href="/mnogodnevnye/">Все многодневные путешествия {ik('strelka')}</a></p>
 </div>
</section>"""


def tablo(S, vv):
    N = S["nastr"]
    out = ""
    for v in vv:
        t = v["_tur"]
        out += f"""<li class="srow" data-tip="{e(t['_tip'])}">
   <span class="s-date">{e(daty_str(v))}<small>{e(dni_ned(v))}</small></span>
   <span class="s-main"><a class="s-name" href="/tury/{t['_id']}/">{e(t.get('название'))}</a>
    <span class="s-meta">{e(', '.join(x for x in (t.get('длительность'), v.get('примечание')) if x))}</span></span>
   {mesta(v) or '<span></span>'}
   <span class="s-price">{e(dengi(t.get('цена')) or 'по запросу')}</span>
   {knopka_vyezda(N, t, v, 'btn-acc', 'Записаться')}</li>"""
    return f'<ul class="sched">{out}</ul>'


def podbor(S):
    dan = [{"id": t["_id"], "n": t.get("название"), "t": t["_tip"], "d": t.get("направление") or "", "a": t.get("короткий анонс") or "",
            "c": dengi(t.get("цена")) or tr("Цена по запросу"), "f": s_put(t["_foto"]) if t["_foto"] else ""} for t in S["tury"]]
    if len(dan) < 3:
        return ""
    num = re.sub(r"\D", "", S["nastr"].get("whatsapp", ""))
    return f"""<section class="podbor" id="podbor"><div class="wrap podbor-in">
 <div><h2>Не знаете, что выбрать?</h2><p class="lead">Ответьте на три вопроса. Покажем подходящий маршрут и подготовим сообщение для WhatsApp.</p></div>
 <div class="qbox" id="qbox" data-wa="{num}" data-tur="{s_put(PREF() + '/tury/')}" aria-live="polite"><p>Напишите нам, и мы подберём тур.</p>
  <a class="btn btn-acc" href="{e(wa(S['nastr'], 'Здравствуйте! Помогите подобрать тур.'))}" target="_blank" rel="noopener">Написать в WhatsApp</a></div>
 <script type="application/json" id="qdata">{json_v_html(dan)}</script>
</div></section>"""


def glavnaya(S):
    N = S["nastr"]
    odno = [t for t in S["tury"] if t["_tip"] == "однодневный"]
    mnogo = [t for t in S["tury"] if t["_tip"] == "многодневный"]
    tseny = [int(re.sub(r"\D", "", t["цена"])) for t in odno if re.sub(r"\D", "", t.get("цена") or "")]
    ot = t_("От {p} с человека", p=dengi(str(min(tseny)))) if tseny else ""
    blizh = S["vse_vyezdy"][:5]
    polosa = ""
    if odno:
        polosa += f'<a href="/odnodnevnye/"><b>{e(t_("{m} на один день", m=mnozh(len(odno), "маршрут", "маршрута", "маршрутов")))}</b><span>{e(ot or "Утром выезд, вечером дома")}</span></a>'
    if blizh:
        polosa += f'<a href="/raspisanie/"><b>{e(t_("Ближайший выезд {d}", d=daty_str(blizh[0])))}</b><span>{e(blizh[0]["_tur"].get("название"))}</span></a>'
    elif mnogo:
        polosa += f'<a href="/mnogodnevnye/"><b>{e(t_("{m} на несколько дней", m=mnozh(len(mnogo), "путешествие", "путешествия", "путешествий")))}</b><span>{e(", ".join(dict.fromkeys(t.get("направление") for t in mnogo[:3] if t.get("направление"))))}</span></a>'
    if N.get("награда"):
        polosa += f'<a href="/o-nas/"><b>{e(N["награда"])}</b><span>Посмотреть диплом</span></a>'
    vyezdy = f"""<section class="wrap block"><div class="head row"><h2>Ближайшие выезды</h2><a class="btn btn-ghost" href="/raspisanie/">Всё расписание</a></div>{tablo(S, blizh)}</section>""" if blizh else ""
    podhod = "".join(f"<li>{ik('galka')}<p>{e(x)}</p></li>" for x in spisok(N.get("наш подход")))
    formaty = "".join(f'<a class="vid" href="{h}">{img(f)}<span><b>{e(a)}</b><small>{e(b)}</small></span>{ik("strelka")}</a>' for h, f, a, b in [
        ("/individualnye/", "/img/hrust.jpg", "Своей компанией", "Маршрут и дата только для вас"),
        ("/korporativnye/", "/img/koster.jpg", "Коллективом", "Выезд для команды и партнёров"),
        ("/arenda/", "/img/car-skidoo.jpg", "Взять машину или снегоход", "Аренда для своей поездки")])
    telo = f"""
<section class="hero">
 <video class="hero-video" autoplay muted loop playsinline poster="/img/hero.jpg" aria-hidden="true">
  <source src="/video/hero-m.mp4" media="(max-width: 700px)" type="video/mp4"><source src="/video/hero.mp4" type="video/mp4"></video>
 <div class="hero-shade"></div>
 <div class="wrap hero-in">
  <h1>{e(N.get('заголовок главной'))}</h1>
  <p class="lead">{e(N.get('текст главной'))}</p>
  <div class="hero-btns"><a class="btn btn-acc" href="#vybor">Выбрать тур</a>
   <a class="btn btn-light" href="{'/raspisanie/' if blizh else '#podbor'}">{'Расписание выездов' if blizh else 'Подобрать за три вопроса'}</a></div>
 </div>
 <div class="polosa"><div class="wrap">{polosa}</div></div>
</section>
{doroga(S)}
{vyezdy}
{podbor(S)}
<section class="wrap block pochemu">
 <figure>{img('/img/car-prado-exp.jpg', 'Экспедиционный Toyota Land Cruiser Prado на осеннем склоне')}</figure>
 <div><h2>Горы ВКО с теми, кто знает дорогу</h2><ul class="podhod">{podhod}</ul><a class="ssylka" href="/o-nas/">Подробнее о нас {ik('strelka')}</a></div>
</section>
<section class="wrap block vidy-w"><h2>Поехать по-своему</h2><div class="vidy">{formaty}</div></section>
{komanda_html(S)}
{otzyvy_html(S)}
{cta(S)}"""
    sayt = CFG.get("site_url", "").rstrip("/")
    ld = {"@context": "https://schema.org", "@type": "TravelAgency", "name": N.get("название"), "url": sayt + PREF() + "/", "image": sayt + "/img/og.jpg",
          "telephone": N.get("телефон"), "address": {"@type": "PostalAddress", "addressLocality": N.get("город"), "addressCountry": "KZ"},
          "sameAs": [x for x in (N.get("instagram"),) if x]}
    if N.get("награда"):
        ld["award"] = N["награда"]
    return stranitsa(S, "/", t_("{n} — джип-туры по Алтаю и ВКО из Усть-Каменогорска", n=N.get("название")),
                     N.get("текст главной", ""), telo, og="/img/og.jpg", glavnaya=True, dannye=[ld])


def komanda_html(S):
    if not S["komanda"]:
        return ""
    k = ""
    for c in S["komanda"]:
        f = foto(c.get("фото"))
        k += f"""<li class="person">{img(f, c.get('имя')) if f else gory(c.get('имя') or 'x', 300, 360)}
  <h3>{e(c.get('имя'))}</h3><p class="rol">{e(c.get('роль'))}</p><p>{e(c.get('о себе'))}</p></li>"""
    return f'<section class="wrap block"><h2>Кто поедет с вами</h2><ul class="people">{k}</ul></section>'


def otzyvy_html(S, tur=None):
    oo = [o for o in S["otzyvy"] if da(o.get("показывать") or "да")]
    if tur:
        oo = [o for o in oo if o.get("тур", "").strip().lower() in (tur.get("название", "").lower(), tur["_id"])]
    if not oo:
        return ""
    k = "".join(f"""<figure class="review"><blockquote>{e(o.get('текст отзыва'))}</blockquote>
  <figcaption><b>{e(o.get('имя'))}</b>{('<span>' + e(o.get('тур')) + '</span>') if o.get('тур') else ''}</figcaption></figure>""" for o in oo[:9])
    return f'<section class="{"sec" if tur else "wrap block"}"><h2>Что говорят гости</h2><div class="reviews">{k}</div></section>'


def cta(S, tekst="Здравствуйте! Хочу подобрать тур."):
    N = S["nastr"]
    return f"""<section class="cta">{gory('Белуха', 900, 620, 'cta-gory')}{kromka('cta', 'vverh')}<div class="wrap cta-in">
 <h2>Поехали с нами</h2><p>Напишите, когда свободны и сколько вас. Подскажем маршрут и ближайшую дату.</p>
 <div class="hero-btns"><a class="btn btn-wa" href="{e(wa(N, tekst))}" target="_blank" rel="noopener">{WA_IK}Написать в WhatsApp</a>
 <a class="btn btn-light" href="{e(tel_ssylka(N))}">{e(N.get('телефон'))}</a></div>
</div></section>"""


def razdel(S, tip, put, h1, lead):
    tury = [t for t in S["tury"] if t["_tip"] == tip]
    if tip == "многодневный":
        bloki = ""
        for t in tury:
            v = blizh_vyezd(S, t)
            tochki = spisok(t.get("точки маршрута"))
            put_html = f'<p class="cherez">{"".join(f"<span>{e(x)}</span>" for x in tochki)}</p>' if tochki else ""
            fakty = "".join(f"<li>{e(x)}</li>" for x in (t.get("длительность"), t_("Ближайший выезд {d}", d=daty_str(v)) if v else "", t.get("направление")) if x)
            bloki += f"""<article class="bigtur"><a class="bigtur-f" href="/tury/{t['_id']}/" tabindex="-1" aria-hidden="true">{foto_tura(t, w=900, h=680)}</a>
 <div><ul class="bigtur-m">{fakty}</ul><h2><a href="/tury/{t['_id']}/">{e(t.get('название'))}</a></h2>
 <p>{e(t.get('короткий анонс'))}</p>{put_html}
 <div class="bigtur-n">{tsena_html(t)}<a class="btn btn-acc" href="/tury/{t['_id']}/">Смотреть программу</a></div></div></article>"""
        filtr = ""
    else:
        napr = list(dict.fromkeys(t.get("направление") for t in tury if t.get("направление")))
        filtr = ('<div class="filtr" data-setka role="group" aria-label="Направление"><button class="on" data-f="" aria-pressed="true">Все</button>'
                 + "".join(f'<button data-f="{e(g)}" aria-pressed="false">{e(g)}</button>' for g in napr) + "</div>") if len(napr) > 1 else ""
        bloki = '<div class="setka">' + "".join(kartochka(S, t) for t in tury) + "</div>"
    telo = f"""{shapka(h1, lead)}
<div class="wrap block">{filtr}{bloki if tury else '<p class="note">Скоро здесь появятся маршруты.</p>'}</div>{cta(S)}"""
    return stranitsa(S, put, f"{h1} — {S['nastr'].get('название')}", lead, telo, og=next((t["_foto"] for t in tury if t["_foto"]), ""))


def marshrut_svg(tochki):
    """Дорога по точкам из таблицы. Джип и пройденный след двигает site.js при прокрутке."""
    sh, x = 104, [44, 116]
    pts = [(x[i % 2], 40 + i * sh) for i in range(len(tochki))]
    d = f"M{pts[0][0]} {pts[0][1]}" + "".join(f" C{a[0]} {a[1] + sh * .55:.0f} {b[0]} {b[1] - sh * .55:.0f} {b[0]} {b[1]}" for a, b in zip(pts, pts[1:]))
    h = pts[-1][1] + 40
    znaki = "".join(f'<circle cx="{a}" cy="{b}" r="7"/>' for a, b in pts)
    li = "".join(f'<li style="top:{b}px">{e(n)}</li>' for (a, b), n in zip(pts, tochki))
    return f"""<div class="put" data-put style="height:{h}px"><svg width="160" height="{h}" viewBox="0 0 160 {h}" aria-hidden="true">
 <path class="put-kray" d="{d}"/><path class="put-asfalt" d="{d}"/><path class="put-sled" pathLength="1" d="{d}"/><path class="put-razm" d="{d}"/>
 <g class="put-znak">{znaki}</g>{JEEP_VERH.replace('<g class="jeep-verh">', f'<g class="jeep-verh" transform="translate({pts[0][0]} {pts[0][1]}) rotate(90)">', 1)}</svg><ol>{li}</ol></div>"""


def tur_stranitsa(S, t):
    N = S["nastr"]
    prog = S["programma"].get(t["_id"], [])
    vy = S["vyezdy"].get(t["_id"], [])
    nazv = t.get("название")
    zapis = t_("Здравствуйте! Хочу записаться на тур «{n}».", n=nazv)
    fakty = [("Длительность", t.get("длительность")), ("Старт", t.get("старт")), ("Финиш", t.get("финиш") if t.get("финиш") != t.get("старт") else ""),
             ("Ближайшая дата", daty_str(vy[0]) if vy else ""), ("Нагрузка", t.get("нагрузка")), ("Возраст", t.get("возраст"))]
    fakty_html = "".join(f"<div><dt>{e(a)}</dt><dd>{e(b)}</dd></div>" for a, b in fakty if b)
    vpech = spisok(t.get("главные впечатления"))
    tochki = spisok(t.get("точки маршрута"))
    gal = [g for g in (foto(x) for x in spisok(t.get("галерея"))) if g]

    def sp(zag, v, znak):
        xs = spisok(v)
        return f'<div class="usl"><h3>{e(zag)}</h3><ul class="spis">{"".join(f"<li>{ik(znak)}{e(x)}</li>" for x in xs)}</ul></div>' if xs else ""

    usl_html = "".join(f'<div class="usl"><h3>{e(a)}</h3><p>{e(b)}</p></div>' for a, b in
                       [("Транспорт", t.get("транспорт")), ("Проживание", t.get("проживание")), ("Питание", t.get("питание"))] if b)
    usl_html += sp("Входит в стоимость", t.get("входит в стоимость"), "galka") + sp("Оплачивается отдельно", t.get("оплачивается отдельно"), "plyus")
    odin = len(prog) == 1
    dni = "".join(f"""<li class="day">{'' if odin else f'<span class="day-n">{e(t_("День {n}", n=d.get("день")))}</span>'}<div><h3>{e(d.get('заголовок дня'))}</h3>
  {''.join(f'<p>{e(p)}</p>' for p in abzacy(d.get('что делаем')))}</div></li>""" for d in prog)
    daty_html = "".join(f"""<li><span>{e(daty_str(v))}<small>{e(dni_ned(v))}</small>{mesta(v)}</span>{knopka_vyezda(N, t, v, 'btn-ghost', 'Выбрать')}</li>""" for v in vy)
    komu = t.get("кому подойдёт")
    osob = "".join(f"<p>{e(x)}</p>" for x in abzacy(t.get("особенности поездки")))
    soboy = sp("С собой", t.get("что взять с собой"), "galka") + (f'<div class="usl"><h3>Документы</h3><p>{e(t.get("документы"))}</p></div>' if t.get("документы") else "")
    gal_html = ('<section class="sec"><h2>Фото</h2><div class="gallery">' + "".join(f'<button type="button" data-foto="{e(s_put(g))}" aria-label="{e(t_("Открыть фото {n}", n=i))}">{img(g)}</button>' for i, g in enumerate(gal, 1)) + "</div></section>") if gal else ""
    mnogo = t["_tip"] == "многодневный"
    razd, razd_n = ("mnogodnevnye", "Многодневные путешествия") if mnogo else ("odnodnevnye", "Однодневные туры")
    eshche = sorted((x for x in S["tury"] if x is not t), key=lambda x: (x["_tip"] != t["_tip"], x.get("направление") != t.get("направление"), x["_por"]))[:3]
    p = dengi(t.get("цена"))
    telo = f"""
<section class="tour-hero"><div class="wrap tour-hero-in">
 <div class="tour-hero-t"><nav class="crumbs" aria-label="Где вы"><a href="/">Главная</a><span>/</span><a href="/{razd}/">{razd_n}</a></nav>
  <h1>{e(nazv)}</h1><p class="lead">{e(t.get('короткий анонс'))}</p>
  <dl class="facts">{fakty_html}</dl></div>
 <figure class="tour-hero-f">{foto_tura(t, lenivo=False)}</figure></div>{kromka(t['_id'])}</section>
<div class="wrap tour">
 <article class="tour-main">
  {'<p class="draft">Программа ещё уточняется: даты, цены и условия могут измениться.</p>' if da(t.get("черновик")) else ''}
  <section class="sec story">{''.join(f'<p>{e(x)}</p>' for x in abzacy(t.get('описание')))}</section>
  {f'<section class="sec"><h2>Главные впечатления</h2><ul class="vpech">{"".join(f"<li>{e(x)}</li>" for x in vpech)}</ul></section>' if vpech else ''}
  {f'<section class="sec"><h2>Маршрут</h2>{marshrut_svg(tochki)}</section>' if len(tochki) > 1 else ''}
  {f'<section class="sec"><h2>{"Программа" if odin else "Программа по дням"}</h2><ol class="days">{dni}</ol></section>' if prog else ''}
  {gal_html}
  {f'<section class="sec"><h2>Условия</h2><div class="usls">{usl_html}</div></section>' if usl_html else ''}
  {f'<section class="sec"><h2>Что взять с собой</h2><div class="usls">{soboy}</div></section>' if soboy else ''}
  {f'<section class="sec"><h2>Кому подойдёт</h2><p class="txt">{e(komu)}</p></section>' if komu else ''}
  {f'<section class="sec story"><h2>Особенности поездки</h2>{osob}</section>' if osob else ''}
  <section class="sec"><h2>Как записаться</h2><p class="txt">{e(t.get('условия бронирования') or N.get('условия бронирования'))}</p>
   {'<p class="txt">К этому туру можно присоединиться на своей машине. Условия подскажем в WhatsApp.</p>' if da(t.get('можно на своём авто')) else ''}</section>
  {otzyvy_html(S, t)}
 </article>
 <aside class="tour-side"><div class="side-card">
  {tsena_html(t, True)}
  {f'<h2 class="side-h">Даты</h2><ul class="dates">{daty_html}</ul>' if vy else '<p class="side-p">Ближайшую дату и наличие мест подскажем в WhatsApp.</p>'}
  <a class="btn btn-acc wide" href="{e(wa(N, zapis))}" target="_blank" rel="noopener">Записаться в WhatsApp</a>
  <a class="btn btn-ghost wide" href="{e(wa(N, t_('Здравствуйте! Есть вопрос по туру «{n}».', n=nazv)))}" target="_blank" rel="noopener">Задать вопрос</a>
 </div></aside>
</div>
{f'<section class="wrap block eshche"><h2>Куда ещё поехать</h2><div class="setka">{"".join(kartochka(S, x) for x in eshche)}</div></section>' if eshche else ''}
<div class="mob-book">{tsena_html(t)}<a class="btn btn-acc" href="{e(wa(N, zapis))}" target="_blank" rel="noopener">Записаться</a></div>"""
    sayt = CFG.get("site_url", "").rstrip("/")
    ld = {"@context": "https://schema.org", "@type": "TouristTrip", "name": nazv, "description": t.get("короткий анонс"), "url": f"{sayt}{PREF()}/tury/{t['_id']}/",
          "provider": {"@type": "TravelAgency", "name": N.get("название"), "telephone": N.get("телефон")}}
    if t["_foto"].startswith("/"):
        ld["image"] = sayt + t["_foto"]
    if tochki:
        ld["itinerary"] = {"@type": "ItemList", "itemListElement": [{"@type": "ListItem", "position": i, "name": x} for i, x in enumerate(tochki, 1)]}
    if p:
        ld["offers"] = {"@type": "Offer", "price": re.sub(r"\D", "", p), "priceCurrency": "KZT"}
    return stranitsa(S, f"/tury/{t['_id']}/", f"{nazv} — {N.get('название')}", t.get("короткий анонс", ""), telo, og=t["_foto"], dannye=[ld])


def raspisanie(S):
    N = S["nastr"]
    vv = S["vse_vyezdy"]
    if vv:
        po_mes = {}
        for v in vv:
            po_mes.setdefault((v["_s"].year, v["_s"].month), []).append(v)
        filtr = ('<div class="filtr" data-raspis role="group" aria-label="Какие выезды показать"><button class="on" data-f="" aria-pressed="true">Все</button><button data-f="однодневный" aria-pressed="false">Однодневные</button><button data-f="многодневный" aria-pressed="false">Многодневные</button></div>'
                 if len({v["_tur"]["_tip"] for v in vv}) > 1 else "")
        telo_r = filtr + "".join(f'<section class="month"><h2>{(MES_YAZ[YAZ][m - 1].capitalize() if YAZ in MES_YAZ else MES_IM[m - 1])} {g}</h2>{tablo(S, xs)}</section>' for (g, m), xs in po_mes.items())
    else:
        telo_r = f"""<div class="pusto"><h2>Ближайшую дату подскажем в WhatsApp</h2><p>Напишите, когда вам удобно и куда хотите поехать. Ответим, есть ли выезд и свободные места.</p>
 <a class="btn btn-acc" href="{e(wa(N, 'Здравствуйте! Подскажите ближайшие выезды.'))}" target="_blank" rel="noopener">Узнать даты в WhatsApp</a></div>
 <section class="block-v"><h2>Куда можно поехать</h2><div class="setka">{"".join(kartochka(S, t) for t in S["tury"][:6])}</div></section>"""
    telo = f'{shapka("Расписание выездов", "Все ближайшие однодневные туры и путешествия в одном месте.")}<div class="wrap block">{telo_r}</div>{cta(S)}'
    return stranitsa(S, "/raspisanie/", f"Расписание выездов — {N.get('название')}", "Ближайшие даты джип-туров из Усть-Каменогорска", telo)


def format_stranitsa(S, klyuch_, put, h1, lead, tekst_wa):
    N = S["nastr"]
    ff = [f for f in S["formaty"] if f.get("страница", "").strip().lower().startswith(klyuch_)]
    karty = ""
    for f in ff:
        p = foto(f.get("фото"))
        karty += f"""<article class="fmt">{img(p) if p else gory(f.get('название') or 'x', 480, 360)}<div><h2>{e(f.get('название'))}</h2><p>{e(f.get('описание'))}</p></div></article>"""
    forma = f"""<form class="req" data-wa="{e(re.sub(r'[^0-9]', '', N.get('whatsapp', '')))}" data-start="{e(tekst_wa)}">
  <h2>Расскажите о поездке</h2><p>Заполните, что знаете. Откроется WhatsApp с готовым сообщением, его останется отправить.</p>
  <label>Ваше имя<input name="Имя" autocomplete="name"></label>
  <div class="para"><label>Сколько человек<input name="Человек" inputmode="numeric"></label>
  <label>Сколько дней<select name="Дней"><option>Один день</option><option>2–3 дня</option><option>Больше 3 дней</option><option>Пока не знаю</option></select></label></div>
  <label>Когда хотите поехать<input name="Даты" placeholder="Например, в конце января"></label>
  <label>Пожелания<textarea name="Пожелания" rows="3" placeholder="Что хотите увидеть, кто едет"></textarea></label>
  <button class="btn btn-acc wide" type="submit">Открыть WhatsApp с сообщением</button>
 </form>"""
    telo = f'{shapka(h1, lead)}<div class="wrap block two-col"><div class="fmts">{karty}</div>{forma}</div>'
    return stranitsa(S, put, f"{h1} — {N.get('название')}", lead, telo)


def arenda(S):
    N = S["nastr"]
    gruppy = {}
    for a in S["arenda"]:
        if da(a.get("показывать") or "да") and a.get("название"):
            gruppy.setdefault((a.get("раздел") or "другое").strip().lower(), []).append(a)
    imena = {"машина": "Машины", "снегоход": "Снегоходы", "инвентарь": "Снаряжение"}

    def knopka(a, tekst="Узнать условия"):
        return f'<a class="btn btn-sm btn-ghost" href="{e(wa(N, t_("Здравствуйте! Хочу узнать условия аренды: {n}.", n=a.get("название", ""))))}" target="_blank" rel="noopener">{tekst}</a>'

    bloki = ""
    for g, xs in gruppy.items():
        s_foto = [(a, foto(a.get("фото"))) for a in xs]
        est = [f for _, f in s_foto if f]
        if len(est) > 1:
            k = "".join(f"""<article class="mash">{img(f, a.get('название')) if f else gory(a.get('название'), 480, 560)}<h3>{e(a.get('название'))}</h3>
  {f"<p>{e(a.get('описание'))}</p>" if a.get('описание') else ''}<div>{f'<span class="price">{e(dengi(a.get("цена")))}<small>{e(a.get("к цене"))}</small></span>' if dengi(a.get('цена')) else ''}{knopka(a)}</div></article>""" for a, f in s_foto)
            vnutri = f'<div class="mashiny">{k}</div>'
        else:  # одно фото на раздел — прайс-лист рядом с фото
            op = next((a.get("описание") for a in xs if a.get("описание")), "")
            st = "".join(f'<li><span>{e(a.get("название"))}</span><b>{e(dengi(a.get("цена")) or "по запросу")}</b>{knopka(a, "Узнать")}</li>' for a in xs)
            vnutri = f'<div class="prays{"" if est else " bez"}">{img(est[0]) if est else ""}<div>{f"<p>{e(op)}</p>" if op else ""}<ul>{st}</ul></div></div>'
        bloki += f'<section class="group"><h2>{e(imena.get(g, g.capitalize()))}</h2>{vnutri}</section>'
    telo = f"""{shapka("Аренда машин и снегоходов", "Поезжайте своим маршрутом и в своём темпе. Напишите, куда и когда собираетесь, и мы расскажем условия.")}
<div class="wrap block">{bloki or '<p class="note">Напишите нам, и мы расскажем, что есть в наличии.</p>'}</div>{cta(S, "Здравствуйте! Хочу узнать об аренде.")}"""
    return stranitsa(S, "/arenda/", f"Аренда внедорожников и снегоходов — {N.get('название')}", "Аренда Toyota Land Cruiser Prado, RAV4, Camry и снегоходов с гидом в Усть-Каменогорске", telo, og="/img/og.jpg")


def o_nas(S):
    N = S["nastr"]
    podhod = "".join(f"<li>{ik('galka')}<p>{e(x)}</p></li>" for x in spisok(N.get("наш подход")))
    vopr = "".join(f'<details class="faq"><summary>{e(q.get("вопрос"))}{ik("plyus")}</summary><p>{e(q.get("ответ"))}</p></details>' for q in S["voprosy"])
    telo = f"""{shapka("О нас", N.get('текст о нас'))}
<section class="wrap block pochemu"><figure>{img('/img/flag.jpg', 'Путешественник под развевающимся флагом Казахстана')}</figure>
 <div><h2>Как мы возим</h2><ul class="podhod">{podhod}</ul>
 <figure class="award">{img('/img/diplom.jpg', t_('Диплом: {n}', n=N.get('награда') or ''))}<figcaption>{e(N.get('награда'))}</figcaption></figure></div>
</section>
{komanda_html(S)}{otzyvy_html(S)}
{f'<section class="wrap block faq-w"><h2>Частые вопросы</h2><div class="faqs">{vopr}</div></section>' if vopr else ''}
{cta(S)}"""
    ld = [{"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q.get("вопрос"), "acceptedAnswer": {"@type": "Answer", "text": q.get("ответ")}} for q in S["voprosy"]]}] if S["voprosy"] else []
    return stranitsa(S, "/o-nas/", f"О нас — {N.get('название')}", N.get("текст о нас", ""), telo, og="/img/diplom.jpg", dannye=ld)


def kontakty(S):
    N = S["nastr"]
    stroki = [(wa(N, "Здравствуйте!"), WA_IK, "WhatsApp", N.get("телефон"), "Написать"), (tel_ssylka(N), ik("tel"), "Телефон", N.get("телефон"), "Позвонить")]
    if N.get("instagram"):
        stroki.append((N["instagram"], ik("insta"), "Instagram", "@" + N["instagram"].rstrip("/").split("/")[-1], "Открыть"))
    if N.get("2гис"):
        stroki.append((N["2гис"], ik("karta"), "2ГИС", N.get("город"), "На карте"))
    k = "".join(f'<li><a href="{e(h)}"{"" if h.startswith("tel:") else " target=_blank rel=noopener"}>{z}<span>{e(a)}</span><b>{e(b)}</b><em>{e(c)}</em></a></li>' for h, z, a, b, c in stroki)
    telo = f'{shapka("Контакты", "Быстрее всего отвечаем в WhatsApp.")}<section class="wrap block kont-w"><ul class="kont">{k}</ul>{img("/img/og.jpg", "Экспедиционный внедорожник DriveJeepKZ")}</section>'
    return stranitsa(S, "/kontakty/", f"Контакты — {N.get('название')}", "Телефон и WhatsApp DriveJeepKZ", telo)


# ---------- сборка ----------
def podgotovit(d):
    nastr = {klyuch(r.get("параметр", "")): r.get("значение", "") for r in d["Настройки"]}
    tury, ids = [], set()
    for i, r in enumerate(d["Туры"]):
        if not da(r.get("показывать") or "да") or not r.get("название"):
            continue
        tid = slug(r.get("id"), r.get("название"))
        while tid in ids:
            tid += "-2"
        ids.add(tid)
        r["_id"] = tid
        tip = (r.get("тип") or "").lower()
        r["_tip"] = "многодневный" if tip.startswith("мног") else "однодневный"
        r["_foto"] = foto(r.get("фото"))
        try:
            r["_por"] = float(r.get("порядок") or 1000 + i)
        except ValueError:
            r["_por"] = 1000 + i
        tury.append(r)
    for r in tury + d["Программа"]:
        for k, v in r.items():
            if isinstance(v, str) and not k.startswith("_"):
                r[k] = chistka(v)
    tury.sort(key=lambda t: t["_por"])
    po_id = {t["_id"]: t for t in tury}
    po_imeni = {t.get("название", "").lower(): t for t in tury}
    najti = lambda v: po_id.get(slug(v, v)) or po_imeni.get((v or "").strip().lower())
    programma = {}
    for r in d["Программа"]:
        t = najti(r.get("id тура"))
        if t:
            programma.setdefault(t["_id"], []).append(r)
        elif r.get("id тура"):
            preduprezhdeniya.append(f"Программа: тур «{r.get('id тура')}» не найден на листе «Туры»")
    for k in programma:
        programma[k].sort(key=lambda x: int(re.sub(r"\D", "", x.get("день") or "0") or 0))
    vyezdy, vse = {}, []
    for r in d["Выезды"]:
        t = najti(r.get("id тура"))
        s = data_(r.get("дата начала"))
        if not t or not s:
            preduprezhdeniya.append(f"Выезды: строка пропущена (тур «{r.get('id тура')}», дата «{r.get('дата начала')}»)")
            continue
        r["_s"], r["_e"], r["_tur"] = s, data_(r.get("дата окончания")) or s, t
        if r["_e"] < SEGODNYA:
            continue
        vyezdy.setdefault(t["_id"], []).append(r)
        vse.append(r)
    for k in vyezdy:
        vyezdy[k].sort(key=lambda x: x["_s"])
    vse.sort(key=lambda x: x["_s"])
    return {"nastr": nastr, "tury": tury, "programma": programma, "vyezdy": vyezdy, "vse_vyezdy": vse,
            "arenda": d["Аренда"], "otzyvy": d["Отзывы"], "komanda": d["Команда"], "formaty": d["Форматы"], "voprosy": d["Вопросы"]}


if "--koren" in sys.argv:  # предпросмотр у себя: сайт в корне, а не в подпапке
    CFG["base_path"] = ""
BAZA = "/" + CFG.get("base_path", "").strip("/") + "/" if CFG.get("base_path", "").strip("/") else "/"


VERSIYA = hashlib.md5((ROOT / "assets/site.css").read_bytes() + (ROOT / "assets/site.js").read_bytes()).hexdigest()[:8]


def PREF(yaz=None):
    yaz = yaz or YAZ
    return "" if yaz == "ru" else "/" + yaz


SLOVA_JS = re.findall(r"T\('([^']+)'\)", (ROOT / "assets/site.js").read_text(encoding="utf-8"))


def perevesti_html(t):
    """Подписи сайта (меню, кнопки, заголовки) переводятся в готовой странице: текст между тегами и подписи в атрибутах."""
    if YAZ == "ru":
        return t.replace('href="@', 'href="')
    hvost = " — DriveJeepKZ"

    def odno(x):
        ch = html.unescape(x)
        sut = ch.strip()
        if not KIR.search(sut):
            return x
        p = tr0(sut)
        if p is None and sut.endswith(hvost):
            p0 = tr0(sut[:-len(hvost)])
            p = p0 + hvost if p0 else None
        if p is None:
            if YAZ == "en":
                NET_PEREVODA.setdefault(norm(sut), set()).add("en")
            return x
        return x.replace(x.strip(), html.escape(p, quote=True))

    chasti = re.split(r"(<script.*?</script>|<nav class=\"yaz\".*?</nav>)", t, flags=re.S)
    for i in range(0, len(chasti), 2):
        c = re.sub(r">([^<>]+)<", lambda m: ">" + odno(m.group(1)) + "<", chasti[i])
        c = re.sub(r'( (?:alt|aria-label|placeholder|data-start|name|content)=")([^"]*)"', lambda m: m.group(1) + odno(m.group(2)) + '"', c)
        chasti[i] = re.sub(r'(<a\b[^>]*? href=")(/(?!/)[^"]*)"', lambda m: m.group(1) + PREF() + m.group(2) + '"', c)
    return "".join(chasti).replace('href="@', 'href="')


def s_put(p):
    """Адрес для скрипта (в data-атрибутах): сразу с подпапкой."""
    return BAZA + p.lstrip("/") if p.startswith("/") else p


def s_bazoy(tekst):
    """Сайт может жить в подпапке (annapjat.github.io/drivejeepkz-site/) — дописываем её ко всем ссылкам от корня."""
    if BAZA == "/":
        return tekst
    return re.sub(r'((?:href|src|poster)=")/(?!/)', r"\1" + BAZA, tekst).replace("url(/", "url(" + BAZA)


def tipograf(t):
    """Короткие предлоги не висят в конце строки. Только текст между тегами, скрипты не трогаем."""
    def kusok(m):
        return re.sub(r"(?<![\w-])([А-Яа-яЁё]{1,2}) (?=\S)", "\\1\u00a0", m.group(0))
    chasti = re.split(r"(<script.*?</script>|<head>.*?</head>)", t, flags=re.S)
    return "".join(c if i % 2 else re.sub(r">[^<>]+<", kusok, c) for i, c in enumerate(chasti))


def zapisat(put, tekst):
    tekst = s_bazoy(perevesti_html(tipograf(tekst) if YAZ == "ru" else tekst))
    put = PREF() + put
    f = DIST / put.strip("/") / "index.html"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(tekst, encoding="utf-8")


def main():
    lokalno = "--local" in sys.argv
    dannye = zagruzit(lokalno)  # до очистки dist/: не скачалось — прежняя сборка цела
    if DIST.exists():
        sohr = {p.name: p.read_bytes() for p in (DIST / "img").glob("drive-*")} if (DIST / "img").exists() else {}
        shutil.rmtree(DIST)
    else:
        sohr = {}
    shutil.copytree(ROOT / "assets", DIST)
    for k, v in sohr.items():
        (DIST / "img" / k).write_bytes(v)
    S = podgotovit(dannye)
    global YAZ
    S0 = S
    for YAZ in YAZYKI:
        S = na_yazyk(S0)
        zapisat("/", glavnaya(S))
        zapisat("/odnodnevnye/", razdel(S, "однодневный", "/odnodnevnye/", "Однодневные туры",
                                        "Поездки на один день из Усть-Каменогорска: утром выезжаем, вечером дома."))
        zapisat("/mnogodnevnye/", razdel(S, "многодневный", "/mnogodnevnye/", "Многодневные путешествия",
                                         "Путешествия на несколько дней по Казахстану и Монголии — с проживанием, питанием и программой по дням."))
        for t in S["tury"]:
            zapisat(f"/tury/{t['_id']}/", tur_stranitsa(S, t))
        zapisat("/raspisanie/", raspisanie(S))
        zapisat("/individualnye/", format_stranitsa(S, "индивид", "/individualnye/", "Индивидуальные поездки",
                                                   "Поездка только для вашей семьи или друзей, в удобную дату и по маршруту под вас.",
                                                   "Здравствуйте! Хочу индивидуальную поездку."))
        zapisat("/korporativnye/", format_stranitsa(S, "корпор", "/korporativnye/", "Корпоративные поездки",
                                                   "Выезды для коллектива и партнёров: на один день или на несколько.",
                                                   "Здравствуйте! Хотим корпоративную поездку."))
        zapisat("/arenda/", arenda(S))
        zapisat("/o-nas/", o_nas(S))
        zapisat("/kontakty/", kontakty(S))
    YAZ, S = "ru", S0
    (DIST / "site.css").write_text(s_bazoy((DIST / "site.css").read_text(encoding="utf-8")), encoding="utf-8")
    (DIST / ".nojekyll").write_text("")
    (DIST / "404.html").write_text(s_bazoy(perevesti_html(stranitsa(S, "/404", "Страница не найдена", "",
        shapka("Здесь дороги нет", "Возможно, тур уже прошёл или ссылка с ошибкой.", '<div class="hero-btns"><a class="btn btn-acc" href="/">На главную</a><a class="btn btn-light" href="/raspisanie/">Расписание</a></div>')))), encoding="utf-8")
    sayt = CFG.get("site_url", "").rstrip("/")
    puti = ["/", "/odnodnevnye/", "/mnogodnevnye/", "/raspisanie/", "/individualnye/", "/korporativnye/", "/arenda/", "/o-nas/", "/kontakty/"] + [f"/tury/{t['_id']}/" for t in S["tury"]]
    if sayt:
        (DIST / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                                          + "".join(f"<url><loc>{sayt}{PREF(k)}{p}</loc></url>" for p in puti for k in YAZYKI) + "</urlset>", encoding="utf-8")
        (DIST / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {sayt}/sitemap.xml\n", encoding="utf-8")
    print(f"готово: {len(puti)} страниц, туров {len(S['tury'])}, выездов впереди {len(S['vse_vyezdy'])}")
    if NET_PEREVODA:
        print(f"  без перевода, показано по-русски: {len(NET_PEREVODA)}")
        if "--slova" in sys.argv:
            print(json.dumps(sorted(NET_PEREVODA), ensure_ascii=False, indent=0))
    for p in dict.fromkeys(preduprezhdeniya):
        print("  внимание:", p)


if __name__ == "__main__":
    main()
