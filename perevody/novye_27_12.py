"""27.12: туры «Золотое кольцо Востока» и «Монголия. Дорогами кочевников» от Айгерим → data/*.csv и spisok.txt"""
import csv, json
P = []          # (ru, kk, en)
def T(ru, kk, en):
    P.append((ru, kk, en)); return ru
UK = "Усть-Каменогорск"
ab = "\n\n".join
sp = ";".join

kol = {
 "id": "zolotoe-koltso-vostoka", "показывать": "да", "черновик": "нет", "тип": "многодневный",
 "название": T("Золотое кольцо Востока", "Шығыстың алтын сақинасы", "Golden Ring of the East"),
 "направление": T("Восточный Казахстан", "Шығыс Қазақстан", "East Kazakhstan"),
 "короткий анонс": T("Сибинские озёра, Зайсан, Киин-Кериш, Маркаколь, Катон-Карагай и Рахмановские ключи за одну поездку",
   "Сібе көлдері, Зайсан, Киін-Керіш, Марқакөл, Катонқарағай және Рахман қайнары — бір сапарда",
   "The Sibiny Lakes, Zaysan, Kiin-Kerish, Markakol, Katon-Karagay and Rakhmanov Springs in one trip"),
 "длительность": T("7 дней / 6 ночей", "7 күн / 6 түн", "7 days / 6 nights"), "старт": UK, "финиш": UK,
 "цена": "740000", "к цене": T("предварительная цена", "алдын ала баға", "preliminary price"),
 "описание": ab([
  T("За одну поездку увидим, насколько разным бывает Восточный Казахстан. Гранитные скалы Сибинских озёр сменятся просторами Зайсана, цветными глинами Киин-Кериша и лесными берегами Маркаколя. Дальше дорога поведёт через горные перевалы к Катон-Карагаю, Язёвому озеру и Рахмановским ключам.",
    "Бір сапарда Шығыс Қазақстанның қаншалықты алуан түрлі екенін көреміз. Сібе көлдерінің гранит жартастарынан кейін Зайсанның кең жазығы, Киін-Керіштің түрлі түсті саздары және Марқакөлдің орманды жағалаулары ашылады. Одан әрі жол тау асулары арқылы Катонқарағайға, Язевое көліне және Рахман қайнарына апарады.",
    "In one trip we will see how varied East Kazakhstan can be. The granite cliffs of the Sibiny Lakes give way to the open expanses of Zaysan, the coloured clays of Kiin-Kerish and the forested shores of Markakol. From there the road leads over mountain passes to Katon-Karagay, Lake Yazevoye and Rakhmanov Springs."),
  T("Начнём путешествие с Сибинских озёр. У Зайсана почувствуем простор открытых берегов, а среди глинистых холмов Киин-Кериша окажемся словно в другом мире. На Маркаколе проведём две ночи, чтобы осталось время побыть у озера и насладиться окружающей природой.",
    "Саяхатты Сібе көлдерінен бастаймыз. Зайсанда ашық жағалаулардың кеңдігін сезінеміз, ал Киін-Керіштің сазды төбелерінің арасында басқа әлемге түскендей боламыз. Марқакөлде екі түн қонамыз: көл жағасында болып, айналадағы табиғатты тамашалауға уақыт жетеді.",
    "We begin at the Sibiny Lakes. At Zaysan we will feel the space of its open shores, and among the clay hills of Kiin-Kerish it is as if we have stepped into another world. We spend two nights at Markakol, leaving time to be by the lake and enjoy the nature around it."),
  T("Продолжим путь по Староавстрийской дороге. Впереди — панорамы Алтая, высокогорные озёра и знакомство с селом Коробиха.",
    "Жолды Ескі австрия жолымен жалғастырамыз. Алда — Алтай көріністері, биік таулы көлдер және Коробиха ауылымен танысу.",
    "We continue along the Old Austrian Road. Ahead are panoramas of the Altai, high mountain lakes and a visit to the village of Korobikha.")]),
 "точки маршрута": sp([
  T("Сибинские озёра", "Сібе көлдері", "Sibiny Lakes"), T("Зайсан", "Зайсан", "Zaysan"), T("Киин-Кериш", "Киін-Керіш", "Kiin-Kerish"),
  T("Маркаколь", "Марқакөл", "Markakol"), T("Староавстрийская дорога", "Ескі австрия жолы", "Old Austrian Road"), "Катон-Карагай",
  T("Язёвое озеро", "Язевое көлі", "Lake Yazevoye"), "Рахмановские ключи", T("Коробиха", "Коробиха", "Korobikha")]),
 "условия бронирования": T("Открыто предварительное бронирование на 2027 год по ценам прошлого сезона. Стоимость предварительная; окончательная цена и состав услуг подтверждаются при бронировании.",
   "2027 жылға алдын ала брондау өткен маусымның бағасымен ашық. Баға алдын ала көрсетілген; түпкілікті баға мен қызметтер құрамы брондау кезінде расталады.",
   "Advance booking for 2027 is open at last season’s prices. The price is preliminary; the final price and the services included are confirmed at booking."),
 "порядок": "90"}

mon = {
 "название": T("Монголия. Дорогами кочевников", "Моңғолия. Көшпенділер жолымен", "Mongolia. Roads of the Nomads"),
 "черновик": "нет",
 "короткий анонс": T("Экспедиция на внедорожниках к леднику Потанина и озеру Хотон-Нур", "Потанин мұздығы мен Хотон-Нұр көліне джиппен экспедиция",
   "A 4x4 expedition to the Potanin Glacier and Lake Khoton Nuur"),
 "длительность": T("10 дней / 9 ночей", "10 күн / 9 түн", "10 days / 9 nights"),
 "цена": "858000", "к цене": T("с человека, раннее бронирование", "бір адамға, ерте брондау", "per person, early booking"),
 "описание": ab([
  T("Через перевалы российского Алтая — к ледникам и высокогорным озёрам Западной Монголии. Впереди Чуйский тракт, просторные долины, кочевые стоянки и горные дороги, по которым мы отправимся на подготовленных внедорожниках.",
    "Ресей Алтайының асулары арқылы — Батыс Моңғолияның мұздықтары мен биік таулы көлдеріне. Алда Шу тракты, кең аңғарлар, көшпенділер қоныстары және арнайы дайындалған джиптермен өтетін тау жолдары.",
    "Over the passes of the Russian Altai to the glaciers and high mountain lakes of Western Mongolia. Ahead lie the Chuysky Tract, wide valleys, nomad camps and mountain roads, which we will travel in specially prepared 4x4s."),
  T("Главные точки экспедиции — ледник Потанина и озеро Хотон-Нур. Нас ждут снежные вершины, прогулки среди гор, знакомство с местной жизнью и день отдыха на берегу озера.",
    "Экспедицияның басты нүктелері — Потанин мұздығы мен Хотон-Нұр көлі. Бізді қарлы шыңдар, тау арасындағы серуендер, жергілікті өмірмен танысу және көл жағасындағы демалыс күні күтеді.",
    "The highlights of the expedition are the Potanin Glacier and Lake Khoton Nuur. Snowy peaks, walks in the mountains, a look at local life and a day of rest on the lakeshore await us.")]),
 "точки маршрута": sp([UK, T("Белокуриха", "Белокуриха", "Belokurikha"), T("Кош-Агач", "Қосағаш", "Kosh-Agach"), T("Улгий (Баян-Өлгий)", "Өлгий (Баян-Өлгий)", "Ölgii (Bayan-Ölgii)"),
   T("Ледник Потанина", "Потанин мұздығы", "Potanin Glacier"), T("Озеро Хотон-Нур", "Хотон-Нұр көлі", "Lake Khoton Nuur"), "Кош-Агач", UK]),
 "возраст": T("от 16 лет", "16 жастан", "16 and over"),
 "входит в стоимость": sp([
  T("Все переезды по программе на специально подготовленных внедорожниках. Размещение — по три туриста в машине", "Бағдарлама бойынша барлық жол арнайы дайындалған джиптермен. Бір көлікте үш турист", "All transfers in the programme in specially prepared 4x4s, three travellers per vehicle"),
  T("Работа гида и организационной команды на протяжении поездки", "Сапар бойы гид пен ұйымдастырушы топтың жұмысы", "A guide and organising team throughout the trip"),
  T("Планирование ежедневных переездов, ориентирование на местности и координация группы", "Күнделікті жолды жоспарлау, жергілікті жерде бағдарлау және топты үйлестіру", "Planning of daily drives, navigation and group coordination"),
  T("Организационная помощь при пересечении границ и получении необходимых разрешений для посещения приграничных территорий", "Шекарадан өтуде және шекара маңындағы аумақтарға баруға қажетті рұқсаттарды алуда ұйымдастырушылық көмек", "Help with border crossings and with obtaining the permits needed to visit border areas"),
  T("Все предусмотренные программой ночёвки в России и Монголии", "Бағдарламада көзделген Ресей мен Моңғолиядағы барлық қонулар", "All overnight stays in the programme, in Russia and Mongolia"),
  T("Питание в заведениях по пути и местах проживания по меню, согласованному организатором", "Жол бойындағы орындарда және қонатын жерлерде ұйымдастырушы келіскен мәзір бойынша тамақ", "Meals at places along the way and where we stay, from a menu agreed by the organiser"),
  T("Рекомендации по документам, одежде и необходимым вещам перед выездом", "Шығар алдында құжаттар, киім және қажетті заттар бойынша кеңестер", "Advice on documents, clothing and essentials before departure")]),
 "оплачивается отдельно": sp([T("Медицинская страховка", "Медициналық сақтандыру", "Medical insurance"), T("Конные прогулки по желанию", "Қалауыңызша атпен серуендеу", "Optional horse riding"),
  T("Дополнительные услуги местных проводников", "Жергілікті жолбасшылардың қосымша қызметтері", "Additional services of local guides"),
  T("Сувениры и другие личные покупки", "Кәдесыйлар мен басқа да жеке сатып алулар", "Souvenirs and other personal purchases")]),
 "особенности поездки": ab([
  T("Это экспедиционный маршрут с продолжительными переездами и участками сложных дорог. В отдельных районах отсутствует мобильная связь, а погода в горах может быстро меняться.",
    "Бұл — ұзақ жүрістері мен күрделі жол учаскелері бар экспедициялық маршрут. Кейбір аудандарда ұялы байланыс жоқ, ал таудағы ауа райы тез өзгеруі мүмкін.",
    "This is an expedition route with long drives and stretches of difficult road. Some areas have no mobile coverage, and mountain weather can change quickly."),
  T("Порядок посещения мест и график движения могут корректироваться с учётом погоды, состояния дорог и времени прохождения границ.",
    "Орындарға бару реті мен қозғалыс кестесі ауа райына, жолдың жай-күйіне және шекарадан өту уақытына қарай өзгертілуі мүмкін.",
    "The order of visits and the driving schedule may be adjusted for the weather, road conditions and border crossing times."),
  T("Возраст участников — от 16 лет. Участие подростков 16–17 лет возможно только в сопровождении родителя или законного представителя.",
    "Қатысушылардың жасы — 16-дан бастап. 16–17 жастағы жасөспірімдер тек ата-анасының немесе заңды өкілінің сүйемелдеуімен қатыса алады.",
    "Participants must be 16 or over. Those aged 16–17 may take part only when accompanied by a parent or legal guardian."),
  T("Можно присоединиться на собственном подготовленном внедорожнике. Подробности об условиях и стоимости — в WhatsApp.",
    "Өзіңіздің дайындалған джипіңізбен қосылуға болады. Шарттары мен құны туралы толығырақ — WhatsApp-та.",
    "You can join in your own prepared 4x4. Ask us on WhatsApp for terms and cost.")]),
 "условия бронирования": T("Предварительная запись открыта. Чтобы узнать подробности и забронировать место, напишите нам в WhatsApp.",
   "Алдын ала жазылу ашық. Толығырақ білу және орын брондау үшін бізге WhatsApp-қа жазыңыз.",
   "Advance booking is open. For details and to reserve a place, message us on WhatsApp.")}

DNI = [
 (("Усть-Каменогорск — Белокуриха", "Өскемен — Белокуриха", "Ust-Kamenogorsk to Belokurikha"),
  ("Отправляемся в сторону российского Алтая. Дорожные пейзажи постепенно сменяются предгорьями. К вечеру прибываем в Белокуриху, заселяемся в гостиницу, ужинаем и отдыхаем перед следующим переездом.",
   "Ресей Алтайына қарай шығамыз. Жол көріністері біртіндеп тау етегіне ауысады. Кешке қарай Белокурихаға жетіп, қонақүйге орналасамыз, кешкі ас ішіп, келесі жол алдында демаламыз.",
   "We set off towards the Russian Altai. The roadside scenery gradually turns to foothills. By evening we reach Belokurikha, check in to the hotel, have dinner and rest before the next drive.")),
 (("Белокуриха — Кош-Агач", "Белокуриха — Қосағаш", "Belokurikha to Kosh-Agach"),
  ("Продолжаем путь по Чуйскому тракту. По дороге — Манжерок, Семинский перевал, Гейзерное озеро и горные панорамы. Вечером прибываем в Кош-Агач и останавливаемся на ночлег.",
   "Шу трактымен жолды жалғастырамыз. Жол бойында — Манжерок, Семинский асуы, Гейзер көлі және тау көріністері. Кешке Қосағашқа жетіп, қонамыз.",
   "We continue along the Chuysky Tract. On the way are Manzherok, the Seminsky Pass, Geyser Lake and mountain panoramas. In the evening we arrive in Kosh-Agach and stop for the night.")),
 (("Кош-Агач — Улгий (Баян-Өлгий)", "Қосағаш — Өлгий (Баян-Өлгий)", "Kosh-Agach to Ölgii (Bayan-Ölgii)"),
  ("Пересекаем российско-монгольскую границу. Впереди первые километры по Монголии: открытые пространства, горные долины и другой ритм жизни. Добираемся до Улгия, размещаемся в гостинице и отдыхаем.",
   "Ресей-Моңғолия шекарасынан өтеміз. Алда Моңғолиядағы алғашқы шақырымдар: ашық кеңістік, тау аңғарлары және өмірдің басқа ырғағы. Өлгийге жетіп, қонақүйге орналасып, демаламыз.",
   "We cross the border between Russia and Mongolia. Ahead are our first kilometres in Mongolia: open spaces, mountain valleys and a different rhythm of life. We reach Ölgii, check in to the hotel and rest.")),
 (("В сторону ледника Потанина", "Потанин мұздығына қарай", "Towards the Potanin Glacier"),
  ("Покидаем город и направляемся в высокогорную часть Монгольского Алтая. Дорога становится сложнее, а пейзажи — суровее. Этот день посвящён переезду через удалённые долины к снежным вершинам.",
   "Қаладан шығып, Моңғол Алтайының биік таулы бөлігіне бет аламыз. Жол күрделене түседі, ал көріністер қаталдана береді. Бұл күн шалғай аңғарлар арқылы қарлы шыңдарға жетуге арналған.",
   "We leave the town and head into the high part of the Mongolian Altai. The road gets harder and the landscape harsher. This day is given to the drive through remote valleys to the snowy peaks.")),
 (("К леднику Потанина", "Потанин мұздығына", "To the Potanin Glacier"),
  ("Один из главных дней экспедиции. Отправляемся к леднику, знакомимся с высокогорными ландшафтами и гуляем по окрестностям. На сложных участках движемся с учётом дорожных условий, оставляя время для остановок и фотографий.",
   "Экспедицияның басты күндерінің бірі. Мұздыққа барамыз, биік тау ландшафттарымен танысып, айналаны аралаймыз. Күрделі учаскелерде жол жағдайын ескеріп жүреміз, аялдамалар мен суретке уақыт қалдырамыз.",
   "One of the main days of the expedition. We go to the glacier, take in the high mountain landscapes and walk in the surrounding area. On difficult stretches we drive to the conditions, leaving time for stops and photos.")),
 (("К озеру Хотон-Нур", "Хотон-Нұр көліне", "To Lake Khoton Nuur"),
  ("Через Цэнгэл направляемся к высокогорному озеру Хотон-Нур. За окнами сменяются долины и хребты, а впереди открывается озёрный простор. Вечер проводим у воды.",
   "Цэнгэл арқылы биік таулы Хотон-Нұр көліне бағыт аламыз. Терезе сыртында аңғарлар мен жоталар алмасып, алдымыздан көл айдыны ашылады. Кешті су жағасында өткіземіз.",
   "We travel through Tsengel to the high mountain lake of Khoton Nuur. Valleys and ridges pass by the windows, then the expanse of the lake opens up ahead. We spend the evening by the water.")),
 (("Отдых на Хотон-Нуре", "Хотон-Нұрдағы демалыс", "A day of rest at Khoton Nuur"),
  ("День без длительных переездов. Гуляем по окрестностям, отправляемся к водопаду, фотографируем и отдыхаем среди гор. Возможность задержаться в красивом месте и спокойно насладиться природой.",
   "Ұзақ жолсыз күн. Айналаны аралап, сарқырамаға барамыз, суретке түсіп, тау арасында демаламыз. Әдемі жерде аялдап, табиғатты асықпай тамашалауға мүмкіндік.",
   "A day without long drives. We walk in the surrounding area, visit a waterfall, take photos and relax among the mountains. A chance to linger in a beautiful place and enjoy nature at an easy pace.")),
 (("Хотон-Нур — граница — Кош-Агач", "Хотон-Нұр — шекара — Қосағаш", "Khoton Nuur to the border and Kosh-Agach"),
  ("Начинаем обратный путь. Добираемся до границы, проходим необходимые процедуры и возвращаемся в Россию. Ночуем в Кош-Агаче.",
   "Кері жолға шығамыз. Шекараға жетіп, қажетті рәсімдерден өтіп, Ресейге ораламыз. Қосағашта қонамыз.",
   "We start the journey back. We reach the border, complete the formalities and return to Russia. We spend the night in Kosh-Agach.")),
 (("По Чуйскому тракту", "Шу трактымен", "Along the Chuysky Tract"),
  ("Продолжаем путешествие по российскому Алтаю. Останавливаемся в живописных местах, гуляем и сохраняем последние кадры горных пейзажей. Место ночёвки выбираем с учётом пройденного пути.",
   "Ресей Алтайы бойынша саяхатты жалғастырамыз. Көрікті жерлерде тоқтап, серуендеп, тау көріністерінің соңғы кадрларын түсіреміз. Қонатын жерді жүрілген жолға қарай таңдаймыз.",
   "We continue through the Russian Altai. We stop in scenic places, walk and take our last shots of the mountains. Where we stay the night depends on how far we have come.")),
 (("Возвращение в Усть-Каменогорск", "Өскеменге оралу", "Return to Ust-Kamenogorsk"),
  ("Завершающий переезд домой. Позади — десять дней горных дорог, ледников, озёр и знакомства с Монголией.",
   "Үйге қарай соңғы жол. Артта — тау жолдарына, мұздықтарға, көлдерге және Моңғолиямен танысуға толы он күн.",
   "The final drive home. Behind us are ten days of mountain roads, glaciers, lakes and getting to know Mongolia.")),
]
prog = [["mongoliya", str(i), T(*a), T(*b)] for i, (a, b) in enumerate(DNI, 1)]
T("Особенности поездки", "Сапардың ерекшеліктері", "Good to know")

chit = lambda f: list(csv.reader(open(f, encoding="utf-8", newline="")))
def pis(f, r): csv.writer(open(f, "w", encoding="utf-8", newline="")).writerows(r)
tury = chit("data/Туры.csv")
if not any(h.startswith("особенности") for h in tury[0]):
    tury[0].append("особенности поездки (абзацы через пустую строку)")
sh = tury[0]; kor = [h.split(" (")[0].split(",")[0].split(":")[0].strip() for h in sh]
for r in tury: r += [""] * (len(sh) - len(r))
im = next(i for i, r in enumerate(tury) if r[0] == "mongoliya")
for k, v in mon.items(): tury[im][kor.index(k)] = v
tury = [r for r in tury if r[0] != kol["id"]]
assert not set(kol) - set(kor), set(kol) - set(kor)
tury.append([kol.get(k, "") for k in kor]); pis("data/Туры.csv", tury)
pr = [r for r in chit("data/Программа.csv") if r[0] != "mongoliya"] + prog; pis("data/Программа.csv", pr)
vy = chit("data/Выезды.csv")[:1] + [["mongoliya","01.06.2027","10.06.2027","",""],["zolotoe-koltso-vostoka","15.07.2027","21.07.2027","",""],["zolotoe-koltso-vostoka","19.08.2027","25.08.2027","",""]]
pis("data/Выезды.csv", vy)
est = {l.split(" | ")[0].strip() for l in open("perevody/spisok.txt", encoding="utf-8")}
with open("perevody/spisok.txt", "a", encoding="utf-8") as f:
    for a in P:
        if a[0] not in est: est.add(a[0]); f.write(" | ".join(a) + "\n")
