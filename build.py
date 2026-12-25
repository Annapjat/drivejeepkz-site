#!/usr/bin/env python3
"""Сборка сайта DriveJeepKZ из таблицы.

Данные берутся из Google Таблицы (если в config.json указан sheet_id и таблица открыта
«по ссылке для просмотра»), иначе из папки data/ (те же листы в CSV).
Результат — готовые страницы в папке dist/. Только стандартная библиотека Python.

Запуск:  python3 build.py            — собрать
         python3 build.py --local    — собрать только из data/, без интернета
"""
import csv, datetime as dt, html, io, json, os, re, shutil, sys, urllib.parse, urllib.request, zipfile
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


def zagruzit(lokalno):
    sid = CFG.get("sheet_id", "").strip()
    iz_tablicy = {}
    if sid and not lokalno:
        try:
            req = urllib.request.Request(f"https://docs.google.com/spreadsheets/d/{sid}/export?format=xlsx",
                                         headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                b = r.read()
            if b[:2] != b"PK":
                raise ValueError("пришёл не файл таблицы — таблица закрыта? Нужен доступ «Все, у кого есть ссылка: читатель»")
            iz_tablicy = xlsx_listy(b)
        except Exception as ex:
            preduprezhdeniya.append(f"таблица не скачалась ({ex}); беру файлы data/")
    dannye = {}
    for l in LISTY:
        if l in iz_tablicy:
            tekst = v_csv(iz_tablicy[l])
        else:
            if iz_tablicy:
                preduprezhdeniya.append(f"в таблице нет листа «{l}»; беру data/{l}.csv")
            f = ROOT / "data" / f"{l}.csv"
            tekst = f.read_text(encoding="utf-8") if f.exists() else ""
        dannye[l] = chitat_csv(tekst)
    return dannye


def da(v):
    return (v or "").strip().lower() in ("да", "yes", "1", "+", "true")


def spisok(v):
    return [x.strip() for x in re.split(r"[;\n]", v or "") if x.strip()]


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
    return f"{d.day} {MES[d.month - 1]}"


def dengi(v):
    cif = re.sub(r"[^\d]", "", v or "")
    if not cif:
        return ""
    pre = "от " if re.match(r"\s*от\b", v or "", re.I) else ("до " if re.match(r"\s*до\b", v or "", re.I) else "")
    return pre + f"{int(cif):,}".replace(",", " ") + " ₸"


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
    return f"https://wa.me/{num}?text={urllib.parse.quote(tekst)}"


MENU = [("/odnodnevnye/", "Однодневные"), ("/mnogodnevnye/", "Многодневные"), ("/raspisanie/", "Расписание"),
        ("/individualnye/", "Индивидуальные"), ("/korporativnye/", "Корпоративные"), ("/arenda/", "Аренда"), ("/o-nas/", "О нас"),
        ("/kontakty/", "Контакты")]


def stranitsa(S, put, zagolovok, opisanie, telo, og="", glavnaya=False):
    N = S["nastr"]
    sayt = CFG.get("site_url", "").rstrip("/")
    menu = "".join(f'<a href="{h}"{" aria-current=page" if put.startswith(h) else ""}>{e(t)}</a>' for h, t in MENU)
    og_img = (sayt + og) if og.startswith("/") else og
    kanon = f'<link rel="canonical" href="{sayt}{put}">' if sayt else ""
    return f"""<!doctype html>
<html lang="ru"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{e(zagolovok)}</title>
<meta name="description" content="{e(opisanie)}">
{kanon}
<meta property="og:type" content="website"><meta property="og:title" content="{e(zagolovok)}">
<meta property="og:description" content="{e(opisanie)}">{f'<meta property="og:image" content="{e(og_img)}">' if og_img else ''}
<link rel="icon" href="/img/logo.jpg">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Oswald:wght@500;600;700&family=Onest:wght@400;500;600;700&display=swap">
<link rel="stylesheet" href="/site.css">
</head><body class="{'home' if glavnaya else ''}">
<header class="top{' over' if glavnaya else ''}">
 <div class="wrap top-in">
  <a class="logo" href="/"><img src="/img/logo.jpg" alt="" width="40" height="40"><span>{e(N.get('название', 'DriveJeepKZ'))}</span></a>
  <nav class="menu" id="menu">{menu}</nav>
  <a class="btn btn-wa top-wa" href="{e(wa(N, 'Здравствуйте! Хочу узнать о турах.'))}" target="_blank" rel="noopener">WhatsApp</a>
  <button class="burger" aria-label="Меню" aria-controls="menu" aria-expanded="false"><span></span></button>
 </div>
</header>
<main>{telo}</main>
<footer class="foot">
 <div class="wrap foot-in">
  <div><a class="logo" href="/"><img src="/img/logo.jpg" alt="" width="36" height="36"><span>{e(N.get('название', 'DriveJeepKZ'))}</span></a>
   <p class="muted">Джип-туры по Алтаю и Восточному Казахстану · {e(N.get('город', ''))}</p></div>
  <div class="foot-links">{"".join(f'<a href="{h}">{e(t)}</a>' for h, t in MENU)}</div>
  <div class="foot-contacts">
   <a href="tel:{e(re.sub(r'[^0-9+]', '', N.get('телефон', '')))}">{e(N.get('телефон', ''))}</a>
   <a href="{e(wa(N, 'Здравствуйте!'))}" target="_blank" rel="noopener">WhatsApp</a>
   {f'<a href="{e(N["instagram"])}" target="_blank" rel="noopener">Instagram</a>' if N.get('instagram') else ''}
   {f'<a href="{e(N["2гис"])}" target="_blank" rel="noopener">2ГИС</a>' if N.get('2гис') else ''}
  </div>
 </div>
</footer>
<a class="wa-float" href="{e(wa(N, 'Здравствуйте! Хочу узнать о турах.'))}" target="_blank" rel="noopener" aria-label="Написать в WhatsApp">
 <svg viewBox="0 0 24 24" width="28" height="28" aria-hidden="true"><path fill="currentColor" d="M12 2a10 10 0 0 0-8.6 15.1L2 22l5-1.3A10 10 0 1 0 12 2zm0 18.2a8.2 8.2 0 0 1-4.2-1.2l-.3-.2-3 .8.8-2.9-.2-.3A8.2 8.2 0 1 1 12 20.2zm4.5-6.1c-.2-.1-1.5-.7-1.7-.8-.2-.1-.4-.1-.6.1l-.8 1c-.1.2-.3.2-.5.1a6.7 6.7 0 0 1-3.3-2.9c-.3-.4.2-.4.7-1.3.1-.2 0-.3 0-.4l-.8-1.8c-.2-.5-.4-.4-.6-.4h-.5c-.2 0-.4.1-.7.3-.2.3-.9.9-.9 2.2s.9 2.5 1 2.7c.1.2 1.8 2.8 4.4 3.9 1.6.7 2.3.8 3.1.6.5-.1 1.5-.6 1.7-1.2.2-.6.2-1.1.2-1.2-.1-.1-.3-.2-.5-.3z"/></svg>
</a>
<script src="/site.js" defer></script>
</body></html>"""


def tsena_html(t, krupno=False):
    p = dengi(t.get("цена"))
    if not p:
        return f'<span class="price{" big" if krupno else ""}">Цена по запросу<small>уточняйте в WhatsApp</small></span>'
    return f'<span class="price{" big" if krupno else ""}">{e(p)}<small>{e(t.get("к цене") or "с человека")}</small></span>'


def blizh_vyezd(S, t):
    vs = S["vyezdy"].get(t["_id"], [])
    return vs[0] if vs else None


def daty_str(v):
    s = den(v["_s"])
    if v["_e"] and v["_e"] != v["_s"]:
        s = (f"{v['_s'].day}–{den(v['_e'])}" if v["_s"].month == v["_e"].month else f"{den(v['_s'])} – {den(v['_e'])}")
    return s


def kartochka(S, t):
    v = blizh_vyezd(S, t)
    data = f'<span class="chip chip-date">{e(daty_str(v))}</span>' if v else ""
    dl = f'<span class="chip">{e(t.get("длительность"))}</span>' if t.get("длительность") else ""
    img = f'<img src="{e(t["_foto"])}" alt="{e(t.get("название"))}" loading="lazy">' if t["_foto"] else '<div class="noimg"></div>'
    return f"""<a class="card" href="/tury/{t['_id']}/">
 <div class="card-img">{img}<div class="card-chips">{dl}{data}</div></div>
 <div class="card-body">
  <p class="eyebrow">{e(t.get('направление'))}</p>
  <h3>{e(t.get('название'))}</h3>
  <p class="muted">{e(t.get('короткий анонс'))}</p>
  <div class="card-foot">{tsena_html(t)}<span class="more">Подробнее →</span></div>
 </div>
</a>"""


def setka(S, tury):
    return '<div class="grid">' + "".join(kartochka(S, t) for t in tury) + "</div>"


# ---------- страницы ----------
def glavnaya(S):
    N = S["nastr"]
    odno = [t for t in S["tury"] if t["_tip"] == "однодневный"]
    mnogo = [t for t in S["tury"] if t["_tip"] == "многодневный"]
    blizh = S["vse_vyezdy"][:6]
    if blizh:
        b = "".join(f"""<a class="next" href="/tury/{v['_tur']['_id']}/">
   <span class="next-date">{e(daty_str(v))}</span>
   <span class="next-name">{e(v['_tur'].get('название'))}</span>
   <span class="next-meta">{e(v['_tur'].get('длительность'))}{(' · мест: ' + e(v.get('свободных мест'))) if v.get('свободных мест') else ''}</span>
  </a>""" for v in blizh)
        blizh_html = f'<div class="nexts">{b}</div><p class="center"><a class="btn btn-ghost" href="/raspisanie/">Всё расписание</a></p>'
    else:
        blizh_html = f'<p class="note">Даты ближайших выездов подскажем в WhatsApp. <a href="{e(wa(N, "Здравствуйте! Подскажите ближайшие выезды."))}" target="_blank" rel="noopener">Узнать даты →</a></p>'
    napr = {}
    for t in S["tury"]:
        if t.get("направление"):
            napr.setdefault(t["направление"], t)
    napr_html = "".join(f"""<a class="dir" href="/{'mnogodnevnye' if t['_tip'] == 'многодневный' else 'odnodnevnye'}/#{e(slug('', n))}">
  {f'<img src="{e(t["_foto"])}" alt="" loading="lazy">' if t['_foto'] else '<div class="noimg"></div>'}<span>{e(n)}</span></a>""" for n, t in napr.items())
    podhod = "".join(f'<li><span class="num">{i:02d}</span><p>{e(x)}</p></li>' for i, x in enumerate(spisok(N.get("наш подход")), 1))
    telo = f"""
<section class="hero">
 <video class="hero-video" autoplay muted loop playsinline poster="/img/og.jpg">
  <source src="/video/hero-m.mp4" media="(max-width: 700px)" type="video/mp4"><source src="/video/hero.mp4" type="video/mp4"></video>
 <div class="hero-shade"></div>
 <div class="wrap hero-in">
  {f'<p class="badge">🏆 {e(N.get("награда"))}</p>' if N.get('награда') else ''}
  <h1>{e(N.get('заголовок главной'))}</h1>
  <p class="lead">{e(N.get('текст главной'))}</p>
  <div class="hero-btns"><a class="btn btn-acc" href="#vybor">Выбрать тур</a>
   <a class="btn btn-light" href="/raspisanie/">Расписание выездов</a></div>
 </div>
</section>

<section class="wrap block" id="vybor">
 <div class="two">
  <a class="choose" href="/odnodnevnye/"><img src="/img/grot.jpg" alt="" loading="lazy"><div>
   <p class="eyebrow">{len(odno)} маршрутов</p><h2>Однодневные туры</h2><p>Утром из Усть-Каменогорска — вечером дома. Гроты, водопады, сёла и пещеры.</p><span class="more">Смотреть туры →</span></div></a>
  <a class="choose" href="/mnogodnevnye/"><img src="/img/koster.jpg" alt="" loading="lazy"><div>
   <p class="eyebrow">{len(mnogo)} путешествия</p><h2>Путешествия на несколько дней</h2><p>Катон-Карагай, Монголия и другие маршруты с проживанием и программой по дням.</p><span class="more">Смотреть путешествия →</span></div></a>
 </div>
</section>

<section class="block soft"><div class="wrap">
 <div class="head"><p class="eyebrow">Расписание</p><h2>Ближайшие выезды</h2></div>
 {blizh_html}
</div></section>

{f'''<section class="wrap block">
 <div class="head row"><div><p class="eyebrow">Главное</p><h2>Многодневные путешествия</h2></div><a class="btn btn-ghost" href="/mnogodnevnye/">Все путешествия</a></div>
 {setka(S, mnogo[:3])}
</section>''' if mnogo else ''}

<section class="wrap block">
 <div class="head row"><div><p class="eyebrow">На один день</p><h2>Однодневные туры</h2></div><a class="btn btn-ghost" href="/odnodnevnye/">Все туры</a></div>
 {setka(S, odno[:3])}
</section>

{f'<section class="block soft"><div class="wrap"><div class="head"><p class="eyebrow">Куда едем</p><h2>Направления</h2></div><div class="dirs">{napr_html}</div></div></section>' if napr_html else ''}

<section class="wrap block">
 <div class="head"><p class="eyebrow">Почему мы</p><h2>Горы ВКО — с теми, кто знает дорогу</h2></div>
 <ul class="why">{podhod}</ul>
</section>
{komanda_html(S)}
{otzyvy_html(S)}
{cta(S)}"""
    return stranitsa(S, "/", f"{N.get('название')} — джип-туры по Алтаю и ВКО из {N.get('город')}а",
                     N.get("текст главной", ""), telo, og="/img/og.jpg", glavnaya=True)


def komanda_html(S):
    if not S["komanda"]:
        return ""
    k = "".join(f"""<div class="person">{f'<img src="{e(foto(c.get("фото")))}" alt="{e(c.get("имя"))}" loading="lazy">' if foto(c.get('фото')) else '<div class="noimg round"></div>'}
  <h3>{e(c.get('имя'))}</h3><p class="eyebrow">{e(c.get('роль'))}</p><p class="muted">{e(c.get('о себе'))}</p></div>""" for c in S["komanda"])
    return f'<section class="block soft"><div class="wrap"><div class="head"><p class="eyebrow">Команда</p><h2>Кто поедет с вами</h2></div><div class="people">{k}</div></div></section>'


def otzyvy_html(S, tur=None):
    oo = [o for o in S["otzyvy"] if da(o.get("показывать") or "да")]
    if tur:
        oo = [o for o in oo if o.get("тур", "").strip().lower() in (tur.get("название", "").lower(), tur["_id"])]
    if not oo:
        return ""
    k = "".join(f"""<figure class="review"><blockquote>{e(o.get('текст отзыва'))}</blockquote>
  <figcaption><b>{e(o.get('имя'))}</b>{(' · ' + e(o.get('тур'))) if o.get('тур') else ''}</figcaption></figure>""" for o in oo[:9])
    return f'<section class="wrap block"><div class="head"><p class="eyebrow">Отзывы</p><h2>Что говорят гости</h2></div><div class="reviews">{k}</div></section>'


def cta(S, tekst="Здравствуйте! Хочу подобрать тур."):
    N = S["nastr"]
    return f"""<section class="cta"><div class="wrap cta-in">
 <h2>Поехали с нами</h2><p>Напишите — подберём тур под вашу дату и компанию.</p>
 <a class="btn btn-acc" href="{e(wa(N, tekst))}" target="_blank" rel="noopener">Написать в WhatsApp</a>
 <a class="phone" href="tel:{e(re.sub(r'[^0-9+]', '', N.get('телефон', '')))}">{e(N.get('телефон'))}</a>
</div></section>"""


def razdel(S, tip, put, h1, lead):
    tury = [t for t in S["tury"] if t["_tip"] == tip]
    gruppy = {}
    for t in tury:
        gruppy.setdefault(t.get("направление") or "Другие", []).append(t)
    chips = "".join(f'<a class="chip-link" href="#{e(slug("", g))}">{e(g)}</a>' for g in gruppy) if len(gruppy) > 1 else ""
    bloki = "".join(f'<section class="group" id="{e(slug("", g))}"><h2 class="h-group">{e(g)}</h2>{setka(S, ts)}</section>' for g, ts in gruppy.items())
    telo = f"""<section class="page-head"><div class="wrap"><p class="crumbs"><a href="/">Главная</a> / {e(h1)}</p>
 <h1>{e(h1)}</h1><p class="lead">{e(lead)}</p>{f'<div class="chips">{chips}</div>' if chips else ''}</div></section>
<div class="wrap block">{bloki or '<p class="note">Скоро здесь появятся маршруты.</p>'}</div>{cta(S)}"""
    return stranitsa(S, put, f"{h1} — {S['nastr'].get('название')}", lead, telo)


def tur_stranitsa(S, t):
    N = S["nastr"]
    prog = S["programma"].get(t["_id"], [])
    vy = S["vyezdy"].get(t["_id"], [])
    nazv = t.get("название")
    zapis = f"Здравствуйте! Хочу записаться на тур «{nazv}»."
    fakty = [("Длительность", t.get("длительность")), ("Старт", t.get("старт")), ("Финиш", t.get("финиш")),
             ("Ближайшая дата", daty_str(vy[0]) if vy else ""), ("Нагрузка", t.get("нагрузка")), ("Возраст", t.get("возраст"))]
    fakty_html = "".join(f"<div><dt>{e(a)}</dt><dd>{e(b)}</dd></div>" for a, b in fakty if b)
    vpech = spisok(t.get("главные впечатления"))
    tochki = spisok(t.get("точки маршрута"))
    gal = [foto(x) for x in spisok(t.get("галерея"))]
    gal = [g for g in gal if g]

    def sp(zag, v, cls=""):
        xs = spisok(v)
        return f'<div class="box {cls}"><h3>{e(zag)}</h3><ul>{"".join(f"<li>{e(x)}</li>" for x in xs)}</ul></div>' if xs else ""

    usloviya = [("Транспорт", t.get("транспорт")), ("Проживание", t.get("проживание")), ("Питание", t.get("питание"))]
    usl_html = "".join(f'<div class="box"><h3>{e(a)}</h3><p>{e(b)}</p></div>' for a, b in usloviya if b)
    dni = "".join(f"""<details class="day"{' open' if i == 0 else ''}><summary><span class="day-n">День {e(d.get('день'))}</span><span class="day-t">{e(d.get('заголовок дня'))}</span></summary>
  <div class="day-b">{''.join(f'<p>{e(p)}</p>' for p in abzacy(d.get('что делаем')))}</div></details>""" for i, d in enumerate(prog))
    daty_html = "".join(f"""<li><span>{e(daty_str(v))}</span>{f'<span class="muted">мест: {e(v.get("свободных мест"))}</span>' if v.get('свободных мест') else ''}
   <a class="btn btn-sm btn-acc" href="{e(wa(N, f'{zapis} Дата: {daty_str(v)}.'))}" target="_blank" rel="noopener">Записаться</a></li>""" for v in vy)
    komu = t.get("кому подойдёт")
    gal_html = ('<section class="sec gallery">' + "".join(f'<img src="{e(g)}" alt="" loading="lazy">' for g in gal) + "</section>") if gal else ""
    doc_html = f'<div class="box"><h3>Документы</h3><p>{e(t.get("документы"))}</p></div>' if t.get("документы") else ""
    soboy_html = (f'<section id="s-soboy" class="sec"><h2>Что взять с собой</h2><div class="boxes">{sp("С собой", t.get("что взять с собой"))}{doc_html}</div></section>'
                  if (t.get("что взять с собой") or t.get("документы")) else "")
    nav = [("o-ture", "О туре", True), ("programma", "Программа", bool(prog)), ("usloviya", "Условия", bool(usl_html or t.get("входит в стоимость"))),
           ("s-soboy", "Что взять", bool(t.get("что взять с собой") or t.get("документы"))), ("bron", "Бронирование", True)]
    nav_html = "".join(f'<a href="#{a}">{e(b)}</a>' for a, b, ok in nav if ok)
    razd = "mnogodnevnye" if t["_tip"] == "многодневный" else "odnodnevnye"
    razd_n = "Многодневные путешествия" if t["_tip"] == "многодневный" else "Однодневные туры"
    chern = '<p class="draft">Черновик: программа, цены и условия пока примерные — уточняются.</p>' if da(t.get("черновик")) else ""
    telo = f"""
<section class="tour-hero">{f'<img src="{e(t["_foto"])}" alt="{e(nazv)}">' if t['_foto'] else '<div class="noimg"></div>'}<div class="hero-shade"></div>
 <div class="wrap tour-hero-in"><p class="crumbs light"><a href="/">Главная</a> / <a href="/{razd}/">{razd_n}</a></p>
  <p class="eyebrow light">{e(t.get('направление'))}{(' · ' + e(t.get('длительность'))) if t.get('длительность') else ''}</p>
  <h1>{e(nazv)}</h1><p class="lead">{e(t.get('короткий анонс'))}</p></div></section>
<nav class="subnav"><div class="wrap">{nav_html}</div></nav>
<div class="wrap tour">
 <article class="tour-main">
  {chern}
  <section id="o-ture" class="sec">
   <div class="story">{''.join(f'<p>{e(p)}</p>' for p in abzacy(t.get('описание')))}</div>
   {f'<div class="box accent"><h3>Главные впечатления</h3><ul class="ticks">{"".join(f"<li>{e(x)}</li>" for x in vpech)}</ul></div>' if vpech else ''}
   {f'<div class="route"><h3>Маршрут</h3><ol>{"".join(f"<li><span>{e(x)}</span></li>" for x in tochki)}</ol></div>' if tochki else ''}
   {f'<div class="box"><h3>Кому подойдёт</h3><p>{e(komu)}</p></div>' if komu else ''}
  </section>
  {f'<section id="programma" class="sec"><h2>Программа по дням</h2>{dni}</section>' if prog else ''}
  {gal_html}
  <section id="usloviya" class="sec"><h2>Условия</h2><div class="boxes">{usl_html}{sp('Входит в стоимость', t.get('входит в стоимость'), 'ok')}{sp('Оплачивается отдельно', t.get('оплачивается отдельно'), 'no')}</div></section>
  {soboy_html}
  <section id="bron" class="sec"><h2>Бронирование</h2><p>{e(t.get('условия бронирования') or N.get('условия бронирования'))}</p>
   {f'<p class="muted">Можно присоединиться на своём автомобиле — условия уточняйте.</p>' if da(t.get('можно на своём авто')) else ''}</section>
  {otzyvy_html(S, t)}
 </article>
 <aside class="tour-side"><div class="side-card">
  {tsena_html(t, True)}
  <dl class="facts">{fakty_html}</dl>
  {f'<h3 class="side-h">Даты</h3><ul class="dates">{daty_html}</ul>' if vy else '<p class="muted small">Ближайшие даты подскажем в WhatsApp.</p>'}
  <a class="btn btn-acc wide" href="{e(wa(N, zapis))}" target="_blank" rel="noopener">Записаться в WhatsApp</a>
  <a class="btn btn-ghost wide" href="{e(wa(N, f'Здравствуйте! Есть вопрос по туру «{nazv}».'))}" target="_blank" rel="noopener">Задать вопрос</a>
 </div></aside>
</div>
<div class="mob-book">{tsena_html(t)}<a class="btn btn-acc" href="{e(wa(N, zapis))}" target="_blank" rel="noopener">Записаться</a></div>"""
    return stranitsa(S, f"/tury/{t['_id']}/", f"{nazv} — {N.get('название')}", t.get("короткий анонс", ""), telo, og=t["_foto"])


def raspisanie(S):
    N = S["nastr"]
    vv = S["vse_vyezdy"]
    if vv:
        po_mes = {}
        for v in vv:
            po_mes.setdefault((v["_s"].year, v["_s"].month), []).append(v)
        bloki = ""
        for (g, m), xs in po_mes.items():
            stroki = "".join(f"""<li class="srow" data-tip="{e(v['_tur']['_tip'])}">
   <span class="s-date">{e(daty_str(v))}</span>
   <a class="s-name" href="/tury/{v['_tur']['_id']}/">{e(v['_tur'].get('название'))}</a>
   <span class="s-meta">{e(v['_tur'].get('длительность'))}{(' · мест: ' + e(v.get('свободных мест'))) if v.get('свободных мест') else ''}{(' · ' + e(v.get('примечание'))) if v.get('примечание') else ''}</span>
   <span class="s-price">{e(dengi(v['_tur'].get('цена')) or 'по запросу')}</span>
   <a class="btn btn-sm btn-acc" href="{e(wa(N, f"Здравствуйте! Хочу записаться на тур «{v['_tur'].get('название')}», дата: {daty_str(v)}."))}" target="_blank" rel="noopener">Записаться</a></li>""" for v in xs)
            bloki += f'<section class="month"><h2 class="h-group">{MES_IM[m - 1]} {g}</h2><ul class="sched">{stroki}</ul></section>'
        filtr = '<div class="chips filt"><button class="chip-link on" data-f="">Все</button><button class="chip-link" data-f="однодневный">Однодневные</button><button class="chip-link" data-f="многодневный">Многодневные</button></div>'
        telo_r = filtr + bloki
    else:
        telo_r = f'<p class="note">Даты новых выездов скоро появятся. Напишите нам — подскажем ближайшие. <a href="{e(wa(N, "Здравствуйте! Подскажите ближайшие выезды."))}" target="_blank" rel="noopener">Узнать даты →</a></p>'
    telo = f"""<section class="page-head"><div class="wrap"><p class="crumbs"><a href="/">Главная</a> / Расписание</p>
 <h1>Расписание выездов</h1><p class="lead">Все ближайшие однодневные туры и путешествия в одном месте.</p></div></section>
<div class="wrap block">{telo_r}</div>{cta(S)}"""
    return stranitsa(S, "/raspisanie/", f"Расписание выездов — {N.get('название')}", "Ближайшие даты туров DriveJeepKZ", telo)


def format_stranitsa(S, klyuch_, put, h1, lead, tekst_wa):
    N = S["nastr"]
    ff = [f for f in S["formaty"] if f.get("страница", "").strip().lower().startswith(klyuch_)]
    karty = "".join(f"""<div class="fmt">{f'<img src="{e(foto(f.get("фото")))}" alt="" loading="lazy">' if foto(f.get('фото')) else ''}
  <div><h3>{e(f.get('название'))}</h3><p class="muted">{e(f.get('описание'))}</p></div></div>""" for f in ff)
    forma = f"""<form class="req" data-wa="{e(re.sub(r'[^0-9]', '', N.get('whatsapp', '')))}" data-start="{e(tekst_wa)}">
  <h2>Оставьте запрос</h2><p class="muted">Заполните, что знаете, — откроется WhatsApp с готовым сообщением.</p>
  <label>Ваше имя<input name="Имя" autocomplete="name"></label>
  <label>Сколько человек<input name="Человек" inputmode="numeric"></label>
  <label>Когда хотите поехать<input name="Даты"></label>
  <label>Сколько дней<select name="Дней"><option>Один день</option><option>2–3 дня</option><option>Больше 3 дней</option><option>Пока не знаю</option></select></label>
  <label>Пожелания<textarea name="Пожелания" rows="3" placeholder="Что хотите увидеть, кто едет, бюджет"></textarea></label>
  <button class="btn btn-acc wide" type="submit">Отправить в WhatsApp</button>
 </form>"""
    telo = f"""<section class="page-head"><div class="wrap"><p class="crumbs"><a href="/">Главная</a> / {e(h1)}</p>
 <h1>{e(h1)}</h1><p class="lead">{e(lead)}</p></div></section>
<div class="wrap block two-col"><div class="fmts">{karty}</div>{forma}</div>"""
    return stranitsa(S, put, f"{h1} — {N.get('название')}", lead, telo)


def arenda(S):
    N = S["nastr"]
    gruppy = {}
    for a in S["arenda"]:
        if da(a.get("показывать") or "да") and a.get("название"):
            gruppy.setdefault((a.get("раздел") or "другое").strip().lower(), []).append(a)
    imena = {"машина": "Машины", "снегоход": "Снегоходы", "инвентарь": "Снаряжение"}
    bloki = ""
    for g, xs in gruppy.items():
        karty = ""
        for a in xs:
            f = foto(a.get("фото"))
            tsena = (f'<span class="price">{e(dengi(a.get("цена")))}<small>{e(a.get("к цене"))}</small></span>' if dengi(a.get("цена"))
                     else '<span class="price">Узнать условия<small>ответим в WhatsApp</small></span>')
            karty += f"""<div class="card">{f'<div class="card-img"><img src="{e(f)}" alt="{e(a.get("название"))}" loading="lazy"></div>' if f else ''}
  <div class="card-body"><h3>{e(a.get('название'))}</h3><p class="muted">{e(a.get('описание'))}</p>
  <div class="card-foot">{tsena}<a class="btn btn-sm btn-acc" href="{e(wa(N, f"Здравствуйте! Хочу узнать условия аренды: {a.get('название')}."))}" target="_blank" rel="noopener">Узнать</a></div></div></div>"""
        bloki += f'<section class="group"><h2 class="h-group">{e(imena.get(g, g.capitalize()))}</h2><div class="grid">{karty}</div></section>'
    telo = f"""<section class="page-head"><div class="wrap"><p class="crumbs"><a href="/">Главная</a> / Аренда</p>
 <h1>Аренда машин и снегоходов</h1><p class="lead">Хотите поехать своим маршрутом и в своём темпе? Напишите, куда и когда собираетесь, — расскажем условия. Цены на машины и инвентарь зависят от срока и сезона.</p></div></section>
<div class="wrap block">{bloki or '<p class="note">Напишите нам — расскажем, что есть в наличии.</p>'}</div>{cta(S, "Здравствуйте! Хочу узнать об аренде.")}"""
    return stranitsa(S, "/arenda/", f"Аренда внедорожников и снегоходов — {N.get('название')}", "Аренда Toyota Land Cruiser Prado, RAV4, Camry и снегоходов с гидом в Усть-Каменогорске", telo)


def o_nas(S):
    N = S["nastr"]
    podhod = "".join(f'<li><span class="num">{i:02d}</span><p>{e(x)}</p></li>' for i, x in enumerate(spisok(N.get("наш подход")), 1))
    vopr = "".join(f'<details class="faq"><summary>{e(q.get("вопрос"))}</summary><p>{e(q.get("ответ"))}</p></details>' for q in S["voprosy"])
    telo = f"""<section class="page-head"><div class="wrap"><p class="crumbs"><a href="/">Главная</a> / О нас</p>
 <h1>О нас</h1><p class="lead">{e(N.get('текст о нас'))}</p></div></section>
<section class="wrap block two">
 <div><h2>Наш подход</h2><ul class="why one">{podhod}</ul></div>
 <figure class="award"><img src="/img/diplom.jpg" alt="Диплом «{e(N.get('награда'))}»" loading="lazy"><figcaption>{e(N.get('награда'))}</figcaption></figure>
</section>
{komanda_html(S)}{otzyvy_html(S)}
{f'<section class="wrap block"><div class="head"><p class="eyebrow">Вопросы</p><h2>Частые вопросы</h2></div><div class="faqs">{vopr}</div></section>' if vopr else ''}
{cta(S)}"""
    return stranitsa(S, "/o-nas/", f"О нас — {N.get('название')}", N.get("текст о нас", ""), telo, og="/img/diplom.jpg")


def kontakty(S):
    N = S["nastr"]
    tel = re.sub(r"[^0-9+]", "", N.get("телефон", ""))
    telo = f"""<section class="page-head"><div class="wrap"><p class="crumbs"><a href="/">Главная</a> / Контакты</p>
 <h1>Контакты</h1><p class="lead">Быстрее всего отвечаем в WhatsApp.</p></div></section>
<section class="wrap block contacts">
 <a class="contact" href="{e(wa(N, 'Здравствуйте!'))}" target="_blank" rel="noopener"><span class="eyebrow">WhatsApp</span><b>{e(N.get('телефон'))}</b><span class="more">Написать →</span></a>
 <a class="contact" href="tel:{e(tel)}"><span class="eyebrow">Телефон</span><b>{e(N.get('телефон'))}</b><span class="more">Позвонить →</span></a>
 {f'<a class="contact" href="{e(N["instagram"])}" target="_blank" rel="noopener"><span class="eyebrow">Instagram</span><b>@{e(N["instagram"].rstrip("/").split("/")[-1])}</b><span class="more">Открыть →</span></a>' if N.get('instagram') else ''}
 {f'<a class="contact" href="{e(N["2гис"])}" target="_blank" rel="noopener"><span class="eyebrow">2ГИС</span><b>{e(N.get("город"))}</b><span class="more">Открыть →</span></a>' if N.get('2гис') else ''}
</section>{cta(S)}"""
    return stranitsa(S, "/kontakty/", f"Контакты — {N.get('название')}", f"Телефон и WhatsApp {N.get('название')}", telo)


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


BAZA = "/" + CFG.get("base_path", "").strip("/") + "/" if CFG.get("base_path", "").strip("/") else "/"


def s_bazoy(tekst):
    """Сайт может жить в подпапке (annapjat.github.io/drivejeepkz-site/) — дописываем её ко всем ссылкам от корня."""
    if BAZA == "/":
        return tekst
    return re.sub(r'((?:href|src|poster)=")/(?!/)', r"\1" + BAZA, tekst).replace("url(/", "url(" + BAZA)


def zapisat(put, tekst):
    tekst = s_bazoy(tekst)
    f = DIST / put.strip("/") / "index.html" if put != "/" else DIST / "index.html"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(tekst, encoding="utf-8")


def main():
    lokalno = "--local" in sys.argv
    if DIST.exists():
        sohr = {p.name: p.read_bytes() for p in (DIST / "img").glob("drive-*")} if (DIST / "img").exists() else {}
        shutil.rmtree(DIST)
    else:
        sohr = {}
    shutil.copytree(ROOT / "assets", DIST)
    for k, v in sohr.items():
        (DIST / "img" / k).write_bytes(v)
    S = podgotovit(zagruzit(lokalno))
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
    (DIST / "site.css").write_text(s_bazoy((DIST / "site.css").read_text(encoding="utf-8")), encoding="utf-8")
    (DIST / ".nojekyll").write_text("")
    (DIST / "404.html").write_text(s_bazoy(stranitsa(S, "/404", "Страница не найдена", "",
        '<section class="page-head"><div class="wrap"><h1>Страница не найдена</h1><p class="lead">Возможно, тур уже прошёл. <a href="/">На главную</a></p></div></section>')), encoding="utf-8")
    sayt = CFG.get("site_url", "").rstrip("/")
    puti = ["/", "/odnodnevnye/", "/mnogodnevnye/", "/raspisanie/", "/individualnye/", "/korporativnye/", "/arenda/", "/o-nas/", "/kontakty/"] + [f"/tury/{t['_id']}/" for t in S["tury"]]
    if sayt:
        (DIST / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                                          + "".join(f"<url><loc>{sayt}{p}</loc></url>" for p in puti) + "</urlset>", encoding="utf-8")
        (DIST / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {sayt}/sitemap.xml\n", encoding="utf-8")
    print(f"готово: {len(puti)} страниц, туров {len(S['tury'])}, выездов впереди {len(S['vse_vyezdy'])}")
    for p in preduprezhdeniya:
        print("  внимание:", p)


if __name__ == "__main__":
    main()
