#!/usr/bin/env python3
"""TERRA WORLD NEWS – static site generator.
Usage: python3 build.py   → writes ./out
Content: content/YYYY-MM-DD.json (one file per daily edition)."""
import json, os, glob, shutil, html, datetime, re
from email.utils import format_datetime

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'out')
SITE = 'https://terraworldnews.com'
TZ = '+02:00'  # editorial times are Berlin time (CEST); adjust for winter time
e = html.escape
CUR_T = ' aria-current="true"'
CUR_P = ' aria-current="page"'
import lang_extra
from lang_extra import lx as LX, JSON as json   # Türkisch/Spanisch: Inline-Tabellen + Daten-JSONs ergänzen (27.10.2026)

# All planned languages (order = language bar). Only languages with content are built.
LANGS = [('bg', 'Български'), ('de', 'Deutsch'), ('en', 'English'), ('es', 'Español'), ('pt', 'Português'), ('fr', 'Français'),
         ('it', 'Italiano'), ('ro', 'Română'), ('tr', 'Türkçe'), ('ru', 'Русский'), ('uk', 'Українська'), ('ar', 'العربية'),
         ('zh', '中文'), ('hi', 'हिन्दी'), ('ja', '日本語'), ('el', 'Ελληνικά'), ('sr', 'Српски')]
PREFIX = {'bg': '/'}  # Bulgarian is the main edition at the root
def pre(l): return PREFIX.get(l, f'/{l}/')
# Startseite: "/" ist sprachneutral (Weiterleitung, x-default EN); bulgarische Startseite unter /bg/ (Nedy 31.10.2026)
def home(l): return '/bg/' if l == 'bg' else pre(l)
LOCALE = {'bg': 'bg_BG', 'de': 'de_DE', 'en': 'en_GB'}

SECTIONS = ['welt', 'europa', 'deutschland', 'bulgarien', 'leben', 'mode', 'ki', 'wirtschaft', 'energie', 'business', 'auto', 'klima', 'ai', 'history', 'film', 'musik', 'games', 'sport']
NAV_HIDE = {'ai'}   # KI seit 27.10.2026 Unterpunkt von Technologie (Nedy): nicht mehr im Hauptmenü, Link im Technologie-Menü
NAV_DD_EXTRA = {'ki': ['ai']}   # zusätzliche Menüpunkte im Aufklapp-Menü (eigene Rubrik als Unterpunkt)
MEDIA = ('games', 'mode', 'auto', 'film', 'musik', 'sport', 'ai', 'ki', 'history', 'wirtschaft', 'energie', 'leben', 'klima', 'welt', 'europa', 'deutschland', 'bulgarien')   # Rubriken mit eigenem Medien-Layout (Reviews/Trailer + News)
SUBS = {'sport': ['fussball', 'championsleague', 'europaleague', 'conferenceleague', 'laenderspiele', 'formel1', 'tennis', 'handball', 'basketball', 'boxen', 'mma', 'extremsport']}   # Formel 1 + Tennis seit 09.10.2026   # Handball + Extremsport seit 08.10.2026
LSUBS = {'history': ['hiheute', 'hifp24', 'hibg', 'hikriege', 'hikalt', 'hiepochen'], 'auto': ['aupremiere', 'auelektro', 'ausport', 'aubranche', 'autech', 'xautovid'], 'klima': ['klextrem', 'klforsch', 'klpolitik', 'kleis', 'klnatur', 'xklimavid'], 'business': ['bzberichte', 'bzipo', 'bzstart', 'bzzukunft', 'bzdeals', 'bzinvest', 'bzvideo'], 'wirtschaft': ['wimaerkte', 'wikonj', 'wibanken', 'wihandel', 'wibg', 'xwirtschaftvid'], 'energie': ['enwind', 'enstrom', 'engas', 'enspeicher', 'xenergievid', 'xenergieexk'], 'welt': ['wusa', 'wnahost', 'wukraine', 'wasien', 'wafrika', 'xweltvid'], 'europa': ['eueu', 'euwahlen', 'eusicher', 'euwirt', 'eugesell', 'xeuropavid'], 'bulgarien': ['bgpolitik', 'bgwirt', 'bgjustiz', 'bgregion', 'bgmeer', 'bgtradition', 'xbulgarienvid'], 'musik': ['rockmetal', 'poprnb', 'electronic', 'filmclassic', 'folkroots'], 'mode': ['imtrend', 'designer', 'xmodevid', 'xmodenews', 'xmodeexk'], 'leben': ['gesundheit', 'fitness', 'liebe', 'ostwest', 'guinness', 'xlebenexk'], 'deutschland': ['debund', 'dewirtschaft', 'delaender', 'berlin', 'oberfranken', 'xdeutschlandvid'], 'ki': ['raumfahrt', 'kforschung', 'ksecurity', 'xkivid', 'xkinews']}
MOVE_SUBS = {'deutschland', 'ki'}   # seit 08.10.2026: Berlin/Oberfranken nur auf der Unterseite, nicht mehr auf der Rubrikseite Deutschland
SUB_KEEP = 30   # Unterseiten dieser Rubriken zeigen die letzten 30 Ausgabetage   # „leichte“ Unterrubriken (seit 08.10.2026): Rubrikseite bleibt, Unterseite zusätzlich (Feld "sub")
SLOGAN = {'bg': ['НОВИНИ', 'ФАКТИ', 'КОНТЕКСТ'], 'de': ['NACHRICHTEN', 'FAKTEN', 'KONTEXT'], 'en': ['NEWS', 'FACTS', 'CONTEXT']}
NAV_GROUPS = [  # Menü-Gruppen (Desktop: Trennstriche, Mobil: Überschriften im aufgeklappten Menü)
    ('news', {'bg': 'Новини', 'de': 'Nachrichten', 'en': 'News'}, ['welt', 'europa', 'deutschland', 'bulgarien']),
    ('life', {'bg': 'Живот', 'de': 'Leben', 'en': 'Life'}, ['leben', 'mode']),
    ('know', {'bg': 'Икономика и знание', 'de': 'Wirtschaft & Wissen', 'en': 'Economy & Knowledge'}, ['ki', 'wirtschaft', 'energie', 'business', 'auto', 'klima', 'history']),   # KI unter Technologie, HISTORY vor FILM (Nedy 27.10.2026)
    ('ent', {'bg': 'Развлечения', 'de': 'Unterhaltung', 'en': 'Entertainment'}, ['film', 'musik', 'games']),
    ('sport', {'bg': 'Спорт', 'de': 'Sport', 'en': 'Sport'}, ['sport'])]   # WOW am 09.10.2026 wieder entfernt (Guinness → Leben & Alltag)   # Unterrubriken (Feld "sub" im Item)
SUB = {'bg': {'rockmetal': ('Рок и метъл', 'rok-i-metal'), 'poprnb': ('Поп и R&B', 'pop-i-rnb'), 'electronic': ('Електронна', 'elektronna'), 'filmclassic': ('Филмова и класическа', 'filmova-i-klasicheska'), 'folkroots': ('Фолк и корени', 'folk'), 'fussball': ('Футбол', 'futbol'), 'championsleague': ('Шампионска лига', 'shampionska-liga'), 'europaleague': ('Лига Европа', 'liga-evropa'), 'conferenceleague': ('Лига на конференциите', 'liga-na-konferentsiite'), 'laenderspiele': ('Национални отбори', 'natsionalni-otbori'), 'boxen': ('Бокс', 'boks'), 'mma': ('ММА', 'mma'), 'liebe': ('Любов и връзки', 'lyubov-i-vrazki'), 'sexualitaet': ('Сексуалност', 'seksualnost'), 'gesundheit': ('Здраве', 'zdrave'), 'fitness': ('Фитнес и движение', 'fitnes-i-dvizhenie'), 'debund': ('Федерална политика', 'federalna-politika'), 'dewirtschaft': ('Икономика и труд', 'ikonomika-i-trud'), 'delaender': ('Провинции и градове', 'provintsii-i-gradove'), 'berlin': ('Берлин', 'berlin'), 'oberfranken': ('Горна Франкония', 'gorna-frankonia'), 'guinness': ('Рекорди на Гинес', 'rekordi-gines'), 'raumfahrt': ('Космос', 'kosmos'), 'formel1': ('Формула 1', 'formula-1'), 'tennis': ('Тенис', 'tenis'), 'handball': ('Хандбал', 'handbal'), 'basketball': ('Баскетбол', 'basketbol'), 'extremsport': ('Екстремни спортове', 'ekstremni-sportove'), 'imtrend': ('На мода', 'na-moda'), 'designer': ('Дизайнери', 'dizayneri'), 'dessous': ('Бельо', 'belyo')},
       'de': {'rockmetal': ('Rock & Metal', 'rock-metal'), 'poprnb': ('Pop & R&B', 'pop-rnb'), 'electronic': ('Electronic', 'electronic'), 'filmclassic': ('Film & Klassik', 'film-klassik'), 'folkroots': ('Folk & Roots', 'folk-roots'), 'fussball': ('Fußball', 'fussball'), 'championsleague': ('Champions League', 'champions-league'), 'europaleague': ('Europa League', 'europa-league'), 'conferenceleague': ('Conference League', 'conference-league'), 'laenderspiele': ('Länderspiele', 'laenderspiele'), 'boxen': ('Boxen', 'boxen'), 'mma': ('MMA', 'mma'), 'liebe': ('Liebe & Beziehung', 'liebe-beziehung'), 'sexualitaet': ('Sexualität', 'sexualitaet'), 'gesundheit': ('Gesundheit', 'gesundheit'), 'fitness': ('Fitness & Bewegung', 'fitness-bewegung'), 'debund': ('Bundespolitik', 'bundespolitik'), 'dewirtschaft': ('Wirtschaft & Arbeit', 'wirtschaft-arbeit'), 'delaender': ('Länder & Städte', 'laender-staedte'), 'berlin': ('Berlin', 'berlin'), 'oberfranken': ('Oberfranken', 'oberfranken'), 'guinness': ('Guinness Records', 'guinness-records'), 'raumfahrt': ('Raumfahrt', 'raumfahrt'), 'formel1': ('Formel 1', 'formel-1'), 'tennis': ('Tennis', 'tennis'), 'handball': ('Handball', 'handball'), 'basketball': ('Basketball', 'basketball'), 'extremsport': ('Extremsport', 'extremsport'), 'imtrend': ('Im Trend', 'im-trend'), 'designer': ('Designer', 'designer'), 'dessous': ('Dessous', 'dessous')},
       'en': {'rockmetal': ('Rock & Metal', 'rock-metal'), 'poprnb': ('Pop & R&B', 'pop-rnb'), 'electronic': ('Electronic', 'electronic'), 'filmclassic': ('Film & Classical', 'film-classical'), 'folkroots': ('Folk & Roots', 'folk-roots'), 'fussball': ('Football', 'football'), 'championsleague': ('Champions League', 'champions-league'), 'europaleague': ('Europa League', 'europa-league'), 'conferenceleague': ('Conference League', 'conference-league'), 'laenderspiele': ('Internationals', 'internationals'), 'boxen': ('Boxing', 'boxing'), 'mma': ('MMA', 'mma'), 'liebe': ('Love & Relationships', 'love-relationships'), 'sexualitaet': ('Sexuality', 'sexuality'), 'gesundheit': ('Health', 'health'), 'fitness': ('Fitness & Movement', 'fitness-movement'), 'debund': ('Federal politics', 'federal-politics'), 'dewirtschaft': ('Economy & jobs', 'economy-jobs'), 'delaender': ('States & cities', 'states-cities'), 'berlin': ('Berlin', 'berlin'), 'oberfranken': ('Upper Franconia', 'upper-franconia'), 'guinness': ('Guinness World Records', 'guinness-world-records'), 'raumfahrt': ('Space', 'space'), 'formel1': ('Formula 1', 'formula-1'), 'tennis': ('Tennis', 'tennis'), 'handball': ('Handball', 'handball'), 'basketball': ('Basketball', 'basketball'), 'extremsport': ('Extreme sports', 'extreme-sports'), 'imtrend': ('Trending', 'trending'), 'designer': ('Designers', 'designers'), 'dessous': ('Lingerie', 'lingerie')}}
SEC = {
 'bg': {'welt': ('Свят', 'svyat'), 'europa': ('Европа', 'evropa'), 'deutschland': ('Германия', 'germania'), 'bulgarien': ('България', 'balgaria'), 'ki': ('Технологии', 'tehnologii'), 'wirtschaft': ('Икономика', 'ikonomika'), 'business': ('Бизнес', 'biznes'), 'auto': ('Авто', 'avto'), 'klima': ('Климат', 'klimat'), 'ai': ('ИИ', 'tehnologii/izkustven-intelekt'), 'history': ('История', 'istoria'), 'energie': ('Енергия', 'energia'), 'kultur': ('Развлечения', 'razvlechenia'), 'games': ('Игри', 'igri'), 'film': ('Филми', 'filmi'), 'musik': ('Музика', 'muzika'), 'mode': ('Мода', 'moda'), 'sport': ('Спорт', 'sport'), 'leben': ('Живот и ежедневие', 'zhivot'), 'wow': ('WOW', 'wow')},
 'de': {'welt': ('Welt', 'welt'), 'europa': ('Europa', 'europa'), 'deutschland': ('Deutschland', 'deutschland'), 'bulgarien': ('Bulgarien', 'bulgarien'), 'ki': ('Technologie', 'technologie'), 'wirtschaft': ('Wirtschaft', 'wirtschaft'), 'business': ('Business', 'business'), 'auto': ('Auto', 'auto'), 'klima': ('Klima', 'klima'), 'ai': ('KI', 'technologie/ki'), 'history': ('History', 'history'), 'energie': ('Energie', 'energie'), 'kultur': ('Entertainment', 'entertainment'), 'leben': ('Leben & Alltag', 'leben-alltag'), 'games': ('Games', 'games'), 'sport': ('Sport', 'sport'), 'film': ('Film', 'film'), 'musik': ('Musik', 'musik'), 'mode': ('Mode', 'mode'), 'wow': ('WOW', 'wow')},
 'en': {'welt': ('World', 'world'), 'europa': ('Europe', 'europe'), 'deutschland': ('Germany', 'germany'), 'bulgarien': ('Bulgaria', 'bulgaria'), 'ki': ('Technology', 'technology'), 'wirtschaft': ('Economy', 'economy'), 'business': ('Business', 'business'), 'auto': ('Cars', 'cars'), 'klima': ('Climate', 'climate'), 'ai': ('AI', 'technology/ai'), 'history': ('History', 'history'), 'energie': ('Energy', 'energy'), 'kultur': ('Entertainment', 'entertainment'), 'leben': ('Everyday Life', 'everyday-life'), 'games': ('Games', 'games'), 'sport': ('Sport', 'sport'), 'film': ('Film', 'film'), 'musik': ('Music', 'music'), 'mode': ('Fashion', 'fashion'), 'wow': ('WOW', 'wow')},
}
SEO_DESC = {
 'mode': {'de': 'Mode-News: Fashion Weeks, Designer und Modehäuser, Trends, Kollektionen, nachhaltige Mode und die Modebranche – täglich, mit Videos.',
          'bg': 'Новини за мода: седмици на модата, дизайнери и модни къщи, тенденции, колекции, устойчива мода и модната индустрия – всеки ден, с видео.',
          'en': 'Fashion news: fashion weeks, designers and fashion houses, trends, collections, sustainable fashion and the fashion industry – daily, with videos.'},
 'auto': {'de': 'Auto-News: neue Modelle und Weltpremieren, Luxusautos, Automessen, Interviews und Branchennachrichten – mit Videos der Hersteller.',
          'bg': 'Авто новини: нови модели и световни премиери, луксозни автомобили, автомобилни изложения, интервюта и новини от бранша – с видео.',
          'en': 'Car news: new models and world premieres, luxury cars, motor shows, interviews and industry news – with manufacturer videos.'},
 'welt': {'de': 'Aktuelle Weltnachrichten von heute: Politik, Konflikte, Wahlen und Krisen weltweit – inklusive USA. Täglich geprüft, mit Quellen und Videos.',
          'bg': 'Актуални световни новини днес: политика, конфликти, избори и кризи по света, включително САЩ. Всеки ден проверени, с източници и видео.',
          'en': "Today's world news: politics, conflicts, elections and crises around the globe, including the US. Fact-checked daily, with sources and videos."},
 'europa': {'de': 'Nachrichten aus Europa und der EU: Brüssel, Regierungen, Wahlen und Entscheidungen, die den Alltag betreffen. Täglich geprüft, mit Quellen.',
            'bg': 'Новини от Европа и ЕС: Брюксел, правителства, избори и решения, които засягат ежедневието. Всеки ден проверени, с източници.',
            'en': 'News from Europe and the EU: Brussels, governments, elections and decisions that affect everyday life. Fact-checked daily, with sources.'},
 'deutschland': {'de': 'Nachrichten aus Deutschland: Bundesregierung, Parteien wie CDU/CSU, AfD, SPD, Grüne und Linke, Wirtschaft und Gesellschaft. Täglich geprüft.',
                 'bg': 'Новини от Германия: федералното правителство, партиите ХДС/ХСС, АзГ (AfD), ГСДП, Зелените и Левицата, икономика и общество.',
                 'en': 'News from Germany: the federal government, parties such as CDU/CSU, AfD, SPD, Greens and Left, economy and society. Fact-checked daily.'},
 'bulgarien': {'de': 'Nachrichten aus Bulgarien: Regierung, Parteien, Wirtschaft, Justiz und Gesellschaft – auf Basis von BTA, BNT und weiteren Quellen. Täglich geprüft.',
               'bg': 'Новини от България: правителство, партии, икономика, правосъдие и общество – по данни на БТА, БНТ и други източници. Всеки ден проверени.',
               'en': 'News from Bulgaria: government, parties, economy, justice and society – based on BTA, BNT and other sources. Fact-checked daily.'},
 'ki': {'de': 'Technologie-News: Wissenschaft, Autos und Mobilität, Quanten- und Biotechnologie, Raumfahrt, Chips und Innovationen – mit Videos.',
        'bg': 'Новини за технологии: наука, автомобили и мобилност, квантови и биотехнологии, космос, чипове и иновации – с видео.',
        'en': 'Technology news: science, cars and mobility, quantum and biotech, space, chips and innovation – with videos.'},
 'ai': {'de': 'KI-News: ChatGPT, Claude, Gemini und neue Modelle, KI-Start-ups, Roboter und Anwendungen – täglich mit Videos und Quellen.',
        'bg': 'Новини за ИИ: ChatGPT, Claude, Gemini и нови модели, стартъпи, роботи и приложения – всеки ден с видео и източници.',
        'en': 'AI news: ChatGPT, Claude, Gemini and new models, AI start-ups, robots and applications – daily with videos and sources.'},
 'wirtschaft': {'de': 'Wirtschaftsnachrichten: Konjunktur, Unternehmen, Preise, Arbeitsmarkt und Handel in Deutschland, Bulgarien und weltweit.',
                'bg': 'Икономически новини: конюнктура, компании, цени, пазар на труда и търговия в България, Германия и света.',
                'en': 'Economy news: growth, companies, prices, jobs and trade in Germany, Bulgaria and worldwide.'},
 'business': None,
 'energie': {'de': 'Energie-News: Wind, Solar, Wasserkraft, Kernenergie, Gas, Stromnetze und Strompreise – mit Fokus auf Bulgarien, Deutschland und Europa.',
             'bg': 'Новини за енергетика: вятър, слънце, ВЕЦ, ядрена енергия, газ, мрежи и цени на тока – с фокус върху България, Германия и Европа.',
             'en': 'Energy news: wind, solar, hydro, nuclear, gas, power grids and electricity prices – focused on Bulgaria, Germany and Europe.'},
 'history': {'de': 'History: Geschichte, die bleibt – animierte Dokumentationen der Reihe „FilmPartner24 – History“, „Heute vor … Jahren“ und Hintergründe zu Deutschland, Bulgarien, Europa und der Welt.',
             'bg': 'История: история, която остава – анимационни документални филми от поредицата „FilmPartner24 – History“, „Днес преди … години“ и истории за Германия, България, Европа и света.',
             'en': 'History: stories that last – animated documentaries from the series “FilmPartner24 – History”, “On this day” and background on Germany, Bulgaria, Europe and the world.'},
 'klima': {'de': 'Klima-News: Erderwärmung, Temperaturrekorde, Unwetter und Naturkatastrophen sowie Klimapolitik – auf Basis wissenschaftlicher Quellen.',
           'bg': 'Новини за климата: затопляне, температурни рекорди, бедствия и климатична политика – по научни източници.',
           'en': 'Climate news: global warming, temperature records, extreme weather, disasters and climate policy – based on scientific sources.'},
 'leben': {'de': 'Leben & Alltag: Gesundheit, Lebenshaltungskosten in Deutschland und Bulgarien, Preisvergleiche, Mieten, Immobilien und die schönsten Orte der Welt.',
           'bg': 'Живот и ежедневие: здраве, разходи за живот в България и Германия, сравнения на цени, наеми, имоти и най-красивите места по света.',
           'en': 'Everyday life: health, cost of living in Germany and Bulgaria, price comparisons, rents, property and the most beautiful places on earth.'},
 'film': {'de': 'Film-News: neue Kinostarts, offizielle Trailer, Streaming und Hollywood – täglich drei Trailer und aktuelle Meldungen.',
          'bg': 'Новини за филми: нови премиери, официални трейлъри, стрийминг и Холивуд – всеки ден три трейлъра и актуални новини.',
          'en': 'Film news: new releases, official trailers, streaming and Hollywood – three trailers and fresh news every day.'},
 'musik': {'de': 'Musik-News: neue Alben im Test, Singles und Videos, Tourdaten und Konzerte weltweit – täglich aktualisiert.',
           'bg': 'Музикални новини: нови албуми, сингли и видеоклипове, турнета и концерти по света – всеки ден.',
           'en': 'Music news: new album reviews, singles and videos, tour dates and concerts worldwide – updated daily.'},
 'games': {'de': 'Games-News und Tests: neue Spiele, Trailer, Updates zu GTA 6, Minecraft, PlayStation, Xbox, Nintendo und PC – täglich mit Wertungen.',
           'bg': 'Новини и ревюта на игри: нови заглавия, трейлъри, новости за GTA 6, Minecraft, PlayStation, Xbox, Nintendo и PC – всеки ден.',
           'en': 'Games news and reviews: new releases, trailers, updates on GTA 6, Minecraft, PlayStation, Xbox, Nintendo and PC – daily, with scores.'},
 'kultur': {'de': 'Kultur und Entertainment: Konzerte, Festivals, Preisverleihungen und Kino.', 'bg': 'Култура и развлечения: концерти, фестивали, награди и кино.', 'en': 'Culture and entertainment: concerts, festivals, awards and cinema.'},
}
SUB_DESC = {
 'rockmetal': {'de': 'Rock & Metal: Rock, Hard Rock, Metal und Punk – Album-Reviews, Musikvideos, Tourdaten und Festivals. Kanal des Tages jeden Montag.',
               'bg': 'Рок и метъл: рок, хард рок, метъл и пънк – ревюта на албуми, видеоклипове, турнета и фестивали. Канал на деня всеки понеделник.',
               'en': 'Rock & Metal: rock, hard rock, metal and punk – album reviews, music videos, tour dates and festivals. Channel of the day every Monday.'},
 'poprnb': {'de': 'Pop & R&B: Pop, R&B, Soul und Hip-Hop – neue Alben, Charts, Musikvideos und Tourneen. Kanal des Tages jeden Dienstag.',
            'bg': 'Поп и R&B: поп, R&B, соул и хип-хоп – нови албуми, класации, видеоклипове и турнета. Канал на деня всеки вторник.',
            'en': 'Pop & R&B: pop, R&B, soul and hip-hop – new albums, charts, music videos and tours. Channel of the day every Tuesday.'},
 'electronic': {'de': 'Electronic: Dance, Trance, Techno und Electro – Releases, DJ-News, Clubs und Festivals. Kanal des Tages jeden Mittwoch.',
                'bg': 'Електронна: денс, транс, техно и електро – нови издания, DJ новини, клубове и фестивали. Канал на деня всяка сряда.',
                'en': 'Electronic: dance, trance, techno and electro – releases, DJ news, clubs and festivals. Channel of the day every Wednesday.'},
 'filmclassic': {'de': 'Film & Klassik: Filmmusik, Scores, Soundtracks und Klassik – mit der Rubrik „Aus dem Studio“. Kanal des Tages jeden Donnerstag.',
                 'bg': 'Филмова и класическа: филмова музика, саундтракове и класика – с рубриката „От студиото“. Канал на деня всеки четвъртък.',
                 'en': 'Film & Classical: film music, scores, soundtracks and classical – with the column “From the studio”. Channel of the day every Thursday.'},
 'folkroots': {'de': 'Folk & Roots: Folk, Country, Weltmusik und Balkan – mit der Rubrik „Balkan Sound“ aus Bulgarien und Südosteuropa. Kanal des Tages jeden Freitag.',
               'bg': 'Фолк и корени: фолк, кънтри, световна музика и Балканите – с рубриката „Балкански звук“ от България и Югоизточна Европа. Канал на деня всеки петък.',
               'en': 'Folk & Roots: folk, country, world music and the Balkans – with the column “Balkan Sound” from Bulgaria and South-East Europe. Channel of the day every Friday.'},
 'imtrend': {'de': 'Im Trend: Party-Looks, Schmuck, extreme Mode, Frisuren, Interior Design, Uhren, Brillen und Kopfschmuck – täglich mit Videos.',
             'bg': 'На мода: визии за парти, бижута, екстремна мода, прически, интериорен дизайн, часовници, очила и украшения за глава – всеки ден с видео.',
             'en': 'Trending: party looks, jewellery, extreme fashion, hairstyles, interior design, watches, eyewear and headpieces – daily, with videos.'},
 'designer': {'de': 'Designer: Modehäuser, Kollektionen, Modelabels und Catwalk – Fashion Weeks und Laufstegshows täglich im Video.',
              'bg': 'Дизайнери: модни къщи, колекции, марки и подиум – седмиците на модата и ревютата всеки ден във видео.',
              'en': 'Designers: fashion houses, collections, labels and the catwalk – fashion weeks and runway shows daily on video.'},
 'dessous': {'de': 'Dessous: Lingerie-Kollektionen, Marken, Burlesque-Bühne und Laufstegshows – Mode-Journalismus mit Stil.',
             'bg': 'Бельо: колекции бельо, марки, бурлеска и ревюта – модна журналистика със стил.',
             'en': 'Lingerie: lingerie collections, brands, burlesque stage and runway shows – fashion journalism with style.'},
 'formel1': {'de': 'Formel 1: Fahrer- und Konstrukteurs-WM, Rennkalender mit allen Siegern, nächster Grand Prix, News und offizielle Videos – nach jedem Rennen aktualisiert.',
             'bg': 'Формула 1: класиране при пилотите и конструкторите, календар с всички победители, следващо Гран при, новини и официални видеа – обновява се след всяко състезание.',
             'en': 'Formula 1: drivers’ and constructors’ standings, race calendar with every winner, next Grand Prix, news and official videos – updated after every race.'},
 'tennis': {'de': 'Tennis: ATP- und WTA-Weltrangliste, laufende Turniere, Deutsche und Bulgaren im Ranking, News und offizielle Videos – täglich aktualisiert.',
            'bg': 'Тенис: световна ранглиста на ATP и WTA, текущи турнири, българи и германци в ранглистата, новини и официални видеа – обновява се всеки ден.',
            'en': 'Tennis: ATP and WTA rankings, current tournaments, Germans and Bulgarians in the rankings, news and official videos – updated daily.'},
 'raumfahrt': {'de': 'Raumfahrt: Missionen von NASA, ESA und DLR, Raketenstarts, Satelliten, Raumsonden, Teleskope und die ISS – mit offiziellen Videos.',
               'bg': 'Космос: мисии на NASA, ESA и DLR, изстрелвания на ракети, спътници, космически сонди, телескопи и МКС – с официални видеа.',
               'en': 'Space: NASA, ESA and DLR missions, rocket launches, satellites, probes, telescopes and the ISS – with official videos.'},
 'guinness': {'de': 'Guinness World Records im Video: die verrücktesten, größten und schnellsten Weltrekorde – jeden Tag ein neues Video vom offiziellen Kanal.',
              'bg': 'Рекордите на Гинес във видео: най-невероятните, най-големите и най-бързите световни рекорди – всеки ден ново видео от официалния канал.',
              'en': 'Guinness World Records on video: the wildest, biggest and fastest world records – a new video from the official channel every day.'},
 'basketball': {'de': 'Basketball: NBA, EuroLeague, easyCredit BBL und FIBA – News, Ergebnisse, Highlights und Analysen, täglich aktualisiert.', 'bg': 'Баскетбол: НБА, Евролига, германската BBL и ФИБА – новини, резултати, акценти и анализи, обновявани всеки ден.', 'en': 'Basketball: NBA, EuroLeague, Germany’s BBL and FIBA – news, results, highlights and analysis, updated daily.'},
 'handball': {'de': 'Handball-Bundesliga: Tabelle, Spieltage und Ergebnisse der Saison mit THW Kiel, SC Magdeburg, Füchse Berlin, SG Flensburg-Handewitt und Co. – täglich aktualisiert.',
              'bg': 'Хандбал Бундеслига: класиране, кръгове и резултати от сезона с THW Kiel, SC Magdeburg, Füchse Berlin, SG Flensburg-Handewitt и др. – обновява се всеки ден.',
              'en': 'Handball Bundesliga: table, matchdays and results of the season with THW Kiel, SC Magdeburg, Füchse Berlin, SG Flensburg-Handewitt and more – updated daily.'},
 'extremsport': {'de': 'Extremsport im Video: Base-Jumps, Big-Wave-Surfen, Freeride, Klettern und extreme Weltrekorde – von offiziellen Kanälen wie Red Bull und GoPro.',
                 'bg': 'Екстремни спортове във видео: бейс скокове, сърф на гигантски вълни, фрийрайд, катерене и екстремни световни рекорди – от официални канали като Red Bull и GoPro.',
                 'en': 'Extreme sports on video: BASE jumps, big-wave surfing, freeride, climbing and extreme world records – from official channels such as Red Bull and GoPro.'},
 'debund': {'de': 'Bundespolitik: Bundestag, Bundesregierung, Parteien und Gesetze – die wichtigsten Entscheidungen aus Berlin, täglich mit Quellen.', 'bg': 'Федерална политика на Германия: Бундестаг, правителство, партии и закони – всеки ден с източници.', 'en': 'German federal politics: Bundestag, government, parties and laws – the key decisions from Berlin, daily with sources.'},
 'dewirtschaft': {'de': 'Wirtschaft & Arbeit in Deutschland: Industrie, Arbeitsmarkt, Preise, Tarife und Insolvenzen – täglich mit Quellen.', 'bg': 'Икономика и труд в Германия: индустрия, пазар на труда, цени, заплати и фалити – всеки ден с източници.', 'en': 'Economy & jobs in Germany: industry, labour market, prices, pay deals and insolvencies – daily with sources.'},
 'delaender': {'de': 'Länder & Städte: Nachrichten aus den Bundesländern und Großstädten – von Hamburg bis Bayern, täglich mit Quellen.', 'bg': 'Провинции и градове: новини от германските провинции и големите градове – от Хамбург до Бавария.', 'en': 'States & cities: news from Germany’s states and big cities – from Hamburg to Bavaria, daily with sources.'},
 'berlin': {'de': 'Berlin-News: Senat und Abgeordnetenhaus, Verkehr, Wohnen, Kultur, Polizei und Breaking News aus der Hauptstadt – täglich mit Quellen.',
            'bg': 'Новини от Берлин: Сенат и парламент, транспорт, жилища, култура, полиция и извънредни новини от германската столица – всеки ден с източници.',
            'en': 'Berlin news: Senate and House of Representatives, transport, housing, culture, police and breaking news from the German capital – daily, with sources.'},
 'oberfranken': {'de': 'Oberfranken-News: Bayreuth und die Richard-Wagner-Festspiele, Bamberg, Coburg, Hof und Kulmbach – Kultur, Tourismus und Region, mit Quellen.',
                 'bg': 'Новини от Горна Франкония: Байройт и фестивалът на Рихард Вагнер, Бамберг, Кобург, Хоф и Кулмбах – култура, туризъм и регион, с източници.',
                 'en': 'Upper Franconia news: Bayreuth and the Richard Wagner Festival, Bamberg, Coburg, Hof and Kulmbach – culture, tourism and the region, with sources.'},
 'fitness': {'de': 'Fitness & Bewegung: Krafttraining und Muskelaufbau, Körperwissen und Anatomie, Mobilität und Rückenfitness, Ernährung und Regeneration – mit der Videoreihe „Trainer erklären“, wissenschaftlich fundiert.',
             'bg': 'Фитнес и движение: силови тренировки и мускулна маса, знания за тялото и анатомия, мобилност и здрав гръб, хранене и възстановяване – с видеопоредицата „Треньорите обясняват“, научно обосновано.',
             'en': 'Fitness & Movement: strength training and muscle building, body knowledge and anatomy, mobility and back health, nutrition and recovery – with the video series “Trainers explain”, evidence-based.'},
 'gesundheit': {'de': 'Gesundheit: Medizin und Forschung, Vorsorge, Ernährung und Bewegung, psychische Gesundheit, Gesundheitssystem in Deutschland und Bulgarien – täglich mit Video, seriös und mit Quellen.',
                'bg': 'Здраве: медицина и изследвания, профилактика, хранене и движение, психично здраве, здравеопазване в Германия и България – всеки ден с видео, сериозно и с източници.',
                'en': 'Health: medicine and research, prevention, nutrition and exercise, mental health, health systems in Germany and Bulgaria – daily with video, serious and sourced.'},
 'sexualitaet': {'de': 'Sexualität: sexuelle Gesundheit, Aufklärung, Verhütung, Sexualforschung, Gesellschaft und Trends – seriös, wissenschaftlich fundiert und mit Quellen.',
                 'bg': 'Сексуалност: сексуално здраве, сексуално образование, контрацепция, изследвания, общество и тенденции – сериозно, научно обосновано и с източници.',
                 'en': 'Sexuality: sexual health, sex education, contraception, sex research, society and trends – serious, science-based and sourced.'},
 'liebe': {'de': 'Liebe & Beziehung: Partnersuche, Online-Dating, Studien zu Beziehungen, Familie und Zusammenleben, Schutz vor Love-Scamming – sachlich und mit Quellen.',
           'bg': 'Любов и връзки: търсене на партньор, онлайн запознанства, изследвания за връзките, семейство и съжителство, защита от любовни измами – обективно и с източници.',
           'en': 'Love & relationships: finding a partner, online dating, research on relationships, family and living together, protection from romance scams – factual and sourced.'},
 'laenderspiele': {'de': 'Länderspiele: Nations-League-Tabellen, alle Spiele der deutschen Nationalmannschaft, DFB-News und Spielzusammenfassungen im Video.',
                   'bg': 'Национални отбори: класирания в Лигата на нациите, всички мачове на Германия, новини и видео обобщения на мачовете.',
                   'en': 'Internationals: Nations League tables, every Germany fixture, national team news and match highlights on video.'},
 'championsleague': {'de': 'Champions League: Tabelle der Ligaphase, alle Spieltage und Ergebnisse, Qualifikation und K.-o.-Runden, Live-Spielstände und News – nach offiziellen UEFA-Daten.',
                     'bg': 'Шампионска лига: класиране в основната фаза, всички кръгове и резултати, квалификации и елиминации, резултати на живо и новини – по официални данни на УЕФА.',
                     'en': 'Champions League: league phase table, every matchday and result, qualifying and knockout rounds, live scores and news – based on official UEFA data.'},
 'europaleague': {'de': 'Europa League: Tabelle der Ligaphase, alle Spieltage und Ergebnisse, Qualifikation und K.-o.-Runden, Live-Spielstände und News – nach offiziellen UEFA-Daten.',
                  'bg': 'Лига Европа: класиране в основната фаза, всички кръгове и резултати, квалификации и елиминации, резултати на живо и новини – по официални данни на УЕФА.',
                  'en': 'Europa League: league phase table, every matchday and result, qualifying and knockout rounds, live scores and news – based on official UEFA data.'},
 'conferenceleague': {'de': 'Conference League: Tabelle der Ligaphase, alle Spieltage und Ergebnisse, Qualifikation und K.-o.-Runden, Live-Spielstände und News – nach offiziellen UEFA-Daten.',
                      'bg': 'Лига на конференциите: класиране в основната фаза, всички кръгове и резултати, квалификации и елиминации, резултати на живо и новини – по официални данни на УЕФА.',
                      'en': 'Conference League: league phase table, every matchday and result, qualifying and knockout rounds, live scores and news – based on official UEFA data.'},
 'fussball': {'de': 'Fußball: Tabellen, Spieltage und Ergebnisse aus Bundesliga, Premier League, La Liga, Serie A, Ligue 1 und der bulgarischen Parva Liga.',
              'bg': 'Футбол: класирания, кръгове и резултати от Първа лига, Бундеслигата, Висшата лига, Ла Лига, Серия А и Лига 1.',
              'en': 'Football: tables, fixtures and results from the Premier League, Bundesliga, La Liga, Serie A, Ligue 1 and Bulgaria\'s Parva Liga.'},
 'boxen': {'de': 'Boxen: Weltmeister und Kämpfe von WBC, WBA, IBF und WBO, Fury vs. Joshua und aktuelle Box-News.',
           'bg': 'Бокс: световни шампиони и мачове на WBC, WBA, IBF и WBO, Фюри срещу Джошуа и актуални новини.',
           'en': 'Boxing: champions and fights across WBC, WBA, IBF and WBO, Fury vs. Joshua and the latest boxing news.'},
 'mma': {'de': 'MMA: UFC, PFL, ONE Championship und OKTAGON – Champions, kommende Kämpfe, Ergebnisse und News.',
         'bg': 'ММА: UFC, PFL, ONE Championship и OKTAGON – шампиони, предстоящи мачове, резултати и новини.',
         'en': 'MMA: UFC, PFL, ONE Championship and OKTAGON – champions, upcoming fights, results and news.'},
}
# ---- TWN MUSIC (seit 26.10.2026, Nedy): 21 Genre-Kategorien in 3 Reihen zu je 7 (Jazz & Blues zusammengelegt, Soul & Funk neu – 26.10.2026). Feld "sub" = Hauptgenre, optional "subs" = weitere Genres.
MROWS = [   # Reihenfolge nach Nedy 26.10.2026: Rock zuerst, Deutschrock & Pop neben Schlager unten
 ({'de': 'Rock & Pop', 'bg': 'Рок и поп', 'en': 'Rock & pop'}, ['rock', 'metal', 'indie', 'pop', 'hiphop', 'rnbsoul', 'punk']),
 ({'de': 'Electronic & International', 'bg': 'Електронна и международна', 'en': 'Electronic & international'}, ['electronic', 'dance', 'latin', 'reggae', 'country', 'folk', 'world']),
 ({'de': 'Deutsch, Balkan & Klassik', 'bg': 'Немска, балканска и класическа', 'en': 'German, Balkan & classical'}, ['schlager', 'deutschpop', 'popfolk', 'jazz', 'soulfunk', 'klassik', 'filmmusik']),
]
MGEN = [k for _r in MROWS for k in _r[1]]
MROW = {k: i for i, _r in enumerate(MROWS) for k in _r[1]}
_MG = {  # key: (DE, BG, EN, slug DE, slug BG, slug EN, Beschreibung DE, BG, EN)
 'pop': ('Pop & K-Pop', 'Поп и K-поп', 'Pop & K-pop', 'pop-k-pop', 'pop-i-k-pop', 'pop-k-pop',
         'Pop & K-Pop: internationaler Pop und K-Pop – neue Alben und Singles, Musikvideos, Chart-News und Tourneen der großen Popstars und Idol-Gruppen.', 'Поп и K-поп: международен поп и K-поп – нови албуми и сингли, видеоклипове, новини от класациите и турнета на големите поп звезди и айдъл групи.', 'Pop & K-pop: international pop and K-pop – new albums and singles, music videos, chart news and tours by the big pop stars and idol groups.'),
 'deutschpop': ('Deutschrock & Pop', 'Немски рок и поп', 'German rock & pop', 'deutschrock-pop', 'nemski-rok-i-pop', 'german-rock-pop',
                'Deutschrock & Pop: deutschsprachiger Rock, Pop und Singer-Songwriter – Alben, Charts, Videos und Tourneen in Deutschland, Österreich und der Schweiz.', 'Немски рок и поп: рок и поп на немски език и автори-изпълнители – албуми, класации, видеоклипове и турнета в Германия, Австрия и Швейцария.', 'German rock & pop: German-language rock, pop and singer-songwriters – albums, charts, videos and tours in Germany, Austria and Switzerland.'),
 'rock': ('Rock', 'Рок', 'Rock', 'rock', 'rok', 'rock',
          'Rock: Classic Rock, Hard Rock und Stadionrock – Album-Reviews, Musikvideos, Tourdaten und Festivals.', 'Рок: класически рок, хард рок и стадионен рок – ревюта на албуми, видеоклипове, турнета и фестивали.', 'Rock: classic rock, hard rock and stadium rock – album reviews, music videos, tour dates and festivals.'),
 'metal': ('Metal', 'Метъл', 'Metal', 'metal', 'metal', 'metal',
           'Metal: Heavy, Thrash, Death, Black, Power und Symphonic Metal – Reviews, Videos, Tourdaten und Festivals.', 'Метъл: хеви, траш, дет, блек, пауър и симфоничен метъл – ревюта, видеоклипове, турнета и фестивали.', 'Metal: heavy, thrash, death, black, power and symphonic metal – reviews, videos, tour dates and festivals.'),
 'hiphop': ('Hip-Hop', 'Хип-хоп', 'Hip-hop', 'hip-hop', 'hip-hop', 'hip-hop',
            'Hip-Hop: Rap aus den USA, Deutschrap und internationale Szenen – neue Alben, Videos, Charts und Tourneen.', 'Хип-хоп: рап от САЩ, немски рап и международни сцени – нови албуми, видеоклипове, класации и турнета.', 'Hip-hop: US rap, German rap and international scenes – new albums, videos, charts and tours.'),
 'rnbsoul': ('R&B & Soul', 'R&B и соул', 'R&B & Soul', 'rnb-soul', 'rnb-i-soul', 'rnb-soul',
             'R&B & Soul: zeitgenössischer R&B, Soul und Neo-Soul – Alben, Videos und Konzerte.', 'R&B и соул: съвременен R&B, соул и неосоул – албуми, видеоклипове и концерти.', 'R&B & Soul: contemporary R&B, soul and neo-soul – albums, videos and concerts.'),
 'indie': ('Indie & Alternative', 'Инди и алтернатива', 'Indie & Alternative', 'indie-alternative', 'indi-i-alternativa', 'indie-alternative',
           'Indie & Alternative: Indie-Rock, Indie-Pop, Alternative, Post-Punk und Shoegaze – mit Schwerpunkt auf neuen Bands.', 'Инди и алтернатива: инди рок, инди поп, алтернатива, пост-пънк и шугейз – с акцент върху новите групи.', 'Indie & Alternative: indie rock, indie pop, alternative, post-punk and shoegaze – with a focus on new bands.'),
 'electronic': ('Electronic', 'Електронна', 'Electronic', 'electronic', 'elektronna', 'electronic',
                'Electronic: Techno, Electro, Ambient und elektronische Pioniere – Releases, Live-Shows und Clubkultur.', 'Електронна: техно, електро, амбиент и пионери на електронната музика – нови издания, концерти и клубна култура.', 'Electronic: techno, electro, ambient and electronic pioneers – releases, live shows and club culture.'),
 'dance': ('Dance & EDM', 'Денс и EDM', 'Dance & EDM', 'dance-edm', 'dens-i-edm', 'dance-edm',
           'Dance & EDM: House, Trance, Drum & Bass, EDM und Hardtekk – DJ-News, Festivals und neue Tracks.', 'Денс и EDM: хаус, транс, дръм енд бейс, EDM и хардтек – DJ новини, фестивали и нови парчета.', 'Dance & EDM: house, trance, drum & bass, EDM and hardtekk – DJ news, festivals and new tracks.'),
 'latin': ('Latin', 'Латино', 'Latin', 'latin', 'latino', 'latin',
           'Latin: Reggaeton, Latin Pop, Salsa und Bachata – Stars, Alben, Videos und Tourneen.', 'Латино: регетон, латино поп, салса и бачата – звезди, албуми, видеоклипове и турнета.', 'Latin: reggaeton, Latin pop, salsa and bachata – stars, albums, videos and tours.'),
 'reggae': ('Afrobeats & Reggae', 'Афробийтс и реге', 'Afrobeats & reggae', 'afrobeats-reggae', 'afrobiyts-i-rege', 'afrobeats-reggae',
            'Afrobeats & Reggae: Afrobeats, Amapiano, Roots, Dancehall und Dub – neue Releases, Stars, Konzerte und Festivals.', 'Афробийтс и реге: афробийтс, амапиано, рутс, денсхол и дъб – нови издания, звезди, концерти и фестивали.', 'Afrobeats & reggae: Afrobeats, amapiano, roots, dancehall and dub – new releases, stars, concerts and festivals.'),
 'popfolk': ('Pop-Folk', 'Попфолк', 'Pop-folk', 'pop-folk', 'popfolk', 'pop-folk',
             'Pop-Folk: bulgarische Chalga, serbischer Turbo-Folk, rumänische Manele und griechischer Laïkó – Stars, Videos, Konzerte und Charts.', 'Попфолк: българска чалга, сръбски турбофолк, румънски манеле и гръцко лайко – звезди, видеоклипове, концерти и класации.', 'Pop-folk: Bulgarian chalga, Serbian turbo-folk, Romanian manele and Greek laïko – stars, videos, concerts and charts.'),
 'country': ('Country', 'Кънтри', 'Country', 'country', 'kantri', 'country',
             'Country: Nashville, Americana und Country-Pop – Alben, Videos, Tourneen und Awards.', 'Кънтри: Нешвил, американа и кънтри поп – албуми, видеоклипове, турнета и награди.', 'Country: Nashville, Americana and country pop – albums, videos, tours and awards.'),
 'folk': ('Folk', 'Фолк', 'Folk', 'folk', 'folk', 'folk',
          'Folk: Singer-Songwriter, Folk-Rock, Neofolk und traditionelle Volksmusik aus aller Welt.', 'Фолк: автори-изпълнители, фолк рок, неофолк и традиционна народна музика от цял свят.', 'Folk: singer-songwriters, folk rock, neofolk and traditional music from around the world.'),
 'schlager': ('Schlager', 'Шлагер', 'Schlager', 'schlager', 'shlager', 'schlager',
              'Schlager: deutschsprachiger Schlager und Schlager-Pop – Alben, Charts, TV-Shows, Künstlerporträts und Tourneen.', 'Шлагер: немскоезичен шлагер и шлагер поп – албуми, класации, телевизионни шоута, портрети и турнета.', 'Schlager: German-language schlager and schlager pop – albums, charts, TV shows, profiles and tours.'),
 'jazz': ('Jazz & Blues', 'Джаз и блус', 'Jazz & blues', 'jazz-blues', 'dzhaz-i-blus', 'jazz-blues',
          'Jazz & Blues: neue Alben, Festivals, Porträts und Konzerte – vom Big Band Sound und modernen Jazz bis zu Blues-Rock, Delta- und Chicago-Blues.', 'Джаз и блус: нови албуми, фестивали, портрети и концерти – от биг бенд и модерен джаз до блус рок, делта и чикагски блус.', 'Jazz & blues: new albums, festivals, profiles and concerts – from big band and modern jazz to blues rock, Delta and Chicago blues.'),
 'soulfunk': ('Soul & Funk', 'Соул и фънк', 'Soul & funk', 'soul-funk', 'soul-i-fank', 'soul-funk',
              'Soul & Funk: Motown, Classic Soul, Funk und Neo-Soul – neue Alben, Legenden, Konzerte und Tourneen.', 'Соул и фънк: Мотаун, класически соул, фънк и нео соул – нови албуми, легенди, концерти и турнета.', 'Soul & funk: Motown, classic soul, funk and neo-soul – new albums, legends, concerts and tours.'),
 'klassik': ('Klassik', 'Класическа', 'Classical', 'klassik', 'klasicheska', 'classical',
             'Klassik: Orchester, Oper, Solisten und Neoklassik – Aufnahmen, Konzerte und Festivals.', 'Класическа музика: оркестри, опера, солисти и неокласика – записи, концерти и фестивали.', 'Classical: orchestras, opera, soloists and neo-classical – recordings, concerts and festivals.'),
 'filmmusik': ('Filmmusik', 'Филмова музика', 'Film music', 'filmmusik', 'filmova-muzika', 'film-music',
               'Filmmusik: Scores, Soundtracks und Komponisten aus Kino, Serien und Games – mit der Rubrik „Aus dem Studio“.', 'Филмова музика: саундтракове и композитори от кино, сериали и игри – с рубриката „От студиото“.', 'Film music: scores, soundtracks and composers from film, TV and games – with the column “From the studio”.'),
 'world': ('World Music', 'Световна музика', 'World music', 'world-music', 'svetovna-muzika', 'world-music',
           'World Music: Musik aus Afrika, Asien, dem Nahen Osten und dem Balkan – Alben, Festivals und Porträts.', 'Световна музика: музика от Африка, Азия, Близкия изток и Балканите – албуми, фестивали и портрети.', 'World music: music from Africa, Asia, the Middle East and the Balkans – albums, festivals and profiles.'),
 'mhistory': ('Music History', 'Музикална история', 'Music History', 'music-history', 'muzikalna-istoriya', 'music-history',
              'Music History: legendäre Konzerte aus Rock, Metal, Pop, Jazz und Soul – komplette Mitschnitte und Live-Momente von offiziellen Kanälen, mit Hintergrund, Besetzung und Setlist.', 'Музикална история: легендарни концерти от рок, метъл, поп, джаз и соул – пълни записи и моменти на живо от официални канали, с история, състав и сетлист.', 'Music History: legendary concerts from rock, metal, pop, jazz and soul – full recordings and live moments from official channels, with background, line-up and setlist.'),
 'punk': ('Punk', 'Пънк', 'Punk', 'punk', 'pank', 'punk',
          'Punk: Punkrock, Hardcore und Pop-Punk – neue Platten, Tourneen und Festivals.', 'Пънк: пънк рок, хардкор и поп пънк – нови албуми, турнета и фестивали.', 'Punk: punk rock, hardcore and pop punk – new records, tours and festivals.'),
}
for _k, _v in _MG.items():
    SUB['de'][_k] = (_v[0], _v[3]); SUB['bg'][_k] = (_v[1], _v[4]); SUB['en'][_k] = (_v[2], _v[5])
    SUB_DESC[_k] = {'de': _v[6], 'bg': _v[7], 'en': _v[8]}
MXTRA = ['mhistory']   # Music History (Nedy 31.10.2026): eigene Kategorie neben dem 3×7-Raster, 2 historische Konzerte täglich
LSUBS['musik'] = MGEN + MXTRA
MOLD = {'rockmetal': ['metal', 'rock', 'punk', 'indie'], 'poprnb': ['pop', 'deutschpop', 'hiphop', 'rnbsoul', 'schlager'], 'electronic': ['electronic', 'dance'],
        'filmclassic': ['filmmusik', 'klassik'], 'folkroots': ['popfolk', 'folk', 'country', 'world', 'latin', 'reggae']}   # alte Kanäle (24.–25.10.2026) → neue Genres
def m_genres(it):
    """Alle Genres einer Musik-Meldung: Hauptgenre ("sub") + weitere ("subs")."""
    g = [it['sub']] if it.get('sub') in MROW or it.get('sub') in MXTRA else []
    return g + [x for x in (it.get('subs') or []) if x in MROW and x not in g]
# ---- TWN GAMES (Nedy 28.10.2026): 21 Kategorien in 3 Reihen zu je 7 wie TWN MUSIC. Feld "sub" = Hauptkategorie, "subs" = weitere (Genres + Plattformen als Filter).
GROWS = [
 ({'de': 'Action & Abenteuer', 'bg': 'Екшън и приключения', 'en': 'Action & adventure'}, ['g_action', 'g_adventure', 'g_openworld', 'g_rpg', 'g_shooter', 'g_horror', 'g_battleroyale']),
 ({'de': 'Strategie & Simulation', 'bg': 'Стратегии и симулации', 'en': 'Strategy & simulation'}, ['g_strategy', 'g_builder', 'g_sim', 'g_sports', 'g_racing', 'g_sandbox', 'g_puzzle']),
 ({'de': 'Plattformen & Gaming-Kultur', 'bg': 'Платформи и гейминг култура', 'en': 'Platforms & gaming culture'}, ['g_pc', 'g_ps', 'g_xbox', 'g_nintendo', 'g_mobile', 'g_esport', 'g_retro']),
]
GGEN = [k for _r in GROWS for k in _r[1]]
GROW = {k: i for i, _r in enumerate(GROWS) for k in _r[1]}
_GG = {  # key: (DE, BG, EN, slug DE, slug BG, slug EN, Beschreibung DE, BG, EN)
 'g_action': ('Action', 'Екшън', 'Action', 'action', 'ekshan', 'action',
              'Action-Spiele: Hack & Slash, Soulslikes, Plattformer und Kampfspiele – Tests, Trailer und News.', 'Екшън игри: hack & slash, soulslike, платформъри и бойни игри – ревюта, трейлъри и новини.', 'Action games: hack and slash, soulslikes, platformers and fighting games – reviews, trailers and news.'),
 'g_adventure': ('Adventure', 'Приключенски', 'Adventure', 'adventure', 'priklyuchenski', 'adventure',
                 'Adventures: Story-Spiele, Point & Click, Krimis und Erzählabenteuer – Tests, Trailer und News.', 'Приключенски игри: сюжетни игри, point & click, криминални истории – ревюта, трейлъри и новини.', 'Adventures: story games, point and click, mysteries and narrative adventures – reviews, trailers and news.'),
 'g_openworld': ('Open World', 'Отворен свят', 'Open world', 'open-world', 'otvoren-svyat', 'open-world',
                 'Open World: riesige Spielwelten von GTA bis Zelda – Tests, Trailer, Release-Termine und News.', 'Отворен свят: огромни светове от GTA до Zelda – ревюта, трейлъри, дати и новини.', 'Open world: huge game worlds from GTA to Zelda – reviews, trailers, release dates and news.'),
 'g_rpg': ('RPG', 'RPG', 'RPG', 'rpg', 'rpg', 'rpg',
           'Rollenspiele: Action-RPGs, JRPGs und klassische Rollenspiele – Tests, Trailer und News.', 'Ролеви игри: екшън RPG, JRPG и класически ролеви игри – ревюта, трейлъри и новини.', 'Role-playing games: action RPGs, JRPGs and classic RPGs – reviews, trailers and news.'),
 'g_shooter': ('Shooter & FPS', 'Шутъри и FPS', 'Shooters & FPS', 'shooter-fps', 'shutari-fps', 'shooter-fps',
               'Shooter: Ego-Shooter, Third-Person- und Multiplayer-Shooter – Tests, Trailer, Updates und News.', 'Шутъри: от първо и трето лице и мултиплейър – ревюта, трейлъри, ъпдейти и новини.', 'Shooters: first-person, third-person and multiplayer shooters – reviews, trailers, updates and news.'),
 'g_horror': ('Survival & Horror', 'Оцеляване и ужаси', 'Survival & horror', 'survival-horror', 'otselyavane-i-uzhasi', 'survival-horror',
              'Survival & Horror: Gruselspiele und Überlebenskämpfe – Tests, Trailer und News.', 'Оцеляване и ужаси: игри на ужаса и оцеляване – ревюта, трейлъри и новини.', 'Survival & horror: horror games and survival titles – reviews, trailers and news.'),
 'g_battleroyale': ('Battle Royale', 'Battle Royale', 'Battle royale', 'battle-royale', 'battle-royale', 'battle-royale',
                    'Battle Royale: Fortnite, Apex Legends, Warzone und Co. – Seasons, Updates und News.', 'Battle Royale: Fortnite, Apex Legends, Warzone и други – сезони, ъпдейти и новини.', 'Battle royale: Fortnite, Apex Legends, Warzone and more – seasons, updates and news.'),
 'g_strategy': ('Strategie & RTS', 'Стратегии и RTS', 'Strategy & RTS', 'strategie-rts', 'strategii-rts', 'strategy-rts',
                'Strategie: Echtzeit-, Runden- und Globalstrategie – Tests, Trailer und News.', 'Стратегии: в реално време, походови и глобални – ревюта, трейлъри и новини.', 'Strategy: real-time, turn-based and grand strategy – reviews, trailers and news.'),
 'g_builder': ('Aufbau & Städtebau', 'Строителство и градове', 'City builders', 'aufbau-staedtebau', 'stroitelstvo-i-gradove', 'city-builders',
               'Aufbauspiele: Städtebau, Wirtschaft, Kolonien und Tycoons – Tests, Trailer und News.', 'Строителни игри: градове, икономика, колонии и тайкуни – ревюта, трейлъри и новини.', 'City builders: cities, economies, colonies and tycoon games – reviews, trailers and news.'),
 'g_sim': ('Simulation', 'Симулации', 'Simulation', 'simulation', 'simulatsii', 'simulation',
           'Simulation: Flug-, Landwirtschafts-, Lebens- und Fahrsimulationen – Tests, Trailer und News.', 'Симулации: полети, ферми, живот и шофиране – ревюта, трейлъри и новини.', 'Simulation: flight, farming, life and driving sims – reviews, trailers and news.'),
 'g_sports': ('Sportspiele', 'Спортни игри', 'Sports games', 'sportspiele', 'sportni-igri', 'sports-games',
              'Sportspiele: EA Sports FC, NBA 2K, Football Manager und Co. – Tests, Updates und News.', 'Спортни игри: EA Sports FC, NBA 2K, Football Manager и други – ревюта, ъпдейти и новини.', 'Sports games: EA Sports FC, NBA 2K, Football Manager and more – reviews, updates and news.'),
 'g_racing': ('Rennspiele', 'Състезателни игри', 'Racing', 'rennspiele', 'sastezatelni-igri', 'racing',
              'Rennspiele: Forza, Gran Turismo, Mario Kart, F1 und Rallye – Tests, Trailer und News.', 'Състезателни игри: Forza, Gran Turismo, Mario Kart, F1 и рали – ревюта, трейлъри и новини.', 'Racing games: Forza, Gran Turismo, Mario Kart, F1 and rally – reviews, trailers and news.'),
 'g_sandbox': ('Sandbox & Kreativ', 'Sandbox и творчество', 'Sandbox & creative', 'sandbox-kreativ', 'sandbox-i-tvorchestvo', 'sandbox-creative',
               'Sandbox & Kreativ: Minecraft, Roblox, Crafting und Bauspiele – Updates, Tests und News.', 'Sandbox и творчество: Minecraft, Roblox, крафтинг и строене – ъпдейти, ревюта и новини.', 'Sandbox & creative: Minecraft, Roblox, crafting and building games – updates, reviews and news.'),
 'g_puzzle': ('Puzzle & Indie', 'Пъзели и инди', 'Puzzle & indie', 'puzzle-indie', 'pazeli-i-indi', 'puzzle-indie',
              'Puzzle & Indie: Knobelspiele, Roguelikes und besondere Spiele kleiner Studios – Tests und News.', 'Пъзели и инди: логически игри, roguelike и игри на малки студиа – ревюта и новини.', 'Puzzle & indie: puzzle games, roguelikes and standout games from small studios – reviews and news.'),
 'g_pc': ('PC Gaming', 'PC гейминг', 'PC gaming', 'pc-gaming', 'pc-geyming', 'pc-gaming',
          'PC Gaming: neue PC-Spiele, Steam, Hardware und Technik – Tests, Trailer und News.', 'PC гейминг: нови игри за PC, Steam, хардуер и технологии – ревюта, трейлъри и новини.', 'PC gaming: new PC games, Steam, hardware and tech – reviews, trailers and news.'),
 'g_ps': ('PlayStation', 'PlayStation', 'PlayStation', 'playstation', 'playstation', 'playstation',
          'PlayStation: PS5-Spiele, State of Play, PlayStation Plus und Sony-Studios – Tests, Trailer und News.', 'PlayStation: игри за PS5, State of Play, PlayStation Plus и студиата на Sony – ревюта, трейлъри и новини.', 'PlayStation: PS5 games, State of Play, PlayStation Plus and Sony studios – reviews, trailers and news.'),
 'g_xbox': ('Xbox', 'Xbox', 'Xbox', 'xbox', 'xbox', 'xbox',
            'Xbox: Spiele für Xbox Series X|S, Game Pass und Microsoft-Studios – Tests, Trailer und News.', 'Xbox: игри за Xbox Series X|S, Game Pass и студиата на Microsoft – ревюта, трейлъри и новини.', 'Xbox: games for Xbox Series X|S, Game Pass and Microsoft studios – reviews, trailers and news.'),
 'g_nintendo': ('Nintendo', 'Nintendo', 'Nintendo', 'nintendo', 'nintendo', 'nintendo',
                'Nintendo: Switch 2, Mario, Zelda, Pokémon und Nintendo Direct – Tests, Trailer und News.', 'Nintendo: Switch 2, Mario, Zelda, Pokémon и Nintendo Direct – ревюта, трейлъри и новини.', 'Nintendo: Switch 2, Mario, Zelda, Pokémon and Nintendo Direct – reviews, trailers and news.'),
 'g_mobile': ('Mobile Gaming', 'Мобилни игри', 'Mobile gaming', 'mobile-gaming', 'mobilni-igri', 'mobile-gaming',
              'Mobile Gaming: Spiele für Smartphone und Tablet (iOS, Android) – Tests, Charts und News.', 'Мобилни игри: игри за смартфон и таблет (iOS, Android) – ревюта, класации и новини.', 'Mobile gaming: games for smartphones and tablets (iOS, Android) – reviews, charts and news.'),
 'g_esport': ('E-Sport', 'Е-спорт', 'Esports', 'e-sport', 'e-sport', 'esports',
              'E-Sport: Counter-Strike 2, League of Legends, Valorant und Dota 2 – Turniere, Teams, Ergebnisse und Termine.', 'Е-спорт: Counter-Strike 2, League of Legends, Valorant и Dota 2 – турнири, отбори, резултати и дати.', 'Esports: Counter-Strike 2, League of Legends, Valorant and Dota 2 – tournaments, teams, results and dates.'),
 'g_retro': ('Retro & Klassiker', 'Ретро и класики', 'Retro & classics', 'retro-klassiker', 'retro-i-klasiki', 'retro-classics',
             'Retro & Klassiker: Remaster, Remakes, Kultkonsolen und Gaming-Geschichte.', 'Ретро и класики: ремастъри, римейкове, култови конзоли и история на игрите.', 'Retro & classics: remasters, remakes, cult consoles and gaming history.'),
}
for _k, _v in _GG.items():
    SUB['de'][_k] = (_v[0], _v[3]); SUB['bg'][_k] = (_v[1], _v[4]); SUB['en'][_k] = (_v[2], _v[5])
    SUB_DESC[_k] = {'de': _v[6], 'bg': _v[7], 'en': _v[8]}
GXTRA = ['g_special', 'g_exk']   # Nedy 04.12.2026: „Games Special“ und „TWN Exklusiv“ als eigene Kacheln neben dem 3×7-Raster
for _k, _v in {'g_special': ('Games Special', 'Games Special', 'Games Special', 'games-special', 'games-special', 'games-special',
                             'Games Special: große Hintergrund-Reportagen der Redaktion über Spiele, Studios und Menschen dahinter.', 'Games Special: големи репортажи на редакцията за игри, студиа и хората зад тях.', 'Games Special: in-depth features by our newsroom on games, studios and the people behind them.'),
               'g_exk': ('TWN Exklusiv', 'TWN Ексклузивно', 'TWN Exclusive', 'twn-exklusiv', 'twn-ekskluzivno', 'twn-exclusive',
                         'TWN Exklusiv: eigene Games-Artikel unserer Autorinnen und Autoren.', 'TWN Ексклузивно: собствени статии за игри от нашите автори.', 'TWN Exclusive: original games articles by our writers.')}.items():
    SUB['de'][_k] = (_v[0], _v[3]); SUB['bg'][_k] = (_v[1], _v[4]); SUB['en'][_k] = (_v[2], _v[5])
    SUB_DESC[_k] = {'de': _v[6], 'bg': _v[7], 'en': _v[8]}
LSUBS['games'] = GGEN + GXTRA
GAME_KW = {   # Schlagwörter (Titel, Teaser, 1. Absatz, Plattform-Angabe rv.pf); früheste Fundstelle bestimmt die Hauptkategorie
 'g_battleroyale': ['battle royale', 'battle-royale', 'fortnite', 'apex legends', 'pubg', 'warzone'],
 'g_horror': ['survival-horror', 'survival horror', 'horror', 'resident evil', 'silent hill', 'zombie', 'dead space', 'grusel', 'until dawn', 'outlast', 'alan wake'],
 'g_shooter': ['ego-shooter', 'shooter', 'fps', 'call of duty', 'battlefield', 'halo', 'doom', 'counter-strike', 'valorant', 'destiny', 'borderlands', 'overwatch', 'rainbow six', 'marathon'],
 'g_openworld': ['open world', 'open-world', 'offene welt', 'offenen welt', 'gta', 'grand theft auto', 'red dead', 'assassin', 'witcher', 'cyberpunk', 'far cry', 'skyrim', 'ghost of'],
 'g_rpg': ['rollenspiel', 'rpg', 'jrpg', 'role-playing', 'final fantasy', 'dragon quest', 'elder scrolls', 'fallout', 'mass effect', 'persona', 'baldur', 'diablo', 'pokémon', 'pokemon', 'path of exile', 'metaphor', 'xenoblade', 'kingdom hearts', 'dragon age'],
 'g_adventure': ['adventure', 'abenteuer', 'point-and-click', 'point & click', 'telltale', 'krimi', 'mystery', 'detektiv', 'detective', 'erzählspiel', 'narrativ', 'zelda', 'uncharted'],
 'g_action': ['action', 'hack and slash', 'hack & slash', 'soulslike', 'souls-like', 'metroidvania', 'plattformer', 'platformer', 'jump & run', 'jump ’n’ run', 'kampfspiel', 'fighting game', 'beat ’em up', 'beat em up', 'god of war', 'devil may cry', 'monster hunter', 'sonic', 'mario', 'metroid', 'tekken', 'street fighter', 'mortal kombat'],
 'g_strategy': ['strategie', 'strategy', 'rts', 'echtzeit', '4x', 'civilization', 'total war', 'xcom', 'age of empires', 'starcraft', 'taktik', 'tactics', 'dawn of war', 'stronghold', 'company of heroes', 'europa universalis', 'crusader kings'],
 'g_builder': ['aufbau', 'städtebau', 'city builder', 'city-builder', 'cities: skylines', 'anno 1', 'anno 2', 'factorio', 'tycoon', 'tropico', 'kolonie', 'frostpunk'],
 'g_sim': ['simulation', 'simulator', 'flight simulator', 'landwirtschafts', 'farming', 'die sims', 'the sims', 'euro truck', 'football manager'],
 'g_sports': ['sportspiel', 'ea sports fc', 'ea fc', 'fc 2', 'fifa', 'nba 2k', 'madden', 'efootball', 'football manager', 'nhl 2', 'wwe 2k', 'golf', 'top spin', 'skate'],
 'g_racing': ['rennspiel', 'racing', 'forza', 'gran turismo', 'mario kart', 'need for speed', 'ea sports f1', 'f1 25', 'f1 26', 'wrc', 'rallye', 'rally', 'motogp'],
 'g_sandbox': ['sandbox', 'minecraft', 'roblox', 'crafting', 'terraria', 'lego', 'kreativmodus'],
 'g_puzzle': ['puzzle', 'knobel', 'rätsel', 'roguelike', 'roguelite', 'indie', 'cozy', 'layton'],
 'g_esport': ['e-sport', 'esport', 'esports', 'e-sports', 'iem kat', 'iem k', 'esl pro', 'blast premier', 'blast rivals', 'pgl major', 'cs2-major', 'cs2 major', 'lol-wm', 'worlds 2', 'the international', 'valorant champions', 'vct'],   # kein „Turnier“ allein (Fire Emblem!)
 'g_retro': ['retro', 'remaster', 'remastered', 'remake', 'klassiker', 'kultspiel', 'jubiläum', 'anniversary', 'snes', 'nes', 'sega', 'atari', 'game boy', 'n64', 'neuauflage'],
 'g_pc': ['pc', 'steam', 'windows', 'epic games store', 'gog', 'steam deck'],
 'g_ps': ['ps5', 'ps4', 'playstation', 'ps vr', 'state of play', 'sony interactive'],
 'g_xbox': ['xbox', 'game pass'],
 'g_nintendo': ['nintendo', 'switch', 'switch 2', 'mario', 'zelda', 'pokémon', 'pokemon', 'metroid', 'kirby', 'pikmin'],
 'g_mobile': ['ios', 'android', 'mobile', 'iphone', 'smartphone', 'mobilspiel', 'handyspiel', 'app store'],
}
GAME_STRICT = {'rts', 'rpg', 'fps', 'gta', 'pc', 'ios', 'nes', 'iem', 'esl', 'pgl', 'vct', '4x', 'gog', 'lego', 'golf', 'skate', 'doom', 'halo', 'sonic', 'mario', 'zelda', 'indie', 'cozy', 'action', 'retro', 'sega', 'atari', 'rally', 'wrc', 'sims', 'switch', 'mobile', 'steam', 'blast', 'krimi', 'skyrim', 'persona', 'diablo', 'fallout', 'marathon', 'destiny', 'mystery', 'puzzle', 'horror', 'zombie', 'tactics', 'strategy', 'racing', 'sandbox', 'esport', 'esports', 'remake', 'remaster', 'remastered', 'klassiker', 'simulator', 'simulation', 'adventure', 'abenteuer', 'shooter', 'metroid', 'kirby', 'pikmin', 'tekken', 'fifa', 'ea fc', 'fc 2', 'windows', 'android', 'iphone', 'n64', 'anno 1', 'anno 2', 'lego', 'turnier', 'tournament', 'taktik', 'echtzeit'}
_GKRE = {k: [re.compile(r'(?<![a-zäöüß0-9])' + re.escape(w) + (r'(?![a-zäöüß0-9])' if w in GAME_STRICT else '')) for w in v] for k, v in GAME_KW.items()}
def games_cats(it):
    """Kategorien einer Games-Meldung per Schlagwort setzen: "sub" (Hauptkategorie, falls nicht gesetzt) und "subs" (alle Treffer inkl. Plattformen)."""
    rv = it.get('rv') or {}
    T = it.get('de') or {}
    txt = ' '.join([str(T.get('t', '')), str(T.get('d', '')), ' '.join(str(p) for p in (T.get('body') or [])[:1])]).lower()
    pf = str(rv.get('pf') or '').lower()
    hits = {}
    for k, rxs in _GKRE.items():
        for rx in rxs:
            m = rx.search(txt)
            if m and (k not in hits or m.start() < hits[k]): hits[k] = m.start()
            if GROW[k] == 2 and k != 'g_esport' and k != 'g_retro' and rx.search(pf): hits[k] = min(hits.get(k, 10 ** 6), 10 ** 5)
    found = sorted(hits, key=lambda k: (hits[k], GGEN.index(k)))
    if not it.get('sub') or it.get('sub') not in GROW:
        main = next((k for k in found if GROW[k] < 2), None) or next((k for k in found), None)
        if main: it['sub'] = main
    extra = [k for k in found if k != it.get('sub')]
    it['subs'] = list(dict.fromkeys([x for x in (it.get('subs') or []) if x in GROW] + extra))
def g_genres(it):
    """Alle Kategorien einer Games-Meldung: Hauptkategorie ("sub") + weitere ("subs")."""
    g = [it['sub']] if it.get('sub') in GROW else []
    return g + [x for x in (it.get('subs') or []) if x in GROW and x not in g] + (['g_special'] if it.get('special') else []) + (['g_exk'] if it.get('au') else [])
# ---- TWN FILM (Nedy 28.10.2026): 21 Kategorien in 3 Reihen zu je 7 wie TWN MUSIC/GAMES. Feld "sub" = Hauptkategorie, "subs" = weitere.
FROWS = [
 ({'de': 'Kino & Entertainment', 'bg': 'Кино и забавление', 'en': 'Cinema & entertainment'}, ['f_action', 'f_thriller', 'f_horror', 'f_scifi', 'f_fantasy', 'f_comedy', 'f_drama']),
 ({'de': 'Filmkunst & Kultur', 'bg': 'Филмово изкуство и култура', 'en': 'Film art & culture'}, ['f_doku', 'f_short', 'f_anim', 'f_arthouse', 'f_history', 'f_bio', 'f_musical']),
 ({'de': 'Filmwelt & Branche', 'bg': 'Филмовият свят и бранша', 'en': 'Film world & industry'}, ['f_europe', 'f_world', 'f_de', 'f_balkan', 'f_series', 'f_fest', 'f_industry']),
]
FGEN = [k for _r in FROWS for k in _r[1]]
FROW = {k: i for i, _r in enumerate(FROWS) for k in _r[1]}
_FG = {  # key: (DE, BG, EN, slug DE, slug BG, slug EN, Beschreibung DE, BG, EN)
 'f_action': ('Action', 'Екшън', 'Action', 'action', 'ekshan', 'action', 'Actionfilme: Blockbuster, Superhelden, Agenten und Martial Arts – Trailer, Kinostarts und News.', 'Екшън филми: блокбъстъри, супергерои, агенти и бойни изкуства – трейлъри, премиери и новини.', 'Action films: blockbusters, superheroes, spies and martial arts – trailers, releases and news.'),
 'f_thriller': ('Thriller & Krimi', 'Трилъри и криминални', 'Thriller & crime', 'thriller-krimi', 'trilari-i-kriminalni', 'thriller-crime', 'Thriller & Krimi: Spannung, Ermittler und Verschwörungen – Trailer, Kinostarts, Serien und News.', 'Трилъри и криминални: напрежение, разследвания и конспирации – трейлъри, премиери, сериали и новини.', 'Thriller & crime: suspense, detectives and conspiracies – trailers, releases, series and news.'),
 'f_horror': ('Horror & Mystery', 'Хорър и мистерия', 'Horror & mystery', 'horror-mystery', 'horar-i-misteriya', 'horror-mystery', 'Horror & Mystery: Grusel, Übernatürliches und Rätsel – Trailer, Kinostarts und News.', 'Хорър и мистерия: ужаси, свръхестествено и загадки – трейлъри, премиери и новини.', 'Horror & mystery: scares, the supernatural and puzzles – trailers, releases and news.'),
 'f_scifi': ('Science-Fiction', 'Научна фантастика', 'Science fiction', 'science-fiction', 'nauchna-fantastika', 'science-fiction', 'Science-Fiction: Zukunftsvisionen, Weltraum und KI auf der Leinwand – Trailer, Kinostarts und News.', 'Научна фантастика: бъдеще, космос и изкуствен интелект на екрана – трейлъри, премиери и новини.', 'Science fiction: visions of the future, space and AI on screen – trailers, releases and news.'),
 'f_fantasy': ('Fantasy', 'Фентъзи', 'Fantasy', 'fantasy', 'fentazi', 'fantasy', 'Fantasy: Magie, Mythen und Märchenwelten – Trailer, Kinostarts, Serien und News.', 'Фентъзи: магия, митове и приказни светове – трейлъри, премиери, сериали и новини.', 'Fantasy: magic, myths and fairy-tale worlds – trailers, releases, series and news.'),
 'f_comedy': ('Komödie', 'Комедия', 'Comedy', 'komoedie', 'komediya', 'comedy', 'Komödien: Lachen im Kino und im Stream – Trailer, Kinostarts und News.', 'Комедии: смях в киното и онлайн – трейлъри, премиери и новини.', 'Comedy: laughs in cinemas and on streaming – trailers, releases and news.'),
 'f_drama': ('Drama & Romanze', 'Драма и романтика', 'Drama & romance', 'drama-romanze', 'drama-i-romantika', 'drama-romance', 'Drama & Romanze: große Gefühle, Schicksale und Liebesgeschichten – Trailer, Kinostarts und News.', 'Драма и романтика: големи чувства, съдби и любовни истории – трейлъри, премиери и новини.', 'Drama & romance: big emotions, destinies and love stories – trailers, releases and news.'),
 'f_doku': ('Dokumentarfilm', 'Документално кино', 'Documentary', 'dokumentarfilm', 'dokumentalno-kino', 'documentary', 'Dokumentarfilme: Kino der Wirklichkeit – Festivals, Kinostarts, Doku-Serien und Porträts.', 'Документално кино: киното на действителността – фестивали, премиери, документални сериали и портрети.', 'Documentaries: cinema of reality – festivals, releases, docuseries and profiles.'),
 'f_short': ('Kurzfilm', 'Късометражно кино', 'Short film', 'kurzfilm', 'kasometrazhno-kino', 'short-film', 'Kurzfilm: Talente, Festivals und Preise der kurzen Form.', 'Късометражно кино: таланти, фестивали и награди.', 'Short film: talent, festivals and awards in the short form.'),
 'f_anim': ('Animation & Anime', 'Анимация и аниме', 'Animation & anime', 'animation-anime', 'animatsiya-i-anime', 'animation-anime', 'Animation & Anime: Pixar, Disney, Ghibli und Anime – Trailer, Kinostarts und News.', 'Анимация и аниме: Pixar, Disney, Ghibli и аниме – трейлъри, премиери и новини.', 'Animation & anime: Pixar, Disney, Ghibli and anime – trailers, releases and news.'),
 'f_arthouse': ('Arthouse & Indie', 'Артхаус и инди', 'Arthouse & indie', 'arthouse-indie', 'arthaus-i-indi', 'arthouse-indie', 'Arthouse & Indie: Autorenfilm, Independent und Festivalentdeckungen.', 'Артхаус и инди: авторско кино, независими продукции и фестивални открития.', 'Arthouse & indie: auteur cinema, independent film and festival discoveries.'),
 'f_history': ('Historienfilm', 'Исторически филми', 'Historical film', 'historienfilm', 'istoricheski-filmi', 'historical-film', 'Historienfilme: Epochen, Kriege und Geschichte auf der Leinwand und im Stream.', 'Исторически филми: епохи, войни и история на екрана.', 'Historical film: eras, wars and history on screen.'),
 'f_bio': ('Biografie', 'Биография', 'Biopic', 'biografie', 'biografiya', 'biopic', 'Biografien: Filme und Serien über reale Menschen – von Musikern bis Politikern.', 'Биографии: филми и сериали за реални личности – от музиканти до политици.', 'Biopics: films and series about real people – from musicians to politicians.'),
 'f_musical': ('Musikfilm & Musical', 'Музикален филм и мюзикъл', 'Music film & musical', 'musikfilm-musical', 'muzikalen-film-i-myuzikal', 'music-film-musical', 'Musikfilme & Musicals: Konzertfilme, Musikerporträts und Musicals.', 'Музикални филми и мюзикъли: концертни филми, портрети на музиканти и мюзикъли.', 'Music films & musicals: concert films, musician profiles and musicals.'),
 'f_europe': ('Europäischer Film', 'Европейско кино', 'European film', 'europaeischer-film', 'evropeysko-kino', 'european-film', 'Europäischer Film: Kino aus Frankreich, Italien, Skandinavien, Spanien und Osteuropa.', 'Европейско кино: филми от Франция, Италия, Скандинавия, Испания и Източна Европа.', 'European film: cinema from France, Italy, Scandinavia, Spain and Eastern Europe.'),
 'f_world': ('Weltkino', 'Световно кино', 'World cinema', 'weltkino', 'svetovno-kino', 'world-cinema', 'Weltkino: Filme aus Asien, Lateinamerika, Afrika und dem Nahen Osten.', 'Световно кино: филми от Азия, Латинска Америка, Африка и Близкия изток.', 'World cinema: films from Asia, Latin America, Africa and the Middle East.'),
 'f_de': ('Deutscher Film', 'Германско кино', 'German film', 'deutscher-film', 'germansko-kino', 'german-film', 'Deutscher Film: Kinostarts, Serien, Stars, Förderung und der Deutsche Filmpreis.', 'Германско кино: премиери, сериали, звезди и Германската филмова награда.', 'German film: releases, series, stars, funding and the German Film Award.'),
 'f_balkan': ('Balkan-Kino', 'Балканско кино', 'Balkan cinema', 'balkan-kino', 'balkansko-kino', 'balkan-cinema', 'Balkan-Kino: Filme und Festivals aus Bulgarien, Rumänien, Serbien, Griechenland und der Region.', 'Балканско кино: филми и фестивали от България, Румъния, Сърбия, Гърция и региона.', 'Balkan cinema: films and festivals from Bulgaria, Romania, Serbia, Greece and the region.'),
 'f_series': ('Serien & TV', 'Сериали и ТВ', 'Series & TV', 'serien-tv', 'seriali-i-tv', 'series-tv', 'Serien & TV: neue Staffeln, Streaming-Premieren bei Netflix, Prime Video, Disney+, Apple TV und in den Mediatheken.', 'Сериали и ТВ: нови сезони и стрийминг премиери в Netflix, Prime Video, Disney+ и Apple TV.', 'Series & TV: new seasons and streaming premieres on Netflix, Prime Video, Disney+, Apple TV and public broadcasters.'),
 'f_fest': ('Filmfestivals', 'Филмови фестивали', 'Film festivals', 'filmfestivals', 'filmovi-festivali', 'film-festivals', 'Filmfestivals & Preise: Berlinale, Cannes, Venedig, Sundance, Oscars – und das PLANET EARTH FILMFESTIVAL in Bayreuth.', 'Филмови фестивали и награди: Берлинале, Кан, Венеция, Сънданс, „Оскар“ – и PLANET EARTH FILMFESTIVAL в Байройт.', 'Film festivals & awards: Berlinale, Cannes, Venice, Sundance, the Oscars – and the PLANET EARTH FILMFESTIVAL in Bayreuth.'),
 'f_industry': ('Filmindustrie', 'Филмова индустрия', 'Film industry', 'filmindustrie', 'filmova-industriya', 'film-industry', 'Filmindustrie: Box Office, Studios, Streaming-Dienste, Deals und Personalien.', 'Филмова индустрия: боксофис, студиа, стрийминг услуги, сделки и назначения.', 'Film industry: box office, studios, streaming services, deals and appointments.'),
}
for _k, _v in _FG.items():
    SUB['de'][_k] = (_v[0], _v[3]); SUB['bg'][_k] = (_v[1], _v[4]); SUB['en'][_k] = (_v[2], _v[5])
    SUB_DESC[_k] = {'de': _v[6], 'bg': _v[7], 'en': _v[8]}
LSUBS['film'] = FGEN
FILM_KW = {
 'f_horror': ['horror', 'grusel', 'mystery', 'geister', 'dämon', 'exorzis', 'slasher', 'stephen king', 'zombie', 'vampir', 'werwolf', 'spuk', 'conjuring', 'final destination'],
 'f_scifi': ['science-fiction', 'sci-fi', 'science fiction', 'scifi', 'weltraum', 'dune', 'star wars', 'star trek', 'alien', 'außerirdisch', 'ki-thriller', 'roboter', 'dystop', 'godzilla', 'panem', 'blade runner', 'avatar', 'zeitreise'],
 'f_fantasy': ['fantasy', 'magie', 'zauber', 'märchen', 'harry potter', 'herr der ringe', 'ringe der macht', 'hexe', 'drachen', 'jumanji', 'narnia', 'wicked'],
 'f_action': ['action', 'marvel', 'avengers', 'superheld', 'superhelden', 'mission: impossible', 'james bond', '007', 'fast & furious', 'john wick', 'batman', 'superman', 'spider-man', 'spiderman', 'dc studios', 'kampfkunst', 'ghost rider'],
 'f_thriller': ['thriller', 'krimi', 'mord', 'ermittler', 'ermittlerin', 'serienkiller', 'heist', 'agenten', 'spionage', 'tatort', 'verschwörung', 'entführung'],
 'f_comedy': ['komödie', 'comedy', 'sitcom', 'satire', 'parodie', 'rom-com', 'tragikomödie'],
 'f_drama': ['drama', 'romanze', 'liebesfilm', 'romantik', 'melodram', 'liebesgeschichte', 'familiendrama'],
 'f_doku': ['dokumentarfilm', 'dokumentation', 'doku', 'dokuserie', 'doku-serie', 'documentary'],
 'f_short': ['kurzfilm', 'kurzfilme', 'short film', 'kurzfilmtage'],
 'f_anim': ['animation', 'animationsfilm', 'animiert', 'anime', 'pixar', 'dreamworks', 'ghibli', 'trickfilm', 'zeichentrick', 'illumination', 'animationsstudio'],
 'f_arthouse': ['arthouse', 'independent', 'indie', 'a24', 'autorenfilm', 'mubi', 'neon'],
 'f_history': ['historienfilm', 'historisch', 'historische', 'weltkrieg', 'mittelalter', 'antike', 'ddr', 'nationalsozialis', 'napoleon', 'römer', 'kaiserin'],
 'f_bio': ['biografie', 'biopic', 'biografisch', 'lebensgeschichte', 'wahre geschichte', 'wahren begebenheit', 'wahren geschichte'],
 'f_musical': ['musical', 'musikfilm', 'konzertfilm', 'liedermacher', 'sängerin', 'sänger', 'musiker'],
 'f_europe': ['europäisch', 'europäische', 'frankreich', 'französisch', 'italien', 'italienisch', 'spanien', 'spanisch', 'britisch', 'großbritannien', 'polen', 'polnisch', 'skandinav', 'dänisch', 'schwedisch', 'norweg', 'österreich', 'cannes', 'venedig', 'karlovy', 'locarno', 'san sebastián', 'europäischer filmpreis', 'cécile de france', 'studiocanal', 'pathé', 'gaumont'],
 'f_world': ['japan', 'japanisch', 'korea', 'koreanisch', 'indien', 'indisch', 'bollywood', 'china', 'chinesisch', 'iran', 'iranisch', 'mexiko', 'brasilien', 'afrika', 'türkisch', 'türkei', 'busan', 'weltkino', 'marrakesch'],
 'f_de': ['deutscher film', 'deutsche produktion', 'deutsche koproduktion', 'deutschen film', 'deutscher filmpreis', 'berlinale', 'constantin film', 'leonine', 'hofer filmtage', 'max ophüls', 'filmfest münchen', 'fatih akin', 'til schweiger', 'schweighöfer', "elyas m'barek", 'bully herbig', 'caroline link', 'tom tykwer', 'christian petzold', 'babylon berlin', 'ard', 'zdf', 'deutsche serie', 'deutsche originals', 'deutsche netflix'],
 'f_balkan': ['bulgar', 'serbi', 'kroati', 'bosni', 'rumän', 'griechen', 'griechisch', 'mazedon', 'albani', 'sarajevo', 'sofia film', 'golden rose', 'varna', 'thessaloniki', 'balkan'],
 'f_series': ['serie', 'staffel', 'miniserie', 'showrunner', 'episode', 'streaming-serie', 'netflix-serie'],
 'f_fest': ['festival', 'filmfest', 'filmfestspiele', 'berlinale', 'cannes', 'venedig', 'tiff', 'sundance', 'karlovy', 'locarno', 'oscar', 'oscars', 'golden globe', 'golden globes', 'academy awards', 'emmy', 'emmys', 'bafta', 'filmpreis', 'gotham awards', 'planet earth filmfestival', 'planet earth film festival'],
 'f_industry': ['box office', 'einspielergebnis', 'kinokasse', 'kinobranche', 'übernahme', 'fusion', 'streik', 'verleih', 'chefin', 'ceo', 'managerin', 'deal', 'abonnenten', 'entlassungen', 'studiochef', 'filmförderung', 'leitet künftig', 'paramount', 'warner bros. discovery'],
}
FILM_STRICT = {'ard', 'zdf', 'band', 'doku', 'indie', 'neon', 'a24', 'tiff', 'ceo', 'deal', 'mord', 'drama', 'action', 'anime', 'alien', 'dune', 'epos', 'ddr', 'serie', 'emmy', 'oscar', 'oscars', 'bafta', 'mubi', 'heist', 'krimi', 'magie', 'hexe', 'fusion', 'streik', 'japan', 'china', 'iran', 'indien', 'busan', 'cannes', 'varna', 'römer', '007', 'folgen', 'sänger', 'musiker', 'polen', 'afrika', 'mexiko', 'spuk', 'zauber', 'satire', 'comedy', 'musical', 'mystery', 'horror', 'fantasy', 'zombie', 'vampir', 'avatar', 'drachen', 'marvel', 'batman', 'superman', 'pixar', 'sitcom', 'verleih', 'thriller', 'festival', 'italien', 'spanien', 'episode', 'staffel', 'animation', 'independent', 'paramount'}
_FKRE = {k: [re.compile(r'(?<![a-zäöüß0-9])' + re.escape(w) + (r'(?![a-zäöüß0-9])' if w in FILM_STRICT else '')) for w in v] for k, v in FILM_KW.items()}
def film_cats(it):
    """Kategorien einer Film-Meldung per Schlagwort setzen: "sub" (Hauptkategorie, falls nicht gesetzt) und "subs" (alle Treffer)."""
    T = it.get('de') or {}
    txt = ' '.join([str(T.get('t', '')), str(T.get('d', '')), ' '.join(str(p) for p in (T.get('body') or [])[:1]), str((it.get('fk') or {}).get('de', ''))]).lower()
    hits = {}
    for k, rxs in _FKRE.items():
        for rx in rxs:
            m = rx.search(txt)
            if m and (k not in hits or m.start() < hits[k]): hits[k] = m.start()
    if it.get('fest'): hits['f_fest'] = min(hits.get('f_fest', 0), 0)
    if (it.get('rv') or {}).get('pf') in ('Serie', 'Streaming-Serie'): hits.setdefault('f_series', 10 ** 5)
    found = sorted(hits, key=lambda k: (hits[k], FGEN.index(k)))
    if not it.get('sub') or it.get('sub') not in FROW:
        main = ('f_fest' if it.get('fest') else None) or next((k for k in found if FROW[k] < 2), None) or next((k for k in found), None)
        if main: it['sub'] = main
    it['subs'] = list(dict.fromkeys([x for x in (it.get('subs') or []) if x in FROW] + [k for k in found if k != it.get('sub')]))
    if 'planet earth' in txt and ('filmfestival' in txt or 'film festival' in txt): it['pe'] = True
def f_genres(it):
    g = [it['sub']] if it.get('sub') in FROW else []
    return g + [x for x in (it.get('subs') or []) if x in FROW and x not in g]
def sec_desc(s, l, fallback):
    d = SEO_DESC.get(s)
    return d[l] if d else fallback

SEC_COLOR = {'welt': 'var(--cobalt)', 'europa': '#5b3fc4', 'deutschland': 'var(--muted)', 'bulgarien': 'var(--teal)', 'usa': '#b23a48', 'ki': '#0f7c9c', 'wirtschaft': 'var(--sand)', 'business': '#0a7d5a', 'auto': '#b8860b', 'klima': '#2f8a4a', 'ai': '#06b6d4', 'history': '#a0672a', 'energie': '#d97706', 'kultur': 'var(--signal)', 'games': '#7b2cbf', 'film': '#d62839', 'musik': '#ff2fb4', 'mode': '#c2185b', 'sport': '#e85d04', 'leben': '#c26a00', 'wow': '#ff2d55'}
NEWS_DIR = {'bg': 'novini', 'de': 'nachrichten', 'en': 'news'}
WEEKDAYS = {'bg': ['понеделник', 'вторник', 'сряда', 'четвъртък', 'петък', 'събота', 'неделя'], 'de': ['Montag', 'Dienstag', 'Mittwoch', 'Donnerstag', 'Freitag', 'Samstag', 'Sonntag'], 'en': ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']}
MONTHS = {'bg': ['януари', 'февруари', 'март', 'април', 'май', 'юни', 'юли', 'август', 'септември', 'октомври', 'ноември', 'декември'], 'de': ['Januar', 'Februar', 'März', 'April', 'Mai', 'Juni', 'Juli', 'August', 'September', 'Oktober', 'November', 'Dezember'], 'en': ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']}

UI = {
 'bg': dict(home='Начало', tagline='Новини от целия свят', ed='Брой {n} · Година I', places='София · Берлин · Светът', clocks=[('Берлин', 'Europe/Berlin'), ('София', 'Europe/Sofia'), ('Лондон', 'Europe/London'), ('Ню Йорк', 'America/New_York'), ('Пекин', 'Asia/Shanghai')],
   brk='Извънредно', brkup='Update', vid='Видео', playv='▶ Пусни видеото', trl='Трейлъри на деня', nat='Най-красивата природа на света', mvd='Музикални видеа на деня', tours='Турнета и концерти', lead='Водеща новина', most='Последни новини', all='Всички новини →', src='Източници', by='Редакция TERRA', read='Четене {m} мин.', hour='ч.', items='новини', facts='Най-важното', more='Още от рубриката', trailer='Трейлър', play='▶ Пусни трейлъра', ytnote='При пускане видеото се зарежда от YouTube (Google).', empty='В тази рубрика скоро ще излизат материали на редакцията.',
   foot='Terra World News (TWN) – независим новинарски портал с новини от целия свят · Редакция София и Берлин', about='За нас', publisher='Издател: FILMPARTNER 24 EOOD', imprint='Импресум', privacy='Поверителност', principles='Редакционни принципи', rss='RSS', back='Към началото',
   desc_home='НОВИНИ. ФАКТИ. КОНТЕКСТ. – TWN – World News (Terra World News): новини от целия свят, от България, Германия и Европа. Всеки ден, проверени и с посочени източници.', title_home='TWN – Terra World News | НОВИНИ. ФАКТИ. КОНТЕКСТ.', live='НА ЖИВО', lang='Език'),
 'de': dict(home='Start', tagline='Nachrichten aus aller Welt', ed='Ausgabe {n} · Jahrgang I', places='Sofia · Berlin · Die Welt', clocks=[('Berlin', 'Europe/Berlin'), ('Sofia', 'Europe/Sofia'), ('London', 'Europe/London'), ('New York', 'America/New_York'), ('Peking', 'Asia/Shanghai')],
   brk='Breaking News', brkup='Update', vid='Video', playv='▶ Video abspielen', trl='Trailer des Tages', nat='Die schönste Natur der Welt', mvd='Musikvideos des Tages', tours='Tourneen & Konzerte', lead='Aufmacher', most='Neueste Meldungen', all='Alle Meldungen →', src='Quellen', by='TERRA-Redaktion', read='Lesezeit {m} Min.', hour='Uhr', items='Meldungen', facts='Das Wichtigste', more='Mehr aus dem Ressort', trailer='Trailer', play='▶ Trailer abspielen', ytnote='Beim Abspielen wird das Video von YouTube (Google) geladen.', empty='In diesem Ressort erscheinen in Kürze Meldungen der Redaktion.',
   foot='Terra World News (TWN) – unabhängiges Nachrichtenportal mit Nachrichten aus aller Welt · Redaktion Sofia & Berlin', about='Über uns', publisher='Herausgeber: FILMPARTNER 24 EOOD', imprint='Impressum', privacy='Datenschutz', principles='Redaktionsgrundsätze', rss='RSS', back='Zur Startseite',
   desc_home='NACHRICHTEN. FAKTEN. KONTEXT. – TWN – World News (Terra World News): Nachrichten aus aller Welt, aus Deutschland, Bulgarien und Europa. Täglich, geprüft und mit Quellenangaben.', title_home='TWN – Terra World News | NACHRICHTEN. FAKTEN. KONTEXT.', live='LIVE', lang='Sprache'),
 'en': dict(home='Home', tagline='News from around the world', ed='Issue {n}', places='', clocks=[('Berlin', 'Europe/Berlin'), ('Sofia', 'Europe/Sofia'), ('London', 'Europe/London'), ('New York', 'America/New_York'), ('Beijing', 'Asia/Shanghai')],
   brk='Breaking News', brkup='Update', vid='Video', playv='▶ Play video', trl='Trailers of the day', nat="The world's most beautiful nature", mvd='Music videos of the day', tours='Tours & concerts', lead='Top story', most='Latest news', all='All news →', src='Sources', by='TWN newsroom', read='{m} min read', hour='', items='stories', facts='Key points', more='More from this section', trailer='Trailer', play='▶ Play trailer', ytnote='Playing the video loads it from YouTube (Google).', empty='Stories from our newsroom will appear in this section soon.',
   foot='Terra World News (TWN) – an independent news portal with news from around the world · Newsrooms in Sofia & Berlin', about='About us', publisher='Publisher: FILMPARTNER 24 EOOD', imprint='Imprint', privacy='Privacy', principles='Editorial principles', rss='RSS', back='Back to home',
   desc_home='NEWS. FACTS. CONTEXT. – TWN – World News (Terra World News): news from around the world, from Europe, Germany, Bulgaria and the USA. Daily, fact-checked and with sources.', title_home='TWN – Terra World News | NEWS. FACTS. CONTEXT.', live='LIVE', lang='Language'),
}
LEGAL_SLUG = {'bg': {'about': 'za-nas', 'imprint': 'impresum', 'privacy': 'poveritelnost', 'principles': 'redaktsionni-printsipi'}, 'de': {'about': 'ueber-uns', 'imprint': 'impressum', 'privacy': 'datenschutz', 'principles': 'redaktionsgrundsaetze'}, 'en': {'about': 'about', 'imprint': 'imprint', 'privacy': 'privacy', 'principles': 'editorial-principles'}}

FILM_W = ('film', 'kino', 'trailer', 'oscar', 'serie', 'netflix', 'regie', 'regisseur', 'schauspiel', 'studio', 'disney', 'marvel', 'berlinale', 'cannes', 'venedig', 'golden globe', 'emmy', 'streaming', 'box office', 'kinostart')
def kultur_to(it):
    if it.get('trl'): return 'film'
    if it.get('mv') or it.get('tour'): return 'musik'
    t = ' '.join([it.get('de', {}).get('t', ''), it.get('de', {}).get('d', '')]).lower()
    return 'film' if any(w in t for w in FILM_W) else 'musik'

_BER_RE = re.compile(r'^(de-|deutschland-|breaking-)?berlin-|^de-(neukoelln|kreuzberg|friedrichshain|lichtenberg|marzahn|spandau|mitte|moabit|wedding|pankow|reinickendorf|tempelhof|treptow|koepenick|charlottenburg|steglitz|zehlendorf|weissensee|schoeneberg)-')
_BER_T = re.compile(r'^(Berlin|Berliner|Neukölln|Kreuzberg|Friedrichshain|Lichtenberg|Marzahn|Spandau|Moabit|Wedding|Pankow|Reinickendorf|Tempelhof|Treptow|Köpenick|Charlottenburg|Steglitz|Zehlendorf|Weißensee|Schöneberg|Hellersdorf|Biesdorf)\b')
MUSIC_KW = {   # Musik-Genres (21, seit 26.10.2026; Jazz & Blues zusammen, Soul & Funk neu): Schlagwörter – frühester Treffer in Genre-Angabe (rv.pf) bzw. Titel/Teaser entscheidet
 'popfolk': ['pop-folk', 'popfolk', 'chalga', 'чалга', 'turbo-folk', 'turbofolk', 'manele', 'laiko', 'laïko', 'попфолк', 'azis', 'preslava', 'преслава', 'andrea (bulgarische', 'galena', 'payner', 'пайнер'],
 'schlager': ['schlager', 'helene fischer', 'andrea berg', 'gabalier', 'silbereisen', 'roland kaiser', 'beatrice egli', 'vanessa mai', 'kerstin ott', 'semino rossi', 'howard carpendale', 'ben zucker', 'giovanni zarrella', 'wolfgang petry', 'nicole', 'matthias reim'],
 'deutschpop': ['deutschrock', 'deutsch-rock', 'grönemeyer', 'westernhagen', 'udo lindenberg', 'kraftklub', 'provinz', 'pohlmann', 'alexander eder', 'no angels', 'söhne mannheims', 'blackout problems', 'jennifer rostock', 'deutschpop', 'deutsch-pop', 'deutschsprachiger pop', 'philipp poisel', 'mark forster', 'max giesinger', 'tim bendzko', 'lea', 'leslie clio', 'johannes oerding', 'nina chuba', 'wincent weiss', 'clueso', 'silbermond', 'revolverheld', 'sarah connor', 'lina', 'soffie', 'tokio hotel', 'bosse', 'peter maffay', 'wanda', 'betterov', 'annenmaykantereit'],
 'filmmusik': ['filmmusik', 'soundtrack', 'film score', 'score', 'filmkomponist', 'hans zimmer', 'john williams', 'hildur', 'ludwig göransson', 'howard shore', 'stranger things'],
 'klassik': ['bocelli', 'igor levit', 'andré rieu', 'andre rieu', 'max richter', 'geigerin', 'klassik', 'classical', 'neoklassik', 'neo-classical', 'orchester', 'orchestra', 'oper', 'opera', 'symphon', 'philharmon', 'pianist', 'dirigent', 'deutsche grammophon', 'geiger', 'cellist'],
 'jazz': ['jazz', 'big band', 'bebop', 'swing', 'blues', 'bluesrock', 'blues-rock', 'beth hart', 'joe bonamassa'],   # Jazz & Blues zusammengelegt (Nedy 26.10.2026)
 'reggae': ['afrobeats', 'afrobeat', 'afro-pop', 'afropop', 'amapiano', 'burna boy', 'wizkid', 'davido', 'tems', 'rema', 'ayra starr', 'tyla', 'asake', 'reggae', 'dancehall', 'dub', 'ska', 'bob marley'],   # Afrobeats & Reggae (Nedy 26.10.2026)
 'latin': ['latin', 'reggaeton', 'salsa', 'bachata', 'cumbia', 'bad bunny', 'karol g', 'daddy yankee', 'shakira', 'j balvin', 'rosalía', 'rosalia'],
 'country': ['country', 'americana', 'bluegrass', 'nashville', 'honky tonk', 'zach bryan', 'morgan wallen', 'luke combs', 'dolly parton', 'kacey musgraves', 'miranda lambert', 'truck stop'],
 'world': ['weltmusik', 'world music', 'balkan', 'flamenco', 'fado', 'orchestra baobab'],   # K-Pop → Pop & K-Pop, Afrobeats → Afrobeats & Reggae (26.10.2026)
 'folk': ['paul simon', 'liedermacher', 'reinhard mey', 'jack johnson', 'neofolk', 'folk', 'singer-songwriter', 'volksmusik', 'roots', 'bob dylan'],
 'metal': ['eisbrecher', 'trivium', 'boundaries', 'igorrr', 'neue deutsche härte', 'symphonic metal', 'metalcore', 'metal', 'thrash', 'death', 'black metal', 'doom', 'djent', 'wacken', 'iron maiden', 'ministry', 'sabbath', 'iommi', 'metallica', 'slayer', 'megadeth', 'rammstein', 'nightwish', 'sabaton', 'tarja', 'apocalyptica', 'mastodon', 'gojira', 'hatebreed', 'motörhead', 'judas priest', 'enslaved'],
 'punk': ['punk', 'hardcore', 'pop-punk', 'blink-182', 'green day', 'toten hosen', 'ärzte', 'feine sahne', 'social distortion', 'offspring'],
 'indie': ['blossoms', 'placebo', 'interpol', 'chvrches', 'two door cinema club', 'ben folds', 'my morning jacket', 'lake street dive', 'phoebe bridgers', 'johnny marr', 'indie', 'alternative', 'shoegaze', 'post-punk', 'britpop', 'grunge', 'emo', 'fontaines d.c.', 'arctic monkeys', 'smashing pumpkins', 'chemical romance', 'radiohead', 'editors', 'wolf alice', 'the cure'],
 'rock': ['staind', 'beatles', 'muse', 'royal blood', 'greta van fleet', 'def leppard', 'palaye royale', 'foreigner', 'danko jones', 'rush', 'skillet', 'a perfect circle', 'king’s x', "king's x", 'jayler', 'deep purple', 'hurricane', 'southside', 'rock am ring', 'rock', 'hard rock', 'stoner', 'alice cooper', 'toto', 'ac/dc', 'scorpions', 'queens of the stone age', 'kings of leon', 'pretty reckless', 'bon jovi', 'nickelback', 'slash', 'foo fighters', 'u2', 'oasis', 'rolling stones', 'queen', 'guns n', 'pink floyd', 'sting', 'rod stewart', 'bryan adams'],
 'hiphop': ['2hollis', 'stereo mc', 'hip-hop', 'hip hop', 'rap', 'rapper', 'rapperin', 'deutschrap', 'trap', 'drill', 'grime', 'kendrick', 'drake', 'eminem', 'travis scott', 'a$ap', 'capital bra', 'ufo361', 'rin', 'ski aggu', 'kontra k', 'haftbefehl', 'ikkimel', 'clipse', 'doechii'],
 'soulfunk': ['soul & funk', 'funk', 'motown', 'neo-soul', 'northern soul', 'james brown', 'aretha franklin', 'stevie wonder', 'marvin gaye', 'funkadelic', 'george clinton', 'earth, wind & fire', 'kool & the gang', 'chaka khan', 'leon bridges', 'kiwanuka', 'erykah badu', 'vulfpeck', 'jamiroquai', 'cory wong', 'nile rodgers'],   # Soul & Funk (Nedy 26.10.2026)
 'rnbsoul': ['craig david', 'r&b', 'rnb', 'soul', 'gospel', 'john legend', 'sza', 'the weeknd', 'anderson .paak'],
 'dance': ['purple disco machine', 'street parade', 'glücksgefühle', 'dance', 'edm', 'house', 'trance', 'drum and bass', 'drum & bass', 'hardtekk', 'hardstyle', 'rave', 'david guetta', 'calvin harris', 'tiësto', 'pendulum', 'fred again'],
 'electronic': ['electronic', 'elektronisch', 'electro', 'techno', 'ambient', 'synth', 'kraftwerk', 'daft punk', 'jean-michel jarre', 'yello', 'dj'],
 'pop': ['k-pop', 'kpop', 'ateez', 'bts', 'blackpink', 'stray kids', 'newjeans', 'aespa', 'le sserafim', 'enhypen', 'txt', 'jungkook', 'jimin', 'rosé', 'britney', 'remi wolf', 'sienna spiro', 'carly rae jepsen', 'michael jackson', 'mico', 'donauinselfest', 'rayes', 'pop', 'charts', 'eurovision', 'esc', 'taylor swift', 'tate mcrae', 'zara larsson', 'olivia rodrigo', 'sabrina carpenter', 'dua lipa', 'harry styles', 'ed sheeran', 'adele', 'raye', 'james blunt', 'winehouse', 'billie eilish', 'lady gaga', 'miley cyrus', 'mariah carey', 'sombr', 'sam fender', 'mercury prize'],
}
MUSIC_STRICT = {'tems', 'rema', 'tyla', 'txt', 'asake', 'rosé', 'rap', 'pop', 'dj', 'esc', 'oper', 'rave', 'house', 'dance', 'score', 'toto', 'soul', 'edm', 'folk', 'roots', 'electro', 'charts', 'trap', 'drill', 'emo', 'dub', 'ska', 'funk', 'swing', 'death', 'rin', 'lea', 'lina', 'emo', 'bts', 'u2', 'queen', 'slash', 'sting', 'nicole', 'bosse', 'wanda', 'soffie', 'oasis', 'synth', 'rock', 'metal', 'punk', 'jazz', 'blues', 'latin', 'world music', 'opera', 'oper', 'trance', 'techno', 'klassik', 'muse', 'rush', 'mico', 'hurricane', 'southside', 'foreigner'}
def music_sub(it, allowed=None):
    """Hauptgenre per Schlagwort setzen (nur, wenn "sub" fehlt oder ein alter Kanal ist). allowed = erlaubte Genres (alter Kanal)."""
    rv = it.get('rv') or {}
    for txt in (str(rv.get('pf') or ''), ' '.join(str((it.get('de') or {}).get(k, '')) for k in ('t', 'd')), ' '.join(str(p) for p in ((it.get('de') or {}).get('body') or [])[:1])):
        t = txt.lower(); best = None
        for k, kws in MUSIC_KW.items():
            if allowed and k not in allowed: continue
            for w in kws:
                m = re.search(r'(?<![a-zäöüß])' + re.escape(w) + (r'(?![a-zäöüß])' if w in MUSIC_STRICT else ''), t)
                if m and (best is None or (m.start(), -len(w)) < best[0]): best = ((m.start(), -len(w)), k)
        if best: it['sub'] = best[1]; return
    if allowed: it['sub'] = allowed[0]
def berlin_sub(it):
    """Berlin-Themen (Hauptstadt-Lokales, Landespolitik, Polizei) → Unterrubrik Berlin. Bundespolitik „in Berlin“ bleibt Deutschland."""
    sub = it.get('sub')
    if isinstance(sub, str) and sub.lower() == 'berlin': it['sub'] = 'berlin'; return
    if sub: return
    kl = ((it.get('kl') or {}).get('de') or '')
    t = ((it.get('de') or {}).get('t') or '')
    if kl == 'Berlin' or _BER_RE.match(it.get('id', '')) or _BER_T.match(t): it['sub'] = 'berlin'

def load():
    load_musik(); load_games(); load_film()
    eds, brk = [], []
    for f in sorted(glob.glob(os.path.join(HERE, 'content', '*.json'))):
        d = json.load(open(f, encoding='utf-8'))
        for it in d['items']:
            it['date'] = d['date']
            if it.get('s') == 'usa': it['s'] = 'welt'
            if it.get('s') == 'klima' and it.get('nat'): it['s'] = 'leben'; it['_kl'] = True  # Naturorte laufen unter Leben & Alltag, Klima hat wieder eigene Rubrik  # Klima/Natur läuft unter Leben & Alltag (seit 03.10.2026)  # USA-Meldungen laufen unter Welt
            if it.get('s') == 'kultur': it['s'] = kultur_to(it)
            if it.get('s') == 'musik':   # Blues seit 26.10.2026 mit Jazz zusammengelegt (Nedy) → "jazz" (Jazz & Blues)
                if it.get('sub') == 'blues': it['sub'] = 'jazz'
                if it.get('subs'): it['subs'] = list(dict.fromkeys('jazz' if x == 'blues' else x for x in it['subs']))
            if it.get('s') == 'musik' and it.get('sub') in MOLD: music_sub(it, MOLD[it['sub']])   # alte Kanäle (bis 25.10.2026) → eines der 21 Genres
            if it.get('s') == 'musik' and not it.get('sub') and it.get('rub') != 'rueckblick': music_sub(it)   # Genre automatisch, falls nicht gesetzt (seit 24.10.2026, 21 Genres seit 26.10.2026)
            if it.get('s') == 'film': film_cats(it)   # TWN FILM: 21 Kategorien automatisch (Nedy 28.10.2026)
            if it.get('s') == 'games': games_cats(it)   # TWN GAMES: 21 Kategorien automatisch (Nedy 28.10.2026)
            if it.get('s') == 'deutschland': berlin_sub(it)   # Berlin-Meldungen automatisch in die Unterrubrik Berlin (seit 08.10.2026)  # Entertainment aufgeteilt in Film und Musik
            if it.get('img') and not it['img']['f'].startswith('/'): it['img']['f'] = '/' + it['img']['f']  # Pfad immer absolut
            if it.get('img') and not os.path.exists(os.path.join(HERE, 'static', it['img']['f'].lstrip('/'))):
                it.pop('img')  # Foto noch nicht geladen (kommt mit dem nächsten Action-Lauf) -> Platzhalter statt grauer Fläche
            for _l in ('bg', 'de', 'en'):
                _b = it.get(_l, {}).get('body') if isinstance(it.get(_l), dict) else None
                if isinstance(_b, str):  # Text als ein Block geliefert -> in Absätze teilen
                    it[_l]['body'] = [p.strip() for p in _b.replace('\r', '').split('\n') if p.strip()]
            lang_extra.merge(it, d['date'])   # Türkisch/Spanisch aus translations/ (seit 27.10.2026)
        if os.path.basename(f)[10:11] == '-':   # YYYY-MM-DD-<zusatz>.json: Breaking News, Leben & Alltag …
            for it in d['items']:
                it.pop('lead', None)
                if f.endswith('-breaking.json'): it['brk'] = True
            brk.append(d)
        else:
            eds.append(d)
    # Business-Seite (content/business/YYYY-MM-DD.json): jeder Bericht wird zusätzlich eine Meldung (Rubrik business, zusätzlich zu den 77)
    for f in sorted(glob.glob(os.path.join(HERE, 'content', 'business', '*.json'))):
        d = json.load(open(f, encoding='utf-8'))
        its = []
        for b in d.get('blocks', []):
            _tx = {'id': b['id'], 'de': b.get('de'), 'en': b.get('en')}   # ES/TR-Übersetzung des Berichts (translations/), sonst später EN-Fassung
            try: lang_extra.merge(_tx, d['date'])
            except Exception: pass
            for _l in ('es', 'tr'):
                if isinstance(_tx.get(_l), dict) and _tx[_l].get('t'): b[_l] = _tx[_l]
            it = {'id': b['id'], 'date': d['date'], 's': 'business', 'time': b.get('time') or d.get('time', '07:00'), 'src': b.get('src', []), 'biz': b}
            if b.get('img') and os.path.exists(os.path.join(HERE, 'static', b['img']['f'].lstrip('/'))): it['img'] = b['img']
            for _l in ('bg', 'de', 'en', 'es', 'tr'):
                if _l in b: it[_l] = {k: b[_l][k] for k in ('t', 'd', 'body') if k in b[_l]}
            its.append(it)
        BIZ[d['date']] = d
        brk.append({'date': d['date'], 'items': its})
    # Breaking-News-Updates (content/YYYY-MM-DD-breaking.json) gehören zur Ausgabe desselben Tages
    for b in brk:
        ed = next((x for x in eds if x['date'] == b['date']), None)
        if ed is None and not any(it.get('brk') for it in b['items']):   # Zusatz-Dateien (Genres, Pop-Folk …) vor der Tagesausgabe: an die letzte Ausgabe hängen, damit Startseite + Breaking-Block bleiben (26.10.2026)
            ed = next((x for x in reversed(eds) if x['date'] < b['date']), None)
        if ed is None:
            ed = {'date': b['date'], 'issue': (eds[-1].get('issue', 0) + 1) if eds else 1, 'items': []}
            eds.append(ed); eds.sort(key=lambda x: x['date'])
        ids = {it['id'] for it in ed['items']}
        ed['items'] += [it for it in b['items'] if it['id'] not in ids]
    # Nur das jeweils neueste Breaking-News-Update ist "live" (roter Block, Badge, Laufband vorn);
    # frühere Updates rutschen als normale Meldungen in "Neueste Meldungen", Ressorts und Laufband.
    allb = [it for d in eds for it in d['items'] if it.get('brk')]
    if allb:
        top = max((it['date'], it['time']) for it in allb)
        if top[0] == eds[-1]['date']:
            for it in allb:
                if (it['date'], it['time']) == top: it['live'] = True
    return eds

def active_langs(eds):
    have = set()
    for d in eds:
        for it in d['items']:
            have |= {l for l, _ in LANGS if l in it}
    return [l for l, _ in LANGS if l in have and l in UI]

def nice_date(date, l):
    dt = datetime.date.fromisoformat(date)
    if l == 'bg': return f'{WEEKDAYS[l][dt.weekday()].capitalize()}, {dt.day} {MONTHS[l][dt.month - 1]} {dt.year}'
    if l == 'en': return f'{WEEKDAYS[l][dt.weekday()]}, {dt.day} {MONTHS[l][dt.month - 1]} {dt.year}'
    if l == 'tr': return f'{dt.day} {MONTHS[l][dt.month - 1]} {dt.year}, {WEEKDAYS[l][dt.weekday()]}'
    if l == 'es': return f'{WEEKDAYS[l][dt.weekday()]}, {dt.day} de {MONTHS[l][dt.month - 1]} de {dt.year}'
    if l == 'it': return f'{WEEKDAYS[l][dt.weekday()]} {dt.day} {MONTHS[l][dt.month - 1]} {dt.year}'
    return f'{WEEKDAYS[l][dt.weekday()]}, {dt.day}. {MONTHS[l][dt.month - 1]} {dt.year}'

def short_date(date, l):
    dt = datetime.date.fromisoformat(date)
    if l == 'es': return f'{dt.day} de {MONTHS[l][dt.month - 1]} de {dt.year}'
    return f'{dt.day} {MONTHS[l][dt.month - 1]} {dt.year}' if l in ('bg', 'en', 'tr', 'it') else f'{dt.day}. {MONTHS[l][dt.month - 1]} {dt.year}'

def also_secs(it):  # zusätzliche Rubriken eines Artikels: Feld "also" oder Label Deutschland–Bulgarien (Nedys Vorgabe 06.10.2026)
    a = list(it.get('also') or [])
    if ((it.get('kl') or {}).get('de') == 'Deutschland–Bulgarien') and 'bulgarien' not in a and it.get('s') != 'bulgarien': a.append('bulgarien')
    if it.get('ex') and 'History' in ((it.get('exk') or {}).get('de') or '') and it.get('s') != 'history' and 'history' not in a: a.append('history')   # FilmPartner24 – History auch unter HISTORY (27.10.2026)
    return a
def art_url(it, l):
    y, m, d = it['date'].split('-')
    return f"{pre(l)}{NEWS_DIR[l]}/{y}/{m}/{d}/{it['id']}"

def sec_url(s, l): return f"{pre(l)}{SEC[l][s][1]}/"
def sub_url(s, k, l): return f"{sec_url(s, l)}{SUB[l][k][1]}/"
def mpage_url(k, n, l): return sub_url('musik', k, l) + (f'{"stranitsa" if l == "bg" else "seite" if l == "de" else "page"}-{n}/' if n > 1 else '')   # Musik-Genre: Seite n
def spage_url(s, k, n, l): return (sub_url(s, k, l) if k else sec_url(s, l)) + (f'{"stranitsa" if l == "bg" else "seite" if l == "de" else "page"}-{n}/' if n > 1 else '')   # Rubrik/Unterrubrik: Seite n (Nedy 27.10.2026)
def hpage_url(n, l): return sec_url('history', l) + (f'{"stranitsa" if l == "bg" else "seite" if l == "de" else "page"}-{n}/' if n > 1 else '')   # HISTORY: Seite n
def sec_home(s, l, sub=None):  # Rubriken mit Unterrubriken (Sport) haben keine eigene Übersichtsseite → erste/zugehörige Unterrubrik
    return sub_url(s, sub, l) if (s in SUBS and sub in SUBS[s]) or (s in LSUBS and sub in LSUBS[s]) else sec_url(s, l)   # Sport: eigene Übersichtsseite (seit 04.10.2026)
def legal_url(k, l): return f"{pre(l)}{LEGAL_SLUG[l][k]}"
def iso(it): return f"{it['date']}T{it['time']}:00{TZ}"
# Dünne Artikel (Nedy 22.12.2026): Seit Ende Oktober schickt Google kaum noch Leser. Viele kurze Meldungen
# ohne eigenen Mehrwert schwächen nach Googles Richtlinien die ganze Website. Artikel mit weniger als
# THIN_WORDS Wörtern Fließtext und ohne Video bleiben für Leser sichtbar, werden aber nicht indexiert
# (noindex, follow) und stehen nicht in den Sitemaps. Auf 0 setzen, um die Regel abzuschalten.
THIN_WORDS = 200
# Maschinelle Übersetzungen (Nedy 22.12.2026): Seit dem Start von ES/TR am 27.10.2026 sind die Google-Klicks
# eingebrochen; Google meldet über 30.000 Seiten „Gefunden – zurzeit nicht indexiert“. Die Übersetzungen
# bleiben für Leser online, werden aber nicht indexiert, nicht per hreflang verknüpft und stehen nicht in
# den Sitemaps. Leeres Tupel = wieder indexieren.
NOINDEX_LANGS = tuple(lang_extra.EXTRA)
def is_thin(it, l):
    if not THIN_WORDS or it.get('yt') or it.get('biz'): return False
    try:
        return sum(len(str(p).split()) for p in (it[l].get('body') or []) if not str(p).startswith('[[')) < THIN_WORDS
    except Exception:
        return False

def read_min(it, l):
    words = sum(len(p.split()) for p in it[l].get('body', [])) + len(it[l]['d'].split())
    return max(1, round(words / 200))

def globe_svg(cls='globe'):
    return (f'<svg class="{cls}" viewBox="0 0 80 80" fill="none" aria-hidden="true"><circle cx="40" cy="40" r="36" stroke="currentColor" stroke-width="5"/>'
            '<ellipse cx="40" cy="40" rx="15" ry="36" stroke="currentColor" stroke-width="3"/><path d="M6 40h68M12 22h56M12 58h56" stroke="currentColor" stroke-width="3"/>'
            '<circle cx="57" cy="23" r="6" fill="#e0342a"/></svg>')

import hashlib as _hl
import datetime as _bd, zoneinfo as _bz
BUILD_DAY = _bd.datetime.now(_bz.ZoneInfo('Europe/Berlin')).date().isoformat()   # Datumsleiste immer mit dem aktuellen Tag, nie mit dem Artikeldatum (Nedy 06.11.2026); terra.js aktualisiert live
ASSET_V={n:_hl.md5(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'static','assets',n),'rb').read()).hexdigest()[:8] for n in ('fonts.css','terra.css')}
ASSET_V['search.js']=_hl.md5(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'search.js'),'rb').read()).hexdigest()[:8]
ASSET_V['terra.js']=_hl.md5(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'terra.js'),'rb').read()).hexdigest()[:8]

OG_HOME_T = 'TERRA WORLD NEWS | NEWS. FACTS. CONTEXT.'   # Social-Vorschau der Startseiten (WhatsApp, Facebook, X): immer Englisch (Nedys Vorgabe 04.10.2026)
OG_HOME_D = 'News from the World, Germany, Bulgaria and Europe – sport, innovation, games, film and music. Fact-checked every day, with sources and videos. In English, German and Bulgarian.'
FBT = {'bg': dict(k='⚽ НА ЖИВО', a='Футбол на живо', ht='Полувреме', ft='Край', p='Пауза'),
       'de': dict(k='⚽ LIVE', a='Fußball live', ht='Halbzeit', ft='Ende', p='Pause'),
       'en': dict(k='⚽ LIVE', a='Football live', ht='Half-time', ft='FT', p='Pause')}
def fb_ticker(l):  # zweites Laufband auf allen Sport-Seiten: heutige Fußballspiele live (gefüllt per terra.js aus /api/live, ohne Spiele ausgeblendet)
    t = FBT[l]
    return (f'<div class="ticker fbt" role="region" aria-label="{e(t["a"])}" data-l="{l}" data-ht="{e(t["ht"])}" data-ft="{e(t["ft"])}" hidden><span class="k"><i class="dot" aria-hidden="true"></i>{e(t["k"])}</span>'
            f'<div class="tk-track"><div class="tk-move"><div class="tk-set"></div><div class="tk-set" aria-hidden="true"></div></div></div>'
            f'<button class="tk-pause" type="button" aria-pressed="false" aria-label="{t["p"]}" title="{t["p"]}"><span aria-hidden="true"></span></button></div>')

def page(l, act, title, desc, canon, body, alternates=None, ld=None, og_type='website', issue=1, date=None, ticker=None, extra_head='', og_img=None, ticker2=''):
    u = UI[l]
    if not ticker2 and canon.startswith(sec_url('sport', l)): ticker2 = fb_ticker(l)
    alts = ''
    if alternates:
        for al, url in alternates.items():
            if al in NOINDEX_LANGS: continue
            alts += f'<link rel="alternate" hreflang="{al}" href="{SITE}{url}">'
        xd = alternates.get('en') or alternates.get('bg')
        if xd: alts += f'<link rel="alternate" hreflang="x-default" href="{SITE}{xd}">'
    langbar = ''
    _lb_order = {'de': 0, 'en': 1, 'bg': 2, 'es': 3, 'tr': 4, 'it': 5}  # Sprachleiste: DE / EN / BG / ES / TR (Nedy 27.10.2026)
    for code, name in sorted(LANGS, key=lambda x: _lb_order.get(x[0], 99)):
        if code in act:
            target = (alternates or {}).get(code, home(code))
            langbar += f'<a href="{target}" hreflang="{code}" lang="{code}" title="{e(name)}"{CUR_T if code == l else ""}>{code.upper()}</a>'

    _DI = {'berlin': '🐻', 'oberfranken': '🏰', 'debund': '🏛', 'xweltvid': '▶', 'xeuropavid': '▶', 'xdeutschlandvid': '▶', 'xbulgarienvid': '▶', 'xwirtschaftvid': '▶', 'xenergievid': '▶', 'xenergieexk': '✍', 'xautovid': '▶', 'xklimavid': '▶', 'xmodevid': '▶', 'xmodenews': '📰', 'xmodeexk': '✍', 'xkivid': '▶', 'xkinews': '📰', 'xlebenexk': '✍',  'bzipo': '🔔', 'bzstart': '🚀', 'bzmodelle': '💡', 'bzzukunft': '🛰', 'bzdeals': '🤝', 'bzvideo': '▶', 'bzberichte': '📊', 'bzinvest': '🗺', 'hiheute': '📅', 'hifp24': '🎬', 'hibg': '🏰', 'hikriege': '⚔', 'hikalt': '🧱', 'hiepochen': '🏛',  'aupremiere': '✨', 'auelektro': '🔌', 'ausport': '🏁', 'aubranche': '🏭', 'autech': '🤖', 'klextrem': '🌪', 'klforsch': '🛰', 'klpolitik': '🏛', 'kleis': '🧊', 'klnatur': '🌳', 'bzberichte': '📊', 'bzinvest': '🗺',  'wimaerkte': '📈', 'wikonj': '📊', 'wibanken': '🏦', 'wihandel': '🚢', 'wibg': '🇧🇬', 'enwind': '🌬', 'enstrom': '⚡', 'engas': '🔥', 'enspeicher': '🔋', 'kforschung': '🔬', 'ksecurity': '🛡',  'dewirtschaft': '🏭', 'delaender': '🗺', 'wusa': '🇺🇸', 'wnahost': '🕌', 'wukraine': '🛡', 'wasien': '🌏', 'wafrika': '🌍', 'eueu': '🇪🇺', 'euwahlen': '🗳', 'eusicher': '🛡', 'euwirt': '💶', 'eugesell': '👥', 'bgpolitik': '🏛', 'bgwirt': '💶', 'bgjustiz': '⚖', 'bgregion': '🗺', 'bgmeer': '🌊', 'bgtradition': '⛪',  'raumfahrt': '🚀', 'ai': '🤖', 'gesundheit': '🩺', 'fitness': '🏋', 'liebe': '❤', 'ostwest': '⚖', 'sexualitaet': '✦', 'guinness': '🏆', 'imtrend': '🔥', 'designer': '✂', 'dessous': '✧',
           'fussball': '⚽', 'championsleague': '★', 'europaleague': '☆', 'conferenceleague': '✩', 'laenderspiele': '🌍', 'formel1': '🏎', 'tennis': '🎾', 'handball': '🤾', 'basketball': '🏀', 'boxen': '🥊', 'mma': '🥋', 'extremsport': '🪂', 'mhistory': '📼'}
    _DS = {'musik': '♪', 'games': '🎮', 'film': '🎬'}
    _NX = LX({'bg': 'Покажи подменю', 'de': 'Untermenü öffnen', 'en': 'Open submenu', 'es': 'Abrir submenú', 'tr': 'Alt menüyü aç'})
    def _di(s, k): return f'<i class="di" aria-hidden="true">{_DI.get(k) or _DS.get(s, "•")}</i>'
    NAV_GEN = LX({'bg': 'Общо', 'de': 'Allgemein', 'en': 'General'})
    clocks = ''.join(f'<span>{e(n)} <b data-tz="{tz}">--:--</b></span>' for n, tz in u['clocks'])
    def _navi(s):
        _on = canon == sec_url(s, l) or (s in SUBS and canon.startswith(sec_url(s, l))) or any(canon.startswith(sec_url(x, l)) for x in NAV_DD_EXTRA.get(s, []))
        if s not in LSUBS and s not in SUBS:
            return f'<a href="{sec_home(s, l)}" style="--c:{SEC_COLOR.get(s, "#d4161c")}"{CUR_P if _on else ""}>{e(SEC[l][s][0])}</a>'
        # Rubriken mit Unterpunkten: Rubrikname und erster Unterpunkt „Allgemein“ führen beide zur Rubrikseite (Nedy 28.10.2026)
        a = f'<a class="nv-top" href="{sec_home(s, l)}" aria-haspopup="true"{CUR_P if _on or canon.startswith(sec_url(s, l)) else ""}>{e(SEC[l][s][0])}<b class="chev" aria-hidden="true"></b></a><button type="button" class="nv-exp" aria-expanded="false" aria-label="{e(_NX.get(l, _NX["en"]))}: {e(SEC[l][s][0])}"><b class="chev" aria-hidden="true"></b></button>'   # Rubrikname wieder anklickbar, zusätzlich „Allgemein“ (Nedy 28.10.2026)
        gen = f'<a class="dd-gen" href="{sec_home(s, l)}"{CUR_P if canon == sec_url(s, l) else ""}><i class="di" aria-hidden="true">◎</i>{e(NAV_GEN.get(l, NAV_GEN["en"]))}</a>'
        if s in LSUBS:
            dd = gen + ''.join(f'<a href="{sec_url(x, l)}"{CUR_P if canon == sec_url(x, l) else ""}>{_di(s, x)}{e(SEC[l][x][0])}</a>' for x in NAV_DD_EXTRA.get(s, [])) + ''.join(f'<a href="{sub_url(s, k, l)}"{CUR_P if canon == sub_url(s, k, l) else ""}>{_di(s, k)}{e(SUB[l][k][0])}</a>' for k in LSUBS[s])
            return f'<span class="nav-dd{" dd-wide" if len(LSUBS[s]) + 1 > 8 else ""}" style="--c:{SEC_COLOR.get(s, "#d4161c")}">{a}<span class="dd">{dd}</span></span>'
        dd = gen + ''.join(f'<a href="{sub_url(s, k, l)}"{CUR_P if canon == sub_url(s, k, l) else ""}>{_di(s, k)}{e(SUB[l][k][0])}</a>' for k in SUBS[s])
        return f'<span class="nav-dd{" dd-wide" if len(SUBS[s]) + 1 > 8 else ""}" style="--c:{SEC_COLOR.get(s, "#d4161c")}">{a}<span class="dd">{dd}</span></span>'
    _home_svg = '<svg viewBox="0 0 24 24" width="17" height="17" aria-hidden="true"><path d="M3 11.2 12 4l9 7.2" fill="none" stroke="currentColor" stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round"/><path d="M5.5 10v9.5h4.6v-5.6h3.8v5.6h4.6V10" fill="none" stroke="currentColor" stroke-width="2.3" stroke-linejoin="round"/></svg>'
    nav = f'<a class="nv-home" href="{home(l)}"{CUR_P if canon == home(l) else ""}>{_home_svg}<span>{e(u["home"])}</span></a>'
    for _g, _gl, _gs in NAV_GROUPS:
        _in = ''.join(_navi(s) for s in _gs if s in SECTIONS)
        if _in: nav += f'<div class="ng ng-{_g}"><span class="ng-h">{e(_gl[l])}</span>{_in}</div>'
    _cur = next((s for s in SECTIONS if canon.startswith(sec_url(s, l))), None)
    swipe = f'<a class="sw-home" href="{home(l)}" aria-label="{e(u["home"])}" title="{e(u["home"])}"{CUR_P if canon == home(l) else ""}>{_home_svg}</a>' + ''.join(f'<a href="{sec_home(s, l)}"{CUR_P if s == _cur else ""}>{e(SEC[l][s][0])}</a>' for s in SECTIONS if s not in NAV_HIDE)
    tick = ''
    ticker = ticker or TICKER.get(l)
    if ticker:
        _ti = ''.join(f'<a href="{x["u"]}">{("<b class=" + chr(34) + "tbk" + chr(34) + ">" + e(u["brk"]) + "</b>") if x.get("b") else ""}<span class="tm">{x["time"]}</span>{e(x["t"])}</a><span class="sep" aria-hidden="true"></span>' for x in ticker[:15])
        _ti2 = _ti.replace('<a ', '<a tabindex="-1" ')
        _pz = LX({'bg': 'Пауза', 'de': 'Pause', 'en': 'Pause'}).get(l, 'Pause')
        tick = (f'<div class="ticker" role="region" aria-label="{u["live"]}"><span class="k"><i class="dot" aria-hidden="true"></i>{u["live"]}</span>'
                f'<div class="tk-track"><div class="tk-move" id="tick"><div class="tk-set">{_ti}</div><div class="tk-set" aria-hidden="true">{_ti2}</div></div></div>'
                f'<button class="tk-pause" type="button" aria-pressed="false" aria-label="{_pz}" title="{_pz}"><span aria-hidden="true"></span></button></div>')
    ldj = f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>' if ld else ''
    return f'''<!DOCTYPE html>
<html lang="{l}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<meta name="robots" content="{"noindex, follow" if l in NOINDEX_LANGS else "index, follow, max-image-preview:large, max-snippet:-1, max-video-preview:-1"}">
<meta name="tdm-reservation" content="1">
<link rel="canonical" href="{SITE}{canon}">
{alts}
<link rel="alternate" type="application/rss+xml" title="TWN – World News ({l.upper()})" href="{SITE}{pre(l)}rss.xml">
<meta name="theme-color" content="#ffffff"><meta name="color-scheme" content="light only">
<link rel="icon" href="/favicon.ico?v=10" sizes="16x16 32x32 48x48"><link rel="icon" type="image/png" sizes="96x96" href="/assets/icon-96.png?v=10"><link rel="icon" type="image/png" sizes="192x192" href="/assets/icon-192.png?v=10"><link rel="apple-touch-icon" href="/assets/apple-touch-icon.png?v=10">
<meta property="og:type" content="{og_type}"><meta property="og:site_name" content="TERRA WORLD NEWS"><meta name="application-name" content="TWN"><meta name="apple-mobile-web-app-title" content="TWN"><link rel="manifest" href="/manifest.webmanifest"><meta property="og:title" content="{e(OG_HOME_T if canon == home(l) else title)}"><meta property="og:description" content="{e(OG_HOME_D if canon == home(l) else desc)}"><meta property="og:url" content="{SITE}{canon}"><meta property="og:image" content="{SITE}{og_img or '/assets/og-image-v4.jpg'}"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="{675 if og_img else 630}"><meta property="og:locale" content="{LOCALE.get(l, l)}">
<meta name="twitter:card" content="summary_large_image"><meta name="twitter:title" content="{e(OG_HOME_T if canon == home(l) else title)}"><meta name="twitter:description" content="{e(OG_HOME_D if canon == home(l) else desc)}"><meta name="twitter:image" content="{SITE}{og_img or '/assets/og-image-v4.jpg'}">
{extra_head}{ldj}
<link rel="preload" as="image" href="/assets/terra-masthead5-800.webp" imagesrcset="/assets/terra-masthead5-800.webp 800w, /assets/terra-masthead5-1600.webp 1600w" imagesizes="(max-width: 700px) 86vw, 620px" type="image/webp">
<link rel="stylesheet" href="/assets/fonts.{ASSET_V['fonts.css']}.css">
<link rel="stylesheet" href="/assets/terra.{ASSET_V['terra.css']}.css">
</head>
<body>
<div class="wrap">
  <div class="top">
    <div class="top-r"><form class="sbox" action="{search_url(l)}" method="get" role="search"><input type="search" name="q" placeholder="{e(SUI[l]['ph'])}" aria-label="{e(SUI[l]['title'])}"><button type="submit" aria-label="{e(SUI[l]['btn'])}"><svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.5" fill="none" stroke="currentColor" stroke-width="2.2"/><path d="M15.5 15.5 21 21" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"/></svg></button></form>
    <nav class="langs" aria-label="{e(u['lang'])}">{langbar}</nav></div>
  </div>
  <header class="mast">
    <p class="brand"><a href="{home(l)}"><img class="mast-logo" src="/assets/terra-masthead5-800.webp" srcset="/assets/terra-masthead5-800.webp 800w, /assets/terra-masthead5-1600.webp 1600w" sizes="(max-width: 700px) 86vw, 620px" width="800" height="209" alt="TERRA WORLD NEWS" fetchpriority="high"></a></p>
    <div class="edition"><span class="ed-clock" id="edclock"><span class="ed-city">{e(u['clocks'][0][0])}</span> <b data-tz="Europe/Berlin">--:--</b></span><span class="mid" id="eddate">{e(nice_date(BUILD_DAY, l))}</span><span class="ed-wx" id="edwx" title="{e(WXT[l])}"></span></div>
  </header>
  <div id="nv-sentinel" aria-hidden="true"></div>
  <nav class="sections nv2" id="mainnav" aria-label="{e(u['home'])}"><div class="nv-bar"><a class="nv-logo" href="{home(l)}" aria-label="TWN – World News"><img src="/assets/nav-w2.png" width="40" height="30" alt=""></a><button type="button" class="nav-tg" aria-expanded="false" aria-controls="navitems"><span class="hb" aria-hidden="true"><i></i><i></i><i></i></span><span class="nav-tl">{ LX({'bg': 'Меню', 'de': 'Menü', 'en': 'Menu'}).get(l, 'Menu') }</span></button><div class="nav-items" id="navitems">{nav}</div><a class="nv-search" href="{search_url(l)}" aria-label="{e(SUI[l]['title'])}"><svg viewBox="0 0 24 24" width="19" height="19" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.5" fill="none" stroke="currentColor" stroke-width="2.4"/><path d="M15.5 15.5 21 21" stroke="currentColor" stroke-width="2.6" stroke-linecap="round"/></svg></a></div><div class="nv-swipe" aria-label="{e(u['home'])}">{swipe}</div></nav>
  {tick}{ticker2}
  <main id="main">
{body}
  </main>
  <footer>
    <div><a href="{home(l)}" class="brand-s"><img src="/assets/twn-logo2-480.webp" srcset="/assets/twn-logo2-480.webp 480w, /assets/twn-logo2-960.webp 960w" sizes="240px" width="480" height="133" alt="TWN – TERRA WORLD NEWS" loading="lazy"></a>{e(u['foot'])}<br>{e(u['publisher'])}<br><span class="wxcredit">{e(WXT[l])} · <a href="https://api.met.no/" rel="noopener nofollow" target="_blank">api.met.no</a></span></div>
    <nav><a href="{legal_url('about', l)}">{e(u['about'])}</a><a href="{legal_url('imprint', l)}">{e(u['imprint'])}</a><a href="{legal_url('privacy', l)}">{e(u['privacy'])}</a><a href="{legal_url('principles', l)}">{e(u['principles'])}</a><a href="{pre(l)}rss.xml">{e(u['rss'])}</a><a class="g-pref" href="https://google.com/preferences/source?q=terraworldnews.com" rel="noopener" target="_blank">{e(GPREF[l])}</a></nav>
    <nav class="social" aria-label="Social Media">{SOCIAL_LINKS}</nav>
  </footer>
</div>
<script src="/assets/terra.{ASSET_V['terra.js']}.js" defer></script>
</body>
</html>'''

# Offizielle TWN-Profile (Nedy 23.12.2026) – Footer-Links und sameAs im ORG-JSON-LD
SOCIAL = [("X", "https://x.com/terraworldnews_"), ("Facebook", "https://www.facebook.com/profile.php?id=61595166179249"), ("Facebook EN", "https://www.facebook.com/profile.php?id=61597994820164"), ("Facebook BG", "https://www.facebook.com/profile.php?id=61597652355218"), ("Threads", "https://www.threads.com/@terraworldnews"),("Instagram", "https://www.instagram.com/terraworldnews/"), ("YouTube", "https://www.youtube.com/@TERRAWORLDNEWS"), ("TikTok", "https://www.tiktok.com/@terraworldnews")]
SOCIAL_LINKS = ''.join(f'<a href="{u}" rel="me noopener" target="_blank">{n}</a>' for n, u in SOCIAL)

def SN(x): return x['n'] if isinstance(x, dict) else x
def SNAMES(xs, n=3):   # Listen/Teaser: höchstens 3 Quellen, je max. 60 Zeichen (Nedy 31.10.2026 – „Quellen ewig lang“); vollständige Liste im Artikel
    xs = list(xs or []); out = []
    for x in xs[:n]:
        t = SN(x); out.append(t if len(t) <= 60 else t[:57].rstrip(' ,–-') + '…')
    return ', '.join(out) + (f' +{len(xs) - n}' if len(xs) > n else '')
def LI(xs): return ''.join(('<li><a href="' + e(x['u']) + '" rel="noopener nofollow" target="_blank">' + e(x['n']) + '</a></li>') if isinstance(x, dict) and x.get('u') else ('<li>' + e(SN(x)) + '</li>') for x in xs)
def CIT(xs): return [({"@type": "CreativeWork", "name": x['n'], "url": x['u']} if isinstance(x, dict) and x.get('u') else SN(x)) for x in xs]

def lic_url(lic):
    import re as _r
    t = (lic or '').strip()
    m = _r.match(r'(?i)^CC[ -]?(BY(?:-SA)?)\s*([\d.]+)\s*([a-z]{2})?$', t)
    if m:
        return f'https://creativecommons.org/licenses/{m.group(1).lower()}/{m.group(2)}/' + (f'{m.group(3).lower()}/' if m.group(3) else '')
    if _r.match(r'(?i)^CC0', t): return 'https://creativecommons.org/publicdomain/zero/1.0/'
    m = _r.match(r'(?i)^OGL\s*v?(\d)', t)
    if m: return f'https://www.nationalarchives.gov.uk/doc/open-government-licence/version/{m.group(1)}/'
    return ''

def credit(im, l, link=False):
    if im.get('cr'):  # z. B. Standbild aus offiziellem Trailer
        t = im['cr'].get(l) or im['cr'].get('de', '')
        return (e(t) + (f' · <a href="{e(im["page"])}" rel="noopener nofollow" target="_blank">YouTube</a>' if link and im.get('page') else '')) if link else e(t)
    if im.get('own'):  # eigene Grafik der Redaktion (Rubrik Business)
        return e({'bg': 'Графика: TERRA WORLD NEWS (собствена графика по данните от източниците)', 'de': 'Grafik: TERRA WORLD NEWS (eigene Darstellung nach den genannten Quellen)', 'tr': 'Grafik: TERRA WORLD NEWS (belirtilen kaynaklara dayalı kendi grafiğimiz)', 'es': 'Gráfico: TERRA WORLD NEWS (elaboración propia a partir de las fuentes citadas)', 'it': 'Grafica: TERRA WORLD NEWS (elaborazione propria sulla base delle fonti citate)'}.get(l, 'Graphic: TERRA WORLD NEWS (own graphic based on the sources listed)'))
    who = (im['art'] + ' / ') if im.get('art') else ''
    lab = {'bg': 'Снимка', 'de': 'Foto', 'tr': 'Fotoğraf', 'es': 'Foto', 'it': 'Foto'}.get(l, 'Photo')
    txt = f'{lab}: {who}Wikimedia Commons, {im["lic"]}'
    if not link: return e(txt)
    lu = lic_url(im.get('lic'))
    mod = LX({'bg': 'изрязана и мащабирана', 'de': 'zugeschnitten und skaliert', 'en': 'cropped and resized'}).get(l, 'cropped and resized')
    lic_h = f'<a href="{lu}" rel="noopener nofollow license" target="_blank">{e(im["lic"])}</a>' if lu else e(im['lic'])
    return (f'{lab}: <a href="{e(im["page"])}" rel="noopener nofollow" target="_blank">{e(who + "Wikimedia Commons")}</a>, {lic_h} ({mod})')

_CAPTAG = [
    (('symbolbild', 'символна', 'symbolic', 'symbol image', 'illustrative'), {'bg': 'Символна снимка', 'de': 'Symbolbild', 'en': 'Symbolic image'}),
    (('archiv', 'архив', 'archive', 'file photo'), {'bg': 'Архивна снимка', 'de': 'Archivbild', 'en': 'Archive image'}),
]
def cap_pre(alt, l):
    """Bildunterschrift: keine Themen-Erklärung, nur Kennzeichnung Symbol-/Archivbild (rechtlich relevant) + Quelle."""
    a = (alt or '').lower()
    for keys, lab in _CAPTAG:
        if any(k in a for k in keys): return e(lab.get(l, lab['en'])) + ' · '
    return ''

def crumbs(l, items):
    """BreadcrumbList für Google: [(name, url), ...] ab Startseite."""
    lst = [(UI[l]['home'], pre(l))] + items
    return {"@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "item": SITE + u} for i, (n, u) in enumerate(lst)]}

PRIO_NAV = ['welt', 'deutschland', 'bulgarien', 'sport', 'games', 'europa', 'ai', 'ki', 'wirtschaft', 'energie', 'business', 'auto', 'klima', 'leben', 'film', 'musik', 'mode', 'wow']
def site_nav(l):
    return {"@type": "ItemList", "name": "Navigation", "itemListElement": [{"@type": "SiteNavigationElement", "position": i + 1, "name": SEC[l][x][0], "url": SITE + sec_home(x, l)} for i, x in enumerate([x for x in PRIO_NAV if x in SEC[l]])]}

def plate(it, l, label=None, cap=False, eager=False):
    im = it.get('img')
    if im:
        alt = im.get('alt', {}).get(l, '')
        lz = '' if eager else ' loading="lazy" decoding="async"'
        tag = f'<img src="{im["f"]}" width="{im["w"]}" height="{im["h"]}" alt="{e(alt)}"{lz}>'
        if cap:
            return f'<figure class="photo-fig"><div class="plate photo">{tag}</div><figcaption>{cap_pre(alt, l)}{credit(im, l, True)}</figcaption></figure>'
        return f'<div class="plate photo">{tag}<span class="credit">{credit(im, l)}</span></div>'
    return f'<div class="plate" style="--c:{SEC_COLOR[it["s"]]}"><canvas data-seed="{it["id"]}" aria-hidden="true"></canvas><span class="lbl">{e(label or SEC[l][it["s"]][0])}</span></div>'

PUBL = {'bg': 'Публикувано', 'de': 'Veröffentlicht', 'en': 'Published'}

def num_date(d):
    y, m, dd = d.split('-')
    return f'{dd}.{m}.{y}'

CH_LINK = {'filmpartner24': 'https://filmpartner24.com/'}
def ch_html(ch):
    u = CH_LINK.get((ch or '').lower().replace(' ', ''))
    return f'<a href="{u}" target="_blank" rel="noopener">{e(ch)}</a>' if u else e(ch)

BK_SLOTS = ['08:00', '11:00', '15:30', '18:30', '21:00']   # 13:00 entfällt (Nedy 06.11.2026)
BKT = {'bg': dict(nxt='Следваща актуализация', tm='утре', live='НА ЖИВО', upd='Актуализация'),
       'de': dict(nxt='Nächstes Update', tm='morgen', live='LIVE', upd='Update'),
       'en': dict(nxt='Next update', tm='tomorrow', live='LIVE', upd='Update')}
def bk_block(cur, l, last):
    """Breaking News auf der Startseite (seit 07.10.2026): roter Kopf mit Update-Zeitleiste,
    dunkles Panel mit Aufmacher (Platz 1), Seitenliste (2–4) und Kachelreihe (5–8)."""
    u = UI[l]; B = BKT[l]; hr = (' ' + u['hour']) if u['hour'] else ''
    def lab(it):
        return f'<span class="bk2-k" style="--c:{SEC_COLOR[it["s"]]}">{e((it.get("kl") or {}).get(l) or SEC[l][it["s"]][0])}</span>'
    def img(it, eager=False):
        im = it.get('img')
        if not im: return plate(it, l)
        alt = im.get('alt', {}).get(l, '')
        lz = '' if eager else ' loading="lazy" decoding="async"'
        pl = '<span class="rt-play" aria-hidden="true">▶</span>' if it.get('yt') else ''
        return f'<div class="bk2-img"><img src="{im["f"]}" width="{im["w"]}" height="{im["h"]}" alt="{e(alt)}"{lz}>{pl}</div>'
    def cr(it):
        im = it.get('img'); return f'<span class="bk2-cr">{credit(im, l)}</span>' if im else ''
    h = cur[0]; T = h[l]
    _below = not h.get('img') or h['img'].get('own')  # eigene Titelgrafik enthält schon Text → Text unter das Bild
    hero = (f'<article class="bk2-hero{" bk2-below" if _below else ""}"><a href="{art_url(h, l)}">{img(h, True)}<div class="bk2-ov">{"" if _below else '<b class="bk2-n">1</b>'}'
            f'<div class="bk2-meta">{'<b class="bk2-n">1</b>' if _below else ""}{lab(h)}<time datetime="{iso(h)}">{h["time"]}{hr}</time></div><h3>{e(T["t"])}</h3><p>{e(T["d"])}</p></div></a>{cr(h)}</article>')
    side = ''.join(f'<li><a href="{art_url(it, l)}">{img(it)}<div><div class="bk2-meta"><b class="bk2-n">{n}</b>{lab(it)}</div><h3>{e(it[l]["t"])}</h3></div></a>{cr(it)}</li>'
                   for n, it in enumerate(cur[1:4], 2))
    row = ''.join(f'<li><a href="{art_url(it, l)}">{img(it)}<div class="bk2-meta"><b class="bk2-n">{n}</b>{lab(it)}</div><h3>{e(it[l]["t"])}</h3></a>{cr(it)}</li>'
                  for n, it in enumerate(cur[4:8], 5))
    slots = ''.join(f'<li class="{"now" if t == last else ("done" if t < last else "up")}">{t}</li>' for t in BK_SLOTS)
    nx = next((t for t in BK_SLOTS if t > last), None)
    nxt = f'{B["nxt"]}: <b>{nx}{hr}</b>' if nx else f'{B["nxt"]}: <b>{B["tm"]} {BK_SLOTS[0]}{hr}</b>'
    return (f'<section class="breaking bk2" aria-label="{e(u["brk"])}"><div class="bk2-head"><h2><span class="bk2-live"><i class="dot" aria-hidden="true"></i>{B["live"]}</span>{e(u["brk"])}</h2>'
            f'<p class="bk-slogan" aria-label="{". ".join(SLOGAN[l])}.">{"<i aria-hidden=\"true\"></i>".join(SLOGAN[l])}</p>'
            f'<span class="bk2-upd">{B["upd"]} <b>{last}{hr}</b></span></div>'
            f'<div class="bk2-bar"><ol class="bk2-slots" aria-hidden="true">{slots}</ol><span class="bk2-nx">{nxt}</span></div>'
            f'<div class="bk2-body"><div class="bk2-top">{hero}<ol class="bk2-side">{side}</ol></div>'
            + (f'<ol class="bk2-row">{row}</ol>' if row else '') + '</div></section>')

EXL = {'bg': 'Ексклузивно', 'de': 'Exklusiv', 'en': 'Exclusive'}
EXB = {'bg': '▶ Гледай видеото и прочети статията', 'de': '▶ Video ansehen & Artikel lesen', 'en': '▶ Watch the video & read the article'}
def ex_block(it, l, lab=None):
    lb = lab or EXL[l]   # eigene Überschrift, z. B. „Im Fokus“ (Nedy 21.12.2026)
    T = it[l]; im = it.get('img')
    st = f' style="background-image:url({im["f"]})"' if im else ''
    kind = (it.get('exk') or {}).get(l, '')
    ch = (it.get('yt') or {}).get('ch', '')
    vl = LX({'bg': 'Видео', 'de': 'Video', 'en': 'Video'})[l]
    return (f'<section class="exband gp gp-home gp-ex" aria-label="{e(lb)}"><div class="gp-head"><h2 class="gp-title">★ {e(lb)}</h2>{gp_slogan(l)}</div>'
            f'<div class="gp-panel vb-panel ex-panel"><div class="ex-card"><a class="ex-img" href="{art_url(it, l)}"{st}><span class="ex-play" aria-hidden="true">▶</span>'
            f'<span class="ex-badge">{e(lb)}{(" · " + e(kind)) if kind else ""}</span></a>'
            f'<div class="ex-txt">{(f'<p class="ov-line">{e(T["ov"])}</p>' if T.get("ov") else "")}<h3><a href="{art_url(it, l)}">{e(T["t"])}</a></h3>{(f'<p class="sub-h">{e(T["st"])}</p>' if T.get("st") else "")}<p>{e(T["d"])}</p><a class="ex-more" href="{art_url(it, l)}">{e(EXB[l])}</a>'
            f'<span class="ex-cr">{vl}: {ch_html(ch)}</span></div></div></div></section>')

# ---- FilmPartner24-Shorts (Nedy 23.12.2026): Kasten unter „Im Fokus“ mit den neuesten Shorts des Herausgebers.
# Daten aus static/fp24/shorts.json (tools/fp24_shorts.py, stündlich); Bilder liegen bei uns, Klick öffnet YouTube.
FP24_CH = 'https://www.youtube.com/@FilmPartner24'
FP24U = {'bg': dict(k='От нашата къща', t='Най-новите Shorts', sub='▶ Абонирай се за канала', note='Предложение на FilmPartner24, издател на TERRA WORLD NEWS. Видеоклиповете се отварят в YouTube.'),
         'de': dict(k='Aus unserem Haus', t='Neueste Shorts', sub='▶ Kanal abonnieren', note='Ein Angebot von FilmPartner24, dem Herausgeber von TERRA WORLD NEWS. Die Videos öffnen sich auf YouTube.'),
         'en': dict(k='From our house', t='Latest Shorts', sub='▶ Subscribe to the channel', note='Brought to you by FilmPartner24, publisher of TERRA WORLD NEWS. Videos open on YouTube.'),
         'es': dict(k='De nuestra casa', t='Últimos Shorts', sub='▶ Suscríbete al canal', note='Una oferta de FilmPartner24, editor de TERRA WORLD NEWS. Los vídeos se abren en YouTube.'),
         'tr': dict(k='Kendi yapımımız', t='En yeni Shorts', sub='▶ Kanala abone ol', note='TERRA WORLD NEWS yayıncısı FilmPartner24’ün sunumudur. Videolar YouTube’da açılır.'),
         'it': dict(k='Dalla nostra casa', t='Ultimi Shorts', sub='▶ Iscriviti al canale', note='Un’offerta di FilmPartner24, editore di TERRA WORLD NEWS. I video si aprono su YouTube.')}
def fp24_block(l):
    try: sh = json.load(open(os.path.join(HERE, 'static', 'fp24', 'shorts.json'), encoding='utf-8'))
    except (FileNotFoundError, ValueError): return ''
    sh = [x for x in sh if os.path.exists(os.path.join(HERE, 'static', 'fp24', x['id'] + '.jpg'))][:4]
    if len(sh) < 3: return ''
    u = FP24U.get(l, FP24U['en'])
    tiles = ''.join(f'<a class="fp-t" href="https://www.youtube.com/shorts/{x["id"]}" target="_blank" rel="noopener">'
                    f'<span class="fp-img"><img src="/fp24/{x["id"]}.jpg" width="360" height="640" alt="" loading="lazy" decoding="async">'
                    f'<span class="ex-play" aria-hidden="true">▶</span><span class="fp-sh">Shorts</span></span><h3>{e(x["t"])}</h3></a>' for x in sh)
    return (f'<section class="fpband gp gp-home gp-fp" aria-label="FilmPartner24 – {e(u["t"])}"><div class="gp-head">'
            f'<a class="fp-logo" href="{FP24_CH}/shorts" target="_blank" rel="noopener"><img src="/assets/fp24-logo.png" width="117" height="70" alt="FilmPartner24"></a>'
            f'<div class="fp-hd"><span class="fp-k">{e(u["k"])}</span><h2 class="gp-title">{e(u["t"])}</h2></div>'
            f'<a class="fp-sub" href="{FP24_CH}?sub_confirmation=1" target="_blank" rel="noopener">{e(u["sub"])}</a></div>'
            f'<div class="gp-panel fp-panel"><div class="fp-grid">{tiles}</div><p class="fp-note">{e(u["note"])}</p></div></section>')

BYP = {'bg': 'Автор: {n}', 'de': 'Von {n}', 'en': 'By {n}'}
def au_name(it, l):  # Autorin/Autor eines eigenen Artikels: "au" als Text oder {bg,de,en}
    a = it.get('au')
    return (a.get(l) or a.get('de') or a.get('en') or '') if isinstance(a, dict) else (a or '')
def byline(it, l):
    return BYP[l].format(n=au_name(it, l)) if it.get('au') else UI[l]['by']
# ---- Autorenseiten (Nedy 08.11.2026): authors/authors.json, eine Seite pro Autor und Sprache, Byline verlinkt
try: AUTHORS = json.load(open(os.path.join(HERE, 'authors', 'authors.json'), encoding='utf-8'))
except (FileNotFoundError, ValueError): AUTHORS = []
AU_DIR = {'bg': 'avtori', 'de': 'autoren', 'en': 'authors', 'es': 'autores', 'tr': 'yazarlar', 'it': 'autori'}
AU_T = LX({'bg': 'Автори', 'de': 'Autorinnen und Autoren', 'en': 'Authors', 'es': 'Autores', 'tr': 'Yazarlar', 'it': 'Autori'})
AU_TOP = LX({'bg': 'Теми', 'de': 'Themengebiete', 'en': 'Topics', 'es': 'Temas', 'tr': 'Konular', 'it': 'Temi'})
AU_ART = LX({'bg': 'Статии', 'de': 'Beiträge', 'en': 'Articles', 'es': 'Artículos', 'tr': 'Yazılar', 'it': 'Articoli'})
AU_CON = LX({'bg': 'Контакт', 'de': 'Kontakt', 'en': 'Contact', 'es': 'Contacto', 'tr': 'İletişim', 'it': 'Contatto'})
AU_TEAM = LX({'bg': 'Нашият екип', 'de': 'Unser Team', 'en': 'Our team', 'es': 'Nuestro equipo', 'tr': 'Ekibimiz', 'it': 'Il nostro team'})
def author_of(it):
    if not it.get('au'): return None
    a = it['au']; ns = set(a.values()) if isinstance(a, dict) else {a}
    return next((x for x in AUTHORS if ns & set(x['match'])), None)
def au_url(a, l): return f"{pre(l)}{AU_DIR.get(l, 'authors')}/{a['key']}"
def au_txt(a, k, l): return a[k].get(l) or a[k].get('en') or a[k]['de']
def author2_of(it):  # zweite Autorin/zweiter Autor: Feld "au2" (Nedy 09.11.2026, Serie WIND – mit Maya Pavllova)
    if not it.get('au2'): return None
    a = it['au2']; ns = set(a.values()) if isinstance(a, dict) else {a}
    return next((x for x in AUTHORS if ns & set(x['match'])), None)
def au2_name(it, l):
    a = it.get('au2')
    return (a.get(l) or a.get('de') or a.get('en') or '') if isinstance(a, dict) else (a or '')
# Byline mit Foto (Nedy 09.11.2026): eigene Artikel zeigen Foto der Autorin/des Autors; alle übrigen Meldungen
# „TERRA-Redaktion · Verantwortlich: Nedy John Cross“ mit seinem Foto (er prüft und gibt jede Meldung frei) – bewusst NICHT als Autor.
CHIEF = next((x for x in AUTHORS if x.get('key') == 'nedy-john-cross'), None)
RESP = {'bg': 'Главен редактор', 'de': 'Chefredakteur', 'en': 'Editor-in-chief', 'es': 'Redactor jefe', 'tr': 'Genel yayın yönetmeni', 'it': 'Caporedattore'}  # Nedy 13.11.2026: „Chefredakteur“ statt „Verantwortlich“
def au_av(a, l, nm):
    return f'<a class="au-av-l" href="{au_url(a, l)}" tabindex="-1" aria-hidden="true"><img class="au-av" src="{a["img"]}" width="36" height="36" alt="" loading="lazy" decoding="async"></a>' if a.get('img') else ''
# „Geprüft von“ (Nedy 09.11.2026): wer einen Beitrag gegengelesen hat – Feld "rv" (Autoren-Key) oder Zuständigkeit je Rubrik in authors/review.json
try: REVIEW = json.load(open(os.path.join(HERE, 'authors', 'review.json'), encoding='utf-8'))
except (FileNotFoundError, ValueError): REVIEW = {}
RVP = {'bg': 'Проверено от', 'de': 'Geprüft von', 'en': 'Reviewed by', 'es': 'Revisado por', 'tr': 'Kontrol eden', 'it': 'Verificato da'}
def reviewer_of(it):
    # Seit 22.12.2026 (Nedy, Echtheit/EU-KI-Verordnung Art. 50 Abs. 4): „Geprüft von“ nur, wenn ein Mensch den Beitrag
    # tatsächlich geprüft hat und das im Feld "rv" vermerkt ist – keine automatische Zuordnung nach Rubrik mehr.
    k = it.get('rv')
    if not k or it.get('au'): return None   # eigene Artikel haben schon Autor/in
    return next((x for x in AUTHORS if x['key'] == k), None)
def review_html(it, l):
    r = reviewer_of(it)
    if not r: return ''
    nm = r['name'].get(l) or r['name'].get('en') or r['name']['de']
    ph = f'<img src="{r["img"]}" alt="" width="24" height="24" loading="lazy" style="width:24px;height:24px;border-radius:50%;object-fit:cover;vertical-align:middle;margin:0 4px 0 2px">' if r.get('img') else ''
    return f'<span class="rv" style="display:inline-flex;align-items:center;gap:2px">{e(RVP.get(l, RVP["en"]))} <a class="au-link" href="{au_url(r, l)}" style="display:inline-flex;align-items:center">{ph}{e(nm)}</a></span>'
# KI-Kennzeichnung (Nedy 22.12.2026, EU-KI-Verordnung Art. 50 Abs. 4 seit 02.08.2026): Beiträge, die automatisch und
# ohne menschliche Prüfung erscheinen (kein Autor "au", kein Prüfvermerk "rv"), tragen einen sichtbaren Hinweis mit
# Link zur Seite „So arbeiten wir“. Eigene Artikel der Redaktion und geprüfte Beiträge tragen ihn nicht.
AIL = {'bg': 'Създадено с помощта на изкуствен интелект', 'de': 'Mit KI-Unterstützung erstellt', 'en': 'Created with AI assistance',
       'es': 'Creado con ayuda de inteligencia artificial', 'tr': 'Yapay zekâ desteğiyle hazırlandı', 'it': "Creato con l'aiuto dell'intelligenza artificiale"}
def is_ai(it): return not it.get('au') and not it.get('rv')
KORR = {'bg': 'Корекция', 'de': 'Korrektur', 'en': 'Correction', 'es': 'Corrección', 'tr': 'Düzeltme', 'it': 'Correzione'}
# Nedy 22.12.2026 abends: Hinweis je Beitrag ausgeschaltet. Die Redaktion liest und kontrolliert die automatisch
# erstellten Beiträge laufend (rund 95 %), der Chefredakteur trägt die redaktionelle Verantwortung; der KI-Einsatz
# wird auf der Seite „So arbeiten wir“ offengelegt. Auf True setzen, um den Hinweis wieder je Beitrag zu zeigen.
AI_LABEL = False
# Nedy 22.12.2026: Die Redaktion liest die Beiträge – automatisch „Von der Redaktion geprüft“ (gemeinsam, ohne
# Einzelnamen, ohne Anklicken). Einzelner Name „Geprüft von …“ weiterhin nur über das Feld "rv".
RVD = {'bg': 'Проверено от редакцията', 'de': 'Von der Redaktion geprüft', 'en': 'Reviewed by the newsroom',
       'es': 'Revisado por la redacción', 'tr': 'Editörlük tarafından kontrol edildi', 'it': 'Verificato dalla redazione'}
def ai_label(it, l):
    if not AI_LABEL or not is_ai(it): return ''
    return (f'<span class="ai-lbl" style="display:inline-block;font-size:.8em;padding:1px 6px;border:1px solid #9aa3b2;border-radius:3px;color:#4b5563;margin-right:6px">'
            f'<a href="{legal_url("principles", l)}" style="color:inherit;text-decoration:none">{e(AIL.get(l, AIL["en"]))}</a></span>')
def byline_html(it, l):
    a = author_of(it)
    if not a:
        if not CHIEF or it.get('au'): return ai_label(it, l) + e(byline(it, l))
        nm = au_txt(CHIEF, 'name', l)
        return (ai_label(it, l) + au_av(CHIEF, l, nm) + f'<span class="au-tx">{e(UI[l]["by"])} · {e(RESP.get(l, RESP["en"]))}: '
                f'<a class="au-link" href="{au_url(CHIEF, l)}">{e(nm)}</a>'
                + (f' · <a class="au-link" href="{legal_url("principles", l)}">{e(RVD.get(l, RVD["en"]))}</a>' if is_ai(it) else '') + '</span>')
    lk = f'<a class="au-link" href="{au_url(a, l)}" rel="author">{e(au_name(it, l))}</a>'
    a2 = author2_of(it)
    if a2: lk += {'bg': ' и ', 'de': ' und ', 'en': ' and ', 'es': ' y ', 'tr': ' ve ', 'it': ' e '}.get(l, ' & ') + f'<a class="au-link" href="{au_url(a2, l)}" rel="author">{e(au2_name(it, l))}</a>'
    return au_av(a, l, au_name(it, l)) + '<span class="au-tx">' + e(BYP[l].split('{n}')[0]) + lk + e(BYP[l].split('{n}')[1]) + '</span>'
def kick(it, l, prefix=''):
    if it.get('live'): prefix = f'<b class="brk">{e(UI[l]["brk"])}</b>' + prefix
    if it.get('ex'): prefix = f'<b class="exk">{e(EXL[l])}</b>' + prefix
    return f'<div class="kick" style="--c:{SEC_COLOR[it["s"]]}"><i></i>{prefix}{e((it.get('kl') or {}).get(l) or SEC[l][it["s"]][0])} · <time class="meta" datetime="{iso(it)}">{num_date(it["date"])}, {it["time"]}{(" " + UI[l]["hour"]) if UI[l]["hour"] else ""}</time></div>'

def card(it, l):
    T = it[l]
    pl = plate(it, l)
    if it.get('yt'): pl = pl.replace('<div class="plate', '<div class="has-v"><span class="rt-play" aria-hidden="true">▶</span><div class="plate', 1) + '</div>'
    return (f'<article class="card"><a href="{art_url(it, l)}">{pl}{kick(it, l)}<h3>{e(T["t"])}</h3></a>'
            f'<p>{e(T["d"])}</p><span class="src">{UI[l]["src"]}: {e(SNAMES(it["src"]))}</span></article>')

# ---- Business: Zahlen, Kennzahlen, Tabellen, Börsen-Laufband
BZ = {'bg': dict(boerse='БОРСА', asof='Данни', explain='Какво означава това за мен?', overview='Пазарите накратко', jump='На тази страница', full='Цялата статия →', nodata='–', desc='Борси, ток и инвестиции – всеки ден с цифри и таблици, обяснени разбираемо: Уолстрийт, Франкфурт, София, енергийната борса IBEX и инвестиции по региони.', noadv='Информацията е само с информативна цел и не е инвестиционен съвет. Цените са към посочения момент; борсите в момента не се обновяват на живо.'),
      'de': dict(boerse='BÖRSE', asof='Datenstand', explain='Was bedeutet das für mich?', overview='Märkte auf einen Blick', jump='Auf dieser Seite', full='Ganzer Artikel →', nodata='–', desc='Börse, Strom und Investitionen – täglich mit Zahlen und Tabellen, verständlich erklärt: Wall Street, Frankfurt, Sofia, die Strombörse IBEX und Investitionen in den Regionen.', noadv='Die Angaben dienen nur der Information und sind keine Anlageberatung. Kurse mit dem genannten Datenstand, keine Echtzeitkurse.'),
      'es': dict(boerse='BOLSA', asof='Datos a', explain='¿Qué significa esto para mí?', overview='Mercados de un vistazo', jump='En esta página', full='Artículo completo →', nodata='–', desc='Bolsa, electricidad e inversión: cada día con cifras y tablas explicadas con claridad: Wall Street, Fráncfort, Sofía, la bolsa eléctrica IBEX e inversiones por regiones.', noadv='Información solo con fines informativos; no es asesoramiento de inversión. Precios a la hora indicada, no en tiempo real.'),
      'tr': dict(boerse='BORSA', asof='Veri tarihi', explain='Bu benim için ne anlama geliyor?', overview='Bir bakışta piyasalar', jump='Bu sayfada', full='Makalenin tamamı →', nodata='–', desc='Borsa, elektrik ve yatırım: Wall Street, Frankfurt, Sofya, IBEX elektrik borsası ve bölgesel yatırımlar her gün rakam ve tablolarla anlaşılır biçimde.', noadv='Bilgiler yalnızca bilgilendirme amaçlıdır, yatırım tavsiyesi değildir. Belirtilen saatteki fiyatlar, gerçek zamanlı değildir.'),
      'en': dict(boerse='MARKETS', asof='Data as of', explain='What does this mean for me?', overview='Markets at a glance', jump='On this page', full='Full article →', nodata='–', desc='Stock markets, electricity and investment – daily with figures and tables, clearly explained: Wall Street, Frankfurt, Sofia, the IBEX power exchange and regional investment.', noadv='For information only, not investment advice. Prices as of the time stated, not real-time quotes.')}
def L(x, l):   # ES/TR: Beschriftungen ohne eigene Fassung auf Englisch statt Deutsch
    return x.get(l) or (x.get('en') if l in ('es', 'tr', 'it') else None) or x.get('de') or next(iter(x.values()), '') if isinstance(x, dict) else ('' if x is None else str(x))
UNITS = {'Pkt.': {'bg': 'пункта', 'en': 'pts'}, 'Mio. EUR': {'bg': 'млн. евро', 'en': 'EUR m'}, 'Mrd. EUR': {'bg': 'млрд. евро', 'en': 'EUR bn'},
         'Mio.': {'bg': 'млн.', 'en': 'm'}, 'Mrd.': {'bg': 'млрд.', 'en': 'bn'}}
def LU(x, l):  # Einheit in der Seitensprache (Daten oft mit deutscher Einheit)
    v = L(x, l); return UNITS.get(v, {}).get(l, v)
def fnum(v, dec, l):
    if v is None: return '–'
    t = f'{abs(v):,.{dec}f}'
    if l in ('de', 'tr', 'es', 'it'): t = t.replace(',', 'X').replace('.', ',').replace('X', '.')
    elif l == 'bg': t = t.replace(',', ' ').replace('.', ',')
    return ('−' if v < 0 else '') + t
def fchg(v, dec, l):
    if v is None: return '<span class="chg">–</span>'
    cls = 'up' if v > 0 else 'dn' if v < 0 else 'eq'
    ar = '▲' if v > 0 else '▼' if v < 0 else '■'
    return f'<span class="chg {cls}"><span aria-hidden="true">{ar}</span> {"+" if v > 0 else ""}{fnum(v, dec, l)} %</span>'
def biz_kpis(b, l):
    out = ''
    for k in b.get('kpi', []):
        ch = fchg(k['chg'], 2, l) if k.get('chg') is not None else ''
        out += f'<div class="kpi"><span class="kl">{e(L(k["l"], l))}</span><b class="kv">{fnum(k["v"], k.get("dec", 2), l)}</b><span class="ku">{e(LU(k.get("u", ""), l))}</span>{ch}</div>'
    return f'<div class="kpis">{out}</div>' if out else ''
def biz_tables(b, l):
    out = ''
    for t in b.get('tables', []):
        cols = t['cols']
        th = ''.join(f'<th scope="col" class="{"n" if c["k"] != "txt" else ""}">{e(L(c["h"], l))}</th>' for c in cols)
        trs = ''
        for r in t['rows']:
            tds = ''
            for i, (c, v) in enumerate(zip(cols, r)):
                if c['k'] == 'txt': cell = e(L(v, l)) if v is not None else '–'
                elif c['k'] == 'chg': cell = fchg(v, c.get('dec', 2), l)
                else: cell = fnum(v, c.get('dec', 2), l)
                tag = 'th scope="row"' if i == 0 else 'td'
                tds += f'<{tag} class="{"n" if c["k"] != "txt" else ""}">{cell}</{tag.split()[0]}>'
            trs += f'<tr>{tds}</tr>'
        out += f'<div class="tbl-wrap"><table class="biz-t"><caption>{e(L(t["cap"], l))}</caption><thead><tr>{th}</tr></thead><tbody>{trs}</tbody></table></div>'
    return out
def biz_explain(b, l):
    x = b.get(l, {}).get('explain')
    return f'<aside class="explain"><h3>{e(BZ[l]["explain"])}</h3><p>{e(x)}</p></aside>' if x else ''
def biz_asof(b, l):
    return f'<p class="asof meta">{e(BZ[l]["asof"])}: {e(L(b.get("asof", ""), l))}</p>' if b.get('asof') else ''
def biz_src(b, l):
    xs = [f'<a href="{e(x["u"])}" rel="noopener nofollow" target="_blank">{e(x["n"] if len(x["n"]) <= 60 else x["n"][:57] + "…")}</a>' for x in b.get('src', []) if isinstance(x, dict) and x.get('u')]
    more = f' · +{len(xs) - 4}' if len(xs) > 4 else ''   # Seite: höchstens 4 Quellen, alle im Artikel (Nedy 31.10.2026)
    return f'<p class="src">{UI[l]["src"]}: {" · ".join(xs[:4])}{more}</p>' if xs else ''
def biz_block(b, l, au, fig=''):
    # Kompakte Karte (Nedy 31.10.2026): Grafik, Titel, Kennzahlen, Teaser – Tabellen und Text aufklappbar, vollständig im Artikel
    body = ''.join(f'<p>{e(x)}</p>' for x in b[l].get('body', []))
    det = LX({'bg': 'Таблици и подробности', 'de': 'Tabellen & Details', 'en': 'Tables & details'}).get(l, 'Tables & details')
    return (f'<section class="biz-block biz-card" id="{e(b["id"])}">{fig}<div class="bc-txt"><h2><a href="{au}">{e(b[l]["t"])}</a></h2>{biz_asof(b, l)}<p class="dek">{e(b[l]["d"])}</p>{biz_kpis(b, l)}'
            f'<details class="bc-more"><summary>{e(det)}</summary><div class="body">{body}</div>{biz_explain(b, l)}{biz_tables(b, l)}</details>{biz_src(b, l)}<p class="bc-link"><a href="{au}">{e(BZ[l]["full"])}</a></p></div></section>')
def boerse_ticker(d, l):
    if not d: return ''
    xs = [t for b in d.get('blocks', []) for t in b.get('ticker', [])]
    if not xs: return ''
    one = ''.join(f'<span class="bq"><b>{e(L(t["n"], l))}</b> {fnum(t["v"], t.get("dec", 2), l)}{(" " + e(LU(t["u"], l))) if t.get("u") else ""} {fchg(t.get("chg"), 2, l)}</span><span class="sep" aria-hidden="true"></span>' for t in xs)
    _pz = LX({'bg': 'Пауза', 'de': 'Pause', 'en': 'Pause'}).get(l, 'Pause')
    _lv = LX({'bg': ('▶ Курсове на живо', 'Курсове на живо: TradingView. При зареждане данни (напр. IP адрес) се предават на TradingView.'),
           'de': ('▶ Live-Kurse', 'Live-Kurse: TradingView. Beim Laden werden Daten (z. B. IP-Adresse) an TradingView übertragen.'),
           'en': ('▶ Live prices', 'Live prices: TradingView. Loading sends data (e.g. your IP address) to TradingView.')})[l]
    return (f'<div class="ticker boerse" role="region" aria-label="{BZ[l]["boerse"]}" data-tv="{"de_DE" if l == "de" else "en"}"><span class="k">{BZ[l]["boerse"]}</span>'
            f'<button class="tv-go" type="button" title="{e(_lv[1])}">{_lv[0]}</button>'
            f'<div class="tk-track"><div class="tk-move"><div class="tk-set">{one}</div><div class="tk-set" aria-hidden="true">{one}</div></div></div>'
            f'<button class="tk-pause" type="button" aria-pressed="false" aria-label="{_pz}" title="{_pz}"><span aria-hidden="true"></span></button></div>')

MPU = {
       'welt': {'bg': dict(rev='Светът във видео', news='Новини от света', badge='ВИДЕО', more='Към статията →', rel='Дата', vid='Видео', older='Предишни дни', playb='▶ Пусни видеото'),
              'de': dict(rev='Welt im Video', news='Welt-News', badge='VIDEO', more='Zum Artikel →', rel='Datum', vid='Video', older='Vortage', playb='▶ Video abspielen'),
              'en': dict(rev='World on video', news='World news', badge='VIDEO', more='Read more →', rel='Date', vid='Video', older='Previous days', playb='▶ Play video')},
       'europa': {'bg': dict(rev='Европа във видео', news='Новини от Европа', badge='ВИДЕО', more='Към статията →', rel='Дата', vid='Видео', older='Предишни дни', playb='▶ Пусни видеото'),
              'de': dict(rev='Europa im Video', news='Europa-News', badge='VIDEO', more='Zum Artikel →', rel='Datum', vid='Video', older='Vortage', playb='▶ Video abspielen'),
              'en': dict(rev='Europe on video', news='Europe news', badge='VIDEO', more='Read more →', rel='Date', vid='Video', older='Previous days', playb='▶ Play video')},
       'deutschland': {'bg': dict(rev='Германия във видео', news='Новини от Германия', badge='ВИДЕО', more='Към статията →', rel='Дата', vid='Видео', older='Предишни дни', playb='▶ Пусни видеото'),
              'de': dict(rev='Deutschland im Video', news='Deutschland-News', badge='VIDEO', more='Zum Artikel →', rel='Datum', vid='Video', older='Vortage', playb='▶ Video abspielen'),
              'en': dict(rev='Germany on video', news='Germany news', badge='VIDEO', more='Read more →', rel='Date', vid='Video', older='Previous days', playb='▶ Play video')},
       'bulgarien': {'bg': dict(rev='България във видео', news='Новини от България', badge='ВИДЕО', more='Към статията →', rel='Дата', vid='Видео', older='Предишни дни', playb='▶ Пусни видеото'),
              'de': dict(rev='Bulgarien im Video', news='Bulgarien-News', badge='VIDEO', more='Zum Artikel →', rel='Datum', vid='Video', older='Vortage', playb='▶ Video abspielen'),
              'en': dict(rev='Bulgaria on video', news='Bulgaria news', badge='VIDEO', more='Read more →', rel='Date', vid='Video', older='Previous days', playb='▶ Play video')},
       'klima': {'bg': dict(rev='Климат във видео', news='Новини за климата', badge='ВИДЕО', more='Към статията →', rel='Дата', vid='Видео', older='Предишни дни', playb='▶ Пусни видеото'),
                'de': dict(rev='Klima im Video', news='Klima-News', badge='VIDEO', more='Zum Artikel →', rel='Datum', vid='Video', older='Vortage', playb='▶ Video abspielen'),
                'en': dict(rev='Climate on video', news='Climate news', badge='VIDEO', more='Read more →', rel='Date', vid='Video', older='Previous days', playb='▶ Play video')},
       'leben': {'bg': dict(rev='Живот във видео', news='Живот и ежедневие', badge='ВИДЕО', more='Към статията →', rel='Дата', vid='Видео', older='Предишни дни', playb='▶ Пусни видеото'),
                'de': dict(rev='Leben im Video', news='Leben & Alltag', badge='VIDEO', more='Zum Artikel →', rel='Datum', vid='Video', older='Vortage', playb='▶ Video abspielen'),
                'en': dict(rev='Life on video', news='Everyday life', badge='VIDEO', more='Read more →', rel='Date', vid='Video', older='Previous days', playb='▶ Play video')},
       'wirtschaft': {'bg': dict(rev='Икономика във видео', news='Новини от икономиката', badge='ВИДЕО', more='Към статията →', rel='Дата', vid='Видео', older='Предишни дни', playb='▶ Пусни видеото'),
                     'de': dict(rev='Wirtschaft im Video', news='Wirtschafts-News', badge='VIDEO', more='Zum Artikel →', rel='Datum', vid='Video', older='Vortage', playb='▶ Video abspielen'),
                     'en': dict(rev='Economy on video', news='Economy news', badge='VIDEO', more='Read more →', rel='Date', vid='Video', older='Previous days', playb='▶ Play video')},
       'energie': {'bg': dict(rev='Енергетика във видео', news='Новини от енергетиката', badge='ВИДЕО', more='Към статията →', rel='Дата', vid='Видео', older='Предишни дни', playb='▶ Пусни видеото'),
                   'de': dict(rev='Energie im Video', news='Energie-News', badge='VIDEO', more='Zum Artikel →', rel='Datum', vid='Video', older='Vortage', playb='▶ Video abspielen'),
                   'en': dict(rev='Energy on video', news='Energy news', badge='VIDEO', more='Read more →', rel='Date', vid='Video', older='Previous days', playb='▶ Play video')},
       'ki': {'bg': dict(rev='Технологии във видео', news='Новини', badge='TECH', more='Към статията →', rel='Дата', vid='Видео', older='Още новини', playb='▶ Пусни видеото'),
             'de': dict(rev='Tech-Videos des Tages', news='Tech-News', badge='TECH', more='Zum Artikel →', rel='Datum', vid='Video', older='Weitere Meldungen', playb='▶ Video abspielen'),
             'en': dict(rev="Today's tech videos", news='Tech news', badge='TECH', more='Read more →', rel='Date', vid='Video', older='More stories', playb='▶ Play video')},
       'history': {'bg': dict(rev='История във видео', news='Истории', badge='ИСТОРИЯ', more='Към статията →', rel='Дата', vid='Видео', older='Още от архива', playb='▶ Пусни видеото'),
             'de': dict(rev='History im Video', news='Geschichten', badge='HISTORY', more='Zum Artikel →', rel='Datum', vid='Video', older='Mehr aus dem Archiv', playb='▶ Video abspielen'),
             'en': dict(rev='History on video', news='Stories', badge='HISTORY', more='Read more →', rel='Date', vid='Video', older='More from the archive', playb='▶ Play video')},
       'ai': {'bg': dict(rev='Видео на деня', news='Новини за ИИ', badge='ИИ', more='Към статията →', rel='Дата', vid='Видео', older='Предишни', playb='▶ Пусни видеото'),
             'de': dict(rev='KI-Videos des Tages', news='KI-News', badge='KI', more='Zum Artikel →', rel='Datum', vid='Video', older='Frühere Beiträge', playb='▶ Video abspielen'),
             'en': dict(rev="Today's AI videos", news='AI news', badge='AI', more='Read more →', rel='Date', vid='Video', older='Earlier stories', playb='▶ Play video')},
       'sport': {'bg': dict(rev='Акценти на деня', badge='СПОРТ', more='Към статията →', rel='Дата', vid='Видео', older='Предишни', playb='▶ Пусни видеото'),
                'de': dict(rev='Highlights des Tages', badge='SPORT', more='Zum Artikel →', rel='Datum', vid='Video', older='Frühere Beiträge', playb='▶ Video abspielen'),
                'en': dict(rev="Today's highlights", badge='SPORT', more='Read more →', rel='Date', vid='Video', older='Earlier stories', playb='▶ Play video')},
       'film': {'bg': dict(rev='Трейлъри на деня', badge='ТРЕЙЛЪР', more='Към статията →', rel='Премиера', devl='Режисьор:', vid='Трейлър', older='Предишни трейлъри'),
               'de': dict(rev='Trailer des Tages', badge='TRAILER', more='Zum Artikel →', rel='Kinostart', devl='Regie:', vid='Trailer', older='Frühere Trailer'),
               'en': dict(rev="Today's trailers", badge='TRAILER', more='Read more →', rel='Release', devl='Director:', vid='Trailer', older='Earlier trailers')},
       'auto': {'bg': dict(playb='▶ Пусни видеото', rev='Автомобили във видео', news='Авто новини', badge='АВТО', more='Към статията →', rel='Премиера', vid='Видео', older='Предишни статии'),
                'de': dict(playb='▶ Video abspielen', rev='Autos im Video', news='Auto-News', badge='AUTO', more='Zum Artikel →', rel='Premiere', vid='Video', older='Frühere Beiträge'),
                'en': dict(playb='▶ Play video', rev='Cars on video', news='Car news', badge='CARS', more='Read more →', rel='Premiere', vid='Video', older='Earlier stories')},
       'mode': {'bg': dict(playb='▶ Пусни видеото', rev='Мода във видео', news='Модни новини', badge='МОДА', more='Към статията →', rel='Дата', vid='Видео', older='Предишни статии'),
                'de': dict(playb='▶ Video abspielen', rev='Mode im Video', news='Mode-News', badge='MODE', more='Zum Artikel →', rel='Datum', vid='Video', older='Frühere Beiträge'),
                'en': dict(playb='▶ Play video', rev='Fashion on video', news='Fashion news', badge='FASHION', more='Read more →', rel='Date', vid='Video', older='Earlier stories')},
       'games': {'bg': dict(rev='Най-новите игри – ревюта', news='Гейм новини', older='Предишни ревюта и новини'),
                'de': dict(rev='Die neusten Spiele – Reviews', news='Game-News', older='Frühere Reviews & News'),
                'en': dict(rev='The latest games – reviews', news='Game news', older='Earlier reviews & news')},
       'musik': {'bg': dict(playb='▶ Пусни видеото', rev='Албуми на деня', badge='АЛБУМ', more='Към ревюто →', rel='Излиза', vid='Видео към сингъла', older='Предишни албуми', single='Сингъл'),
                'de': dict(playb='▶ Video abspielen', rev='Album-Reviews des Tages', badge='ALBUM', more='Zum Review →', rel='Release', vid='Video zur Single', older='Frühere Alben', single='Single'),
                'en': dict(playb='▶ Play video', rev="Today's album reviews", badge='ALBUM', more='Read the review →', rel='Release', vid='Single video', older='Earlier albums', single='Single')}}
GPU = {'bg': dict(rev='Ревюта на деня', news='Новини', older='Предишни ревюта', more='Към ревюто →', badge='РЕВЮ', pf='Платформи', rel='Излиза', dev='Студио', vid='Трейлър', single='Сингъл'),
       'de': dict(rev='Reviews des Tages', news='News', older='Frühere Reviews', more='Zum Review →', badge='REVIEW', pf='Plattformen', rel='Release', dev='Studio', vid='Trailer', single='Single'),
       'en': dict(rev="Today's reviews", news='News', older='Earlier reviews', more='Read the review →', badge='REVIEW', pf='Platforms', rel='Release', dev='Studio', vid='Trailer', single='Single')}
RVU = {'bg': dict(box='Оценка на критиката', avg='Среден рейтинг', pro='Плюсове', con='Минуси', fz='Обобщение', scores='Оценки', pf='Платформи', dev='Студио', rel='Излиза', note='Обобщение на публикуваните ревюта – с източници по-долу.'),
       'de': dict(box='Wertung der Kritik', avg='Kritiker-Schnitt', pro='Stärken', con='Schwächen', fz='Fazit der Kritik', scores='Wertungen', pf='Plattformen', dev='Studio', rel='Release', note='Zusammenfassung veröffentlichter Tests – Quellen unten.'),
       'en': dict(box="Critics' rating", avg='Critic average', pro='Pros', con='Cons', fz="Critics' verdict", scores='Scores', pf='Platforms', dev='Studio', rel='Release', note='Summary of published reviews – sources below.')}
def rv_ring(rv, cls=''):  # runde Wertungs-Plakette (0–100) aus rv.num, Farbe nach Höhe
    n = rv.get('num')
    if not isinstance(n, (int, float)): return ''
    n = max(0, min(100, int(round(n)))); c = '#22c55e' if n >= 80 else '#eab308' if n >= 65 else '#f97316'
    return (f'<div class="rv-ring{cls}" style="--p:{n};--rc:{c}" role="img" aria-label="{e(rv.get("agg", ""))} {n}/100"><b>{n}</b>'
            + (f'<small>{e(rv.get("agg", ""))}</small>' if rv.get('agg') else '') + '</div>')
def rv_list(rv, k, l, n=None):
    xs = (rv.get(k) or {}).get(l) or []
    return xs[:n] if n else xs
def rv_box(it, l):  # Review-Kasten im Artikel: Plakette, Einzelwertungen, Stärken/Schwächen, Fazit, Infos
    rv = it.get('rv') or {}
    if not (rv.get('num') or rv.get('pro') or rv.get('con') or rv.get('fz')): return ''
    R = RVU[l]; sc = rv.get('score', {}).get(l) if isinstance(rv.get('score'), dict) else rv.get('score')
    info = ''.join(f'<div><dt>{e(a)}</dt><dd>{e(b)}</dd></div>' for a, b in ((R['pf'], rv.get('pf')), (R['dev'], rv.get('dev')), (R['rel'], rv.get('rel'))) if b)
    pros = ''.join(f'<li>{e(x)}</li>' for x in rv_list(rv, 'pro', l)); cons = ''.join(f'<li>{e(x)}</li>' for x in rv_list(rv, 'con', l))
    fz = (rv.get('fz') or {}).get(l, '')
    return (f'<section class="rv-box" aria-label="{e(R["box"])}"><div class="rv-top">{rv_ring(rv)}<div class="rv-head"><h2>{e(R["box"])}</h2>'
            + (f'<p class="rv-sc"><span>{e(R["scores"])}:</span> {e(sc)}</p>' if sc else '') + (f'<dl class="rv-info">{info}</dl>' if info else '') + '</div></div>'
            + ((f'<div class="rv-pc"><div class="rv-pro"><h3>+ {e(R["pro"])}</h3><ul>{pros}</ul></div>' if pros else '<div class="rv-pc">') + (f'<div class="rv-con"><h3>– {e(R["con"])}</h3><ul>{cons}</ul></div>' if cons else '') + '</div>' if (pros or cons) else '')
            + (f'<div class="rv-fz"><h3>{e(R["fz"])}</h3><p>{e(fz)}</p></div>' if fz else '') + f'<p class="rv-note">{e(R["note"])}</p></section>')
def gp_slogan(l):  # Slogan rechts im Rubrik-Kopf (statt Datum)
    return '<span class="gp-slogan" aria-label="' + '. '.join(SLOGAN[l]) + '.">' + '<i aria-hidden="true"></i>'.join(SLOGAN[l]) + '</span>'
# ---- Musik-Sparte (seit 24.10.2026): Wochenplan der Kanäle, Rubriken, Songs der Woche, Tour-Radar, Release-Kalender
MUSIK = {}   # content/musik/releases.json, content/musik/songs.json
def load_musik():
    for n in ('releases', 'songs', 'collage', 'popfolk-stars', 'history-collage'):
        fp = os.path.join(HERE, 'content', 'musik', n + '.json')
        if os.path.exists(fp): MUSIK[n] = json.load(open(fp, encoding='utf-8'))
MPLAN = ['rockmetal', 'poprnb', 'electronic', 'filmclassic', 'folkroots', 'rueckblick', 'longread']   # Mo … So
RUB = {   # eigene Rubriken der Musik-Sparte (Feld "rub" im Item)
 'rueckblick': {'bg': ('Седмицата в музиката', 'Най-важното от седмицата във всички жанрове – всяка събота.'),
                'de': ('Wochenrückblick', 'Das Wichtigste der Woche aus allen Genres – jeden Samstag.'),
                'en': ('Week in review', 'The most important stories of the week across all genres – every Saturday.')},
 'longread': {'bg': ('Long Read', 'Интервюта, портрети и анализи на албуми – всяка неделя.'),
              'de': ('Long Read', 'Interviews, Porträts und Album-Einordnungen – jeden Sonntag.'),
              'en': ('Long read', 'Interviews, profiles and album deep dives – every Sunday.')},
 'studio': {'bg': ('От студиото', 'Композиторът Неди Джон Крос за филмовата музика: как работи един саундтрак.'),
            'de': ('Aus dem Studio', 'Komponist Nedy John Cross über Filmmusik: wie ein Score funktioniert.'),
            'en': ('From the studio', 'Composer Nedy John Cross on film music: how a score works.')},
 'buehne': {'bg': ('Някога на сцената', 'Спомени от турнетата през 90-те и срещи с големите имена на рока.'),
            'de': ('Damals auf der Bühne', 'Erinnerungen an Touren der 90er und Begegnungen mit den Großen des Rock.'),
            'en': ('Back on stage', 'Memories of 1990s tours and encounters with the greats of rock.')},
 'balkan': {'bg': ('Балкански звук', 'Музика от България и Югоизточна Европа – от фолк до метъл.'),
            'de': ('Balkan Sound', 'Musik aus Bulgarien und Südosteuropa – von Folk bis Metal.'),
            'en': ('Balkan Sound', 'Music from Bulgaria and South-East Europe – from folk to metal.')},
}
MZU = {'bg': dict(plan='Седмичен план', today='днес', days=['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Нд'], chan='Каналите', chn='{n} статии за 7 дни', rub='Само в TWN', newest='Последно:', songs='3 песни на седмицата', week='Седмица', tours='Тур-радар', rel='Календар на изданията', relnote='Според обявите на изпълнители и лейбъли към {d}; възможни са промени.', live='на живо', reissue='преиздание', single='сингъл', ep='EP', box='бокс сет', src='Източници', open='Към канала →', review='Към ревюто →', genres='Жанрове', mgsub='Новини · Класации · Турнета · Нови издания', allg='Всички жанрове', gempty='В категория „{g}“ скоро ще се появят първите материали на редакцията.', glatest='Най-новото от музиката'),
       'de': dict(plan='Wochenplan', today='heute', days=['Mo', 'Di', 'Mi', 'Do', 'Fr', 'Sa', 'So'], chan='Die Kanäle', chn='{n} Beiträge in 7 Tagen', rub='Nur bei TWN', newest='Zuletzt:', songs='3 Songs der Woche', week='Woche', tours='Tour-Radar', rel='Release-Kalender', relnote='Nach Ankündigungen von Künstlern und Labels, Stand {d}; Änderungen möglich.', live='Live', reissue='Neuauflage', single='Single', ep='EP', box='Box-Set', src='Quellen', open='Zum Kanal →', review='Zum Review →', genres='Genres', mgsub='News · Charts · Tourdaten · Releases', allg='Alle Genres', gempty='In der Kategorie „{g}“ erscheinen in Kürze die ersten Beiträge der Redaktion.', glatest='Neueste Musik-Meldungen'),
       'en': dict(plan='Weekly plan', today='today', days=['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'], chan='The channels', chn='{n} stories in 7 days', rub='Only on TWN', newest='Latest:', songs='3 songs of the week', week='Week', tours='Tour radar', rel='Release calendar', relnote='Based on artist and label announcements as of {d}; subject to change.', live='live', reissue='reissue', single='single', ep='EP', box='box set', src='Sources', open='Go to channel →', review='Read the review →', genres='Genres', mgsub='News · Charts · Tours · Releases', allg='All genres', gempty='The first stories in the “{g}” category will appear here soon.', glatest='Latest music news')}
def mplan_name(k, l): return SUB[l][k][0] if k in SUB[l] else RUB[k][l][0]
def mplan_url(k, l): return sub_url('musik', k, l) if k in SUB[l] else None
def musik_grid(l, cur=None):
    """TWN MUSIC: 21 Genres in 3 Reihen zu je 7 (Nedy 26.10.2026). Zähler = Beiträge der letzten 30 Ausgabetage."""
    Z = MZU[l]; pool = MUSIK.get('all') or []
    rows = ''
    for i, (lab, keys) in enumerate(MROWS):
        tiles = ''
        for k in keys:
            n = sum(1 for x in pool if k in m_genres(x))
            tiles += (f'<a class="mg{" on" if k == cur else ""}{" mg-0" if not n else ""}" href="{sub_url("musik", k, l)}"' + (' aria-current="page"' if k == cur else '') +
                      f'><b>{e(SUB[l][k][0])}</b>' + (f'<span>{n}</span>' if n else '') + '</a>')
        rows += f'<div class="mg-row mg-r{i + 1}"><h3>{i + 1:02d} — {e(lab[l])}</h3><div class="mg-tiles">{tiles}</div></div>'
    allc = ' on' if cur is None else ''
    C = (MUSIK.get('collage') or {}).get('photos') or []
    crl = (LX({'bg': 'Колаж в заглавието', 'de': 'Collage im Kopf', 'en': 'Header collage'})[l] + ': ' + ' · '.join(f'<a href="{e(x["page"])}" rel="noopener nofollow" target="_blank">{e(x["art"])}</a> ({e(x["lic"])})' for x in C)
           + LX({'bg': ' – Wikimedia Commons, изрязани и оцветени; колажът е под лиценз CC BY-SA 4.0', 'de': ' – Wikimedia Commons, zugeschnitten und eingefärbt; Collage unter CC BY-SA 4.0', 'en': ' – Wikimedia Commons, cropped and recoloured; collage licensed CC BY-SA 4.0'})[l]) if C else ''
    return (f'<section class="mg-wrap" aria-label="{e(Z["genres"])}"><div class="mg-head"><p class="mg-kick">TERRA WORLD NEWS</p><p class="mg-brand">MUSIC</p>'
            f'<p class="mg-sub">{e(Z["mgsub"])}</p><a class="mg-all{allc}" href="{sec_url("musik", l)}">{e(Z["allg"])}</a></div>{rows}' + (mh_banner(l) if cur != 'mhistory' else '')
            + (f'<p class="mg-cr">{crl}' + (f'<br>{mh_credit(l)}' if cur != 'mhistory' and mh_credit(l) else '') + '</p>' if crl else '') + '</section>')
def mhistory_teaser(l, pool):
    """Music History (31.10.2026): die 4 neuesten historischen Konzerte als Band auf der Musik-Startseite."""
    xs = sorted([x for x in pool if x.get('sub') == 'mhistory'], key=lambda x: (x['date'], x['time']), reverse=True)[:4]
    if not xs: return ''
    cards = ''.join(f'<article class="mh"><a href="{art_url(x, l)}"><div class="mh-img"' + (f' style="background-image:url({x["img"]["f"]})"' if x.get('img') else '') + '>' + ('<span class="mh-play">▶</span>' if x.get('yt') else '') + f'</div><h3>{e(x[l]["t"])}</h3></a></article>' for x in xs)
    return (f'<section class="mp-hist"><h2 class="gp-h">◷ {e(SUB[l]["mhistory"][0])} <a class="mh-all" href="{sub_url("musik", "mhistory", l)}">{e(LX({"bg": "Всички концерти →", "de": "Alle Konzerte →", "en": "All concerts →"})[l])}</a></h2>'
            f'<div class="mh-grid">{cards}</div></section>')
MHU = {'bg': dict(kick='TWN · Архив на рока', sub='Легендарни концерти · Интервюта · Истории', cta='Към архива →', conc='Легендарни концерти', iv='Интервюта', art='Истории и статии',
                  intro='Концертите, които написаха историята на рока и попа – пълни записи и моменти на живо от официални канали, с история, състав и сетлист. Всеки ден нови.', n='{n} концерта', vid='Видео', more='Към статията →', empty='Скоро тук.', cr='Колаж'),
       'de': dict(kick='TWN · Das Rock-Archiv', sub='Legendäre Konzerte · Interviews · Geschichten', cta='Ins Archiv →', conc='Legendäre Konzerte', iv='Interviews', art='Geschichten & Hintergründe',
                  intro='Die Konzerte, die Rock- und Popgeschichte geschrieben haben – Mitschnitte und Live-Momente von offiziellen Kanälen, mit Hintergrund, Besetzung und Setlist. Jeden Tag neu.', n='{n} Konzerte', vid='Video', more='Zum Artikel →', empty='Demnächst hier.', cr='Collage'),
       'en': dict(kick='TWN · The rock archive', sub='Legendary concerts · Interviews · Stories', cta='Enter the archive →', conc='Legendary concerts', iv='Interviews', art='Stories & background',
                  intro='The concerts that wrote rock and pop history – recordings and live moments from official channels, with background, line-up and setlist. New every day.', n='{n} concerts', vid='Video', more='Read more →', empty='Coming soon.', cr='Collage')}
FITU = {'bg': dict(kick='TWN · Фитнес', title='ФИТНЕС <span>И ДВИЖЕНИЕ</span>', sub='Тренировки · Мускули · Знания за тялото · Здраве', series='Треньорите обясняват', vid='Фитнес във видео', cr='Колаж'),
        'de': dict(kick='TWN · Fitness', title='FITNESS <span>& BEWEGUNG</span>', sub='Training · Muskelaufbau · Körperwissen · Gesundheit', series='Trainer erklären', vid='Fitness im Video', cr='Collage'),
        'en': dict(kick='TWN · Fitness', title='FITNESS <span>& MOVEMENT</span>', sub='Training · Muscle building · Body knowledge · Health', series='Trainers explain', vid='Fitness on video', cr='Collage')}
FITCAT = [   # Themengruppen (Feld "kl" → Schlüssel "fk" im Item)
 ('kraft', {'bg': 'Силови тренировки и мускули', 'de': 'Krafttraining & Muskelaufbau', 'en': 'Strength & muscle', 'es': 'Fuerza y músculo', 'tr': 'Kuvvet ve kas'}, {'bg': 'Упражнения, планове, растеж на мускулите, грешки', 'de': 'Übungen, Trainingspläne, Muskelwachstum, typische Fehler', 'en': 'Exercises, plans, muscle growth, common mistakes', 'es': 'Ejercicios, planes, crecimiento muscular, errores comunes', 'tr': 'Egzersizler, programlar, kas gelişimi, sık hatalar'}, '🏋'),
 ('koerper', {'bg': 'Знания за тялото и анатомия', 'de': 'Körperwissen & Anatomie', 'en': 'Body knowledge & anatomy', 'es': 'Conocer el cuerpo y anatomía', 'tr': 'Vücut bilgisi ve anatomi'}, {'bg': 'Мускули, стави, сухожилия, метаболизъм', 'de': 'Muskeln, Gelenke, Sehnen, Stoffwechsel', 'en': 'Muscles, joints, tendons, metabolism', 'es': 'Músculos, articulaciones, tendones, metabolismo', 'tr': 'Kaslar, eklemler, tendonlar, metabolizma'}, '🫀'),
 ('mobil', {'bg': 'Движение и мобилност', 'de': 'Bewegung & Mobilität', 'en': 'Movement & mobility', 'es': 'Movimiento y movilidad', 'tr': 'Hareket ve mobilite'}, {'bg': 'Гръб, гъвкавост, стойка, разтягане', 'de': 'Rücken, Beweglichkeit, Haltung, Dehnen', 'en': 'Back, flexibility, posture, stretching', 'es': 'Espalda, flexibilidad, postura, estiramientos', 'tr': 'Sırt, esneklik, duruş, esneme'}, '🤸'),
 ('trainer', {'bg': 'Треньорите обясняват', 'de': 'Trainer erklären', 'en': 'Trainers explain', 'es': 'Los entrenadores explican', 'tr': 'Antrenörler anlatıyor'}, {'bg': 'Видеоуроци, интервюта, демонстрации', 'de': 'Videoanleitungen, Interviews, Übungsdemos', 'en': 'Video guides, interviews, exercise demos', 'es': 'Guías en vídeo, entrevistas, demostraciones', 'tr': 'Video rehberler, röportajlar, egzersiz gösterimleri'}, '▶'),
 ('legenden', {'bg': 'Легендите на желязото', 'de': 'Legenden des Eisens', 'en': 'Iron legends', 'es': 'Leyendas del hierro', 'tr': 'Demirin efsaneleri'}, {'bg': 'Арнолд, Сталоун, Рони Колман – тренировки и интервюта', 'de': 'Arnold, Stallone, Ronnie Coleman – Training & Interviews', 'en': 'Arnold, Stallone, Ronnie Coleman – training & interviews', 'es': 'Arnold, Stallone, Ronnie Coleman – entrenamiento y entrevistas', 'tr': 'Arnold, Stallone, Ronnie Coleman – antrenman ve röportajlar'}, '★'),
 ('ernaehrung', {'bg': 'Хранене и възстановяване', 'de': 'Ernährung & Regeneration', 'en': 'Nutrition & recovery', 'es': 'Nutrición y recuperación', 'tr': 'Beslenme ve toparlanma'}, {'bg': 'Протеини, енергия, сън, възстановяване', 'de': 'Proteine, Energiebedarf, Schlaf, Regeneration', 'en': 'Protein, energy needs, sleep, recovery', 'es': 'Proteínas, energía, sueño, recuperación', 'tr': 'Protein, enerji ihtiyacı, uyku, toparlanma'}, '🥗'),
]
def fitness_block(l, its):
    """Fitness & Bewegung: Collage-Kopf mit Schriftzug, fünf Themenkacheln (Zähler) – darunter die normale Video-/Artikelliste."""
    F = FITU[l]
    try: C = json.load(open(os.path.join(HERE, 'content', 'leben', 'fitness-collage.json'), encoding='utf-8'))
    except (FileNotFoundError, ValueError): C = {}
    strip = (f'<div class="fxb-strip" aria-hidden="true"><img src="{C["f"]}" alt="" width="{C.get("w", 1600)}" height="{C.get("h", 440)}"><img src="{C["f"]}" alt="" width="{C.get("w", 1600)}" height="{C.get("h", 440)}"></div>') if C.get('f') else ''
    tiles = ''
    for key, nm, ds, ic in FITCAT:
        _in = lambda x: x.get('fk') == key or key in (x.get('fks') or [])   # "fks": zusätzliche Themengruppen (Nedy 31.10.2026: Videos auch in die Unterkategorien)
        n = sum(1 for x in its if _in(x))
        first = next((x for x in its if _in(x)), None)
        href = f' href="{art_url(first, l)}"' if first else ''
        tiles += f'<a class="fxt fxt-{key}"{href}><i>{ic}</i><b>{e(LX(nm)[l])}</b><span>{e(LX(ds)[l])}</span>' + (f'<em>{n}</em>' if n else '') + '</a>'
    cr = ''
    if C.get('photos'):
        cr = ('<p class="mg-cr fxb-cr">' + e(F['cr']) + ': ' + ' · '.join(f'<a href="{e(x["page"])}" rel="noopener nofollow" target="_blank">{e(x["art"])}</a> ({e(x["lic"])})' for x in C['photos'])
              + e(LX({'bg': ' – Wikimedia Commons, изрязани и оцветени; колажът е под лиценз CC BY-SA 4.0', 'de': ' – Wikimedia Commons, zugeschnitten und eingefärbt; Collage unter CC BY-SA 4.0', 'en': ' – Wikimedia Commons, cropped and recoloured; collage licensed CC BY-SA 4.0'})[l]) + '</p>')
    return (f'<section class="fxb">{strip}<div class="fxb-txt"><p class="fxb-kick"><span class="fxb-pulse"></span>{e(F["kick"])}</p><p class="fxb-title">{F["title"]}</p><p class="fxb-sub">{e(F["sub"])}</p>'
            f'<p class="fxb-series">▶ {e(F["series"])}</p></div></section>{cr}<div class="fxt-grid">{tiles}</div>')
HUBU = {   # Leben & Alltag (Allgemein) und Gesundheit im Fitness-Design (Nedy 31.10.2026)
 'leben': {'bg': dict(kick='TWN · Живот и ежедневие', title='ЖИВОТ <span>И ЕЖЕДНЕВИЕ</span>', sub='Здраве · Фитнес · Любов · Пари · Природа', series='Ексклузивно от редакцията'),
           'de': dict(kick='TWN · Leben & Alltag', title='LEBEN <span>& ALLTAG</span>', sub='Gesundheit · Fitness · Liebe · Geld · Natur', series='Exklusiv aus der Redaktion'),
           'en': dict(kick='TWN · Everyday life', title='EVERYDAY <span>LIFE</span>', sub='Health · Fitness · Love · Money · Nature', series='Exclusive from the newsroom'),
           'es': dict(kick='TWN · Vida cotidiana', title='VIDA <span>COTIDIANA</span>', sub='Salud · Fitness · Amor · Dinero · Naturaleza', series='Exclusivo de la redacción'),
           'tr': dict(kick='TWN · Günlük yaşam', title='GÜNLÜK <span>YAŞAM</span>', sub='Sağlık · Fitness · Aşk · Para · Doğa', series='Editörlükten özel')},
 'gesundheit': {'bg': dict(kick='TWN · Здраве', title='<span>ЗДРАВЕ</span>', sub='Медицина · Изследвания · Профилактика · Психика', series='Изследване на деня'),
           'de': dict(kick='TWN · Gesundheit', title='<span>GESUNDHEIT</span>', sub='Medizin · Forschung · Gehirn & Körper · Psyche', series='Studie des Tages'),
           'en': dict(kick='TWN · Health', title='<span>HEALTH</span>', sub='Medicine · Research · Prevention · Mind', series='Study of the day'),
           'es': dict(kick='TWN · Salud', title='<span>SALUD</span>', sub='Medicina · Investigación · Prevención · Mente', series='Estudio del día'),
           'tr': dict(kick='TWN · Sağlık', title='<span>SAĞLIK</span>', sub='Tıp · Araştırma · Önleme · Ruh sağlığı', series='Günün araştırması')}}
GESCAT = [   # Themengruppen Gesundheit – Zuordnung über "gk" oder den deutschen Kicker
 ('med', 'Medizin & Forschung', {'bg': 'Медицина и изследвания', 'de': 'Medizin & Forschung', 'en': 'Medicine & research', 'es': 'Medicina e investigación', 'tr': 'Tıp ve araştırma'}, {'bg': 'Нови изследвания, терапии, одобрения', 'de': 'Neue Studien, Therapien, Zulassungen', 'en': 'New studies, therapies, approvals', 'es': 'Nuevos estudios, terapias, aprobaciones', 'tr': 'Yeni araştırmalar, tedaviler, onaylar'}, '🔬'),
 ('vor', 'Vorsorge & Lebensstil', {'bg': 'Профилактика и начин на живот', 'de': 'Vorsorge & Lebensstil', 'en': 'Prevention & lifestyle', 'es': 'Prevención y estilo de vida', 'tr': 'Önleme ve yaşam tarzı'}, {'bg': 'Хранене, сън, ваксини, скрининг', 'de': 'Ernährung, Schlaf, Impfungen, Früherkennung', 'en': 'Diet, sleep, vaccines, screening', 'es': 'Alimentación, sueño, vacunas, cribado', 'tr': 'Beslenme, uyku, aşılar, tarama'}, '🥦'),
 ('psy', 'Psychische Gesundheit', {'bg': 'Психично здраве', 'de': 'Psychische Gesundheit', 'en': 'Mental health', 'es': 'Salud mental', 'tr': 'Ruh sağlığı'}, {'bg': 'Стрес, бърнаут, депресия, тревожност', 'de': 'Stress, Burnout, Depression, Angst', 'en': 'Stress, burnout, depression, anxiety', 'es': 'Estrés, burnout, depresión, ansiedad', 'tr': 'Stres, tükenmişlik, depresyon, kaygı'}, '🧠'),
 ('sys', 'Gesundheitssystem', {'bg': 'Здравеопазване', 'de': 'Gesundheitssystem', 'en': 'Health system', 'es': 'Sistema sanitario', 'tr': 'Sağlık sistemi'}, {'bg': 'НЗОК, болници, лекарства, реформи', 'de': 'Krankenkassen, Kliniken, Medikamente, Reformen', 'en': 'Insurers, hospitals, medicines, reforms', 'es': 'Seguros, hospitales, medicamentos, reformas', 'tr': 'Sigorta, hastaneler, ilaçlar, reformlar'}, '🏥'),
 ('video', None, {'bg': 'Здраве във видео', 'de': 'Gesundheit im Video', 'en': 'Health on video', 'es': 'Salud en vídeo', 'tr': 'Videoda sağlık'}, {'bg': 'Обяснения от клиники и институции', 'de': 'Erklärvideos von Kliniken und Behörden', 'en': 'Explainers from clinics and agencies', 'es': 'Explicaciones de clínicas e instituciones', 'tr': 'Klinik ve kurumlardan açıklamalar'}, '▶'),
 ('gehirn', 'Gehirn & Körper', {'bg': 'Мозък и тяло', 'de': 'Gehirn & Körper', 'en': 'Brain & body', 'es': 'Cerebro y cuerpo', 'tr': 'Beyin ve beden'}, {'bg': 'Анатомия, органи, нерви, функции на тялото', 'de': 'Anatomie, Organe, Nerven, Körperfunktionen', 'en': 'Anatomy, organs, nerves, body functions', 'es': 'Anatomía, órganos, nervios, funciones del cuerpo', 'tr': 'Anatomi, organlar, sinirler, vücut işlevleri'}, '🧬'),
]
LEBCAT = [   # Kacheln auf „Leben & Alltag – Allgemein“: Unterrubriken + Exklusiv-Artikel
 ('gesundheit', '🩺', {'bg': 'Медицина, профилактика, психично здраве', 'de': 'Medizin, Vorsorge, psychische Gesundheit', 'en': 'Medicine, prevention, mental health', 'es': 'Medicina, prevención, salud mental', 'tr': 'Tıp, önleme, ruh sağlığı'}),
 ('fitness', '🏋', {'bg': 'Тренировки, мускули, движение', 'de': 'Training, Muskelaufbau, Bewegung', 'en': 'Training, muscle, movement', 'es': 'Entrenamiento, músculo, movimiento', 'tr': 'Antrenman, kas, hareket'}),
 ('liebe', '❤', {'bg': 'Връзки, запознанства, истории', 'de': 'Beziehung, Kennenlernen, Erfahrungen', 'en': 'Relationships, dating, stories', 'es': 'Relaciones, citas, historias', 'tr': 'İlişkiler, tanışma, hikâyeler'}),
 ('ostwest', '⚖', {'bg': 'Цени, заплати, жилища: Изток срещу Запад', 'de': 'Preise, Löhne, Wohnen: Osteuropa gegen Westeuropa', 'en': 'Prices, wages, housing: Eastern vs Western Europe', 'es': 'Precios, salarios, vivienda: Este frente a Oeste', 'tr': 'Fiyatlar, maaşlar, konut: Doğu ve Batı Avrupa'}),
 ('guinness', '🏆', {'bg': 'Рекорди от цял свят във видео', 'de': 'Rekorde aus aller Welt im Video', 'en': 'Records from around the world on video', 'es': 'Récords de todo el mundo en vídeo', 'tr': 'Dünyadan rekorlar videoda'}),
 ('exklusiv', '✍', {'bg': 'Собствени статии на нашите автори', 'de': 'Eigene Artikel unserer Autorinnen und Autoren', 'en': 'Original articles by our writers', 'es': 'Artículos propios de nuestros autores', 'tr': 'Yazarlarımızın özgün makaleleri'}),
]
# Rubrik „Ost & West“ (Nedy 09.11.2026): Vergleiche Osteuropa – Westeuropa in Leben & Alltag
for _lg, _v in {'bg': ('Изток и Запад', 'iztok-i-zapad'), 'de': ('Ost & West', 'ost-west'), 'en': ('East & West', 'east-west'), 'es': ('Este y Oeste', 'este-oeste'), 'tr': ('Doğu ve Batı', 'dogu-bati'), 'it': ('Est e Ovest', 'est-ovest')}.items():
    if _lg in SUB: SUB[_lg]['ostwest'] = _v
SUB_DESC['ostwest'] = {'de': 'Ost & West: Preise, Löhne, Renten, Wohnen und Lebensqualität im Vergleich – Deutschland und Westeuropa gegen Bulgarien, Rumänien, Polen und Osteuropa. Mit Zahlen und Quellen.',
                       'bg': 'Изток и Запад: цени, заплати, пенсии, жилища и качество на живот в сравнение – Германия и Западна Европа срещу България, Румъния, Полша и Източна Европа. С цифри и източници.',
                       'en': 'East & West: prices, wages, pensions, housing and quality of life compared – Germany and Western Europe vs Bulgaria, Romania, Poland and Eastern Europe. With figures and sources.'}
def hub_block(l, kind, tiles):
    """Kopf im Fitness-Design (laufende Collage, Neon-Rahmen, großer Schriftzug) + Themenkacheln – für Leben-Allgemein und Gesundheit."""
    F = HUBU[kind][l] if l in HUBU[kind] else HUBU[kind]['en']
    try: C = json.load(open(os.path.join(HERE, 'content', 'leben', f'{kind}-collage.json'), encoding='utf-8'))
    except (FileNotFoundError, ValueError): C = {}
    strip = (f'<div class="fxb-strip" aria-hidden="true"><img src="{C["f"]}" alt="" width="{C.get("w", 1920)}" height="{C.get("h", 440)}"><img src="{C["f"]}" alt="" width="{C.get("w", 1920)}" height="{C.get("h", 440)}"></div>') if C.get('f') else ''
    cr = ''
    if C.get('photos'):
        cr = ('<p class="mg-cr fxb-cr">' + e(FITU[l]['cr']) + ': ' + ' · '.join(f'<a href="{e(x["page"])}" rel="noopener nofollow" target="_blank">{e(x["art"])}</a> ({e(x["lic"])})' for x in C['photos'])
              + e(LX({'bg': ' – Wikimedia Commons, изрязани и оцветени; колажът е под лиценз CC BY-SA 4.0', 'de': ' – Wikimedia Commons, zugeschnitten und eingefärbt; Collage unter CC BY-SA 4.0', 'en': ' – Wikimedia Commons, cropped and recoloured; collage licensed CC BY-SA 4.0'})[l]) + '</p>')
    return (f'<section class="fxb hub-{kind}">{strip}<div class="fxb-txt"><p class="fxb-kick"><span class="fxb-pulse"></span>{e(F["kick"])}</p><p class="fxb-title">{F["title"]}</p><p class="fxb-sub">{e(F["sub"])}</p>'
            f'<p class="fxb-series">▶ {e(F["series"])}</p></div></section>{cr}<div class="fxt-grid hubt-{kind}">{tiles}</div>')
def gesundheit_block(l, its):
    tiles = ''
    for key, kde, nm, ds, ic in GESCAT:
        if key == 'video': _in = lambda x: bool(x.get('yt'))
        else: _in = lambda x, k=key, d=kde: x.get('gk') == k or (x.get('kl') or {}).get('de') == d or k in (x.get('gks') or []) or (k == 'med' and bool(x.get('studie')))   # Studie des Tages zählt zu Medizin & Forschung (Nedy 31.10.2026)
        xs = [x for x in its if _in(x)]
        href = f' href="{art_url(xs[0], l)}"' if xs else ''
        tiles += f'<a class="fxt fxt-{key}"{href}><i>{ic}</i><b>{e(LX(nm)[l])}</b><span>{e(LX(ds)[l])}</span>' + (f'<em>{len(xs)}</em>' if xs else '') + '</a>'
    return hub_block(l, 'gesundheit', tiles)
def leben_block(l, its):
    tiles = ''
    for key, ic, ds in LEBCAT:
        if key == 'exklusiv':
            xs = [x for x in its if x.get('au')]
            href = f' href="{sub_url("leben", "xlebenexk", l)}"'
            nm = LX({'bg': 'TWN Ексклузивно', 'de': 'TWN Exklusiv', 'en': 'TWN Exclusive', 'es': 'TWN Exclusivo', 'tr': 'TWN Özel'})[l]
        else:
            xs = [x for x in its if x.get('sub') == key]
            href = f' href="{sub_url("leben", key, l)}"'; nm = SUB[l][key][0]
        tiles += f'<a class="fxt fxt-{key}"{href}><i>{ic}</i><b>{e(nm)}</b><span>{e(LX(ds)[l])}</span>' + (f'<em>{len(xs)}</em>' if xs else '') + '</a>'
    return hub_block(l, 'leben', tiles)
HUBU['mode'] = {'bg': dict(kick='TWN · Мода', title='<span>МОДА</span>', sub='Трендове · Дизайнери · Модни седмици · Стил', series='Мода във видео'),
 'de': dict(kick='TWN · Mode', title='<span>MODE</span>', sub='Trends · Designer · Fashion Weeks · Stil', series='Mode im Video'),
 'en': dict(kick='TWN · Fashion', title='<span>FASHION</span>', sub='Trends · Designers · Fashion weeks · Style', series='Fashion on video'),
 'es': dict(kick='TWN · Moda', title='<span>MODA</span>', sub='Tendencias · Diseñadores · Semanas de la moda · Estilo', series='Moda en vídeo'),
 'tr': dict(kick='TWN · Moda', title='<span>MODA</span>', sub='Trendler · Tasarımcılar · Moda haftaları · Stil', series='Videoda moda')}
HUBU['ki'] = {'bg': dict(kick='TWN · Технологии', title='<span>ТЕХНОЛОГИИ</span>', sub='ИИ · Космос · Чипове · Роботи · Наука', series='Технологии във видео'),
 'de': dict(kick='TWN · Technologie', title='<span>TECHNOLOGIE</span>', sub='KI · Raumfahrt · Chips · Roboter · Forschung', series='Tech im Video'),
 'en': dict(kick='TWN · Technology', title='<span>TECHNOLOGY</span>', sub='AI · Space · Chips · Robots · Research', series='Tech on video'),
 'es': dict(kick='TWN · Tecnología', title='<span>TECNOLOGÍA</span>', sub='IA · Espacio · Chips · Robots · Investigación', series='Tecnología en vídeo'),
 'tr': dict(kick='TWN · Teknoloji', title='<span>TEKNOLOJİ</span>', sub='Yapay zekâ · Uzay · Çipler · Robotlar · Araştırma', series='Videoda teknoloji')}
def _tile(l, key, ic, nm, ds, xs, href=None):
    if href is None: href = art_url(xs[0], l) if xs else ''
    return f'<a class="fxt fxt-{key}"' + (f' href="{href}"' if href else '') + f'><i>{ic}</i><b>{e(nm)}</b><span>{e(LX(ds)[l])}</span>' + (f'<em>{len(xs)}</em>' if xs else '') + '</a>'
def mode_block(l, its):
    D = {'imtrend': ('🔥', {'bg': 'Улична мода, сезонни трендове, визии', 'de': 'Streetstyle, Saisontrends, Looks', 'en': 'Street style, seasonal trends, looks', 'es': 'Estilo urbano, tendencias, looks', 'tr': 'Sokak stili, sezon trendleri, görünümler'}),
         'designer': ('✂', {'bg': 'Модни къщи, колекции, ревюта', 'de': 'Modehäuser, Kollektionen, Schauen', 'en': 'Fashion houses, collections, shows', 'es': 'Casas de moda, colecciones, desfiles', 'tr': 'Moda evleri, koleksiyonlar, defileler'}),
         'dessous': ('✦', {'bg': 'Марки, бельо, бранш', 'de': 'Marken, Wäsche, Branche', 'en': 'Brands, lingerie, industry', 'es': 'Marcas, lencería, sector', 'tr': 'Markalar, iç giyim, sektör'})}
    t = ''.join(_tile(l, k, D[k][0], SUB[l][k][0], D[k][1], [x for x in its if x.get('sub') == k], sub_url('mode', k, l)) for k in LSUBS['mode'] if k in D)
    t += _tile(l, 'video', '▶', LX({'bg': 'Мода във видео', 'de': 'Mode im Video', 'en': 'Fashion on video', 'es': 'Moda en vídeo', 'tr': 'Videoda moda'})[l], {'bg': 'Ревюта и модни къщи – официални канали', 'de': 'Schauen und Modehäuser – offizielle Kanäle', 'en': 'Shows and fashion houses, official channels', 'es': 'Desfiles y casas de moda, canales oficiales', 'tr': 'Defileler ve moda evleri, resmî kanallar'}, [x for x in its if x.get('yt')], sub_url('mode', 'xmodevid', l))
    t += _tile(l, 'news', '📰', LX({'bg': 'Модни новини', 'de': 'Mode-News', 'en': 'Fashion news', 'es': 'Noticias de moda', 'tr': 'Moda haberleri'})[l], {'bg': 'Бизнес, магазини, марки', 'de': 'Business, Läden, Marken', 'en': 'Business, stores, brands', 'es': 'Negocio, tiendas, marcas', 'tr': 'İş dünyası, mağazalar, markalar'}, [x for x in its if not x.get('yt')], sub_url('mode', 'xmodenews', l))
    t += _tile(l, 'exklusiv', '✍', LX({'bg': 'TWN Ексклузивно', 'de': 'TWN Exklusiv', 'en': 'TWN Exclusive', 'es': 'TWN Exclusivo', 'tr': 'TWN Özel'})[l], {'bg': 'Собствени статии на нашите автори', 'de': 'Eigene Artikel unserer Autorinnen und Autoren', 'en': 'Original articles by our writers', 'es': 'Artículos propios de nuestros autores', 'tr': 'Yazarlarımızın özgün makaleleri'}, [x for x in its if x.get('au')], sub_url('mode', 'xmodeexk', l))
    return hub_block(l, 'mode', t)
def ki_block(l, its, ai_its):
    def kw(x, words):
        if x.get('hk') or x.get('hks'): return False
        T = x.get('de') or x.get('en') or {}
        h = (str(T.get('t', '')) + ' ' + str(T.get('d', ''))).lower()
        return any(w in h for w in words)
    sec = ['cyber', 'hacker', 'sicherheitslücke', 'it-sicherheit', 'ransomware', 'datenleck', 'phishing', 'malware']
    sci = ['forsch', 'wissenschaft', 'studie', 'physik', 'quanten', 'labor', 'max-planck', 'mit-video', 'universität']
    rest = [x for x in its if x.get('sub') != 'raumfahrt']
    t = _tile(l, 'ai', '🤖', SEC[l]['ai'][0], {'bg': 'Модели, компании, регулация', 'de': 'Modelle, Firmen, Regulierung', 'en': 'Models, companies, regulation', 'es': 'Modelos, empresas, regulación', 'tr': 'Modeller, şirketler, düzenleme'}, ai_its, sec_url('ai', l))
    t += _tile(l, 'raumfahrt', '🚀', SUB[l]['raumfahrt'][0], {'bg': 'Ракети, сонди, телескопи', 'de': 'Raketen, Sonden, Teleskope', 'en': 'Rockets, probes, telescopes', 'es': 'Cohetes, sondas, telescopios', 'tr': 'Roketler, sondalar, teleskoplar'}, [x for x in its if x.get('sub') == 'raumfahrt'], sub_url('ki', 'raumfahrt', l))
    t += _tile(l, 'video', '▶', LX({'bg': 'Технологии във видео', 'de': 'Tech im Video', 'en': 'Tech on video', 'es': 'Tecnología en vídeo', 'tr': 'Videoda teknoloji'})[l], {'bg': 'Обяснено от институти и производители', 'de': 'Erklärt von Instituten und Herstellern', 'en': 'Explained by institutes and makers', 'es': 'Explicado por institutos y fabricantes', 'tr': 'Enstitü ve üreticilerden açıklamalar'}, [x for x in rest if x.get('yt')], sub_url('ki', 'xkivid', l))
    t += _tile(l, 'forschung', '🔬', LX({'bg': 'Наука и изследвания', 'de': 'Wissenschaft & Forschung', 'en': 'Science & research', 'es': 'Ciencia e investigación', 'tr': 'Bilim ve araştırma'})[l], {'bg': 'Квантови технологии, физика, лаборатории', 'de': 'Quanten, Physik, Labore', 'en': 'Quantum, physics, labs', 'es': 'Cuántica, física, laboratorios', 'tr': 'Kuantum, fizik, laboratuvarlar'}, [x for x in rest if x.get('hk') == 'forschung' or kw(x, sci)], sub_url('ki', 'kforschung', l))
    t += _tile(l, 'security', '🛡', LX({'bg': 'Киберсигурност', 'de': 'IT-Sicherheit', 'en': 'Cybersecurity', 'es': 'Ciberseguridad', 'tr': 'Siber güvenlik'})[l], {'bg': 'Атаки, пропуски, защита', 'de': 'Angriffe, Lücken, Schutz', 'en': 'Attacks, flaws, protection', 'es': 'Ataques, fallos, protección', 'tr': 'Saldırılar, açıklar, koruma'}, [x for x in rest if x.get('hk') == 'security' or kw(x, sec)], sub_url('ki', 'ksecurity', l))
    t += _tile(l, 'news', '📰', LX({'bg': 'Технологични новини', 'de': 'Tech-News', 'en': 'Tech news', 'es': 'Noticias tecnológicas', 'tr': 'Teknoloji haberleri'})[l], {'bg': 'Чипове, смартфони, мобилност, индустрия', 'de': 'Chips, Smartphones, Mobilität, Industrie', 'en': 'Chips, smartphones, mobility, industry', 'es': 'Chips, móviles, movilidad, industria', 'tr': 'Çipler, akıllı telefonlar, mobilite, sanayi'}, [x for x in rest if not x.get('yt')], sub_url('ki', 'xkinews', l))
    return hub_block(l, 'ki', t)
KWHUB = {   # Wirtschaft, Energie, Auto, Klima im Hub-Design (Nedy 31.10.2026) – Kacheln über Stichwörter in Titel/Teaser (DE/EN)
 'wirtschaft': ({'bg': dict(kick='TWN · Икономика', title='<span>ИКОНОМИКА</span>', sub='Пазари · Конюнктура · Търговия · Банки', series='Икономика във видео'), 'de': dict(kick='TWN · Wirtschaft', title='<span>WIRTSCHAFT</span>', sub='Märkte · Konjunktur · Handel · Banken', series='Wirtschaft im Video'), 'en': dict(kick='TWN · Economy', title='<span>ECONOMY</span>', sub='Markets · Economy · Trade · Banks', series='Economy on video'), 'es': dict(kick='TWN · Economía', title='<span>ECONOMÍA</span>', sub='Mercados · Coyuntura · Comercio · Bancos', series='Economía en vídeo'), 'tr': dict(kick='TWN · Ekonomi', title='<span>EKONOMİ</span>', sub='Piyasalar · Konjonktür · Ticaret · Bankalar', series='Videoda ekonomi')},
   [('maerkte', '📈', {'bg': 'Пазари и борси', 'de': 'Märkte & Börse', 'en': 'Markets & stocks', 'es': 'Mercados y bolsa', 'tr': 'Piyasalar ve borsa'}, {'bg': 'Акции, индекси, облигации', 'de': 'Aktien, Indizes, Anleihen', 'en': 'Stocks, indices, bonds', 'es': 'Acciones, índices, bonos', 'tr': 'Hisseler, endeksler, tahviller'}, ['börse', 'dax', 'aktie', 'anleihe', 'nasdaq', 'dow jones', 's&p', 'kurs', 'stock', 'shares', 'bond']),
    ('konjunktur', '📊', {'bg': 'Конюнктура и инфлация', 'de': 'Konjunktur & Inflation', 'en': 'Growth & inflation', 'es': 'Coyuntura e inflación', 'tr': 'Büyüme ve enflasyon'}, {'bg': 'БВП, цени, пазар на труда', 'de': 'BIP, Preise, Arbeitsmarkt', 'en': 'GDP, prices, jobs', 'es': 'PIB, precios, empleo', 'tr': 'GSYH, fiyatlar, istihdam'}, ['inflation', 'bip', 'wachstum', 'konjunktur', 'rezession', 'arbeitslos', 'einkaufsmanager', 'ifo', 'gdp', 'preise', 'schrumpft', 'wächst']),
    ('banken', '🏦', {'bg': 'Банки и централни банки', 'de': 'Banken & Notenbanken', 'en': 'Banks & central banks', 'es': 'Bancos y bancos centrales', 'tr': 'Bankalar ve merkez bankaları'}, {'bg': 'ЕЦБ, Фед, лихви, валути', 'de': 'EZB, Fed, Zinsen, Währungen', 'en': 'ECB, Fed, rates, currencies', 'es': 'BCE, Fed, tipos, divisas', 'tr': 'AMB, Fed, faiz, döviz'}, ['ezb', 'fed', 'notenbank', 'zins', 'leitzins', 'bank', 'währung', 'euro-einführung', 'ecb', 'central bank']),
    ('handel', '🚢', {'bg': 'Търговия и мита', 'de': 'Handel & Zölle', 'en': 'Trade & tariffs', 'es': 'Comercio y aranceles', 'tr': 'Ticaret ve gümrük'}, {'bg': 'Износ, внос, търговски спорове', 'de': 'Export, Import, Handelsstreit', 'en': 'Exports, imports, trade disputes', 'es': 'Exportaciones, importaciones, disputas', 'tr': 'İhracat, ithalat, ticaret anlaşmazlıkları'}, ['zoll', 'zölle', 'handel', 'export', 'import', 'lieferkette', 'tariff', 'trade']),
    ('bulgarien', '🇧🇬', {'bg': 'Икономика на България', 'de': 'Bulgariens Wirtschaft', 'en': 'Bulgaria’s economy', 'es': 'Economía de Bulgaria', 'tr': 'Bulgaristan ekonomisi'}, {'bg': 'Евро, заплати, инвестиции', 'de': 'Euro, Löhne, Investitionen', 'en': 'Euro, wages, investment', 'es': 'Euro, salarios, inversión', 'tr': 'Euro, ücretler, yatırım'}, ['bulgar', 'sofia', 'burgas', 'plowdiw', 'варна', 'warna']),
    ('video', '▶', {'bg': 'Икономика във видео', 'de': 'Wirtschaft im Video', 'en': 'Economy on video', 'es': 'Economía en vídeo', 'tr': 'Videoda ekonomi'}, {'bg': 'Обяснено от институции и медии', 'de': 'Erklärt von Institutionen und Sendern', 'en': 'Explained by institutions and broadcasters', 'es': 'Explicado por instituciones y medios', 'tr': 'Kurumlardan ve yayıncılardan'}, 'video')]),
 'energie': ({'bg': dict(kick='TWN · Енергия', title='<span>ЕНЕРГИЯ</span>', sub='Вятър · Слънце · Ток · Газ · Водород', series='Енергия във видео'), 'de': dict(kick='TWN · Energie', title='<span>ENERGIE</span>', sub='Wind · Solar · Strom · Gas · Wasserstoff', series='Energie im Video'), 'en': dict(kick='TWN · Energy', title='<span>ENERGY</span>', sub='Wind · Solar · Power · Gas · Hydrogen', series='Energy on video'), 'es': dict(kick='TWN · Energía', title='<span>ENERGÍA</span>', sub='Eólica · Solar · Electricidad · Gas · Hidrógeno', series='Energía en vídeo'), 'tr': dict(kick='TWN · Enerji', title='<span>ENERJİ</span>', sub='Rüzgâr · Güneş · Elektrik · Gaz · Hidrojen', series='Videoda enerji')},
   [('wind', '🌬', {'bg': 'Вятър и слънце', 'de': 'Wind & Solar', 'en': 'Wind & solar', 'es': 'Eólica y solar', 'tr': 'Rüzgâr ve güneş'}, {'bg': 'Паркове, офшор, фотоволтаици', 'de': 'Windparks, Offshore, Photovoltaik', 'en': 'Wind farms, offshore, PV', 'es': 'Parques eólicos, offshore, FV', 'tr': 'Rüzgâr çiftlikleri, açık deniz, GES'}, ['wind', 'solar', 'photovoltaik', 'erneuerbar', 'offshore', 'pv-', 'sonnen']),
    ('strom', '⚡', {'bg': 'Ток и мрежи', 'de': 'Strom & Netze', 'en': 'Power & grids', 'es': 'Electricidad y redes', 'tr': 'Elektrik ve şebekeler'}, {'bg': 'Цени, мрежи, сигурност на доставките', 'de': 'Preise, Netze, Versorgungssicherheit', 'en': 'Prices, grids, security of supply', 'es': 'Precios, redes, suministro', 'tr': 'Fiyatlar, şebekeler, arz güvenliği'}, ['strom', 'netz', 'umlage', 'kraftwerk', 'blackout', 'elektrizität']),
    ('gas', '🔥', {'bg': 'Газ и нефт', 'de': 'Gas & Öl', 'en': 'Gas & oil', 'es': 'Gas y petróleo', 'tr': 'Gaz ve petrol'}, {'bg': 'LNG, тръбопроводи, ОПЕК', 'de': 'LNG, Pipelines, OPEC', 'en': 'LNG, pipelines, OPEC', 'es': 'GNL, gasoductos, OPEP', 'tr': 'LNG, boru hatları, OPEC'}, ['gas', 'öl', 'lng', 'opec', 'pipeline', 'brent', 'erdöl', 'raffinerie']),
    ('speicher', '🔋', {'bg': 'Водород и съхранение', 'de': 'Wasserstoff & Speicher', 'en': 'Hydrogen & storage', 'es': 'Hidrógeno y almacenamiento', 'tr': 'Hidrojen ve depolama'}, {'bg': 'Батерии, електролиза, атом', 'de': 'Batterien, Elektrolyse, Kernkraft', 'en': 'Batteries, electrolysis, nuclear', 'es': 'Baterías, electrólisis, nuclear', 'tr': 'Bataryalar, elektroliz, nükleer'}, ['wasserstoff', 'speicher', 'batterie', 'elektroly', 'atom', 'kern', 'reaktor', 'akw']),
    ('video', '▶', {'bg': 'Енергия във видео', 'de': 'Energie im Video', 'en': 'Energy on video', 'es': 'Energía en vídeo', 'tr': 'Videoda enerji'}, {'bg': 'Технологии и проекти, обяснени', 'de': 'Technik und Projekte erklärt', 'en': 'Technology and projects explained', 'es': 'Tecnología y proyectos explicados', 'tr': 'Teknoloji ve projeler'}, 'video'),
    ('exklusiv', '✍', {'bg': 'TWN Ексклузивно', 'de': 'TWN Exklusiv', 'en': 'TWN Exclusive', 'es': 'TWN Exclusivo', 'tr': 'TWN Özel'}, {'bg': 'Собствени статии на нашите автори', 'de': 'Eigene Artikel unserer Autorinnen und Autoren', 'en': 'Original articles by our writers', 'es': 'Artículos propios de nuestros autores', 'tr': 'Yazarlarımızın özgün makaleleri'}, 'au')]),
 'auto': ({'bg': dict(kick='TWN · Авто', title='<span>АВТО</span>', sub='Премиери · Електромобили · Спортни коли · Бранш', series='Авто във видео'), 'de': dict(kick='TWN · Auto', title='<span>AUTO</span>', sub='Premieren · E-Autos · Sportwagen · Branche', series='Autos im Video'), 'en': dict(kick='TWN · Cars', title='<span>CARS</span>', sub='Premieres · EVs · Sports cars · Industry', series='Cars on video'), 'es': dict(kick='TWN · Motor', title='<span>MOTOR</span>', sub='Estrenos · Eléctricos · Deportivos · Sector', series='Coches en vídeo'), 'tr': dict(kick='TWN · Otomobil', title='<span>OTOMOBİL</span>', sub='Lansmanlar · Elektrikliler · Spor arabalar · Sektör', series='Videoda otomobil')},
   [('premiere', '✨', {'bg': 'Премиери и новости', 'de': 'Premieren & Neuheiten', 'en': 'Premieres & new models', 'es': 'Estrenos y novedades', 'tr': 'Lansmanlar ve yenilikler'}, {'bg': 'Нови модели, концепти, салони', 'de': 'Neue Modelle, Studien, Messen', 'en': 'New models, concepts, shows', 'es': 'Nuevos modelos, prototipos, salones', 'tr': 'Yeni modeller, konseptler, fuarlar'}, ['premiere', 'neu', 'vorgestellt', 'debüt', 'enthüllt', 'studie', 'concept', 'messe']),
    ('elektro', '🔌', {'bg': 'Електромобили', 'de': 'E-Autos', 'en': 'Electric cars', 'es': 'Coches eléctricos', 'tr': 'Elektrikli otomobiller'}, {'bg': 'Батерии, обхват, зареждане', 'de': 'Akku, Reichweite, Laden', 'en': 'Battery, range, charging', 'es': 'Batería, autonomía, carga', 'tr': 'Batarya, menzil, şarj'}, ['elektro', 'e-auto', 'akku', 'batterie', 'reichweite', 'lade', 'stromer', 'electric']),
    ('sport', '🏁', {'bg': 'Спортни и луксозни коли', 'de': 'Sportwagen & Luxus', 'en': 'Sports & luxury cars', 'es': 'Deportivos y lujo', 'tr': 'Spor ve lüks arabalar'}, {'bg': 'Ferrari, Porsche, Bugatti и др.', 'de': 'Ferrari, Porsche, Bugatti & Co.', 'en': 'Ferrari, Porsche, Bugatti & co.', 'es': 'Ferrari, Porsche, Bugatti y más', 'tr': 'Ferrari, Porsche, Bugatti vb.'}, ['ferrari', 'porsche', 'lamborghini', 'bugatti', 'mclaren', 'bentley', 'rolls', 'aston', 'maybach', 'koenigsegg', 'pagani', 'sportwagen', 'supersportler']),
    ('branche', '🏭', {'bg': 'Бранш и пазар', 'de': 'Branche & Markt', 'en': 'Industry & market', 'es': 'Sector y mercado', 'tr': 'Sektör ve pazar'}, {'bg': 'Продажби, заводи, работни места', 'de': 'Absatz, Werke, Arbeitsplätze', 'en': 'Sales, plants, jobs', 'es': 'Ventas, plantas, empleo', 'tr': 'Satışlar, fabrikalar, istihdam'}, ['absatz', 'werk', 'stellen', 'zulassung', 'gewinn', 'umsatz', 'zölle', 'zoll', 'quartal', 'produktion', 'arbeitsplätze']),
    ('tech', '🤖', {'bg': 'Технологии и автономно', 'de': 'Technik & autonomes Fahren', 'en': 'Tech & autonomous driving', 'es': 'Tecnología y conducción autónoma', 'tr': 'Teknoloji ve otonom sürüş'}, {'bg': 'Софтуер, асистенти, роботакси', 'de': 'Software, Assistenten, Robotaxis', 'en': 'Software, assistants, robotaxis', 'es': 'Software, asistentes, robotaxis', 'tr': 'Yazılım, asistanlar, robotaksiler'}, ['autonom', 'robotaxi', 'software', 'assistent', 'waymo', 'fahrerlos', 'sensor', 'chip']),
    ('video', '▶', {'bg': 'Авто във видео', 'de': 'Autos im Video', 'en': 'Cars on video', 'es': 'Coches en vídeo', 'tr': 'Videoda otomobil'}, {'bg': 'Официални видеа на производителите', 'de': 'Offizielle Videos der Hersteller', 'en': 'Official manufacturer videos', 'es': 'Vídeos oficiales de los fabricantes', 'tr': 'Üreticilerin resmî videoları'}, 'video')]),
 'klima': ({'bg': dict(kick='TWN · Климат', title='<span>КЛИМАТ</span>', sub='Време · Изследвания · Политика · Природа', series='Климат във видео'), 'de': dict(kick='TWN · Klima', title='<span>KLIMA</span>', sub='Wetter · Forschung · Politik · Natur', series='Klima im Video'), 'en': dict(kick='TWN · Climate', title='<span>CLIMATE</span>', sub='Weather · Research · Policy · Nature', series='Climate on video'), 'es': dict(kick='TWN · Clima', title='<span>CLIMA</span>', sub='Tiempo · Ciencia · Política · Naturaleza', series='Clima en vídeo'), 'tr': dict(kick='TWN · İklim', title='<span>İKLİM</span>', sub='Hava · Araştırma · Politika · Doğa', series='Videoda iklim')},
   [('extrem', '🌪', {'bg': 'Време и екстремни явления', 'de': 'Wetter & Extreme', 'en': 'Weather & extremes', 'es': 'Tiempo y extremos', 'tr': 'Hava ve aşırı olaylar'}, {'bg': 'Жеги, бури, наводнения, суша', 'de': 'Hitze, Stürme, Fluten, Dürre', 'en': 'Heat, storms, floods, drought', 'es': 'Calor, tormentas, inundaciones, sequía', 'tr': 'Sıcaklar, fırtınalar, seller, kuraklık'}, ['hitze', 'sturm', 'dürre', 'flut', 'hurrikan', 'unwetter', 'wetter', 'überschwemm', 'taifun', 'waldbrand', 'hochwasser', 'zyklon']),
    ('forschung', '🛰', {'bg': 'Изследвания и данни', 'de': 'Forschung & Daten', 'en': 'Research & data', 'es': 'Investigación y datos', 'tr': 'Araştırma ve veriler'}, {'bg': 'Температури, сателити, изследвания', 'de': 'Temperaturen, Satelliten, Studien', 'en': 'Temperatures, satellites, studies', 'es': 'Temperaturas, satélites, estudios', 'tr': 'Sıcaklıklar, uydular, araştırmalar'}, ['studie', 'forsch', 'copernicus', 'wmo', 'satellit', 'rekord', 'messung', 'daten', 'temperatur']),
    ('politik', '🏛', {'bg': 'Климатична политика', 'de': 'Klimapolitik', 'en': 'Climate policy', 'es': 'Política climática', 'tr': 'İklim politikası'}, {'bg': 'COP, цели, емисии, ЕС', 'de': 'COP, Ziele, Emissionen, EU', 'en': 'COP, targets, emissions, EU', 'es': 'COP, objetivos, emisiones, UE', 'tr': 'COP, hedefler, emisyonlar, AB'}, ['cop', 'klimaziel', 'klimaschutz', 'abkommen', 'emission', 'co2', 'klimagesetz', 'eu-kommission', 'klimakonferenz']),
    ('eis', '🧊', {'bg': 'Лед, океани, морета', 'de': 'Eis, Meere & Ozeane', 'en': 'Ice, seas & oceans', 'es': 'Hielo, mares y océanos', 'tr': 'Buz, denizler ve okyanuslar'}, {'bg': 'Ледници, полюси, морско равнище', 'de': 'Gletscher, Pole, Meeresspiegel', 'en': 'Glaciers, poles, sea level', 'es': 'Glaciares, polos, nivel del mar', 'tr': 'Buzullar, kutuplar, deniz seviyesi'}, ['gletscher', 'eis', 'arktis', 'antarktis', 'meer', 'ozean', 'koralle', 'meeresspiegel', 'polar']),
    ('natur', '🌳', {'bg': 'Природа и видове', 'de': 'Natur & Arten', 'en': 'Nature & species', 'es': 'Naturaleza y especies', 'tr': 'Doğa ve türler'}, {'bg': 'Гори, животни, биоразнообразие', 'de': 'Wälder, Tiere, Artenvielfalt', 'en': 'Forests, animals, biodiversity', 'es': 'Bosques, animales, biodiversidad', 'tr': 'Ormanlar, hayvanlar, biyoçeşitlilik'}, ['wald', 'wälder', 'art', 'tier', 'biodivers', 'moor', 'amazonas', 'regenwald', 'vogel']),
    ('video', '▶', {'bg': 'Климат във видео', 'de': 'Klima im Video', 'en': 'Climate on video', 'es': 'Clima en vídeo', 'tr': 'Videoda iklim'}, {'bg': 'Обяснено от NASA, ESA, DWD и др.', 'de': 'Erklärt von NASA, ESA, DWD & Co.', 'en': 'Explained by NASA, ESA, DWD & co.', 'es': 'Explicado por NASA, ESA, DWD y otros', 'tr': 'NASA, ESA, DWD vb. anlatıyor'}, 'video')]),
}
for _k, (_h, _t) in KWHUB.items(): HUBU[_k] = _h
KWHUB.update({   # Welt, Europa, Deutschland, Bulgarien im Hub-Design (Nedy 31.10.2026), kompakter Kopf
 'welt': ({'bg': {'kick': 'TWN · Свят', 'title': '<span>СВЯТ</span>', 'sub': 'Политика · Конфликти · Дипломация · Общество', 'series': 'Светът във видео'}, 'de': {'kick': 'TWN · Welt', 'title': '<span>WELT</span>', 'sub': 'Politik · Konflikte · Diplomatie · Gesellschaft', 'series': 'Welt im Video'}, 'en': {'kick': 'TWN · World', 'title': '<span>WORLD</span>', 'sub': 'Politics · Conflicts · Diplomacy · Society', 'series': 'World on video'}, 'es': {'kick': 'TWN · Mundo', 'title': '<span>MUNDO</span>', 'sub': 'Política · Conflictos · Diplomacia · Sociedad', 'series': 'El mundo en vídeo'}, 'tr': {'kick': 'TWN · Dünya', 'title': '<span>DÜNYA</span>', 'sub': 'Siyaset · Çatışmalar · Diplomasi · Toplum', 'series': 'Videoda dünya'}},
   [('usa', '🇺🇸', {'bg': 'САЩ и Америка', 'de': 'USA & Amerika', 'en': 'USA & the Americas', 'es': 'EE. UU. y América', 'tr': 'ABD ve Amerika'}, {'bg': 'Вашингтон, избори, Латинска Америка', 'de': 'Washington, Wahlen, Lateinamerika', 'en': 'Washington, elections, Latin America', 'es': 'Washington, elecciones, Latinoamérica', 'tr': 'Washington, seçimler, Latin Amerika'}, ['usa', 'washington', 'trump', 'midterm', 'kongress', 'senat', 'mexiko', 'kanada', 'brasilien', 'venezuela', 'argentin', 'white house']),
    ('nahost', '🕌', {'bg': 'Близкият изток', 'de': 'Nahost', 'en': 'Middle East', 'es': 'Oriente Medio', 'tr': 'Orta Doğu'}, {'bg': 'Израел, Газа, Иран, Персийския залив', 'de': 'Israel, Gaza, Iran, Golfstaaten', 'en': 'Israel, Gaza, Iran, Gulf states', 'es': 'Israel, Gaza, Irán, Golfo', 'tr': 'İsrail, Gazze, İran, Körfez'}, ['israel', 'gaza', 'iran', 'libanon', 'syrien', 'irak', 'saudi', 'katar', 'jemen', 'hamas', 'hisbollah', 'nahost', 'teheran', 'middle east']),
    ('ukraine', '🛡', {'bg': 'Украйна и Русия', 'de': 'Ukraine & Russland', 'en': 'Ukraine & Russia', 'es': 'Ucrania y Rusia', 'tr': 'Ukrayna ve Rusya'}, {'bg': 'Война, преговори, санкции', 'de': 'Krieg, Verhandlungen, Sanktionen', 'en': 'War, talks, sanctions', 'es': 'Guerra, negociaciones, sanciones', 'tr': 'Savaş, müzakereler, yaptırımlar'}, ['ukrain', 'russland', 'kreml', 'moskau', 'kiew', 'putin', 'selenskyj', 'russia', 'kyiv']),
    ('asien', '🌏', {'bg': 'Азия и Тихия океан', 'de': 'Asien & Pazifik', 'en': 'Asia & Pacific', 'es': 'Asia y Pacífico', 'tr': 'Asya ve Pasifik'}, {'bg': 'Китай, Индия, Япония, Корея', 'de': 'China, Indien, Japan, Korea', 'en': 'China, India, Japan, Korea', 'es': 'China, India, Japón, Corea', 'tr': 'Çin, Hindistan, Japonya, Kore'}, ['china', 'peking', 'indien', 'japan', 'korea', 'taiwan', 'pakistan', 'indonesien', 'philippinen', 'australien', 'vietnam', 'asien']),
    ('afrika', '🌍', {'bg': 'Африка', 'de': 'Afrika', 'en': 'Africa', 'es': 'África', 'tr': 'Afrika'}, {'bg': 'Политика, развитие, кризи', 'de': 'Politik, Entwicklung, Krisen', 'en': 'Politics, development, crises', 'es': 'Política, desarrollo, crisis', 'tr': 'Siyaset, kalkınma, krizler'}, ['afrika', 'nigeria', 'kenia', 'sudan', 'äthiopien', 'südafrika', 'kongo', 'uganda', 'sahel', 'mali', 'ägypten', 'africa']),
    ('video', '▶', {'bg': 'Светът във видео', 'de': 'Welt im Video', 'en': 'World on video', 'es': 'El mundo en vídeo', 'tr': 'Videoda dünya'}, {'bg': 'Официални канали на институции и медии', 'de': 'Offizielle Kanäle von Institutionen und Sendern', 'en': 'Official channels of institutions and broadcasters', 'es': 'Canales oficiales de instituciones y medios', 'tr': 'Kurum ve yayıncıların resmî kanalları'}, 'video')]),
 'europa': ({'bg': {'kick': 'TWN · Европа', 'title': '<span>ЕВРОПА</span>', 'sub': 'ЕС · Правителства · Избори · Сигурност', 'series': 'Европа във видео'}, 'de': {'kick': 'TWN · Europa', 'title': '<span>EUROPA</span>', 'sub': 'EU · Regierungen · Wahlen · Sicherheit', 'series': 'Europa im Video'}, 'en': {'kick': 'TWN · Europe', 'title': '<span>EUROPE</span>', 'sub': 'EU · Governments · Elections · Security', 'series': 'Europe on video'}, 'es': {'kick': 'TWN · Europa', 'title': '<span>EUROPA</span>', 'sub': 'UE · Gobiernos · Elecciones · Seguridad', 'series': 'Europa en vídeo'}, 'tr': {'kick': 'TWN · Avrupa', 'title': '<span>AVRUPA</span>', 'sub': 'AB · Hükümetler · Seçimler · Güvenlik', 'series': 'Videoda Avrupa'}},
   [('eu', '🇪🇺', {'bg': 'Политика на ЕС', 'de': 'EU-Politik', 'en': 'EU politics', 'es': 'Política de la UE', 'tr': 'AB siyaseti'}, {'bg': 'Комисия, Парламент, Съвет', 'de': 'Kommission, Parlament, Rat', 'en': 'Commission, Parliament, Council', 'es': 'Comisión, Parlamento, Consejo', 'tr': 'Komisyon, Parlamento, Konsey'}, ['eu-', 'eu ', 'brüssel', 'kommission', 'europaparlament', 'europäische union', 'von der leyen', 'eu-gipfel', 'brussels']),
    ('wahlen', '🗳', {'bg': 'Избори и правителства', 'de': 'Wahlen & Regierungen', 'en': 'Elections & governments', 'es': 'Elecciones y gobiernos', 'tr': 'Seçimler ve hükümetler'}, {'bg': 'Кабинети, коалиции, гласуване', 'de': 'Kabinette, Koalitionen, Abstimmungen', 'en': 'Cabinets, coalitions, votes', 'es': 'Gabinetes, coaliciones, votaciones', 'tr': 'Kabineler, koalisyonlar, oylamalar'}, ['wahl', 'regierung', 'premier', 'ministerpräsident', 'koalition', 'parlament', 'präsident', 'rücktritt', 'misstrauen']),
    ('sicherheit', '🛡', {'bg': 'Сигурност и отбрана', 'de': 'Sicherheit & Verteidigung', 'en': 'Security & defence', 'es': 'Seguridad y defensa', 'tr': 'Güvenlik ve savunma'}, {'bg': 'НАТО, армия, война в Украйна', 'de': 'NATO, Armee, Ukraine-Krieg', 'en': 'NATO, armed forces, Ukraine war', 'es': 'OTAN, ejército, guerra en Ucrania', 'tr': 'NATO, ordu, Ukrayna savaşı'}, ['nato', 'armee', 'verteidigung', 'militär', 'rüstung', 'drohne', 'ukrain', 'russland', 'soldat']),
    ('wirtschaft', '💶', {'bg': 'Икономика и еврото', 'de': 'Wirtschaft & Euro', 'en': 'Economy & euro', 'es': 'Economía y euro', 'tr': 'Ekonomi ve euro'}, {'bg': 'Растеж, инфлация, ЕЦБ', 'de': 'Wachstum, Inflation, EZB', 'en': 'Growth, inflation, ECB', 'es': 'Crecimiento, inflación, BCE', 'tr': 'Büyüme, enflasyon, AMB'}, ['euro', 'inflation', 'ezb', 'wachstum', 'wirtschaft', 'haushalt', 'schulden', 'eurozone']),
    ('gesellschaft', '👥', {'bg': 'Общество и миграция', 'de': 'Gesellschaft & Migration', 'en': 'Society & migration', 'es': 'Sociedad y migración', 'tr': 'Toplum ve göç'}, {'bg': 'Протести, граници, права', 'de': 'Proteste, Grenzen, Rechte', 'en': 'Protests, borders, rights', 'es': 'Protestas, fronteras, derechos', 'tr': 'Protestolar, sınırlar, haklar'}, ['protest', 'migration', 'grenze', 'asyl', 'demonstr', 'streik', 'flüchtling', 'gericht']),
    ('video', '▶', {'bg': 'Европа във видео', 'de': 'Europa im Video', 'en': 'Europe on video', 'es': 'Europa en vídeo', 'tr': 'Videoda Avrupa'}, {'bg': 'Официални канали на институции и медии', 'de': 'Offizielle Kanäle von Institutionen und Sendern', 'en': 'Official channels of institutions and broadcasters', 'es': 'Canales oficiales de instituciones y medios', 'tr': 'Kurum ve yayıncıların resmî kanalları'}, 'video')]),
 'deutschland': ({'bg': {'kick': 'TWN · Германия', 'title': '<span>ГЕРМАНИЯ</span>', 'sub': 'Политика · Икономика · Регионите · Общество', 'series': 'Германия във видео'}, 'de': {'kick': 'TWN · Deutschland', 'title': '<span>DEUTSCHLAND</span>', 'sub': 'Politik · Wirtschaft · Regionen · Gesellschaft', 'series': 'Deutschland im Video'}, 'en': {'kick': 'TWN · Germany', 'title': '<span>GERMANY</span>', 'sub': 'Politics · Economy · Regions · Society', 'series': 'Germany on video'}, 'es': {'kick': 'TWN · Alemania', 'title': '<span>ALEMANIA</span>', 'sub': 'Política · Economía · Regiones · Sociedad', 'series': 'Alemania en vídeo'}, 'tr': {'kick': 'TWN · Almanya', 'title': '<span>ALMANYA</span>', 'sub': 'Siyaset · Ekonomi · Bölgeler · Toplum', 'series': 'Videoda Almanya'}},
   [('bund', '🏛', {'bg': 'Федерална политика', 'de': 'Bundespolitik', 'en': 'Federal politics', 'es': 'Política federal', 'tr': 'Federal siyaset'}, {'bg': 'Бундестаг, правителство, партии', 'de': 'Bundestag, Regierung, Parteien', 'en': 'Bundestag, government, parties', 'es': 'Bundestag, gobierno, partidos', 'tr': 'Federal Meclis, hükümet, partiler'}, ['bundestag', 'bundesregierung', 'kanzler', 'merz', 'koalition', 'cdu', 'spd', 'afd', 'grüne', 'linke', 'fdp', 'csu', 'minister']),
    ('berlin', '🐻', None, {'bg': 'Столицата: политика, град, култура', 'de': 'Hauptstadt: Politik, Stadt, Kultur', 'en': 'Capital: politics, city, culture', 'es': 'Capital: política, ciudad, cultura', 'tr': 'Başkent: siyaset, şehir, kültür'}, ('sub', 'berlin')),
    ('oberfranken', '🏰', None, {'bg': 'Байройт, Бамберг и региона', 'de': 'Bayreuth, Bamberg und die Region', 'en': 'Bayreuth, Bamberg and the region', 'es': 'Bayreuth, Bamberg y la región', 'tr': 'Bayreuth, Bamberg ve bölge'}, ('sub', 'oberfranken')),
    ('wirtschaft', '🏭', {'bg': 'Икономика и труд', 'de': 'Wirtschaft & Arbeit', 'en': 'Economy & jobs', 'es': 'Economía y empleo', 'tr': 'Ekonomi ve istihdam'}, {'bg': 'Индустрия, работни места, цени', 'de': 'Industrie, Jobs, Preise', 'en': 'Industry, jobs, prices', 'es': 'Industria, empleo, precios', 'tr': 'Sanayi, işler, fiyatlar'}, ['wirtschaft', 'arbeitsmarkt', 'arbeitslos', 'inflation', 'industrie', 'stellen', 'insolvenz', 'preise', 'tarif', 'streik']),
    ('laender', '🗺', {'bg': 'Провинции и градове', 'de': 'Länder & Städte', 'en': 'States & cities', 'es': 'Estados federados y ciudades', 'tr': 'Eyaletler ve şehirler'}, {'bg': 'От Хамбург до Бавария', 'de': 'Von Hamburg bis Bayern', 'en': 'From Hamburg to Bavaria', 'es': 'De Hamburgo a Baviera', 'tr': 'Hamburg’dan Bavyera’ya'}, ['hamburg', 'münchen', 'bayern', 'köln', 'sachsen', 'thüringen', 'brandenburg', 'niedersachsen', 'hessen', 'nrw', 'baden-württemberg', 'magdeburg', 'dresden', 'leipzig']),
    ('video', '▶', {'bg': 'Германия във видео', 'de': 'Deutschland im Video', 'en': 'Germany on video', 'es': 'Alemania en vídeo', 'tr': 'Videoda Almanya'}, {'bg': 'Официални канали на институции и медии', 'de': 'Offizielle Kanäle von Institutionen und Sendern', 'en': 'Official channels of institutions and broadcasters', 'es': 'Canales oficiales de instituciones y medios', 'tr': 'Kurum ve yayıncıların resmî kanalları'}, 'video')]),
 'bulgarien': ({'bg': {'kick': 'TWN · България', 'title': '<span>БЪЛГАРИЯ</span>', 'sub': 'Политика · Икономика · Регионите · Черно море', 'series': 'България във видео'}, 'de': {'kick': 'TWN · Bulgarien', 'title': '<span>BULGARIEN</span>', 'sub': 'Politik · Wirtschaft · Regionen · Schwarzes Meer', 'series': 'Bulgarien im Video'}, 'en': {'kick': 'TWN · Bulgaria', 'title': '<span>BULGARIA</span>', 'sub': 'Politics · Economy · Regions · Black Sea', 'series': 'Bulgaria on video'}, 'es': {'kick': 'TWN · Bulgaria', 'title': '<span>BULGARIA</span>', 'sub': 'Política · Economía · Regiones · Mar Negro', 'series': 'Bulgaria en vídeo'}, 'tr': {'kick': 'TWN · Bulgaristan', 'title': '<span>BULGARİSTAN</span>', 'sub': 'Siyaset · Ekonomi · Bölgeler · Karadeniz', 'series': 'Videoda Bulgaristan'}},
   [('politik', '🏛', {'bg': 'Политика и избори', 'de': 'Politik & Wahlen', 'en': 'Politics & elections', 'es': 'Política y elecciones', 'tr': 'Siyaset ve seçimler'}, {'bg': 'Парламент, правителство, президент', 'de': 'Parlament, Regierung, Präsident', 'en': 'Parliament, government, president', 'es': 'Parlamento, gobierno, presidente', 'tr': 'Parlamento, hükümet, cumhurbaşkanı'}, ['wahl', 'regierung', 'parlament', 'präsident', 'partei', 'koalition', 'minister', 'premier', 'stichwahl']),
    ('wirtschaft', '💶', {'bg': 'Икономика и еврото', 'de': 'Wirtschaft & Euro', 'en': 'Economy & euro', 'es': 'Economía y euro', 'tr': 'Ekonomi ve euro'}, {'bg': 'Цени, заплати, инвестиции', 'de': 'Preise, Löhne, Investitionen', 'en': 'Prices, wages, investment', 'es': 'Precios, salarios, inversión', 'tr': 'Fiyatlar, ücretler, yatırım'}, ['euro', 'lohn', 'löhne', 'preise', 'inflation', 'wirtschaft', 'investition', 'mindestlohn', 'haushalt', 'steuer']),
    ('justiz', '⚖', {'bg': 'Правосъдие и корупция', 'de': 'Justiz & Korruption', 'en': 'Justice & corruption', 'es': 'Justicia y corrupción', 'tr': 'Yargı ve yolsuzluk'}, {'bg': 'Съдилища, прокуратура, разследвания', 'de': 'Gerichte, Staatsanwaltschaft, Ermittlungen', 'en': 'Courts, prosecutors, investigations', 'es': 'Tribunales, fiscalía, investigaciones', 'tr': 'Mahkemeler, savcılık, soruşturmalar'}, ['gericht', 'staatsanwalt', 'korruption', 'justiz', 'richter', 'ermittl', 'anklage', 'festgenommen', 'prozess']),
    ('regionen', '🗺', {'bg': 'София и регионите', 'de': 'Sofia & Regionen', 'en': 'Sofia & regions', 'es': 'Sofía y regiones', 'tr': 'Sofya ve bölgeler'}, {'bg': 'Пловдив, Варна, Бургас и др.', 'de': 'Plowdiw, Warna, Burgas & Co.', 'en': 'Plovdiv, Varna, Burgas & more', 'es': 'Plovdiv, Varna, Burgas y más', 'tr': 'Filibe, Varna, Burgaz vb.'}, ['sofia', 'plowdiw', 'plovdiv', 'warna', 'varna', 'burgas', 'russe', 'ruse', 'stara sagora', 'pasardschik', 'batak', 'blagoewgrad', 'schumen']),
    ('meer', '🌊', {'bg': 'Черно море и туризъм', 'de': 'Schwarzes Meer & Tourismus', 'en': 'Black Sea & tourism', 'es': 'Mar Negro y turismo', 'tr': 'Karadeniz ve turizm'}, {'bg': 'Курорти, пристанища, природа', 'de': 'Urlaubsorte, Häfen, Natur', 'en': 'Resorts, ports, nature', 'es': 'Balnearios, puertos, naturaleza', 'tr': 'Tatil yerleri, limanlar, doğa'}, ['schwarzes meer', 'schwarzmeer', 'tourismus', 'hafen', 'küste', 'strand', 'urlaub', 'black sea', 'kaliakra']),
    ('tradition', '⛪', {'bg': 'Традиции и религия', 'de': 'Tradition & Religion', 'en': 'Tradition & religion', 'es': 'Tradición y religión', 'tr': 'Gelenek ve din'}, {'bg': 'Празници, светци, обичаи', 'de': 'Feiertage, Heilige, Bräuche', 'en': 'Feast days, saints, customs', 'es': 'Fiestas, santos, costumbres', 'tr': 'Bayramlar, azizler, gelenekler'}, ['heilige', 'namenstag', 'feiertag', 'brauch', 'bräuche', 'tradition', 'kirche', 'kloster', 'patriarch', 'religion']),   # Nedy 04.12.2026
    ('video', '▶', {'bg': 'България във видео', 'de': 'Bulgarien im Video', 'en': 'Bulgaria on video', 'es': 'Bulgaria en vídeo', 'tr': 'Videoda Bulgaristan'}, {'bg': 'Официални канали на институции и медии', 'de': 'Offizielle Kanäle von Institutionen und Sendern', 'en': 'Official channels of institutions and broadcasters', 'es': 'Canales oficiales de instituciones y medios', 'tr': 'Kurum ve yayıncıların resmî kanalları'}, 'video')]),
})
for _k in ('welt', 'europa', 'deutschland', 'bulgarien'): HUBU[_k] = KWHUB[_k][0]
DEVIRT = {'debund': 'bund', 'dewirtschaft': 'wirtschaft', 'delaender': 'laender'}   # Deutschland-Unterpunkte aus Themenkacheln (Nedy 31.10.2026)
DEVSEC = {k: 'deutschland' for k in DEVIRT}
for _sec, _lst in {'welt': [('wusa', 'usa'), ('wnahost', 'nahost'), ('wukraine', 'ukraine'), ('wasien', 'asien'), ('wafrika', 'afrika')], 'europa': [('eueu', 'eu'), ('euwahlen', 'wahlen'), ('eusicher', 'sicherheit'), ('euwirt', 'wirtschaft'), ('eugesell', 'gesellschaft')], 'bulgarien': [('bgpolitik', 'politik'), ('bgwirt', 'wirtschaft'), ('bgjustiz', 'justiz'), ('bgregion', 'regionen'), ('bgmeer', 'meer'), ('bgtradition', 'tradition')]}.items():   # Welt, Europa, Bulgarien ebenso (Nedy 31.10.2026)
    for _k, _tk in _lst: DEVIRT[_k] = _tk; DEVSEC[_k] = _sec
for _lg, _d in {'bg': {'wusa': ('САЩ и Америка', 'sasht-i-amerika'), 'wnahost': ('Близкият изток', 'blizkiyat-iztok'), 'wukraine': ('Украйна и Русия', 'ukrayna-i-rusiya'), 'wasien': ('Азия и Тихия океан', 'aziya-i-tihiya-okean'), 'wafrika': ('Африка', 'afrika'), 'eueu': ('Политика на ЕС', 'politika-na-es'), 'euwahlen': ('Избори и правителства', 'izbori-i-pravitelstva'), 'eusicher': ('Сигурност и отбрана', 'sigurnost-i-otbrana'), 'euwirt': ('Икономика и еврото', 'ikonomika-i-evroto'), 'eugesell': ('Общество и миграция', 'obshtestvo-i-migratsiya'), 'bgpolitik': ('Политика и избори', 'politika-i-izbori'), 'bgwirt': ('Икономика и еврото', 'ikonomika-i-evroto'), 'bgjustiz': ('Правосъдие и корупция', 'pravosadie-i-koruptsiya'), 'bgregion': ('София и регионите', 'sofiya-i-regionite'), 'bgmeer': ('Черно море и туризъм', 'cherno-more-i-turizam'), 'bgtradition': ('Традиции и религия', 'traditsii-i-religiya')}, 'de': {'wusa': ('USA & Amerika', 'usa-amerika'), 'wnahost': ('Nahost', 'nahost'), 'wukraine': ('Ukraine & Russland', 'ukraine-russland'), 'wasien': ('Asien & Pazifik', 'asien-pazifik'), 'wafrika': ('Afrika', 'afrika'), 'eueu': ('EU-Politik', 'eu-politik'), 'euwahlen': ('Wahlen & Regierungen', 'wahlen-regierungen'), 'eusicher': ('Sicherheit & Verteidigung', 'sicherheit-verteidigung'), 'euwirt': ('Wirtschaft & Euro', 'wirtschaft-euro'), 'eugesell': ('Gesellschaft & Migration', 'gesellschaft-migration'), 'bgpolitik': ('Politik & Wahlen', 'politik-wahlen'), 'bgwirt': ('Wirtschaft & Euro', 'wirtschaft-euro'), 'bgjustiz': ('Justiz & Korruption', 'justiz-korruption'), 'bgregion': ('Sofia & Regionen', 'sofia-regionen'), 'bgmeer': ('Schwarzes Meer & Tourismus', 'schwarzes-meer-tourismus'), 'bgtradition': ('Tradition & Religion', 'tradition-religion')}, 'en': {'wusa': ('USA & the Americas', 'usa-the-americas'), 'wnahost': ('Middle East', 'middle-east'), 'wukraine': ('Ukraine & Russia', 'ukraine-russia'), 'wasien': ('Asia & Pacific', 'asia-pacific'), 'wafrika': ('Africa', 'africa'), 'eueu': ('EU politics', 'eu-politics'), 'euwahlen': ('Elections & governments', 'elections-governments'), 'eusicher': ('Security & defence', 'security-defence'), 'euwirt': ('Economy & euro', 'economy-euro'), 'eugesell': ('Society & migration', 'society-migration'), 'bgpolitik': ('Politics & elections', 'politics-elections'), 'bgwirt': ('Economy & euro', 'economy-euro'), 'bgjustiz': ('Justice & corruption', 'justice-corruption'), 'bgregion': ('Sofia & regions', 'sofia-regions'), 'bgmeer': ('Black Sea & tourism', 'black-sea-tourism'), 'bgtradition': ('Tradition & religion', 'tradition-religion')}, 'es': {'wusa': ('EE. UU. y América', 'ee-uu-y-america'), 'wnahost': ('Oriente Medio', 'oriente-medio'), 'wukraine': ('Ucrania y Rusia', 'ucrania-y-rusia'), 'wasien': ('Asia y Pacífico', 'asia-y-pacifico'), 'wafrika': ('África', 'africa'), 'eueu': ('Política de la UE', 'politica-de-la-ue'), 'euwahlen': ('Elecciones y gobiernos', 'elecciones-y-gobiernos'), 'eusicher': ('Seguridad y defensa', 'seguridad-y-defensa'), 'euwirt': ('Economía y euro', 'economia-y-euro'), 'eugesell': ('Sociedad y migración', 'sociedad-y-migracion'), 'bgpolitik': ('Política y elecciones', 'politica-y-elecciones'), 'bgwirt': ('Economía y euro', 'economia-y-euro'), 'bgjustiz': ('Justicia y corrupción', 'justicia-y-corrupcion'), 'bgregion': ('Sofía y regiones', 'sofia-y-regiones'), 'bgmeer': ('Mar Negro y turismo', 'mar-negro-y-turismo')}, 'tr': {'wusa': ('ABD ve Amerika', 'abd-ve-amerika'), 'wnahost': ('Orta Doğu', 'orta-dogu'), 'wukraine': ('Ukrayna ve Rusya', 'ukrayna-ve-rusya'), 'wasien': ('Asya ve Pasifik', 'asya-ve-pasifik'), 'wafrika': ('Afrika', 'afrika'), 'eueu': ('AB siyaseti', 'ab-siyaseti'), 'euwahlen': ('Seçimler ve hükümetler', 'secimler-ve-hukumetler'), 'eusicher': ('Güvenlik ve savunma', 'guvenlik-ve-savunma'), 'euwirt': ('Ekonomi ve euro', 'ekonomi-ve-euro'), 'eugesell': ('Toplum ve göç', 'toplum-ve-goc'), 'bgpolitik': ('Siyaset ve seçimler', 'siyaset-ve-secimler'), 'bgwirt': ('Ekonomi ve euro', 'ekonomi-ve-euro'), 'bgjustiz': ('Yargı ve yolsuzluk', 'yargi-ve-yolsuzluk'), 'bgregion': ('Sofya ve bölgeler', 'sofya-ve-bolgeler'), 'bgmeer': ('Karadeniz ve turizm', 'karadeniz-ve-turizm')}}.items():
    if _lg in ('es', 'tr'): continue   # ES/TR kommen über i18n/ui_tr_es.json
    SUB.setdefault(_lg, {}).update({_k: tuple(_v) for _k, _v in _d.items()})
for _sec, _lst in {'wirtschaft': [('wimaerkte', 'maerkte'), ('wikonj', 'konjunktur'), ('wibanken', 'banken'), ('wihandel', 'handel'), ('wibg', 'bulgarien')], 'energie': [('enwind', 'wind'), ('enstrom', 'strom'), ('engas', 'gas'), ('enspeicher', 'speicher')], 'ki': [('kforschung', 'forschung'), ('ksecurity', 'security')]}.items():   # Wirtschaft, Energie, Technologie ebenso (Nedy 31.10.2026)
    for _k, _tk in _lst: DEVIRT[_k] = _tk; DEVSEC[_k] = _sec
for _lg, _d in {'bg': {'wimaerkte': ('Пазари и борси', 'pazari-i-borsi'), 'wikonj': ('Конюнктура и инфлация', 'konyunktura-i-inflatsiya'), 'wibanken': ('Банки и централни банки', 'banki-i-tsentralni-banki'), 'wihandel': ('Търговия и мита', 'targoviya-i-mita'), 'wibg': ('Икономика на България', 'ikonomika-na-balgariya'), 'enwind': ('Вятър и слънце', 'vyatar-i-slantse'), 'enstrom': ('Ток и мрежи', 'tok-i-mrezhi'), 'engas': ('Газ и нефт', 'gaz-i-neft'), 'enspeicher': ('Водород и съхранение', 'vodorod-i-sahranenie'), 'kforschung': ('Наука и изследвания', 'nauka-i-izsledvaniya'), 'ksecurity': ('Киберсигурност', 'kibersigurnost')}, 'de': {'wimaerkte': ('Märkte & Börse', 'maerkte-boerse'), 'wikonj': ('Konjunktur & Inflation', 'konjunktur-inflation'), 'wibanken': ('Banken & Notenbanken', 'banken-notenbanken'), 'wihandel': ('Handel & Zölle', 'handel-zoelle'), 'wibg': ('Bulgariens Wirtschaft', 'bulgariens-wirtschaft'), 'enwind': ('Wind & Solar', 'wind-solar'), 'enstrom': ('Strom & Netze', 'strom-netze'), 'engas': ('Gas & Öl', 'gas-oel'), 'enspeicher': ('Wasserstoff & Speicher', 'wasserstoff-speicher'), 'kforschung': ('Wissenschaft & Forschung', 'wissenschaft-forschung'), 'ksecurity': ('IT-Sicherheit', 'it-sicherheit')}, 'en': {'wimaerkte': ('Markets & stocks', 'markets-stocks'), 'wikonj': ('Growth & inflation', 'growth-inflation'), 'wibanken': ('Banks & central banks', 'banks-central-banks'), 'wihandel': ('Trade & tariffs', 'trade-tariffs'), 'wibg': ('Bulgaria’s economy', 'bulgarias-economy'), 'enwind': ('Wind & solar', 'wind-solar'), 'enstrom': ('Power & grids', 'power-grids'), 'engas': ('Gas & oil', 'gas-oil'), 'enspeicher': ('Hydrogen & storage', 'hydrogen-storage'), 'kforschung': ('Science & research', 'science-research'), 'ksecurity': ('Cybersecurity', 'cybersecurity')}, 'es': {'wimaerkte': ('Mercados y bolsa', 'mercados-y-bolsa'), 'wikonj': ('Coyuntura e inflación', 'coyuntura-e-inflacion'), 'wibanken': ('Bancos y bancos centrales', 'bancos-y-bancos-centrales'), 'wihandel': ('Comercio y aranceles', 'comercio-y-aranceles'), 'wibg': ('Economía de Bulgaria', 'economia-de-bulgaria'), 'enwind': ('Eólica y solar', 'eolica-y-solar'), 'enstrom': ('Electricidad y redes', 'electricidad-y-redes'), 'engas': ('Gas y petróleo', 'gas-y-petroleo'), 'enspeicher': ('Hidrógeno y almacenamiento', 'hidrogeno-y-almacenamiento'), 'kforschung': ('Ciencia e investigación', 'ciencia-e-investigacion'), 'ksecurity': ('Ciberseguridad', 'ciberseguridad')}, 'tr': {'wimaerkte': ('Piyasalar ve borsa', 'piyasalar-ve-borsa'), 'wikonj': ('Büyüme ve enflasyon', 'buyume-ve-enflasyon'), 'wibanken': ('Bankalar ve merkez bankaları', 'bankalar-ve-merkez-bankalari'), 'wihandel': ('Ticaret ve gümrük', 'ticaret-ve-gumruk'), 'wibg': ('Bulgaristan ekonomisi', 'bulgaristan-ekonomisi'), 'enwind': ('Rüzgâr ve güneş', 'ruzgar-ve-gunes'), 'enstrom': ('Elektrik ve şebekeler', 'elektrik-ve-sebekeler'), 'engas': ('Gaz ve petrol', 'gaz-ve-petrol'), 'enspeicher': ('Hidrojen ve depolama', 'hidrojen-ve-depolama'), 'kforschung': ('Bilim ve araştırma', 'bilim-ve-arastirma'), 'ksecurity': ('Siber güvenlik', 'siber-guvenlik')}}.items():
    if _lg in ('es', 'tr'): continue
    SUB.setdefault(_lg, {}).update({_k: tuple(_v) for _k, _v in _d.items()})
for _sec, _lst in {'auto': [('aupremiere', 'premiere'), ('auelektro', 'elektro'), ('ausport', 'sport'), ('aubranche', 'branche'), ('autech', 'tech')], 'klima': [('klextrem', 'extrem'), ('klforsch', 'forschung'), ('klpolitik', 'politik'), ('kleis', 'eis'), ('klnatur', 'natur')], 'business': [('bzberichte', 'berichte'), ('bzinvest', 'invest')]}.items():   # Auto, Klima, Business ebenso (Nedy 31.10.2026)
    for _k, _tk in _lst: DEVIRT[_k] = _tk; DEVSEC[_k] = _sec
for _lg, _d in {'bg': {'aupremiere': ('Премиери и новости', 'premieri-i-novosti'), 'auelektro': ('Електромобили', 'elektromobili'), 'ausport': ('Спортни и луксозни коли', 'sportni-i-luksozni-koli'), 'aubranche': ('Бранш и пазар', 'bransh-i-pazar'), 'autech': ('Технологии и автономно', 'tehnologii-i-avtonomno'), 'klextrem': ('Време и екстремни явления', 'vreme-i-ekstremni-yavleniya'), 'klforsch': ('Изследвания и данни', 'izsledvaniya-i-danni'), 'klpolitik': ('Климатична политика', 'klimatichna-politika'), 'kleis': ('Лед, океани, морета', 'led-okeani-moreta'), 'klnatur': ('Природа и видове', 'priroda-i-vidove'), 'bzberichte': ('Пазарни доклади', 'pazarni-dokladi'), 'bzinvest': ('Инвестиции по региони', 'investitsii-po-regioni')}, 'de': {'aupremiere': ('Premieren & Neuheiten', 'premieren-neuheiten'), 'auelektro': ('E-Autos', 'e-autos'), 'ausport': ('Sportwagen & Luxus', 'sportwagen-luxus'), 'aubranche': ('Branche & Markt', 'branche-markt'), 'autech': ('Technik & autonomes Fahren', 'technik-autonomes-fahren'), 'klextrem': ('Wetter & Extreme', 'wetter-extreme'), 'klforsch': ('Forschung & Daten', 'forschung-daten'), 'klpolitik': ('Klimapolitik', 'klimapolitik'), 'kleis': ('Eis, Meere & Ozeane', 'eis-meere-ozeane'), 'klnatur': ('Natur & Arten', 'natur-arten'), 'bzberichte': ('Marktberichte', 'marktberichte'), 'bzinvest': ('Investitionen in Regionen', 'investitionen-in-regionen')}, 'en': {'aupremiere': ('Premieres & new models', 'premieres-new-models'), 'auelektro': ('Electric cars', 'electric-cars'), 'ausport': ('Sports & luxury cars', 'sports-luxury-cars'), 'aubranche': ('Industry & market', 'industry-market'), 'autech': ('Tech & autonomous driving', 'tech-autonomous-driving'), 'klextrem': ('Weather & extremes', 'weather-extremes'), 'klforsch': ('Research & data', 'research-data'), 'klpolitik': ('Climate policy', 'climate-policy'), 'kleis': ('Ice, seas & oceans', 'ice-seas-oceans'), 'klnatur': ('Nature & species', 'nature-species'), 'bzberichte': ('Market reports', 'market-reports'), 'bzinvest': ('Regional investment', 'regional-investment')}, 'es': {'aupremiere': ('Estrenos y novedades', 'estrenos-y-novedades'), 'auelektro': ('Coches eléctricos', 'coches-electricos'), 'ausport': ('Deportivos y lujo', 'deportivos-y-lujo'), 'aubranche': ('Sector y mercado', 'sector-y-mercado'), 'autech': ('Tecnología y conducción autónoma', 'tecnologia-y-conduccion-autonoma'), 'klextrem': ('Tiempo y extremos', 'tiempo-y-extremos'), 'klforsch': ('Investigación y datos', 'investigacion-y-datos'), 'klpolitik': ('Política climática', 'politica-climatica'), 'kleis': ('Hielo, mares y océanos', 'hielo-mares-y-oceanos'), 'klnatur': ('Naturaleza y especies', 'naturaleza-y-especies'), 'bzberichte': ('Informes de mercado', 'informes-de-mercado'), 'bzinvest': ('Inversión por regiones', 'inversion-por-regiones')}, 'tr': {'aupremiere': ('Lansmanlar ve yenilikler', 'lansmanlar-ve-yenilikler'), 'auelektro': ('Elektrikli otomobiller', 'elektrikli-otomobiller'), 'ausport': ('Spor ve lüks arabalar', 'spor-ve-lueks-arabalar'), 'aubranche': ('Sektör ve pazar', 'sektoer-ve-pazar'), 'autech': ('Teknoloji ve otonom sürüş', 'teknoloji-ve-otonom-suerues'), 'klextrem': ('Hava ve aşırı olaylar', 'hava-ve-asiri-olaylar'), 'klforsch': ('Araştırma ve veriler', 'arastirma-ve-veriler'), 'klpolitik': ('İklim politikası', 'iklim-politikasi'), 'kleis': ('Buz, denizler ve okyanuslar', 'buz-denizler-ve-okyanuslar'), 'klnatur': ('Doğa ve türler', 'doga-ve-tuerler'), 'bzberichte': ('Piyasa raporları', 'piyasa-raporlari'), 'bzinvest': ('Bölgesel yatırımlar', 'boelgesel-yatirimlar')}}.items():
    if _lg in ('es', 'tr'): continue
    SUB.setdefault(_lg, {}).update({_k: tuple(_v) for _k, _v in _d.items()})
for _sec, _lst in {'history': [('hiheute', 'heute'), ('hifp24', 'fp24'), ('hibg', 'bulgarien'), ('hikriege', 'kriege'), ('hikalt', 'kalt'), ('hiepochen', 'epochen')]}.items():   # History ebenso (Nedy 01.11.2026)
    for _k, _tk in _lst: DEVIRT[_k] = _tk; DEVSEC[_k] = _sec
for _lg, _d in {'bg': {'hiheute': ('Днес преди … години', 'dnes-predi-godini'), 'hifp24': ('FilmPartner24 – History', 'filmpartner24-history'), 'hibg': ('История на България', 'istoriya-na-balgariya'), 'hikriege': ('Световните войни', 'svetovnite-voyni'), 'hikalt': ('Студената война', 'studenata-voyna'), 'hiepochen': ('Античност и Средновековие', 'antichnost-i-srednovekovie')}, 'de': {'hiheute': ('Heute vor … Jahren', 'heute-vor-jahren'), 'hifp24': ('FilmPartner24 – History', 'filmpartner24-history'), 'hibg': ('Bulgariens Geschichte', 'bulgariens-geschichte'), 'hikriege': ('Weltkriege', 'weltkriege'), 'hikalt': ('Kalter Krieg & 20. Jh.', 'kalter-krieg-20-jh'), 'hiepochen': ('Antike & Mittelalter', 'antike-mittelalter')}, 'en': {'hiheute': ('On this day', 'on-this-day'), 'hifp24': ('FilmPartner24 – History', 'filmpartner24-history'), 'hibg': ('Bulgaria’s history', 'bulgarias-history'), 'hikriege': ('World wars', 'world-wars'), 'hikalt': ('Cold War & 20th century', 'cold-war-20th-century'), 'hiepochen': ('Antiquity & Middle Ages', 'antiquity-middle-ages')}, 'es': {'hiheute': ('Un día como hoy', 'un-dia-como-hoy'), 'hifp24': ('FilmPartner24 – History', 'filmpartner24-history'), 'hibg': ('Historia de Bulgaria', 'historia-de-bulgaria'), 'hikriege': ('Guerras mundiales', 'guerras-mundiales'), 'hikalt': ('Guerra Fría y siglo XX', 'guerra-fria-y-siglo-xx'), 'hiepochen': ('Antigüedad y Edad Media', 'antigueedad-y-edad-media')}, 'tr': {'hiheute': ('Tarihte bugün', 'tarihte-buguen'), 'hifp24': ('FilmPartner24 – History', 'filmpartner24-history'), 'hibg': ('Bulgaristan tarihi', 'bulgaristan-tarihi'), 'hikriege': ('Dünya savaşları', 'duenya-savaslari'), 'hikalt': ('Soğuk Savaş ve 20. yüzyıl', 'soguk-savas-ve-20-yuezyil'), 'hiepochen': ('Antik çağ ve Orta Çağ', 'antik-cag-ve-orta-cag')}}.items():
    if _lg in ('es', 'tr'): continue
    SUB.setdefault(_lg, {}).update({_k: tuple(_v) for _k, _v in _d.items()})
for _k, _tk in {'bzipo': 'ipo', 'bzstart': 'startups', 'bzmodelle': 'modelle', 'bzzukunft': 'zukunft', 'bzdeals': 'deals', 'bzvideo': 'video'}.items(): DEVIRT[_k] = _tk; DEVSEC[_k] = 'business'   # Business-Unterpunkte (Nedy 01.11.2026)
for _lg, _d in {'bg': {'bzipo': ('Първични публични предлагания (IPO)', 'parvichni-publichni-predlaganiya'), 'bzstart': ('Стартъпи и основатели', 'startapi-i-osnovateli'), 'bzmodelle': ('Бизнес модели на бъдещето', 'biznes-modeli-na-badeshteto'), 'bzzukunft': ('Браншове на бъдещето', 'branshove-na-badeshteto'), 'bzdeals': ('Компании и сделки', 'kompanii-i-sdelki'), 'bzvideo': ('Бизнес във видео', 'biznes-vav-video')}, 'de': {'bzipo': ('Börsengänge (IPOs)', 'boersengaenge'), 'bzstart': ('Start-ups & Gründer', 'start-ups-gruender'), 'bzmodelle': ('Geschäftsmodelle der Zukunft', 'geschaeftsmodelle-der-zukunft'), 'bzzukunft': ('Zukunftsbranchen', 'zukunftsbranchen'), 'bzdeals': ('Unternehmen & Deals', 'unternehmen-deals'), 'bzvideo': ('Business im Video', 'business-im-video')}, 'en': {'bzipo': ('IPOs', 'ipos'), 'bzstart': ('Start-ups & founders', 'start-ups-founders'), 'bzmodelle': ('Business models of the future', 'business-models-of-the-future'), 'bzzukunft': ('Future industries', 'future-industries'), 'bzdeals': ('Companies & deals', 'companies-deals'), 'bzvideo': ('Business on video', 'business-on-video')}, 'es': {'bzipo': ('Salidas a bolsa (OPV)', 'salidas-a-bolsa'), 'bzstart': ('Start-ups y fundadores', 'start-ups-fundadores'), 'bzmodelle': ('Modelos de negocio del futuro', 'modelos-de-negocio-del-futuro'), 'bzzukunft': ('Sectores del futuro', 'sectores-del-futuro'), 'bzdeals': ('Empresas y operaciones', 'empresas-operaciones'), 'bzvideo': ('Negocios en vídeo', 'negocios-en-video')}, 'tr': {'bzipo': ('Halka arzlar', 'halka-arzlar'), 'bzstart': ('Girişimler ve kurucular', 'girisimler-kurucular'), 'bzmodelle': ('Geleceğin iş modelleri', 'gelecegin-is-modelleri'), 'bzzukunft': ('Geleceğin sektörleri', 'gelecegin-sektorleri'), 'bzdeals': ('Şirketler ve anlaşmalar', 'sirketler-anlasmalar'), 'bzvideo': ('Videoda iş dünyası', 'videoda-is-dunyasi')}}.items():
    if _lg in ('es', 'tr'): continue
    SUB.setdefault(_lg, {}).update({_k: tuple(_v) for _k, _v in _d.items()})
BZKW = {'ipo': ['börsengang', 'ipo', 'erstnotiz', 'börsendebüt', 'börsenneuling', 'aktienplatzierung'],
        'startups': ['start-up', 'startup', 'gründer', 'finanzierungsrunde', 'risikokapital', 'venture capital', 'unicorn', 'wagniskapital'],
        'modelle': ['geschäftsmodell', 'abo-modell', 'business model', 'umsatzmodell', 'monetarisier', 'preismodell', 'bezahlschranke', 'werbegeschäft', 'lizenzgebühr'],
        'deals': ['übernahme', 'übernimmt', 'fusion', 'milliardendeal', 'zukauf', 'merger', 'acquisition', 'takeover', 'kauft', 'steigt bei', 'steigt ein'],
        'zukunft': ['rechenzentr', 'data center', 'ki-chip', 'gigafactory', 'supercomputer', 'stromspeicher', 'batteriespeicher', 'wasserstoff', 'biotech', 'raumfahrt', 'satellit', 'robot', 'quanten']}
for _k, (_kind, _sec) in {'xweltvid': ('video', 'welt'), 'xeuropavid': ('video', 'europa'), 'xdeutschlandvid': ('video', 'deutschland'), 'xbulgarienvid': ('video', 'bulgarien'), 'xwirtschaftvid': ('video', 'wirtschaft'), 'xenergievid': ('video', 'energie'), 'xenergieexk': ('exklusiv', 'energie'), 'xautovid': ('video', 'auto'), 'xklimavid': ('video', 'klima'), 'xmodevid': ('video', 'mode'), 'xmodenews': ('news', 'mode'), 'xmodeexk': ('exklusiv', 'mode'), 'xkivid': ('video', 'ki'), 'xkinews': ('news', 'ki'), 'xlebenexk': ('exklusiv', 'leben')}.items(): DEVIRT[_k] = _kind; DEVSEC[_k] = _sec   # Video/News/Exklusiv-Unterpunkte passend zu den Kacheln (Nedy 01.11.2026)
for _lg, _d in {'bg': {'xweltvid': ('Светът във видео', 'svetat-vav-video'), 'xeuropavid': ('Европа във видео', 'evropa-vav-video'), 'xdeutschlandvid': ('Германия във видео', 'germaniya-vav-video'), 'xbulgarienvid': ('България във видео', 'balgariya-vav-video'), 'xwirtschaftvid': ('Икономика във видео', 'ikonomika-vav-video'), 'xenergievid': ('Енергия във видео', 'energiya-vav-video'), 'xenergieexk': ('TWN Ексклузивно', 'twn-ekskluzivno'), 'xautovid': ('Авто във видео', 'avto-vav-video'), 'xklimavid': ('Климат във видео', 'klimat-vav-video'), 'xmodevid': ('Мода във видео', 'moda-vav-video'), 'xmodenews': ('Модни новини', 'modni-novini'), 'xmodeexk': ('TWN Ексклузивно', 'twn-ekskluzivno'), 'xkivid': ('Технологии във видео', 'tehnologii-vav-video'), 'xkinews': ('Технологични новини', 'tehnologichni-novini'), 'xlebenexk': ('TWN Ексклузивно', 'twn-ekskluzivno')}, 'de': {'xweltvid': ('Welt im Video', 'welt-im-video'), 'xeuropavid': ('Europa im Video', 'europa-im-video'), 'xdeutschlandvid': ('Deutschland im Video', 'deutschland-im-video'), 'xbulgarienvid': ('Bulgarien im Video', 'bulgarien-im-video'), 'xwirtschaftvid': ('Wirtschaft im Video', 'wirtschaft-im-video'), 'xenergievid': ('Energie im Video', 'energie-im-video'), 'xenergieexk': ('TWN Exklusiv', 'twn-exklusiv'), 'xautovid': ('Autos im Video', 'autos-im-video'), 'xklimavid': ('Klima im Video', 'klima-im-video'), 'xmodevid': ('Mode im Video', 'mode-im-video'), 'xmodenews': ('Mode-News', 'mode-news'), 'xmodeexk': ('TWN Exklusiv', 'twn-exklusiv'), 'xkivid': ('Tech im Video', 'tech-im-video'), 'xkinews': ('Tech-News', 'tech-news'), 'xlebenexk': ('TWN Exklusiv', 'twn-exklusiv')}, 'en': {'xweltvid': ('World on video', 'world-on-video'), 'xeuropavid': ('Europe on video', 'europe-on-video'), 'xdeutschlandvid': ('Germany on video', 'germany-on-video'), 'xbulgarienvid': ('Bulgaria on video', 'bulgaria-on-video'), 'xwirtschaftvid': ('Economy on video', 'economy-on-video'), 'xenergievid': ('Energy on video', 'energy-on-video'), 'xenergieexk': ('TWN Exclusive', 'twn-exclusive'), 'xautovid': ('Cars on video', 'cars-on-video'), 'xklimavid': ('Climate on video', 'climate-on-video'), 'xmodevid': ('Fashion on video', 'fashion-on-video'), 'xmodenews': ('Fashion news', 'fashion-news'), 'xmodeexk': ('TWN Exclusive', 'twn-exclusive'), 'xkivid': ('Tech on video', 'tech-on-video'), 'xkinews': ('Tech news', 'tech-news'), 'xlebenexk': ('TWN Exclusive', 'twn-exclusive')}, 'es': {'xweltvid': ('El mundo en vídeo', 'el-mundo-en-video'), 'xeuropavid': ('Europa en vídeo', 'europa-en-video'), 'xdeutschlandvid': ('Alemania en vídeo', 'alemania-en-video'), 'xbulgarienvid': ('Bulgaria en vídeo', 'bulgaria-en-video'), 'xwirtschaftvid': ('Economía en vídeo', 'economia-en-video'), 'xenergievid': ('Energía en vídeo', 'energia-en-video'), 'xenergieexk': ('TWN Exclusivo', 'twn-exclusivo'), 'xautovid': ('Coches en vídeo', 'coches-en-video'), 'xklimavid': ('Clima en vídeo', 'clima-en-video'), 'xmodevid': ('Moda en vídeo', 'moda-en-video'), 'xmodenews': ('Noticias de moda', 'noticias-de-moda'), 'xmodeexk': ('TWN Exclusivo', 'twn-exclusivo'), 'xkivid': ('Tecnología en vídeo', 'tecnologia-en-video'), 'xkinews': ('Noticias tecnológicas', 'noticias-tecnologicas'), 'xlebenexk': ('TWN Exclusivo', 'twn-exclusivo')}, 'tr': {'xweltvid': ('Videoda dünya', 'videoda-duenya'), 'xeuropavid': ('Videoda Avrupa', 'videoda-avrupa'), 'xdeutschlandvid': ('Videoda Almanya', 'videoda-almanya'), 'xbulgarienvid': ('Videoda Bulgaristan', 'videoda-bulgaristan'), 'xwirtschaftvid': ('Videoda ekonomi', 'videoda-ekonomi'), 'xenergievid': ('Videoda enerji', 'videoda-enerji'), 'xenergieexk': ('TWN Özel', 'twn-oezel'), 'xautovid': ('Videoda otomobil', 'videoda-otomobil'), 'xklimavid': ('Videoda iklim', 'videoda-iklim'), 'xmodevid': ('Videoda moda', 'videoda-moda'), 'xmodenews': ('Moda haberleri', 'moda-haberleri'), 'xmodeexk': ('TWN Özel', 'twn-oezel'), 'xkivid': ('Videoda teknoloji', 'videoda-teknoloji'), 'xkinews': ('Teknoloji haberleri', 'teknoloji-haberleri'), 'xlebenexk': ('TWN Özel', 'twn-oezel')}}.items():
    if _lg in ('es', 'tr'): continue
    SUB.setdefault(_lg, {}).update({_k: tuple(_v) for _k, _v in _d.items()})
for _lg, _v in {'bg': 'Борси и пазари', 'de': 'Börse & Märkte', 'en': 'Stocks & markets', 'es': 'Bolsa y mercados', 'tr': 'Borsa ve piyasalar'}.items():
    if _lg in ('es', 'tr'): continue
    SUB[_lg]['bzberichte'] = (_v, SUB[_lg]['bzberichte'][1])
DEVKW = {'forschung': ['forsch', 'wissenschaft', 'studie', 'physik', 'quanten', 'labor', 'max-planck', 'mit-video', 'universität'],
         'security': ['cyber', 'hacker', 'sicherheitslücke', 'it-sicherheit', 'ransomware', 'datenleck', 'phishing', 'malware']}
def devirt(it, k):
    sec = DEVSEC[k]
    if sec == 'history':   # History: auch FilmPartner24-History (Rubrik Europa, Feld "also"), Sonderkacheln Kalenderblatt/Videos
        if not (it.get('s') == 'history' or 'history' in also_secs(it)): return False
        key = DEVIRT[k]
        if it.get('hk'): return it.get('hk') == key or key in (it.get('hks') or [])
        if key == 'heute': return ((it.get('kl') or {}).get('de') or '').startswith('Heute vor') or 'heute-vor' in it['id']
        if key == 'fp24': return bool(it.get('ex'))
        m = next((t[4] for t in KWHUB['history'][1] if t[0] == key), [])
        h = ' '.join(str((it.get(lg) or {}).get(f, '')) for lg in ('de', 'en') for f in ('t', 'd')).lower()
        return any(w in h for w in m)
    key = DEVIRT[k]
    if k.startswith('x'):   # Video / News / Exklusiv je Rubrik
        if it.get('s') != sec or it.get('biz'): return False
        if key == 'video': return bool(it.get('yt'))
        if key == 'exklusiv': return bool(it.get('au'))
        if key == 'news': return not it.get('yt') and not it.get('sub')
        return False
    if sec != 'business' or key not in BZKW and key != 'video':
        if it.get('s') != sec or it.get('sub'): return False
    if sec == 'business' and (key in BZKW or key == 'video'):   # Business-Themen aus Business, Wirtschaft, Technologie, KI, Energie
        if it.get('s') not in ('business', 'wirtschaft', 'ki', 'ai', 'energie') or it.get('biz'): return False
        if it.get('bk'): return it['bk'] == key
        if key == 'video': return bool(it.get('yt')) and it.get('s') in ('business', 'wirtschaft')
        h = ' '.join(str((it.get(lg) or {}).get(f, '')) for lg in ('de', 'en') for f in ('t', 'd')).lower()
        return any(re.search(r'(?<![a-zäöüß])' + re.escape(w.strip()) + (r'\b' if w in ('ipo', 'fusion', 'merger', 'kauft') else ''), h) for w in BZKW[key])
    if sec == 'business':   # Business: Marktberichte = Tagesberichte (ohne Investitionen), Investitionen = Regionen-Berichte
        b = it.get('biz')
        if not b: return False
        return it['id'].startswith('invest') if key == 'invest' else not it['id'].startswith('invest')
    if it.get('hk') or it.get('hks'): return it.get('hk') == key or key in (it.get('hks') or [])
    m = DEVKW.get(key, []) if sec == 'ki' else next((t[4] for t in KWHUB[sec][1] if t[0] == key), [])
    h = ' '.join(str((it.get(lg) or {}).get(f, '')) for lg in ('de', 'en') for f in ('t', 'd')).lower()
    return any(w in h for w in m)
KWHUB['history'] = ({'bg': {'kick': 'TWN · История', 'title': '<span>ИСТОРИЯ</span>', 'sub': 'Минало · Личности · Повратни точки · Днес преди …', 'series': 'FilmPartner24 – History'}, 'de': {'kick': 'TWN · History', 'title': '<span>HISTORY</span>', 'sub': 'Geschichte · Persönlichkeiten · Wendepunkte · Heute vor …', 'series': 'FilmPartner24 – History'}, 'en': {'kick': 'TWN · History', 'title': '<span>HISTORY</span>', 'sub': 'The past · People · Turning points · On this day', 'series': 'FilmPartner24 – History'}, 'es': {'kick': 'TWN · Historia', 'title': '<span>HISTORIA</span>', 'sub': 'Pasado · Personajes · Momentos clave · Un día como hoy', 'series': 'FilmPartner24 – History'}, 'tr': {'kick': 'TWN · Tarih', 'title': '<span>TARİH</span>', 'sub': 'Geçmiş · Kişiler · Dönüm noktaları · Tarihte bugün', 'series': 'FilmPartner24 – History'}},
 [('heute', '📅', {'bg': 'Днес преди … години', 'de': 'Heute vor … Jahren', 'en': 'On this day', 'es': 'Un día como hoy', 'tr': 'Tarihte bugün'}, {'bg': 'Годишнини и календар', 'de': 'Jahrestage und Kalenderblatt', 'en': 'Anniversaries and calendar', 'es': 'Aniversarios y efemérides', 'tr': 'Yıl dönümleri ve takvim'}, 'heute'), ('fp24', '🎬', {'bg': 'FilmPartner24 – History', 'de': 'FilmPartner24 – History', 'en': 'FilmPartner24 – History', 'es': 'FilmPartner24 – History', 'tr': 'FilmPartner24 – History'}, {'bg': 'Анимирани документални видеа', 'de': 'Animierte Doku-Videos', 'en': 'Animated documentary videos', 'es': 'Documentales animados', 'tr': 'Animasyonlu belgeseller'}, 'ex'), ('bulgarien', '🏰', {'bg': 'История на България', 'de': 'Bulgariens Geschichte', 'en': 'Bulgaria’s history', 'es': 'Historia de Bulgaria', 'tr': 'Bulgaristan tarihi'}, {'bg': 'Траки, царства, освобождение', 'de': 'Thraker, Zarenreiche, Befreiung', 'en': 'Thracians, empires, liberation', 'es': 'Tracios, imperios, liberación', 'tr': 'Trakyalılar, krallıklar, kurtuluş'}, ['bulgar', 'thrak', 'zaren', 'sofia', 'plowdiw', 'osman', 'aprilaufstand', 'schipka', '1878', '1876']), ('kriege', '⚔', {'bg': 'Световните войни', 'de': 'Weltkriege', 'en': 'World wars', 'es': 'Guerras mundiales', 'tr': 'Dünya savaşları'}, {'bg': '1914–1918 и 1939–1945', 'de': '1914–1918 und 1939–1945', 'en': '1914–1918 and 1939–1945', 'es': '1914–1918 y 1939–1945', 'tr': '1914–1918 ve 1939–1945'}, ['weltkrieg', '1939', '1940', '1941', '1942', '1943', '1944', '1945', '1914', '1918', 'wehrmacht', 'feldzug', 'blitzkrieg', 'erobert']), ('kalt', '🧱', {'bg': 'Студената война', 'de': 'Kalter Krieg & 20. Jh.', 'en': 'Cold War & 20th century', 'es': 'Guerra Fría y siglo XX', 'tr': 'Soğuk Savaş ve 20. yüzyıl'}, {'bg': 'Стената, Изтокът и Западът', 'de': 'Mauer, Ost und West', 'en': 'The Wall, East and West', 'es': 'El Muro, Este y Oeste', 'tr': 'Duvar, Doğu ve Batı'}, ['kalter krieg', 'kalten krieg', 'mauer', 'ddr', 'sowjet', 'checkpoint', '1961', '1989', '1990']), ('epochen', '🏛', {'bg': 'Античност и Средновековие', 'de': 'Antike & Mittelalter', 'en': 'Antiquity & Middle Ages', 'es': 'Antigüedad y Edad Media', 'tr': 'Antik çağ ve Orta Çağ'}, {'bg': 'Рим, империи, мирни договори', 'de': 'Rom, Reiche, Friedensschlüsse', 'en': 'Rome, empires, peace treaties', 'es': 'Roma, imperios, tratados', 'tr': 'Roma, imparatorluklar, barışlar'}, ['antike', 'römisch', 'rom ', 'mittelalter', 'frieden', '1648', 'reich', 'kaiser', 'renaissance', 'byzanz'])])
HUBU['history'] = KWHUB['history'][0]
def kw_block(l, kind, its):
    def txt(x):
        h = ''
        for lg in ('de', 'en'):
            T = x.get(lg) or {}; h += ' ' + str(T.get('t', '')) + ' ' + str(T.get('d', ''))
        return h.lower()
    tiles = ''
    for key, ic, nm, ds, m in KWHUB[kind][1]:
        if isinstance(m, tuple) and m[0] == 'sub':   # Unterrubrik (z. B. Berlin) – Link auf deren Seite
            xs = [x for x in its if x.get('sub') == m[1]]
            tiles += _tile(l, key, ic, SUB[l][m[1]][0], ds, xs, sub_url(kind, m[1], l)); continue
        if m == 'heute': xs = [x for x in its if ((x.get('kl') or {}).get('de') or '').startswith('Heute vor') or 'heute-vor' in x['id']]
        elif m == 'ex': xs = [x for x in its if x.get('ex')]
        elif m == 'video': xs = [x for x in its if x.get('yt')]
        elif m == 'au': xs = [x for x in its if x.get('au')]
        else: xs = [x for x in its if ((x.get('hk') == key or key in (x.get('hks') or [])) if (x.get('hk') or x.get('hks')) else any(w in txt(x) for w in m))]   # feste Zuordnung "hk" vor Stichwörtern (Nedy 31.10.2026)
        _dv = next((v for v, kk in DEVIRT.items() if kk == key and DEVSEC.get(v) == kind), None)
        tiles += _tile(l, key, ic, LX(nm)[l], ds, xs, sub_url(kind, _dv, l) if _dv else None)
    return hub_block(l, kind, tiles)
HUBU['business'] = {'bg': dict(kick='TWN · Бизнес', title='БИЗНЕС <span>И ИНВЕСТИЦИИ</span>', sub='Пазари · Компании · Бизнес модели · Капитал · Бъдеще', series='Пазарите накратко'),
 'de': dict(kick='TWN · Business', title='BUSINESS <span>& INVESTMENT</span>', sub='Märkte · Unternehmen · Geschäftsmodelle · Kapital · Zukunft', series='Märkte auf einen Blick'),
 'en': dict(kick='TWN · Business', title='BUSINESS <span>& INVESTMENT</span>', sub='Markets · Companies · Business models · Capital · Future', series='Markets at a glance'),
 'es': dict(kick='TWN · Negocios', title='NEGOCIOS <span>E INVERSIÓN</span>', sub='Mercados · Empresas · Modelos de negocio · Capital · Futuro', series='Mercados de un vistazo'),
 'tr': dict(kick='TWN · İş dünyası', title='İŞ DÜNYASI <span>& YATIRIM</span>', sub='Piyasalar · Şirketler · İş modelleri · Sermaye · Gelecek', series='Bir bakışta piyasalar')}
BZH = {'bg': dict(mka='Цени при затваряне на последната търговска сесия · издание от', top='Водеща тема', mk='Пазарите накратко', mkn='Цени при затваряне – не в реално време. Курсове на живо: бутонът в лентата горе.', ipo='Календар на IPO', ipon='Само обявени листвания с източник. Не е инвестиционен съвет.', ipo0='В момента няма потвърдени дати.', radar='Радар: пазари на бъдещето', radarn='Браншове с голям потенциал – обяснени журналистически, с възможности и рискове.', more='Към статията →', st={'bestätigt': 'потвърдено', 'erwartet': 'очаквано', 'erfolgt': 'проведено'}, all='Всички пазарни данни ↓'),
 'de': dict(mka='Schlusskurse des letzten Handelstags · Ausgabe vom', top='Top-Story', mk='Märkte auf einen Blick', mkn='Schlusskurse, keine Echtzeitkurse. Live-Kurse: Knopf im Laufband oben.', ipo='IPO-Kalender', ipon='Nur angekündigte Börsengänge mit Quelle. Keine Anlageberatung.', ipo0='Derzeit keine bestätigten Termine.', radar='Zukunftsmärkte-Radar', radarn='Branchen mit großem Potenzial – journalistisch erklärt, mit Chancen und Risiken.', more='Zum Artikel →', st={'bestätigt': 'bestätigt', 'erwartet': 'erwartet', 'erfolgt': 'erfolgt'}, all='Alle Marktdaten ↓'),
 'en': dict(mka='Closing prices of the last trading day · edition of', top='Top story', mk='Markets at a glance', mkn='Closing prices, not real-time. Live prices: button in the ticker above.', ipo='IPO calendar', ipon='Announced listings with sources only. Not investment advice.', ipo0='No confirmed dates at the moment.', radar='Future markets radar', radarn='Sectors with big potential – explained journalistically, with opportunities and risks.', more='Read more →', st={'bestätigt': 'confirmed', 'erwartet': 'expected', 'erfolgt': 'listed'}, all='All market data ↓'),
 'es': dict(mka='Cierres de la última sesión · edición del', top='Tema principal', mk='Mercados de un vistazo', mkn='Precios de cierre, no en tiempo real. Cotizaciones en vivo: botón en la cinta superior.', ipo='Calendario de OPV', ipon='Solo salidas a bolsa anunciadas, con fuente. No es asesoramiento.', ipo0='No hay fechas confirmadas por ahora.', radar='Radar de mercados del futuro', radarn='Sectores con gran potencial, explicados con oportunidades y riesgos.', more='Leer más →', st={'bestätigt': 'confirmada', 'erwartet': 'prevista', 'erfolgt': 'realizada'}, all='Todos los datos ↓'),
 'tr': dict(mka='Son işlem günü kapanışları · baskı:', top='Manşet', mk='Bir bakışta piyasalar', mkn='Kapanış fiyatları, gerçek zamanlı değil. Canlı fiyatlar: üstteki banttaki düğme.', ipo='Halka arz takvimi', ipon='Yalnızca duyurulmuş halka arzlar, kaynaklı. Yatırım tavsiyesi değildir.', ipo0='Şu anda onaylı tarih yok.', radar='Geleceğin piyasaları radarı', radarn='Büyük potansiyelli sektörler: fırsatlar ve risklerle birlikte.', more='Devamı →', st={'bestätigt': 'onaylandı', 'erwartet': 'bekleniyor', 'erfolgt': 'gerçekleşti'}, all='Tüm piyasa verileri ↓')}
BZTILES = [   # (Schlüssel, Icon, Name, Beschreibung, Stichwörter oder Sonderfall)
 ('maerkte', '📈', {'bg': 'Борси и пазари', 'de': 'Börse & Märkte', 'en': 'Stocks & markets', 'es': 'Bolsa y mercados', 'tr': 'Borsa ve piyasalar'}, {'bg': 'Акции, индекси, ETF, суровини', 'de': 'Aktien, Indizes, ETFs, Rohstoffe', 'en': 'Stocks, indices, ETFs, commodities', 'es': 'Acciones, índices, ETF, materias primas', 'tr': 'Hisseler, endeksler, ETF, emtia'}, 'markets'),
 ('ipo', '🔔', {'bg': 'Първични публични предлагания (IPO)', 'de': 'Börsengänge (IPOs)', 'en': 'IPOs', 'es': 'Salidas a bolsa (OPV)', 'tr': 'Halka arzlar'}, {'bg': 'Нови листвания, емисии, календар', 'de': 'Neue Listings, Emissionen, Kalender', 'en': 'New listings, offerings, calendar', 'es': 'Nuevas cotizaciones, emisiones, calendario', 'tr': 'Yeni kotasyonlar, ihraçlar, takvim'}, 'ipo'),
 ('startups', '🚀', {'bg': 'Стартъпи и основатели', 'de': 'Start-ups & Gründer', 'en': 'Start-ups & founders', 'es': 'Start-ups y fundadores', 'tr': 'Girişimler ve kurucular'}, {'bg': 'Нови компании, идеи, финансиране', 'de': 'Neue Firmen, Ideen, Finanzierung', 'en': 'New companies, ideas, funding', 'es': 'Nuevas empresas, ideas, financiación', 'tr': 'Yeni şirketler, fikirler, finansman'}, ['start-up', 'startup', 'gründer', 'finanzierungsrunde', 'risikokapital', 'venture capital', 'unicorn', 'wagniskapital']),
 ('modelle', '💡', {'bg': 'Бизнес модели на бъдещето', 'de': 'Geschäftsmodelle der Zukunft', 'en': 'Business models of the future', 'es': 'Modelos de negocio del futuro', 'tr': 'Geleceğin iş modelleri'}, {'bg': 'Дигитални стратегии, нови пазари', 'de': 'Digitale Strategien, neue Märkte', 'en': 'Digital strategies, new markets', 'es': 'Estrategias digitales, nuevos mercados', 'tr': 'Dijital stratejiler, yeni pazarlar'}, ['geschäftsmodell', 'abo-modell', 'plattformökonomie', 'business model', 'subscription']),
 ('zukunft', '🛰', {'bg': 'Браншове на бъдещето', 'de': 'Zukunftsbranchen', 'en': 'Future industries', 'es': 'Sectores del futuro', 'tr': 'Geleceğin sektörleri'}, {'bg': 'ИИ, роботика, биотех, космос', 'de': 'KI, Robotik, Biotech, Raumfahrt', 'en': 'AI, robotics, biotech, space', 'es': 'IA, robótica, biotecnología, espacio', 'tr': 'Yapay zekâ, robotik, biyoteknoloji, uzay'}, 'radar'),
 ('deals', '🤝', {'bg': 'Компании и сделки', 'de': 'Unternehmen & Deals', 'en': 'Companies & deals', 'es': 'Empresas y operaciones', 'tr': 'Şirketler ve anlaşmalar'}, {'bg': 'Сливания, придобивания, разширяване', 'de': 'Fusionen, Übernahmen, Expansion', 'en': 'Mergers, takeovers, expansion', 'es': 'Fusiones, adquisiciones, expansión', 'tr': 'Birleşmeler, satın almalar, büyüme'}, ['übernahme', 'übernimmt', 'fusion', 'milliardendeal', 'kauft ', 'zukauf', 'merger', 'acquisition', 'takeover']),
 ('regionen', '🗺', {'bg': 'Инвестиции по региони', 'de': 'Investitionen in Regionen', 'en': 'Regional investment', 'es': 'Inversión por regiones', 'tr': 'Bölgesel yatırımlar'}, {'bg': 'Проекти в България и Германия', 'de': 'Projekte in Bulgarien und Deutschland', 'en': 'Projects in Bulgaria and Germany', 'es': 'Proyectos en Bulgaria y Alemania', 'tr': 'Bulgaristan ve Almanya’da projeler'}, 'invest'),
 ('video', '▶', {'bg': 'Бизнес във видео', 'de': 'Business im Video', 'en': 'Business on video', 'es': 'Negocios en vídeo', 'tr': 'Videoda iş dünyası'}, {'bg': 'Обяснения от борси и институции', 'de': 'Erklärt von Börsen und Institutionen', 'en': 'Explained by exchanges and institutions', 'es': 'Explicado por bolsas e instituciones', 'tr': 'Borsalar ve kurumlardan açıklamalar'}, 'video'),
]
BZRADAR = [   # Zukunftsmärkte-Radar: Branche, Stichwörter, Kurztext
 ('speicher', ['stromspeicher', 'batteriespeicher', 'speicher', 'wasserstoff', 'netzausbau'], {'bg': 'Енергия и съхранение', 'de': 'Energie & Speicher', 'en': 'Energy & storage', 'es': 'Energía y almacenamiento', 'tr': 'Enerji ve depolama'}, {'bg': 'Растеж чрез батерии, мрежи и зелена инфраструктура', 'de': 'Wachstum durch Stromspeicher, Netze und grüne Infrastruktur', 'en': 'Growth through batteries, grids and green infrastructure', 'es': 'Crecimiento con baterías, redes e infraestructura verde', 'tr': 'Bataryalar, şebekeler ve yeşil altyapı ile büyüme'}),
 ('rechenzentren', ['rechenzentr', 'data center', 'datacenter', 'ki-chip', 'nvidia', 'gigafactory', 'supercomputer'], {'bg': 'ИИ и центрове за данни', 'de': 'KI & Rechenzentren', 'en': 'AI & data centres', 'es': 'IA y centros de datos', 'tr': 'Yapay zekâ ve veri merkezleri'}, {'bg': 'Милиардни инвестиции в изчислителна мощ', 'de': 'Milliardeninvestitionen in Rechenleistung', 'en': 'Billions invested in computing power', 'es': 'Miles de millones en capacidad de cálculo', 'tr': 'İşlem gücüne milyarlarca yatırım'}),
 ('biotech', ['biotech', 'medizintechnik', 'pharma', 'arzneimittel', 'therapie', 'wirkstoff'], {'bg': 'Биотехнологии', 'de': 'Biotech & Medizin', 'en': 'Biotech & medicine', 'es': 'Biotecnología y medicina', 'tr': 'Biyoteknoloji ve tıp'}, {'bg': 'Нови терапии, силни пазари на растеж', 'de': 'Neue Therapien, starke Wachstumsmärkte', 'en': 'New therapies, strong growth markets', 'es': 'Nuevas terapias, mercados en crecimiento', 'tr': 'Yeni tedaviler, güçlü büyüme pazarları'}),
 ('raumfahrt', ['raumfahrt', 'satellit', 'rakete', 'starlink', 'spacex', 'esa', 'orbit'], {'bg': 'Космическа икономика', 'de': 'Raumfahrt & Satelliten', 'en': 'Space & satellites', 'es': 'Espacio y satélites', 'tr': 'Uzay ve uydular'}, {'bg': 'Ракети, сателити и нови услуги от орбита', 'de': 'Raketen, Satelliten und neue Dienste aus dem Orbit', 'en': 'Rockets, satellites and new services from orbit', 'es': 'Cohetes, satélites y nuevos servicios desde la órbita', 'tr': 'Roketler, uydular ve yörüngeden yeni hizmetler'}),
]
def _bz_txt(x):
    h = ''
    for lg in ('de', 'en'):
        T = x.get(lg) or {}; h += ' ' + str(T.get('t', '')) + ' ' + str(T.get('d', ''))
    return h.lower()
def business_hub(l, its, bd, pool, full=True):
    """Business & Investment (Nedy 31.10.2026): Hub-Kopf, 8 Kacheln, Top-Story | Märkte | IPO-Kalender, Zukunftsmärkte-Radar."""
    Z = BZH[l] if l in BZH else BZH['en']
    blocks = bd.get('blocks', []) if bd else []
    try: IPO = json.load(open(os.path.join(HERE, 'content', 'business-extra', 'ipo.json'), encoding='utf-8'))
    except (FileNotFoundError, ValueError): IPO = {}
    ipos = IPO.get('items', [])
    pool = sorted(pool, key=lambda x: (x['date'], x['time']), reverse=True)
    radar = []
    for key, kws, nm, ds in BZRADAR:
        xs = [x for x in pool if x.get('rk') == key or any(w in _bz_txt(x) for w in kws)]
        radar.append((key, nm, ds, xs))
    tiles = ''
    for key, ic, nm, ds, m in BZTILES:
        if key == 'modelle' and 'bzmodelle' not in LSUBS.get('business', []): continue   # erst mit eigener Seite zeigen
        if m == 'markets':
            bs = [b for b in blocks if b['id'] in ('wallstreet', 'deutsche-boerse', 'bg-energie-aktien', 'strom-ibex')]
            tiles += _tile(l, key, ic, LX(nm)[l], ds, bs, sub_url('business', 'bzberichte', l))
        elif m == 'ipo': tiles += _tile(l, key, ic, LX(nm)[l], ds, ipos, sub_url('business', 'bzipo', l))
        elif m == 'invest':
            bs = [b for b in blocks if b['id'].startswith('invest')]
            tiles += _tile(l, key, ic, LX(nm)[l], ds, bs, sub_url('business', 'bzinvest', l))
        elif m == 'radar': tiles += _tile(l, key, ic, LX(nm)[l], ds, [x for r in radar for x in r[3][:5]], sub_url('business', 'bzzukunft', l))
        elif m == 'video': tiles += _tile(l, key, ic, LX(nm)[l], ds, [x for x in pool if x.get('yt') and x['s'] in ('business', 'wirtschaft')], sub_url('business', 'bzvideo', l))
        else: tiles += _tile(l, key, ic, LX(nm)[l], ds, [x for x in pool if (x.get('bk') == key if x.get('bk') else (x['s'] != 'business' and any(w in _bz_txt(x) for w in m)))], (sub_url('business', {'startups': 'bzstart', 'deals': 'bzdeals'}[key], l) if key != 'modelle' else None))
    hub = hub_block(l, 'business', tiles)
    # Top-Story: neueste Business-/Wirtschaftsmeldung mit Foto
    top = next((x for x in pool if x.get('img') and x['s'] in ('business', 'wirtschaft') and not x.get('biz')), None) or next((x for x in pool if x.get('img')), None)
    tb = ''
    if top:
        tb = (f'<article class="bzh-box bzh-top"><a href="{art_url(top, l)}" class="bzh-tim"{"" if not top.get("img") else f" style=\"background-image:url({top['img']['f']})\""}><span class="bzh-badge">{e(Z["top"])}</span></a>'
              f'<div class="bzh-tt"><a href="{art_url(top, l)}"><h3>{e(top[l]["t"])}</h3></a><p>{e(top[l]["d"])}</p><p class="bzh-meta">{e(nice_date(top["date"], l))}</p><a class="bzh-more" href="{art_url(top, l)}">{e(Z["more"])}</a></div></article>')
    # Märkte auf einen Blick (Schlusskurse aus der Tagesdatei)
    want = ['DAX', 'Euro Stoxx 50', 'Dow Jones', 'S&P 500', 'Nasdaq', 'SOFIX', 'Brent', 'Gold']
    tk = {L(t['n'], 'de'): t for b in blocks for t in b.get('ticker', [])}
    rows = ''.join(f'<tr><th scope="row">{e(n)}</th><td class="n">{fnum(tk[n]["v"], tk[n].get("dec", 2), l)}</td><td class="n">{fchg(tk[n].get("chg"), 2, l)}</td></tr>' for n in want if n in tk)
    mk = (f'<section class="bzh-box bzh-mk" id="bz-mk"><h2>📊 {e(Z["mk"])}</h2><p class="bzh-asof">{e(Z["mka"])} {e(nice_date(bd["date"], l))}</p>'
          f'<table class="bzh-t"><tbody>{rows}</tbody></table><p class="bzh-note">{e(Z["mkn"])}</p>' + (f'<a class="bzh-more" href="#biz-all">{e(Z["all"])}</a>' if full else '') + '</section>') if rows else ''
    # IPO-Kalender
    li = ''
    for x in ipos[:4]:
        d = x.get('date', ''); st = Z['st'].get(x.get('status', ''), x.get('status', ''))
        nt = x.get('note', {}); nt = nt.get(l) or nt.get('en') or nt.get('de', '') if isinstance(nt, dict) else nt
        li += (f'<li><div class="bzh-ipo-h"><b>{e(x["name"])}</b><span class="bzh-ipo-d">{e(d)}</span></div><span class="bzh-ipo-m">{e(x.get("exchange", ""))} · {e(LX(x["sector"])[l] if isinstance(x.get("sector"), dict) else x.get("sector", ""))} · <i class="st-{e(x.get("status", ""))}">{e(st)}</i></span>'
               + (f'<span class="bzh-ipo-n">{e(nt)}</span>' if nt else '') + (f'<a class="bzh-ipo-s" href="{e(x["src_u"])}" rel="noopener nofollow" target="_blank">{e(x.get("src_n", "Quelle"))}</a>' if x.get('src_u') else '') + '</li>')
    ipo = (f'<section class="bzh-box bzh-ipo" id="bz-ipo"><h2>🔔 {e(Z["ipo"])}</h2>' + (f'<p class="bzh-asof">{e(BZ[l]["asof"] if l in BZ else BZ["en"]["asof"])}: {e(nice_date(IPO["asof"], l))}</p>' if IPO.get('asof') else '')
           + (f'<ul>{li}</ul>' if li else f'<p class="bzh-note">{e(Z["ipo0"])}</p>') + f'<p class="bzh-note">{e(Z["ipon"])}</p></section>')
    row = f'<div class="bzh-row">{tb}{mk}{ipo}</div>'
    # Zukunftsmärkte-Radar
    cards = ''; _used = set()
    try: RI = json.load(open(os.path.join(HERE, 'content', 'business-extra', 'radar-img.json'), encoding='utf-8'))
    except (FileNotFoundError, ValueError): RI = {}
    for key, nm, ds, xs in radar:
        if key in RI:   # feste Branchenfotos (Commons) – Link zur neuesten passenden Meldung
            x = xs[0] if xs else None
            href = f' href="{art_url(x, l)}"' if x else ''
            cards += f'<a class="bzh-rc bzh-rc-{key}"{href}><span class="bzh-rim" style="background-image:url({RI[key]["f"]})"></span><b>{e(LX(nm)[l])}</b><span>{e(LX(ds)[l])}</span></a>'
            continue
        x = next((y for y in xs if y.get('img') and not y['img'].get('own') and y['img'].get('page', y['img']['f']) not in _used), None) or next((y for y in xs if y.get('img') and y['img'].get('page', y['img']['f']) not in _used), None)
        if x: _used.add(x['img'].get('page', x['img']['f']))
        bg = f' style="background-image:url({x["img"]["f"]})"' if x else ''
        href = f' href="{art_url(x, l)}"' if x else ''
        cards += f'<a class="bzh-rc bzh-rc-{key}"{href}><span class="bzh-rim"{bg}></span><b>{e(LX(nm)[l])}</b><span>{e(LX(ds)[l])}</span></a>'
    rcr = (' · '.join(f'<a href="{e(v["page"])}" rel="noopener nofollow" target="_blank">{e(v["art"])}</a> ({e(v["lic"])})' for v in RI.values())) if RI else ''
    rad = f'<section class="bzh-radar" id="bz-radar"><div class="bzh-rh"><h2>🎯 {e(Z["radar"])}</h2><p>{e(Z["radarn"])}</p></div><div class="bzh-rg">{cards}</div>' + (f'<p class="mg-cr bzh-rcr">{e(FITU[l]["cr"].replace("Collage", "Fotos").replace("Колаж", "Снимки"))}: {rcr} – Wikimedia Commons</p>' if rcr else '') + '</section>'
    return hub + row + rad
def mh_items():
    return sorted([x for x in (MUSIK.get('all') or []) if x.get('sub') == 'mhistory'], key=lambda x: (x['date'], x['time']), reverse=True)
def mh_credit(l):
    C = (MUSIK.get('history-collage') or {}).get('photos') or []
    if not C: return ''
    return (MHU[l]['cr'] + ': ' + ' · '.join(f'<a href="{e(x["page"])}" rel="noopener nofollow" target="_blank">{e(x["art"])}</a> ({e(x["lic"])})' for x in C)
            + LX({'bg': ' – Wikimedia Commons, изрязани и оцветени; колажът е под лиценз CC BY-SA 4.0', 'de': ' – Wikimedia Commons, zugeschnitten und eingefärbt; Collage unter CC BY-SA 4.0', 'en': ' – Wikimedia Commons, cropped and recoloured; collage licensed CC BY-SA 4.0'})[l])
def mh_banner(l, hero=False):
    """Music History (Nedy 31.10.2026): Eye-Catcher – laufende Konzert-Collage über die ganze Breite, Neon-Rahmen, großer Schriftzug."""
    H = MHU[l]; C = MUSIK.get('history-collage') or {}
    n = len(mh_items())
    strip = (f'<div class="mhb-strip" aria-hidden="true"><img src="{C["f"]}" alt="" width="{C.get("w", 1600)}" height="{C.get("h", 440)}"><img src="{C["f"]}" alt="" width="{C.get("w", 1600)}" height="{C.get("h", 440)}"></div>') if C.get('f') else ''
    inner = (f'<div class="mhb-txt"><p class="mhb-kick"><span class="mhb-dot"></span>{e(H["kick"])}</p><p class="mhb-title">MUSIC <span>HISTORY</span></p><p class="mhb-sub">{e(H["sub"])}</p>'
             + (f'<p class="mhb-intro">{e(H["intro"])}</p>' if hero else f'<span class="mhb-cta">{e(H["cta"])}</span>') + (f'<span class="mhb-n">{e(H["n"].format(n=n))}</span>' if n and not hero else '') + '</div>')
    if hero:
        return f'<section class="mhb mhb-hero">{strip}{inner}</section>' + (f'<p class="mg-cr mhb-cr">{mh_credit(l)}</p>' if C.get('photos') else '')
    return f'<a class="mhb" href="{sub_url("musik", "mhistory", l)}">{strip}{inner}</a>'
def mh_page(l):
    """Eigene Seite Music History: Collage-Kopf, Legendäre Konzerte (große Videokarten), Interviews, Geschichten."""
    H = MHU[l]; xs = mh_items()
    conc = [x for x in xs if x.get('yt') and x.get('mhk', 'konzert') == 'konzert']
    ivs = [x for x in xs if x.get('mhk') == 'interview']
    arts = [x for x in xs if x not in conc and x not in ivs]
    def big(it):
        v = it['yt'] if isinstance(it['yt'], dict) else it['yt'][0]
        im = it.get('img'); st = f' style="background-image:url({im["f"]})"' if im else ''
        cr = f'<p class="gr-cr">{credit(im, l, True)}</p>' if im else ''
        fx = ''.join(f'<li>{e(f)}</li>' for f in (it[l].get('facts') or [])[:3])
        return (f'<article class="mhc"><div class="mhc-media"><div class="yt gr-yt" data-yt="{e(v["id"])}"{st}><span class="gr-badge">MUSIC HISTORY</span>'
                f'<button type="button" class="yt-play">{e(UI[l]["playv"])}</button><span class="yt-note">{e(UI[l]["ytnote"])}</span></div>{cr}</div>'
                f'<div class="mhc-txt"><a href="{art_url(it, l)}"><h3>{e(it[l]["t"])}</h3></a><p class="gr-dek">{e(it[l]["d"])}</p>' + (f'<ul class="mhc-facts">{fx}</ul>' if fx else '') +
                f'<p class="gr-yt-src">{e(H["vid"])}: YouTube · {ch_html(v.get("ch", ""))}</p><a class="gr-more" href="{art_url(it, l)}">{e(H["more"])}</a></div></article>')
    def small(it):
        st = f' style="background-image:url({it["img"]["f"]})"' if it.get('img') else ''
        return (f'<article class="gs"><a href="{art_url(it, l)}"><div class="gs-img mh-img"{st}>' + ('<span class="mh-play">▶</span>' if it.get('yt') else '') + f'</div>{kick(it, l)}<h3>{e(it[l]["t"])}</h3></a></article>')
    out = ''
    out += f'<h2 class="gp-h mh-h">◷ {e(H["conc"])}</h2>' + (''.join(big(x) for x in conc) if conc else f'<p class="mg-empty">{e(H["empty"])}</p>')
    if ivs: out += f'<h2 class="gp-h mh-h">🎙 {e(H["iv"])}</h2><div class="gs-grid">' + ''.join(small(x) for x in ivs) + '</div>'
    if arts: out += f'<h2 class="gp-h mh-h">✎ {e(H["art"])}</h2><div class="gs-grid">' + ''.join(small(x) for x in arts) + '</div>'
    return out
def musik_extras(l, its, day0, genre=None):
    """Liefert (oben, mitte) für die Musik-Seite: Genre-Raster oben; Songs der Woche, Rubriken, Tour-Radar und Release-Kalender in der Mitte.
    Auf Genre-Seiten (genre=…) nur Raster, Tour-Radar und Release-Kalender dieses Genres."""
    import datetime as _dm
    Z = MZU[l]; d0 = _dm.date.fromisoformat(day0)
    top = musik_grid(l, genre)
    if genre == 'mhistory':
        return mh_banner(l, hero=True), mh_page(l)
    if genre:
        mid = ''
        if not any(genre in m_genres(x) for x in its):   # noch keine Meldung in diesem Genre: Hinweis + neueste Musik-Meldungen aller Genres
            nw = sorted(MUSIK.get('all') or [], key=lambda x: (x['date'], x['time']), reverse=True)[:6]
            mid += f'<p class="mg-empty">{e(Z["gempty"].format(g=SUB[l][genre][0]))}</p>'
            if nw: mid += f'<h2 class="gp-h">{e(Z["glatest"])}</h2><div class="gs-grid">' + ''.join(
                f'<article class="gs"><a href="{art_url(x, l)}"><div class="gs-img"' + (f' style="background-image:url({x["img"]["f"]})"' if x.get('img') else '') + f'></div>{kick(x, l)}<h3>{e(x[l]["t"])}</h3></a></article>' for x in nw) + '</div>'
        tw = re.compile(r'tour|konzert|open.air|arena|live', re.I)
        tours = [x for x in sorted(MUSIK.get('all') or [], key=lambda x: (x['date'], x['time']), reverse=True) if genre in m_genres(x) and not x.get('rv') and not x.get('fest') and (x.get('tour') or tw.search(x['id']))][:8]
        if tours:
            tl = ''.join(f'<li><a href="{art_url(x, l)}"><span class="tr-g">{e(SUB[l][x["sub"]][0])}</span><b>{e(x[l]["t"])}</b><time datetime="{x["date"]}">{num_date(x["date"])}</time></a></li>' for x in tours)
            mid += f'<section class="mp-tour"><h2 class="gp-h">◎ {e(Z["tours"])} · {e(SUB[l][genre][0])}</h2><ul class="tr-list">{tl}</ul></section>'
        R = MUSIK.get('releases') or {}
        rr = [r for r in R.get('releases', []) if r['date'] >= day0 and (r.get('g') == genre or genre in (r.get('gs') or []))]
        if rr:
            rows = ''.join(f'<li><span class="rl-g">{e(short_date(r["date"], l))}</span><b>{e(r["artist"])}</b> – <i>{e(r["title"])}</i>' + (f' <small>({e(Z.get(r["type"], ""))})</small>' if r.get('type') else '') + '</li>' for r in sorted(rr, key=lambda r: r['date']))
            mid += f'<section class="mp-rel"><h2 class="gp-h">▤ {e(Z["rel"])} · {e(SUB[l][genre][0])}</h2><div class="rl-day"><ul>{rows}</ul></div><p class="rl-note">{e(Z["relnote"].format(d=short_date(R.get("asof", day0), l)))}</p></section>'
        return top, mid
    mid = popfolk_teaser(l, MUSIK.get('all') or []) + genre_teaser(l, MUSIK.get('all') or [])
    # Songs der Woche (content/musik/songs.json: neueste Woche, die day0 nicht überschreitet)
    wk = [w for w in (MUSIK.get('songs') or {}).get('weeks', []) if w['from'] <= day0]
    if wk:
        w = max(wk, key=lambda x: x['from'])
        sg = ''
        for x in w['songs'][:3]:
            ref = next((it for it in its if it['id'] == x.get('ref')), None)
            bgimg = f' style="background-image:url({ref["img"]["f"]})"' if ref and ref.get('img') else ''
            sg += (f'<article class="sow"><div class="yt gr-yt sow-yt" data-yt="{e(x["yt"]["id"])}"{bgimg}><span class="gr-badge">{e(SUB[l].get(x.get("g"), ("",))[0])}</span>'
                   f'<button type="button" class="yt-play">{e(UI[l]["playv"])}</button><span class="yt-note">{e(UI[l]["ytnote"])}</span></div>'
                   f'<h3>{e(x["artist"])} – „{e(x["title"])}“</h3><p>{e(L(x.get("note", {}), l))}</p><p class="gr-yt-src">YouTube · {ch_html(x["yt"].get("ch", ""))}</p>'
                   + (f'<a class="gr-more" href="{art_url(ref, l)}">{e(Z["review"])}</a>' if ref else '') + '</article>')
        mid += f'<section class="mp-sow"><h2 class="gp-h">♫ {e(Z["songs"])} <small>{e(Z["week"])} {short_date(w["from"], l)} – {short_date(w["to"], l)}</small></h2><div class="sow-grid">{sg}</div></section>'
    # eigene Rubriken
    rt = ''
    for k, v in RUB.items():
        last = next((x for x in sorted(its, key=lambda x: (x['date'], x['time']), reverse=True) if x.get('rub') == k), None)
        rt += (f'<div class="mr"><h3>{e(v[l][0])}</h3><p>{e(v[l][1])}</p>'
               + (f'<a href="{art_url(last, l)}"><span>{e(Z["newest"])}</span> {e(last[l]["t"])}</a>' if last else '') + '</div>')
    mid += f'<section class="mp-rub"><h2 class="gp-h">★ {e(Z["rub"])}</h2><div class="mr-grid">{rt}</div></section>'
    # Tour-Radar: Tour-Meldungen der letzten 14 Tage
    cut14 = (d0 - _dm.timedelta(days=13)).isoformat()
    tw = re.compile(r'tour|konzert|open.air|arena|live', re.I)
    tours = [x for x in sorted(its, key=lambda x: (x['date'], x['time']), reverse=True) if x['date'] >= cut14 and not x.get('rv') and not x.get('fest') and (x.get('tour') or tw.search(x['id']))][:8]
    if tours:
        tl = ''.join(f'<li><a href="{art_url(x, l)}"><span class="tr-g">{e(SUB[l][x["sub"]][0]) if x.get("sub") else "♫"}</span><b>{e(x[l]["t"])}</b><time datetime="{x["date"]}">{num_date(x["date"])}</time></a></li>' for x in tours)
        mid += f'<section class="mp-tour"><h2 class="gp-h">◎ {e(Z["tours"])}</h2><ul class="tr-list">{tl}</ul></section>'
    # Release-Kalender: kommende Release-Freitage (max. 2)
    R = MUSIK.get('releases') or {}
    up = sorted({r['date'] for r in R.get('releases', []) if r['date'] >= day0})[:2]
    if up:
        rk = ''
        for dd in up:
            rows = ''
            for r in [r for r in R['releases'] if r['date'] == dd]:
                tp = Z.get(r.get('type', ''), '') if r.get('type') else ''
                rows += (f'<li><a class="rl-g rl-r{MROW.get(r.get("g"), 0) + 1}" href="{sub_url("musik", r["g"], l) if r.get("g") in MROW else sec_url("musik", l)}">{e(SUB[l].get(r.get("g"), ("",))[0])}</a><b>{e(r["artist"])}</b> – <i>{e(r["title"])}</i>'
                         + (f' <small>({e(tp)})</small>' if tp else '') + '</li>')
            rk += f'<div class="rl-day"><h3>{e(Z["days"][_dm.date.fromisoformat(dd).weekday()])}, {short_date(dd, l)}</h3><ul>{rows}</ul></div>'
        srcs = ''.join(f'<li><a href="{e(x["u"])}" rel="noopener nofollow" target="_blank">{e(x["n"])}</a></li>' for x in R.get('src', []))
        mid += (f'<section class="mp-rel"><h2 class="gp-h">▤ {e(Z["rel"])}</h2><div class="rl-grid">{rk}</div><p class="rl-note">{e(Z["relnote"].format(d=short_date(R.get("asof", day0), l)))}</p>'
                + (f'<details class="rl-src"><summary>{e(Z["src"])}</summary><ul>{srcs}</ul></details>' if srcs else '') + '</section>')
    return top, mid
# ---- TWN GAMES Seitenblöcke (Nedy 28.10.2026): Kategorie-Raster, 3 Games der Woche, Release-Kalender, E-Sport & Event-Radar, Messen & Events
GAMES = {}   # content/games/releases.json, content/games/events.json, collage.json; 'all'/'hist' = Meldungen (im Bau gesetzt)
def load_games():
    for n in ('releases', 'events', 'collage'):
        fp = os.path.join(HERE, 'content', 'games', n + '.json')
        if os.path.exists(fp): GAMES[n] = json.load(open(fp, encoding='utf-8'))
GZU = {'bg': dict(genres='Категории', gsub='Новини · Ревюта · Нови игри · Трейлъри · Е-спорт', allg='Всички категории', gempty='В категория „{g}“ скоро ще се появят първите материали на редакцията.', glatest='Най-новото от игрите',
                  gotw='3 игри на седмицата', gotw_n='Най-висока оценка на критиката за последните 7 дни', rel='Календар на новите игри', relnote='Според обявите на издатели и платформи към {d}; възможни са промени.', radar='Е-спорт и събития – радар', ev='Гейминг изложения и събития', evnote='Дати според организаторите към {d}; възможни са промени.',
                  kinds={'messe': 'Изложение', 'showcase': 'Шоукейс', 'esport': 'Е-спорт', 'award': 'Награди'}, src='Източници', review='Към ревюто →', remaster='ремастър', dlc='разширение', early='ранен достъп', vids='Трейлъри и ревюта', news='Новини', today='днес', days=['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Нд'], more='Още дати', relcat='Нови игри'),
       'de': dict(genres='Kategorien', gsub='News · Reviews · Releases · Trailer · E-Sport', allg='Alle Kategorien', gempty='In der Kategorie „{g}“ erscheinen in Kürze die ersten Beiträge der Redaktion.', glatest='Neueste Games-Meldungen',
                  gotw='3 Games der Woche', gotw_n='Höchster Kritiker-Schnitt der letzten 7 Tage', rel='Games-Release-Kalender', relnote='Nach Ankündigungen von Publishern und Plattformen, Stand {d}; Änderungen möglich.', radar='E-Sport & Event-Radar', ev='Gaming-Messen & Events', evnote='Termine laut Veranstaltern, Stand {d}; Änderungen möglich.',
                  kinds={'messe': 'Messe', 'showcase': 'Showcase', 'esport': 'E-Sport', 'award': 'Awards'}, src='Quellen', review='Zum Review →', remaster='Remaster', dlc='Erweiterung', early='Early Access', vids='Trailer & Reviews', news='News', today='heute', days=['Mo', 'Di', 'Mi', 'Do', 'Fr', 'Sa', 'So'], more='Weitere Termine', relcat='Releases'),
       'en': dict(genres='Categories', gsub='News · Reviews · Releases · Trailers · Esports', allg='All categories', gempty='The first stories in the “{g}” category will appear here soon.', glatest='Latest games news',
                  gotw='3 games of the week', gotw_n='Highest critic average of the last 7 days', rel='Games release calendar', relnote='Based on publisher and platform announcements as of {d}; subject to change.', radar='Esports & event radar', ev='Gaming shows & events', evnote='Dates according to organisers as of {d}; subject to change.',
                  kinds={'messe': 'Show', 'showcase': 'Showcase', 'esport': 'Esports', 'award': 'Awards'}, src='Sources', review='Read the review →', remaster='remaster', dlc='expansion', early='early access', vids='Trailers & reviews', news='News', today='today', days=['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'], more='More dates', relcat='Releases')}
def games_grid(l, cur=None):
    """TWN GAMES: 21 Kategorien in 3 Reihen zu je 7 (Nedy 28.10.2026). Zähler = alle Beiträge der Kategorie."""
    Z = GZU[l]; pool = GAMES.get('hist') or []
    rows = ''
    for i, (lab, keys) in enumerate(GROWS):
        tiles = ''
        for k in keys:
            n = sum(1 for x in pool if k in g_genres(x))
            tiles += (f'<a class="mg{" on" if k == cur else ""}{" mg-0" if not n else ""}" href="{sub_url("games", k, l)}"' + (' aria-current="page"' if k == cur else '') +
                      f'><b>{e(SUB[l][k][0])}</b>' + (f'<span>{n}</span>' if n else '') + '</a>')
        rows += f'<div class="mg-row mg-r{i + 1}"><h3>{i + 1:02d} — {e(lab[l])}</h3><div class="mg-tiles">{tiles}</div></div>'
    tiles = ''   # Games Special + TWN Exklusiv (Nedy 04.12.2026)
    for k, ic in (('g_special', '★'), ('g_exk', '✍')):
        n = sum(1 for x in pool if k in g_genres(x))
        tiles += (f'<a class="mg mg-x{" on" if k == cur else ""}" href="{sub_url("games", k, l)}"' + (' aria-current="page"' if k == cur else '') +
                  f'><b>{ic} {e(SUB[l][k][0])}</b>' + (f'<span>{n}</span>' if n else '') + '</a>')
    rows += f'<div class="mg-row mg-rx"><h3>{e(LX({"bg": "TWN Специално", "de": "TWN Spezial", "en": "TWN Special", "es": "TWN Especial", "tr": "TWN Özel"})[l])}</h3><div class="mg-tiles">{tiles}</div></div>'
    allc = ' on' if cur is None else ''
    C = (GAMES.get('collage') or {}).get('photos') or []
    crl = (LX({'bg': 'Колаж в заглавието', 'de': 'Collage im Kopf', 'en': 'Header collage'})[l] + ': ' + ' · '.join(f'<a href="{e(x["page"])}" rel="noopener nofollow" target="_blank">{e(x["art"])}</a> ({e(x["lic"])})' for x in C)
           + LX({'bg': ' – Wikimedia Commons, изрязани и оцветени; колажът е под лиценз CC BY-SA 4.0', 'de': ' – Wikimedia Commons, zugeschnitten und eingefärbt; Collage unter CC BY-SA 4.0', 'en': ' – Wikimedia Commons, cropped and recoloured; collage licensed CC BY-SA 4.0'})[l]) if C else ''
    return (f'<section class="mg-wrap gg-wrap" aria-label="{e(Z["genres"])}"><div class="mg-head"><p class="mg-kick">TERRA WORLD NEWS</p><p class="mg-brand">GAMES</p>'
            f'<p class="mg-sub">{e(Z["gsub"])}</p><a class="mg-all{allc}" href="{sec_url("games", l)}">{e(Z["allg"])}</a></div>{rows}' + (f'<p class="mg-cr">{crl}</p>' if crl else '') + '</section>')
def g_chip(k, l):
    return f'<a class="rl-g rl-r{GROW.get(k, 0) + 1}" href="{sub_url("games", k, l)}">{e(SUB[l][k][0])}</a>' if k in GROW else ''
def games_releases(l, day0, cat=None, ndays=None, nmax=None):
    """Release-Kalender (content/games/releases.json): kommende Termine, nach Tag gruppiert."""
    import datetime as _dg
    Z = GZU[l]; R = GAMES.get('releases') or {}
    rr = [r for r in R.get('releases', []) if r['date'] >= day0 and (cat is None or cat == r.get('g') or cat in (r.get('gs') or []) or cat in (r.get('p') or []) or (cat == 'g_retro' and r.get('type') == 'remaster'))]
    if not rr: return ''
    rr = sorted(rr, key=lambda r: (r['date'], r['title']))
    if nmax: rr = rr[:nmax]
    days = sorted({r['date'] for r in rr})
    if ndays: days = days[:ndays]; rr = [r for r in rr if r['date'] in days]
    rk = ''
    for dd in days:
        rows = ''
        for r in [r for r in rr if r['date'] == dd]:
            tp = Z.get(r.get('type') or '', '') if r.get('type') else ''
            rows += (f'<li>{g_chip(r.get("g"), l)}<b>{e(r["title"])}</b>' + (f' <small>({e(tp)})</small>' if tp else '')
                     + f' <small class="rl-pf">{e(r.get("pf", ""))}</small>' + (f' <a class="rl-s" href="{e(r["src"]["u"])}" rel="noopener nofollow" target="_blank" title="{e(r["src"]["n"])}">↗</a>' if r.get('src') else '') + '</li>')
        rk += f'<div class="rl-day"><h3>{e(Z["days"][_dg.date.fromisoformat(dd).weekday()])}, {short_date(dd, l)}</h3><ul>{rows}</ul></div>'
    srcs = ''.join(f'<li><a href="{e(x["u"])}" rel="noopener nofollow" target="_blank">{e(x["n"])}</a></li>' for x in R.get('src', []))
    ttl = Z['rel'] + (f' · {SUB[l][cat][0]}' if cat else '')
    return (f'<section class="mp-rel"><h2 class="gp-h">▤ {e(ttl)}</h2><div class="rl-grid">{rk}</div><p class="rl-note">{e(Z["relnote"].format(d=short_date(R.get("asof", day0), l)))}</p>'
            + (f'<details class="rl-src"><summary>{e(Z["src"])}</summary><ul>{srcs}</ul></details>' if srcs else '') + '</section>')
def games_events(l, day0, only=None, nmax=12, title=None):
    """Messen, Showcases, Awards und E-Sport-Finals (content/games/events.json)."""
    Z = GZU[l]; E = GAMES.get('events') or {}
    ev = [x for x in E.get('events', []) if x['to'] >= day0 and (only is None or x.get('kind') in only)]
    if not ev: return ''
    ev = sorted(ev, key=lambda x: x['from'])[:nmax]
    def rng(x):
        return short_date(x['from'], l) + (f' – {short_date(x["to"], l)}' if x['to'] != x['from'] else '')
    li = ''
    for x in ev:
        live = x['from'] <= day0 <= x['to']
        pl = x.get('place') or {}
        pl = pl.get(l) or pl.get('en', '') if isinstance(pl, dict) else pl
        li += (f'<li class="ev-{e(x.get("kind", ""))}{" ev-live" if live else ""}"><span class="ev-d">{e(rng(x))}</span><span class="ev-k">{e(Z["kinds"].get(x.get("kind"), ""))}' + (f' · {e(x["game"])}' if x.get('game') else '') + '</span>'
               f'<b>{e(x["name"])}</b><span class="ev-p">{e(pl)}</span><p>{e(L(x.get("d", {}), l))}</p>' + (f'<a class="ev-s" href="{e(x["src"]["u"])}" rel="noopener nofollow" target="_blank">{e(x["src"]["n"])} ↗</a>' if x.get('src') else '') + '</li>')
    return (f'<section class="mp-ev"><h2 class="gp-h">◎ {e(title or Z["ev"])}</h2><ul class="ev-list">{li}</ul>'
            f'<p class="rl-note">{e(Z["evnote"].format(d=short_date(E.get("asof", day0), l)))}</p></section>')
def games_extras(l, its, day0, cat=None):
    """Liefert (oben, mitte) für die Games-Seite: Kategorie-Raster oben; 3 Games der Woche, Release-Kalender, E-Sport & Event-Radar, Messen & Events in der Mitte.
    Auf Kategorie-Seiten (cat=…) nur Raster, Kalender dieser Kategorie (E-Sport: Turniere)."""
    import datetime as _dg
    Z = GZU[l]; d0 = _dg.date.fromisoformat(day0)
    top = games_grid(l, cat)
    allg = sorted(GAMES.get('hist') or [], key=lambda x: (x['date'], x['time']), reverse=True)
    if cat:
        mid = ''
        if not any(cat in g_genres(x) for x in its):
            nw = allg[:6]
            mid += f'<p class="mg-empty">{e(Z["gempty"].format(g=SUB[l][cat][0]))}</p>'
            if nw: mid += f'<h2 class="gp-h">{e(Z["glatest"])}</h2><div class="gs-grid">' + ''.join(
                f'<article class="gs"><a href="{art_url(x, l)}"><div class="gs-img"' + (f' style="background-image:url({x["img"]["f"]})"' if x.get('img') else '') + f'></div>{kick(x, l)}<h3>{e(x[l]["t"])}</h3></a></article>' for x in nw if l in x) + '</div>'
        if cat == 'g_esport': mid += games_events(l, day0, only=('esport',), nmax=12, title=Z['radar'])
        else: mid += games_releases(l, day0, cat=cat, nmax=24)
        return top, mid
    mid = ''
    # Games Special (Nedy 04.12.2026): bleibt ein halbes Jahr groß oben auf der Games-Seite stehen
    cut180 = (d0 - _dg.timedelta(days=180)).isoformat()
    sp = [x for x in allg if x.get('special') and x['date'] >= cut180 and l in x][:2]
    if sp:
        sc = ''
        for x in sp:
            bgimg = f' style="background-image:url({x["img"]["f"]})"' if x.get('img') else ''
            sb = x['special'].get(l) or x['special'].get('en', '') if isinstance(x['special'], dict) else ''
            sc += (f'<article class="gsp-card"><a href="{art_url(x, l)}"><div class="gsp-img"{bgimg}><span class="spx-badge">{e(sb)}</span></div>'
                   f'<div class="gsp-c"><h3>{e(x[l]["t"])}</h3><p>{e(x[l]["d"])}</p>' + (f'<p class="gsp-au">{e(x["au"])}</p>' if x.get('au') else '') + '</div></a></article>')
        top += f'<section class="gsp"><h2 class="gp-h">★ {e(SUB[l]["g_special"][0])} <a class="gsp-all" href="{sub_url("games", "g_special", l)}">{e(LX({"bg": "Всички →", "de": "Alle →", "en": "All →", "es": "Todos →", "tr": "Tümü →"})[l])}</a></h2>{sc}</section>'
    # 3 Games der Woche: höchster Kritiker-Schnitt (rv.num) der letzten 7 Tage
    cut7 = (d0 - _dg.timedelta(days=6)).isoformat()
    best = sorted([x for x in allg if x['date'] >= cut7 and isinstance((x.get('rv') or {}).get('num'), (int, float)) and l in x], key=lambda x: (-x['rv']['num'], x['date']))[:3]
    if len(best) == 3:
        sg = ''
        for i, x in enumerate(best):
            v = (x['yt'] if isinstance(x['yt'], dict) else x['yt'][0]) if x.get('yt') else None
            bgimg = f' style="background-image:url({x["img"]["f"]})"' if x.get('img') else ''
            head = (f'<div class="yt gr-yt sow-yt" data-yt="{e(v["id"])}"{bgimg}><span class="gr-badge">#{i + 1}</span>{rv_ring(x["rv"], " rv-ov")}<button type="button" class="yt-play">{e(UI[l]["playv"])}</button><span class="yt-note">{e(UI[l]["ytnote"])}</span></div>'
                    if v else f'<a href="{art_url(x, l)}"><div class="sow-yt gs-img"{bgimg}><span class="gr-badge">#{i + 1}</span>{rv_ring(x["rv"], " rv-ov")}</div></a>')
            cats = ''.join(g_chip(k, l) for k in g_genres(x)[:3])
            sg += (f'<article class="sow gotw">{head}<div class="gotw-c">{cats}</div><h3><a href="{art_url(x, l)}">{e(x[l]["t"])}</a></h3><p>{e(x[l]["d"])}</p>'
                   + (f'<p class="gr-yt-src">YouTube · {ch_html(v.get("ch", ""))}</p>' if v else '') + f'<a class="gr-more" href="{art_url(x, l)}">{e(Z["review"])}</a></article>')
        mid += f'<section class="mp-sow"><h2 class="gp-h">★ {e(Z["gotw"])} <small>{e(Z["gotw_n"])}</small></h2><div class="sow-grid">{sg}</div></section>'
    mid += games_releases(l, day0, ndays=8, nmax=18)
    # E-Sport & Event-Radar: E-Sport-/Showcase-Meldungen der letzten 30 Tage + die nächsten Turniere
    cut30 = (d0 - _dg.timedelta(days=29)).isoformat()
    evw = re.compile(r'e-sport|esport|turnier|showcase|state of play|nintendo direct|game awards|gamescom|xbox games showcase|summer game fest|tokyo game show', re.I)
    rad = [x for x in allg if x['date'] >= cut30 and l in x and ('g_esport' in g_genres(x) or evw.search(' '.join([x['de'].get('t', ''), x['de'].get('d', '')])))][:6]
    nxt = sorted([x for x in (GAMES.get('events') or {}).get('events', []) if x['to'] >= day0 and x.get('kind') in ('esport', 'showcase', 'award')], key=lambda x: x['from'])[:6]
    if rad or nxt:
        tl = ''.join(f'<li><a href="{art_url(x, l)}"><span class="tr-g">{e(SUB[l][g_genres(x)[0]][0]) if g_genres(x) else "▶"}</span><b>{e(x[l]["t"])}</b><time datetime="{x["date"]}">{num_date(x["date"])}</time></a></li>' for x in rad)
        tl += ''.join(f'<li><a href="{e(x["src"]["u"])}" rel="noopener nofollow" target="_blank"><span class="tr-g tr-ev">{e(Z["kinds"].get(x["kind"], ""))}</span><b>{e(x["name"])}' + (f' <small>· {e(x["game"])}</small>' if x.get('game') else '') + f'</b><time datetime="{x["from"]}">{num_date(x["from"])}</time></a></li>' for x in nxt)
        mid += f'<section class="mp-tour"><h2 class="gp-h">◎ {e(Z["radar"])}</h2><ul class="tr-list">{tl}</ul></section>'
    mid += games_events(l, day0, only=('messe', 'showcase', 'award'), nmax=10)
    return top, mid
# ---- TWN FILM Seitenblöcke (Nedy 28.10.2026): Kategorie-Raster, Neu im Kino, PLANET EARTH FILMFESTIVAL (Festival-Bühne), Festival-Kalender, Kino-Radar, Streaming-Kalender
FILM = {}   # content/film/*.json; 'hist' = alle Film-Meldungen (im Bau gesetzt)
def load_film():
    for n in ('kinostarts', 'streaming', 'festivals', 'planet-earth', 'collage'):
        fp = os.path.join(HERE, 'content', 'film', n + '.json')
        if os.path.exists(fp): FILM[n] = json.load(open(fp, encoding='utf-8'))
FZU = {'bg': dict(genres='Категории', fsub='Кино · Стрийминг · Трейлъри · Ревюта · Фестивали', allg='Всички категории', gempty='В категория „{g}“ скоро ще се появят първите материали на редакцията.', glatest='Най-новото от киното',
                  week='Нови в киното тази седмица', week_n='Премиери в Германия', kino='Кино-радар', kino_n='Премиери в германските кина', kinonote='Според дистрибуторите към {d}; възможни са промени.', stream='Стрийминг календар', streamnote='Според стрийминг услугите към {d}; възможни са промени.',
                  fcal='Календар на фестивалите и наградите', fcalnote='Дати според организаторите към {d}; възможни са промени.', kinds={'festival': 'Фестивал', 'award': 'Награди', 'kurzfilm': 'Късометражно', 'doku': 'Документално', 'animation': 'Анимация', 'own': 'TWN фестивал'},
                  dir='Режисьор', src='Източници', toart='Към статията →', film='филм', serie='сериал', vids='Трейлъри и видеа', news='Новини', days=['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Нд'], top='Акцент',
                  pe_kick='Нашият фестивал', pe_dates='19–24 юли 2027 · Reichshof, Байройт', pe_site='Към сайта на фестивала', pe_submit='Подай филм (FilmFreeway)', pe_cats='Награди', pe_news='Новини за фестивала', pe_more='Всичко за филмовите фестивали →', pe_count='още {n} дни', pe_live='Фестивалът тече', pe_none='Новините на TWN за PLANET EARTH FILMFESTIVAL ще се появят тук.', fvids='Видеа от фестивалите'),
       'de': dict(genres='Kategorien', fsub='Kino · Streaming · Trailer · Reviews · Festivals', allg='Alle Kategorien', gempty='In der Kategorie „{g}“ erscheinen in Kürze die ersten Beiträge der Redaktion.', glatest='Neueste Film-Meldungen',
                  week='Neu im Kino diese Woche', week_n='Bundesweite Kinostarts', kino='Kino-Radar', kino_n='Kommende Kinostarts in Deutschland', kinonote='Nach Angaben der Verleiher, Stand {d}; Änderungen möglich.', stream='Streaming-Kalender', streamnote='Nach Angaben der Streamingdienste, Stand {d}; Änderungen möglich.',
                  fcal='Festival- & Preiskalender', fcalnote='Termine laut Veranstaltern, Stand {d}; Änderungen möglich.', kinds={'festival': 'Festival', 'award': 'Preise', 'kurzfilm': 'Kurzfilm', 'doku': 'Dokumentarfilm', 'animation': 'Animation', 'own': 'TWN-Festival'},
                  dir='Regie', src='Quellen', toart='Zum Artikel →', film='Film', serie='Serie', vids='Trailer & Videos', news='News', days=['Mo', 'Di', 'Mi', 'Do', 'Fr', 'Sa', 'So'], top='Highlight',
                  pe_kick='Unser Festival', pe_dates='19.–24. Juli 2027 · Reichshof Bayreuth', pe_site='Zur Festival-Website', pe_submit='Film einreichen (FilmFreeway)', pe_cats='Preise', pe_news='Neues vom Festival', pe_more='Alles zu Filmfestivals →', pe_count='noch {n} Tage', pe_live='Das Festival läuft', pe_none='Hier erscheinen die TWN-Berichte zum PLANET EARTH FILMFESTIVAL.', fvids='Videos von den Festivals'),
       'en': dict(genres='Categories', fsub='Cinema · Streaming · Trailers · Reviews · Festivals', allg='All categories', gempty='The first stories in the “{g}” category will appear here soon.', glatest='Latest film news',
                  week='New in cinemas this week', week_n='Nationwide releases in Germany', kino='Cinema radar', kino_n='Upcoming cinema releases in Germany', kinonote='According to distributors as of {d}; subject to change.', stream='Streaming calendar', streamnote='According to the streaming services as of {d}; subject to change.',
                  fcal='Festival & awards calendar', fcalnote='Dates according to organisers as of {d}; subject to change.', kinds={'festival': 'Festival', 'award': 'Awards', 'kurzfilm': 'Short film', 'doku': 'Documentary', 'animation': 'Animation', 'own': 'TWN festival'},
                  dir='Director', src='Sources', toart='Read more →', film='film', serie='series', vids='Trailers & videos', news='News', days=['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'], top='Highlight',
                  pe_kick='Our festival', pe_dates='19–24 July 2027 · Reichshof Bayreuth', pe_site='Festival website', pe_submit='Submit a film (FilmFreeway)', pe_cats='Awards', pe_news='Festival news', pe_more='All about film festivals →', pe_count='{n} days to go', pe_live='The festival is on', pe_none='TWN coverage of the PLANET EARTH FILMFESTIVAL will appear here.', fvids='Festival videos')}
def film_grid(l, cur=None):
    """TWN FILM: 21 Kategorien in 3 Reihen zu je 7 (Nedy 28.10.2026). Zähler = alle Beiträge der Kategorie."""
    Z = FZU[l]; pool = FILM.get('hist') or []
    rows = ''
    for i, (lab, keys) in enumerate(FROWS):
        tiles = ''
        for k in keys:
            n = sum(1 for x in pool if k in f_genres(x))
            tiles += (f'<a class="mg{" on" if k == cur else ""}{" mg-0" if not n else ""}{" mg-pe" if k == "f_fest" else ""}" href="{sub_url("film", k, l)}"' + (' aria-current="page"' if k == cur else '') +
                      f'><b>{e(SUB[l][k][0])}</b>' + (f'<span>{n}</span>' if n else '') + '</a>')
        rows += f'<div class="mg-row mg-r{i + 1}"><h3>{i + 1:02d} — {e(lab[l])}</h3><div class="mg-tiles">{tiles}</div></div>'
    allc = ' on' if cur is None else ''
    C = (FILM.get('collage') or {}).get('photos') or []
    crl = (LX({'bg': 'Колаж в заглавието', 'de': 'Collage im Kopf', 'en': 'Header collage'})[l] + ': ' + ' · '.join(f'<a href="{e(x["page"])}" rel="noopener nofollow" target="_blank">{e(x["art"])}</a> ({e(x["lic"])})' for x in C)
           + LX({'bg': ' – Wikimedia Commons, изрязани и оцветени; колажът е под лиценз CC BY-SA 4.0', 'de': ' – Wikimedia Commons, zugeschnitten und eingefärbt; Collage unter CC BY-SA 4.0', 'en': ' – Wikimedia Commons, cropped and recoloured; collage licensed CC BY-SA 4.0'})[l]) if C else ''
    return (f'<section class="mg-wrap fg-wrap" aria-label="{e(Z["genres"])}"><div class="mg-head"><p class="mg-kick">TERRA WORLD NEWS</p><p class="mg-brand">FILM</p>'
            f'<p class="mg-sub">{e(Z["fsub"])}</p><a class="mg-all{allc}" href="{sec_url("film", l)}">{e(Z["allg"])}</a></div>{rows}' + (f'<p class="mg-cr">{crl}</p>' if crl else '') + '</section>')
def f_chip(k, l):
    return f'<a class="rl-g rl-r{FROW.get(k, 0) + 1}" href="{sub_url("film", k, l)}">{e(SUB[l][k][0])}</a>' if k in FROW else ''
def _f_match(title):
    """TWN-Meldung zu einem Filmtitel (für Bild/Trailer-Link), neueste zuerst."""
    t = re.sub(r'[„“"”:–-].*$', '', title).strip().lower() if len(title) > 40 else title.lower()
    t = t.split(' – ')[0].strip()
    if len(t) < 4: return None
    for x in sorted(FILM.get('hist') or [], key=lambda x: (x['date'], x['time']), reverse=True):
        if t in (x.get('de') or {}).get('t', '').lower(): return x
    return None
def film_kino(l, day0, cat=None, weeks=4, nmax=None):
    import datetime as _df
    Z = FZU[l]; K = FILM.get('kinostarts') or {}
    rr = [r for r in K.get('starts', []) if r['date'] >= day0 and (cat is None or cat == r.get('g') or cat in (r.get('gs') or []))]
    if not rr: return ''
    days = sorted({r['date'] for r in rr})[:weeks]
    rr = sorted([r for r in rr if r['date'] in days], key=lambda r: (r['date'], not r.get('top'), r['title']))
    if nmax: rr = rr[:nmax]; days = sorted({r['date'] for r in rr})
    rk = ''
    for dd in days:
        rows = ''
        for r in [r for r in rr if r['date'] == dd]:
            m = _f_match(r['title'])
            ttl = f'<a href="{art_url(m, l)}">{e(r["title"])}</a>' if m and l in m else e(r['title'])
            rows += (f'<li{" class=" + chr(34) + "fk-top" + chr(34) if r.get("top") else ""}>{f_chip(r.get("g"), l)}<b>{ttl}</b>' + (f' <small>({e(r["orig"])})</small>' if r.get('orig') else '')
                     + f' <small class="rl-pf">{e(r.get("country", ""))}' + (f' · {e(Z["dir"])}: {e(r["dir"])}' if r.get('dir') else '') + '</small>'
                     + (f' <a class="rl-s" href="{e(r["src"]["u"])}" rel="noopener nofollow" target="_blank" title="{e(r["src"]["n"])}">↗</a>' if r.get('src') else '') + '</li>')
        rk += f'<div class="rl-day"><h3>{e(Z["days"][_df.date.fromisoformat(dd).weekday()])}, {short_date(dd, l)}</h3><ul>{rows}</ul></div>'
    srcs = ''.join(f'<li><a href="{e(x["u"])}" rel="noopener nofollow" target="_blank">{e(x["n"])}</a></li>' for x in K.get('src', []))
    return (f'<section class="mp-rel fk-rel"><h2 class="gp-h">◉ {e(Z["kino"] + (" · " + SUB[l][cat][0] if cat else ""))} <small>{e(Z["kino_n"])}</small></h2><div class="rl-grid">{rk}</div><p class="rl-note">{e(Z["kinonote"].format(d=short_date(K.get("asof", day0), l)))}</p>'
            + (f'<details class="rl-src"><summary>{e(Z["src"])}</summary><ul>{srcs}</ul></details>' if srcs else '') + '</section>')
def film_stream(l, day0, cat=None, nmax=14):
    import datetime as _df
    Z = FZU[l]; S = FILM.get('streaming') or {}
    rr = [r for r in S.get('items', []) if r['date'] >= day0 and (cat is None or cat == r.get('g') or cat in (r.get('gs') or []) or (cat == 'f_series' and r.get('kind') == 'serie'))]
    if not rr: return ''
    rr = sorted(rr, key=lambda r: (r['date'], not r.get('top')))[:nmax]
    li = ''
    for r in rr:
        kd = Z['serie'] if r.get('kind') == 'serie' else Z['film']
        li += (f'<li><span class="st-d">{e(short_date(r["date"], l))}</span><span class="st-svc">{e(r.get("svc", ""))}</span>{f_chip(r.get("g"), l)}<b>{e(r["title"])}</b>'
               f' <small>{e(kd)}' + (f' · {e(r["season"])}' if r.get('season') else '') + '</small>' + (f' <a class="rl-s" href="{e(r["src"]["u"])}" rel="noopener nofollow" target="_blank" title="{e(r["src"]["n"])}">↗</a>' if r.get('src') else '') + '</li>')
    return (f'<section class="mp-st"><h2 class="gp-h">▶ {e(Z["stream"] + (" · " + SUB[l][cat][0] if cat else ""))}</h2><ul class="st-list">{li}</ul>'
            f'<p class="rl-note">{e(Z["streamnote"].format(d=short_date(S.get("asof", day0), l)))}</p></section>')
def film_fcal(l, day0, nmax=10, only=None):
    Z = FZU[l]; F = FILM.get('festivals') or {}
    ev = sorted([x for x in F.get('fests', []) if x['to'] >= day0 and (only is None or x.get('kind') in only)], key=lambda x: x['from'])[:nmax]
    if not ev: return ''
    def rng(x): return short_date(x['from'], l) + (f' – {short_date(x["to"], l)}' if x['to'] != x['from'] else '')
    li = ''
    for x in ev:
        pl = (x.get('place') or {}); pl = pl.get(l) or pl.get('en', '') if isinstance(pl, dict) else pl
        live = x['from'] <= day0 <= x['to']
        li += (f'<li class="ev-{e(x.get("kind", ""))}{" ev-live" if live else ""}"><span class="ev-d">{e(rng(x))}</span><span class="ev-k">{e(Z["kinds"].get(x.get("kind"), ""))}</span>'
               f'<b>{e(x["name"])}</b><span class="ev-p">{e(pl)}</span><p>{e(L(x.get("d", {}), l))}</p>' + (f'<a class="ev-s" href="{e(x["src"]["u"])}" rel="noopener nofollow" target="_blank">{e(x["src"]["n"])} ↗</a>' if x.get('src') else '') + '</li>')
    return (f'<section class="mp-ev"><h2 class="gp-h">✦ {e(Z["fcal"])}</h2><ul class="ev-list">{li}</ul>'
            f'<p class="rl-note">{e(Z["fcalnote"].format(d=short_date(F.get("asof", day0), l)))}</p></section>')
def film_pe(l, day0, big=False):
    """PLANET EARTH FILMFESTIVAL – eigene Marke (Nedy 28.10.2026), immer mit Transparenzhinweis."""
    import datetime as _df
    P = FILM.get('planet-earth') or {}
    if not P: return ''
    Z = FZU[l]
    d0 = _df.date.fromisoformat(day0); a = _df.date.fromisoformat(P['from']); b = _df.date.fromisoformat(P['to'])
    cd = Z['pe_live'] if a <= d0 <= b else (Z['pe_count'].format(n=(a - d0).days) if d0 < a else '')
    pe_its = sorted([x for x in (FILM.get('hist') or []) if x.get('pe') and l in x], key=lambda x: (x['date'], x['time']), reverse=True)[:4 if big else 2]
    news = ''.join(f'<li><a href="{art_url(x, l)}"><time datetime="{x["date"]}">{num_date(x["date"])}</time> {e(x[l]["t"])}</a></li>' for x in pe_its)
    cats = ''.join(f'<li>{e(c)}</li>' for c in (P.get('cats') or {}).get(l, []))
    return (f'<section class="pe{" pe-big" if big else ""}" aria-label="PLANET EARTH FILMFESTIVAL"><div class="pe-in">'
            f'<div class="pe-top"><div class="pe-txt">'
            f'<p class="pe-kick">★ {e(Z["pe_kick"])} ★</p><p class="pe-brand"><span>PLANET EARTH</span><b>FILMFESTIVAL</b></p>'
            f'<p class="pe-date">{e(Z["pe_dates"])}' + (f' <i>{e(cd)}</i>' if cd else '') + '</p>'
            f'<p class="pe-about">{e(L(P.get("about", {}), l))}</p>'
            f'<div class="pe-cta"><a class="pe-btn" href="{e(P["site"])}" rel="noopener" target="_blank">{e(Z["pe_site"])} ↗</a><a class="pe-btn pe-btn2" href="{e(P["submit"])}" rel="noopener" target="_blank">{e(Z["pe_submit"])} ↗</a></div>'
            f'</div><a class="pe-logo" href="{e(P["site"])}" rel="noopener" target="_blank" aria-hidden="true" tabindex="-1">'
            '<img src="/assets/film/planet-earth-logo-1000.webp" srcset="/assets/film/planet-earth-logo-600.webp 600w, /assets/film/planet-earth-logo-1000.webp 1000w" sizes="(max-width:760px) 90vw, 440px" width="1000" height="592" alt="" loading="lazy" decoding="async"></a></div>'
            + (f'<div class="pe-cats"><h3>{e(Z["pe_cats"])} <small>({e(L(P.get("cats_note", {}), l))})</small></h3><ul>{cats}</ul></div>' if big and cats else '')
            + f'<div class="pe-news"><h3>{e(Z["pe_news"])}</h3>' + (f'<ul>{news}</ul>' if news else f'<p>{e(Z["pe_none"])}</p>') + '</div>'
            + ('' if big else f'<a class="pe-more" href="{sub_url("film", "f_fest", l)}">{e(Z["pe_more"])}</a>')
            + f'<p class="pe-disc">{e(L(P.get("disclosure", {}), l))}</p></div></section>')
def film_week(l, day0):
    """Neu im Kino diese Woche: bis zu 3 Starts des aktuellen Kino-Donnerstags (Highlights zuerst)."""
    import datetime as _df
    Z = FZU[l]; K = FILM.get('kinostarts') or {}
    d0 = _df.date.fromisoformat(day0)
    wk = [r for r in K.get('starts', []) if abs((_df.date.fromisoformat(r['date']) - d0).days) <= 3]
    if not wk: return ''
    wk = sorted(wk, key=lambda r: (not r.get('top'), r['title']))[:3]
    cards = ''
    for r in wk:
        m = _f_match(r['title'])
        bgimg = f' style="background-image:url({m["img"]["f"]})"' if m and m.get('img') else ''
        v = (m['yt'] if isinstance(m['yt'], dict) else m['yt'][0]) if m and m.get('yt') else None
        head = (f'<div class="yt gr-yt sow-yt" data-yt="{e(v["id"])}"{bgimg}><span class="gr-badge">{e(short_date(r["date"], l))}</span><button type="button" class="yt-play">{e(UI[l]["play"])}</button><span class="yt-note">{e(UI[l]["ytnote"])}</span></div>'
                if v else f'<div class="sow-yt gs-img{"" if bgimg else " fw-card"}"{bgimg}><span class="gr-badge">{e(short_date(r["date"], l))}</span>' + ('' if bgimg else f'<b class="fw-t">{e(r["title"])}</b>') + '</div>')
        chips = ''.join(f_chip(k, l) for k in [r.get('g')] + (r.get('gs') or [])[:2])
        cards += (f'<article class="sow gotw">{head}<div class="gotw-c">{chips}</div><h3>' + (f'<a href="{art_url(m, l)}">{e(r["title"])}</a>' if m and l in m else e(r['title'])) + '</h3>'
                  + f'<p>{e(r.get("country", ""))}' + (f' · {e(Z["dir"])}: {e(r["dir"])}' if r.get('dir') else '') + '</p>'
                  + (f'<a class="gr-more" href="{art_url(m, l)}">{e(Z["toart"])}</a>' if m and l in m else '') + '</article>')
    return f'<section class="mp-sow"><h2 class="gp-h">★ {e(Z["week"])} <small>{e(Z["week_n"])}</small></h2><div class="sow-grid">{cards}</div></section>'
UTD = {'de': dict(kick='In eigener Sache · Startschuss für unsere Trilogie', tag='Bleib im Licht.', sub='Eine Sci-Fi-Horror-Trilogie in drei Teilen von Nedy John Cross',
                  intro='Unter den Bergen Bulgariens erwacht etwas. Die Drehbücher aller drei Teile sind fertig geschrieben – jetzt fällt der Startschuss für UNDER THE DARK. Vor uns liegt eine Reise über viele Jahre: drei Filme, drei Generationen, eine Welt ohne Licht. Eine internationale Koproduktion aus den USA, Deutschland und Bulgarien.',
                  parts=('Teil 1', 'Teil 2', 'Teil 3'), status='Projektstart · Drehbücher fertig · Teil 1 bis 3 in Entwicklung', cta='Zur Trilogie auf underthedark.com', more='Mehr erfahren', cr='Konzeptbilder: © 2026 Nedy John Cross', url='https://www.underthedark.com/de/'),
       'bg': dict(kick='Наша продукция · Старт на нашата трилогия', tag='Остани в светлината.', sub='Научнофантастична хорър трилогия в три части от Неди Джон Крос',
                  intro='Нещо се пробужда под планините на България. Сценариите и на трите части са завършени – сега даваме старт на UNDER THE DARK. Пред нас е пътуване, което ще продължи години: три филма, три поколения, един свят без светлина. Международна копродукция между САЩ, Германия и България.',
                  parts=('Част 1', 'Част 2', 'Част 3'), status='Старт на проекта · Сценариите са готови · Части 1 до 3 в разработка', cta='Към трилогията на underthedark.com', more='Научи повече', cr='Концептуални изображения: © 2026 Nedy John Cross', url='https://www.underthedark.com/bg/'),
       'en': dict(kick='Our own production · The journey begins', tag='Stay in the light.', sub='A sci-fi horror trilogy in three parts by Nedy John Cross',
                  intro='Something is waking beneath the mountains of Bulgaria. The screenplays for all three parts are finished – and now UNDER THE DARK officially gets under way. Ahead of us lies a journey of many years: three films, three generations, a world without light. An international co-production between the USA, Germany and Bulgaria.',
                  parts=('Part 1', 'Part 2', 'Part 3'), status='Project launch · Screenplays complete · Parts 1 to 3 in development', cta='Discover the trilogy at underthedark.com', more='Learn more', cr='Concept art: © 2026 Nedy John Cross', url='https://www.underthedark.com/')}
def utd_banner(l):
    """UNDER THE DARK – Ankündigung der eigenen Trilogie auf der Film-Startseite, direkt unter dem Kategorie-Kasten (Nedy 05.12.2026)."""
    U = UTD[l]; ps = ('How It All Began', 'The Invasion', 'The Sun Warriors')
    tri = ''.join(f'<span><b>{e(U["parts"][i])}</b>{e(p)}</span>' for i, p in enumerate(ps))
    return (f'<a class="utd" href="{U["url"]}" target="_blank" rel="noopener" aria-label="UNDER THE DARK – {e(U["cta"])}">'
            f'<div class="utd-txt"><p class="utd-kick"><span class="utd-dot"></span>{e(U["kick"])}</p>'
            f'<img class="utd-logo" src="/assets/film/utd-logo.webp" alt="UNDER THE DARK" width="800" height="400">'
            f'<p class="utd-sub">{e(U["sub"])}</p><p class="utd-tri">{tri}</p><p class="utd-intro">{e(U["intro"])}</p>'
            f'<p class="utd-st">{e(U["status"])}</p><span class="utd-more">{e(U["more"])} →</span></div>'
            f'<p class="utd-cr">{e(U["cr"])}</p></a>')
def film_extras(l, its, day0, cat=None):
    """(oben, mitte, nach Festivals) für die Film-Seite."""
    Z = FZU[l]
    # Hervorgehobener Film-Beitrag (Nedy 23.12.2026, z. B. Nachruf): "featfilm": {"until": "JJJJ-MM-TT"} → großer Kasten ganz oben
    _fx = sorted([x for x in (FILM.get('hist') or []) + list(its) if x.get(l) and (x.get('featfilm') or {}).get('until', '') >= str(day0)[:10] >= x.get('date', '9')], key=lambda x: (x['date'], x['time']), reverse=True)
    top = film_grid(l, cat) + ('' if cat else (ex_block(_fx[0], l, (_fx[0].get('featfilm') or {}).get('lab', {}).get(l)) if _fx else '') + utd_banner(l))
    if cat:
        mid = ''
        if cat == 'f_fest': top += film_pe(l, day0, big=True)
        if not any(cat in f_genres(x) for x in its):
            nw = sorted(FILM.get('hist') or [], key=lambda x: (x['date'], x['time']), reverse=True)[:6]
            mid += f'<p class="mg-empty">{e(Z["gempty"].format(g=SUB[l][cat][0]))}</p>'
            if nw: mid += f'<h2 class="gp-h">{e(Z["glatest"])}</h2><div class="gs-grid">' + ''.join(
                f'<article class="gs"><a href="{art_url(x, l)}"><div class="gs-img"' + (f' style="background-image:url({x["img"]["f"]})"' if x.get('img') else '') + f'></div>{kick(x, l)}<h3>{e(x[l]["t"])}</h3></a></article>' for x in nw if l in x) + '</div>'
        if cat == 'f_fest': mid += film_fcal(l, day0, nmax=40)
        elif cat == 'f_series': mid += film_stream(l, day0, cat=cat, nmax=30)
        elif cat == 'f_short': mid += film_fcal(l, day0, nmax=12, only=('kurzfilm',))
        elif cat == 'f_industry': mid += film_fcal(l, day0, nmax=8, only=('award',))
        else: mid += film_kino(l, day0, cat=cat, weeks=12, nmax=24) + film_stream(l, day0, cat=cat, nmax=12)
        return top, mid, ''
    mid = film_week(l, day0) + film_pe(l, day0)
    after = film_fcal(l, day0, nmax=8) + film_kino(l, day0, weeks=4) + film_stream(l, day0, nmax=14)
    return top, mid, after
# ---- POP-FOLK (Nedy 26.10.2026): eigene, üppige Genre-Seite mit 7 Ländern, Videos, Boulevard und Stars. Items aus content/<datum>-popfolk.json (Feld "pfk": "video" | "news" | "boulevard", "land").
PF_LANDS = [  # (Code, Flagge, Land DE/BG/EN, Stil DE/BG/EN)
 ('bg', '🇧🇬', ('Bulgarien', 'България', 'Bulgaria'), ('Chalga', 'Чалга', 'Chalga')),
 ('rs', '🇷🇸', ('Serbien', 'Сърбия', 'Serbia'), ('Turbo-Folk', 'Турбофолк', 'Turbo-folk')),
 ('ro', '🇷🇴', ('Rumänien', 'Румъния', 'Romania'), ('Manele', 'Манеле', 'Manele')),
 ('gr', '🇬🇷', ('Griechenland', 'Гърция', 'Greece'), ('Modern Laïko & Skiladiko', 'Модерно лайко и скиладико', 'Modern laïko & skyladiko')),
 ('tr', '🇹🇷', ('Türkei', 'Турция', 'Turkey'), ('Arabesk-Pop', 'Арабеск поп', 'Arabesque pop')),
 ('al', '🇦🇱🇽🇰', ('Albanien & Kosovo', 'Албания и Косово', 'Albania & Kosovo'), ('Tallava', 'Талава', 'Tallava')),
 ('ba', '🇧🇦', ('Bosnien und Herzegowina', 'Босна и Херцеговина', 'Bosnia and Herzegovina'), ('Turbo-Folk & Sevdah-Fusion', 'Турбофолк и севдах фюжън', 'Turbo-folk & sevdah fusion')),
]
_LI = {'de': 0, 'bg': 1, 'en': 2}
PFU = {'de': dict(tag='Chalga · Turbo-Folk · Manele · Laïko · Arabesk · Tallava · Sevdah', vids='Videos des Tages', boul='Boulevard', stars='Die Stars', lands='Sieben Länder, ein Sound', news='Pop-Folk-News', more='Weitere Meldungen', nolands='Hier erscheinen in Kürze Meldungen aus {x}.', mv='Musikvideo', live='Live', play='▶ Video abspielen', read='Weiterlesen →', star_cr='Fotos: Wikimedia Commons, zugeschnitten; die Collage im Kopf der Seite ist aus diesen Fotos zusammengesetzt und eingefärbt (CC BY-SA 4.0).'),
       'bg': dict(tag='Чалга · Турбофолк · Манеле · Лайко · Арабеск · Талава · Севдах', vids='Видеата на деня', boul='Клюки', stars='Звездите', lands='Седем държави, един звук', news='Новини от попфолка', more='Още новини', nolands='Скоро тук ще се появят новини от {x}.', mv='Видеоклип', live='На живо', play='▶ Пусни видеото', read='Прочети →', star_cr='Снимки: Wikimedia Commons, изрязани; колажът в горната част на страницата е съставен от тези снимки и оцветен (CC BY-SA 4.0).'),
       'en': dict(tag='Chalga · Turbo-folk · Manele · Laïko · Arabesque · Tallava · Sevdah', vids='Videos of the day', boul='Gossip', stars='The stars', lands='Seven countries, one sound', news='Pop-folk news', more='More stories', nolands='Stories from {x} will appear here soon.', mv='Music video', live='Live', play='▶ Play video', read='Read more →', star_cr='Photos: Wikimedia Commons, cropped; the header collage is assembled from these photos and recoloured (CC BY-SA 4.0).')}
def pf_land(it):
    return next((x for x in PF_LANDS if x[0] == it.get('land')), None)
def popfolk_page(l, its, day0, others, SX):
    """Pop-Folk-Genre-Seite: Hero, Länder-Chips, 3 Videos, Boulevard, Stars, Länder-Blöcke, News, Genre-Raster."""
    P = PFU[l]; li = _LI[l]; u = UI[l]
    its = sorted(its, key=lambda x: (x['date'], x['time']), reverse=True)
    def bg(it): return f' style="background-image:url({it["img"]["f"]})"' if it.get('img') else ''
    def flag(it):
        x = pf_land(it); return f'<span class="pf-flag" title="{e(x[2][li])}">{x[1]} {e(x[3][li])}</span>' if x else ''
    def card(it, big=False):
        return (f'<article class="pf-card{" pf-big" if big else ""}"><a href="{art_url(it, l)}"><div class="pf-img"{bg(it)}>' + ('<span class="pf-play" aria-hidden="true">▶</span>' if it.get('yt') else '') +
                f'</div><div class="pf-txt">{flag(it)}<h3>{e(it[l]["t"])}</h3>' + (f'<p>{e(it[l]["d"])}</p>' if big else '') + '</div></a></article>')
    used = set()
    _yv = [x for x in its if x.get('yt')]
    vids = ([x for x in _yv if not x.get('hit')] + [x for x in _yv if x.get('hit')])[:3]; used |= {x['id'] for x in vids}   # neue Clips zuerst, Hits danach
    wall = [x for x in _yv if x['id'] not in used][:12]; used |= {x['id'] for x in wall}   # Video-Wall: weitere Clips (u. a. Pop-Folk-Hits)
    boul = [x for x in its if x.get('pfk') == 'boulevard' and x['id'] not in used][:6]; used |= {x['id'] for x in boul}
    albs = [x for x in its if (x.get('pfk') == 'review' or x.get('gk') == 'review') and x['id'] not in used][:3]; used |= {x['id'] for x in albs}
    # Hero
    chips = ''.join(f'<a class="pf-chip" href="#pf-{c}"><b>{fl}</b><span>{e(n[li])}</span><i>{e(s[li])}</i></a>' for c, fl, n, s in PF_LANDS)
    html = (f'<div class="gp gp-musik gp-popfolk"><div class="pf-hero"><p class="pf-kick">TWN MUSIC</p><h1 class="pf-title">{e(SUB[l]["popfolk"][0])}</h1>'
            f'<p class="pf-tag">{e(P["tag"])}</p></div><div class="gp-main"><div class="gp-panel">'
            f'<nav class="pf-chips" aria-label="{e(P["lands"])}">{chips}</nav>')
    # Videos des Tages
    if vids:
        vc = ''
        for it in vids:
            v = it['yt'] if isinstance(it['yt'], dict) else it['yt'][0]
            im = it.get('img'); cr = f'<p class="gr-cr">{credit(im, l, True)}</p>' if im else ''
            kind = P['live'] if it.get('vk') == 'live' else P['mv']
            vc += (f'<article class="pf-vid"><div class="yt gr-yt" data-yt="{e(v["id"])}"{bg(it)}><span class="gr-badge">{e(kind)}</span>'
                   f'<button type="button" class="yt-play">{e(P["play"])}</button><span class="yt-note">{e(u["ytnote"])}</span></div>{cr}'
                   f'<div class="pf-txt">{flag(it)}<a href="{art_url(it, l)}"><h3>{e(it[l]["t"])}</h3></a><p>{e(it[l]["d"])}</p><p class="gr-yt-src">YouTube · {ch_html(v.get("ch", ""))}</p></div></article>')
        html += f'<h2 class="pf-h">▶ {e(P["vids"])}</h2><div class="pf-vids">{vc}</div>'
    if wall:
        wc = ''
        for it in wall:
            v = it['yt'] if isinstance(it['yt'], dict) else it['yt'][0]
            wc += (f'<article class="pf-vid pf-wv"><div class="yt gr-yt" data-yt="{e(v["id"])}"{bg(it)}><span class="gr-badge">{e(P["live"] if it.get("vk") == "live" else P["mv"])}</span>'
                   f'<button type="button" class="yt-play">{e(P["play"])}</button><span class="yt-note">{e(u["ytnote"])}</span></div>'
                   f'<div class="pf-txt">{flag(it)}<a href="{art_url(it, l)}"><h3>{e(it[l]["t"])}</h3></a><p class="gr-yt-src">YouTube · {ch_html(v.get("ch", ""))}</p></div></article>')
        html += f'<h2 class="pf-h">♫ {e(LX({"bg": "Попфолк хитове във видео", "de": "Pop-Folk-Hits im Video", "en": "Pop-folk hits on video"})[l])}</h2><div class="pf-wall">{wc}</div>'
    if albs: html += f'<h2 class="pf-h">◉ {e(LX({"bg": "Нови албуми", "de": "Neue Alben", "en": "New albums"})[l])}</h2><div class="pf-grid pf-boul">' + ''.join(card(x, True) for x in albs) + '</div>'
    if boul: html += f'<h2 class="pf-h pf-h-b">✦ {e(P["boul"])}</h2><div class="pf-grid pf-boul">' + ''.join(card(x, i < 2) for i, x in enumerate(boul)) + '</div>'
    # Stars (content/musik/popfolk-stars.json)
    stars = (MUSIK.get('popfolk-stars') or {}).get('stars') or []
    if stars:
        sc = ''
        for s in stars:
            x = next((y for y in PF_LANDS if y[0] == s.get('land')), None)
            sc += (f'<figure class="pf-star"><div class="pf-star-img" style="background-image:url({e(s["f"])})"></div><figcaption><b>{e(s["name"])}</b>'
                   + (f'<span>{x[1]} {e(x[3][li])}</span>' if x else '') + f'<small><a href="{e(s["page"])}" rel="noopener nofollow" target="_blank">{e(s["art"])}</a>, {e(s["lic"])}</small></figcaption></figure>')
        html += f'<h2 class="pf-h">★ {e(P["stars"])}</h2><div class="pf-stars">{sc}</div><p class="mg-cr">{e(P["star_cr"])}</p>'
    # Länder-Blöcke
    html += f'<h2 class="pf-h">{e(P["lands"])}</h2>'
    for c, fl, n, s in PF_LANDS:
        li_its = [x for x in its if x.get('land') == c and x['id'] not in used][:4]
        used |= {x['id'] for x in li_its}
        body = ('<div class="pf-grid">' + ''.join(card(x) for x in li_its) + '</div>') if li_its else f'<p class="pf-none">{e(P["nolands"].format(x=n[li]))}</p>'
        html += f'<section class="pf-land" id="pf-{c}"><h3 class="pf-lh"><b>{fl}</b> {e(n[li])} <i>{e(s[li])}</i></h3>{body}</section>'
    _rall = [x for x in its if x['id'] not in used]; rest = _rall[:12]   # weitere Seiten: alle älteren Pop-Folk-Beiträge (Nedy 26.10.2026)
    if rest: html += f'<h2 class="pf-h">{e(P["more"])}</h2><div class="pf-grid">' + ''.join(card(x) for x in rest) + '</div>'
    popfolk_page.rest = [_rall[12:][i:i + MPER] for i in range(0, len(_rall) - 12, MPER)] if len(_rall) > 12 else []
    html += mpager(l, 1, len(popfolk_page.rest) + 1, lambda m: mpage_url('popfolk', m, l))
    html = html.replace('<!--PFTOP-->', mpager(l, 1, len(popfolk_page.rest) + 1, lambda m: mpage_url('popfolk', m, l), top=True), 1)
    html += musik_grid(l, 'popfolk') + '<!--PFTOP-->'
    html += f'</div><aside class="sec-side"><h2 class="list-h">{e(SX["other"])}</h2>{others}</aside></div></div>'
    return html
def genre_teaser(l, its):
    """Block „Neu in den Genres“ auf der Musik-Startseite: die neuesten Beiträge der Genre-Aufgaben (Feld "gk")."""
    gx = sorted([x for x in its if l in x and x.get('gk') and not x.get('pfk')], key=lambda x: (x['date'], x['time']), reverse=True)[:8]
    if not gx: return ''
    lab = {'video': ('Video', 'Видео', 'Video'), 'review': ('Review', 'Ревю', 'Review'), 'news': ('News', 'Новини', 'News')}
    cards = ''.join(f'<article class="pf-card gx-card"><a href="{art_url(x, l)}"><div class="pf-img"' + (f' style="background-image:url({x["img"]["f"]})"' if x.get('img') else '') + '>'
                    + ('<span class="pf-play" aria-hidden="true">▶</span>' if x.get('yt') else '') + f'</div><div class="pf-txt"><span class="pf-flag">{e(SUB[l][x["sub"]][0]) if x.get("sub") in SUB[l] else ""} · {e(lab.get(x["gk"], ("", "", ""))[_LI[l]])}</span><h3>{e(x[l]["t"])}</h3></div></a></article>' for x in gx)
    return f'<section class="gx-teaser"><h2 class="gp-h">♫ {e(LX({"bg": "Ново в жанровете", "de": "Neu in den Genres", "en": "New in the genres"})[l])}</h2><div class="pf-grid">{cards}</div></section>'
def popfolk_teaser(l, its):
    """Block „Pop-Folk“ auf der Musik-Startseite: die 4 neuesten Pop-Folk-Meldungen."""
    pf = sorted([x for x in its if x.get('pfk')], key=lambda x: (x['date'], x['time']), reverse=True)[:4]
    if not pf: return ''
    P = PFU[l]
    cards = ''.join(f'<article class="pf-card"><a href="{art_url(x, l)}"><div class="pf-img"' + (f' style="background-image:url({x["img"]["f"]})"' if x.get('img') else '') + '>'
                    + ('<span class="pf-play" aria-hidden="true">▶</span>' if x.get('yt') else '') + f'</div><div class="pf-txt"><h3>{e(x[l]["t"])}</h3></div></a></article>' for x in pf)
    return (f'<section class="pf-teaser"><h2 class="pf-h"><a href="{sub_url("musik", "popfolk", l)}">♛ {e(SUB[l]["popfolk"][0])}</a> <small>{e(P["tag"])}</small></h2>'
            f'<div class="pf-grid">{cards}</div></section>')
MPER = 30   # Musik-Genre-Seiten: 30 Beiträge pro Seite, Blättern mit Seitenzahlen (Nedy 26.10.2026)
def mpager(l, n, total, url, top=False):
    """Nummerierte Seitenleiste (1 2 3 … n) für die Musik-Genre-Seiten."""
    if total < 2: return ''
    lab = LX({'bg': 'Страници', 'de': 'Seiten', 'en': 'Pages'})[l]
    show = sorted({1, total} | set(range(max(1, n - 2), min(total, n + 2) + 1)))
    out, prev = '', 0
    for k in show:
        if k - prev > 1: out += '<span class="mpg-gap">…</span>'
        out += f'<span class="on" aria-current="page">{k}</span>' if k == n else f'<a href="{url(k)}">{k}</a>'
        prev = k
    pv = f'<a class="mpg-nav" href="{url(n - 1)}" aria-label="←">←</a>' if n > 1 else ''
    nx = f'<a class="mpg-nav" href="{url(n + 1)}" aria-label="→">→</a>' if n < total else ''
    if top:   # zusätzlich oben unter dem Genre-Raster (Desktop: ohne langes Scrollen sichtbar)
        al = LX({'bg': 'Архив – страници:', 'de': 'Archiv – Seiten:', 'en': 'Archive – pages:'})[l]
        return f'<nav class="mpg mpg-top" aria-label="{lab}"><b class="mpg-lab">{al}</b>{pv}{out}{nx}</nav>'
    return f'<nav class="mpg" aria-label="{lab}">{pv}{out}{nx}</nav>'
def games_page(l, its, day0, others, SX, kind='games', title=None, mgenre=None, mpage_url=None):
    u = UI[l]; g = dict(GPU[l]); g.update(MPU.get(kind, {}).get(l, {}))
    def thumb_ov(it):   # Nedy 31.10.2026: Profi-Thumbnail – Foto + Verlauf + Kicker + Schlagzeile direkt im Player (Fitness/Gesundheit)
        _s, _k = it.get('s'), it.get('sub')
        if it.get('ex') or (it.get('img') or {}).get('own'): return ''   # eigene Titelbilder (z. B. FilmPartner24) haben schon Schrift
        if not ((_s == 'leben' and _k in ('fitness', 'gesundheit')) or _s in ('history', 'mode', 'ki', 'ai', 'wirtschaft', 'energie', 'auto', 'klima', 'welt', 'europa', 'deutschland', 'bulgarien')): return ''
        k = it.get('kl') if isinstance(it.get('kl'), dict) else {}; kt = k.get(l) or k.get('en') or k.get('de') or ''
        if not kt and _k and _k in SUB.get(l, {}): kt = SUB[l][_k][0]
        if _s == 'leben': pre = 'TWN FITNESS' if _k == 'fitness' else LX({'bg': 'TWN ЗДРАВЕ', 'de': 'TWN GESUNDHEIT', 'en': 'TWN HEALTH', 'es': 'TWN SALUD', 'tr': 'TWN SAĞLIK'})[l]
        else: pre = 'TWN ' + SEC[l][_s][0].upper()
        cls = _k if _s == 'leben' else _s
        return f'<span class="gr-thumb gr-thumb-{cls}" aria-hidden="true"><em>{e(pre)}{(" · " + e(kt)) if kt else ""}</em><strong>{e(it[l]["t"])}</strong></span>'
    def cover_style(it):
        im = it.get('img')
        return f' style="background-image:url({im["f"]})"' if im else ''
    def review(it):
        if not it.get('yt'):   # Review ohne Video (z. B. kein offizielles Single-Video): Foto statt Player
            rv = it.get('rv', {}); im = it.get('img')
            sc = rv.get('score', {}).get(l) if isinstance(rv.get('score'), dict) else rv.get('score')
            meta = ' · '.join(x for x in [rv.get('pf'), (g['rel'] + ' ' + rv['rel']) if rv.get('rel') else ''] if x)
            cr = f'<p class="gr-cr">{credit(im, l, True)}</p>' if im else ''
            return (f'<article class="gr"><div class="gr-media"><a href="{art_url(it, l)}"><div class="gs-img gr-noyt"{cover_style(it)}><span class="gr-badge">{g["badge"]}</span></div></a>{cr}</div>'
                    f'<div class="gr-txt">' + (f'<div class="gr-score">{e(sc)}</div>' if sc else '') + f'<a href="{art_url(it, l)}"><h3>{e(it[l]["t"])}</h3></a>' + (f'<p class="gr-meta">{e(meta)}</p>' if meta else '')
                    + f'<p class="gr-dek">{e(it[l]["d"])}</p><a class="gr-more" href="{art_url(it, l)}">{e(g["more"])}</a></div></article>')
        v = it['yt'] if isinstance(it['yt'], dict) else it['yt'][0]
        rv = it.get('rv', {})
        meta = ' · '.join(x for x in [rv.get('pf'), (g['rel'] + ' ' + rv['rel']) if rv.get('rel') else '', ((g['devl'] + ' ' + rv['dev']) if g.get('devl') else rv['dev']) if rv.get('dev') else ''] if x)
        sc = rv.get('score', {}).get(l) if isinstance(rv.get('score'), dict) else rv.get('score')
        im = it.get('img')
        cvl = LX({'bg': 'Обложка', 'de': 'Albumcover', 'en': 'Album cover'})[l]
        cr = (f'<p class="gr-cr">{credit(im, l, True)}' + (f' · {cvl} {e(it["cover"].get("cr", ""))}' if it.get('cover') else '') + '</p>') if im else ''
        cov = f'<img class="gr-cover" src="{e(it["cover"]["f"])}" alt="{e(it["cover"].get("alt", {}).get(l, ""))}" width="600" height="600" loading="lazy">' if it.get('cover') else ''
        pc = ''.join(f'<li class="p">{e(x)}</li>' for x in rv_list(rv, 'pro', l, 2)) + ''.join(f'<li class="c">{e(x)}</li>' for x in rv_list(rv, 'con', l, 2))
        return (f'<article class="gr"><div class="gr-media"><div class="yt gr-yt" data-yt="{e(v["id"])}"{cover_style(it)}><span class="gr-badge">{g["badge"]}</span>{rv_ring(rv, " rv-ov")}{cov}{thumb_ov(it)}'
                f'<button type="button" class="yt-play">{e(g.get("playb") or u["play"])}</button><span class="yt-note">{e(u["ytnote"])}</span></div>{cr}</div>'
                f'<div class="gr-txt">' + (f'<div class="gr-score">{e(sc)}</div>' if sc else '') +
                f'<a href="{art_url(it, l)}"><h3>{e(it[l]["t"])}</h3></a>' + (f'<p class="gr-meta">{e(meta)}</p>' if meta else '') +
                f'<p class="gr-dek">{e(it[l]["d"])}</p>' + (f'<ul class="rv-mini">{pc}</ul>' if pc else '') + (f'<p class="gr-single">{e(g["single"])}: <b>{e(rv["single"])}</b></p>' if rv.get('single') else '') + f'<p class="gr-yt-src">{e(g["vid"])}: YouTube · {e(v.get("ch", ""))}</p><a class="gr-more" href="{art_url(it, l)}">{e(g["more"])}</a></div></article>')
    def small(it):
        return (f'<article class="gs"><a href="{art_url(it, l)}"><div class="gs-img"{cover_style(it)}>' + ('<span class="rt-play" aria-hidden="true">▶</span>' if it.get('yt') else '') +
                f'</div>{kick(it, l)}<h3>{e(it[l]["t"])}</h3></a></article>')
    today = [it for it in its if it['date'] == day0]
    if kind in ('ai', 'ki'):  # KI / Technologie: 3 Video-Artikel oben, 3 News unten (bevorzugt "mn"), Rest unter „Frühere“
        revs = [it for it in today if it.get('yt')][:4]
        news = ([it for it in today if it.get('mn') and it not in revs] + [it for it in today if not it.get('mn') and it not in revs])[:3]
    elif kind in ('wirtschaft', 'energie', 'leben', 'klima', 'welt', 'europa', 'deutschland', 'bulgarien'):  # Artikel aus den 77: mit Video oben, alle übrigen des Tages als News darunter
        revs = [it for it in today if it.get('yt')][:3]
        news = [it for it in today if it not in revs]
    elif kind in ('games', 'auto', 'mode'):
        revs = [it for it in today if it.get('yt')]
        news = [it for it in today if not it.get('yt')]
    else:  # Film/Musik: Reviews = Items mit rv, News = Items mit "mn"; alte Entertainment-Meldungen laufen unter „Frühere“
        revs = [it for it in today if it.get('rv') and it.get('yt')]
        news = [it for it in today if it.get('mn') and it not in revs]
    if kind == 'history':   # HISTORY (27.10.2026): oben die Videos (FilmPartner24 – History), dann die neuesten Geschichten, Rest im Archiv mit Seitenzahlen
        _srt = sorted(its, key=lambda x: (x['date'], x['time']), reverse=True)
        revs = [x for x in _srt if x.get('yt')][:4]
        news = [x for x in _srt if x not in revs][:9]
    mvids = []
    if kind == 'musik' and mgenre:   # Genre-Seite (Nedy 26.10.2026): 3 Musikvideos, 3 Album-Reviews, Konzerte & News – jeweils die neuesten der letzten 30 Tage
        _srt = sorted(its, key=lambda x: (x['date'], x['time']), reverse=True)
        mvids = [x for x in _srt if x.get('gk') == 'video' and x.get('yt')][:3]
        revs = [x for x in _srt if x.get('rv') and x not in mvids][:3]
        news = [x for x in _srt if x not in mvids and x not in revs and (x.get('mn') or x.get('gk'))][:6]
    if kind == 'film' and mgenre:   # Film-Kategorie (Nedy 28.10.2026): neueste Trailer/Videos, dann News – Rest im Archiv mit Seitenzahlen
        _srt = sorted(its, key=lambda x: (x['date'], x['time']), reverse=True)
        if mgenre == 'f_fest': _srt = [x for x in _srt if x.get('pe')] + [x for x in _srt if x.get('fest') and not x.get('pe')] + [x for x in _srt if not x.get('fest') and not x.get('pe')]   # Festival-Seite: eigenes Festival, dann Festival-Berichte
        revs = [x for x in _srt if x.get('yt')][:4]
        news = [x for x in _srt if x not in revs][:9]
    if kind == 'games' and mgenre:   # Games-Kategorie (Nedy 28.10.2026): neueste Trailer/Reviews, dann News – Rest im Archiv mit Seitenzahlen
        _srt = sorted(its, key=lambda x: (x['date'], x['time']), reverse=True)
        revs = [x for x in _srt if x.get('yt')][:4]
        news = [x for x in _srt if x not in revs][:9]
    if kind == 'games' and not mgenre and title is None:   # Games-Startseite: Specials stehen im eigenen Block oben, nicht noch einmal als „Review“ (Nedy 04.12.2026)
        revs = [x for x in revs if not x.get('special')]; news = [x for x in news if not x.get('special')]
    fests = []
    if kind in ('musik', 'film') and not (kind == 'film' and mgenre):  # Festivals (Musik Di + Fr, Film Mi + Sa, je 3 Artikel mit Video, Feld "fest"): eigener Block, neueste zuerst, letzte 7 Tage
        import datetime as _dfe
        _cut = (_dfe.date.fromisoformat(day0) - _dfe.timedelta(days=7)).isoformat()
        fests = sorted([it for it in its if it.get('fest') and it['date'] >= _cut], key=lambda x: (x['date'], x['time']), reverse=True)[:6]
        revs = [it for it in revs if it not in fests]; news = [it for it in news if it not in fests]
    def fest_card(it):
        v = it['yt'] if isinstance(it['yt'], dict) else it['yt'][0]
        im = it.get('img'); cr = f'<p class="gr-cr">{credit(im, l, True)}</p>' if im else ''
        fl = LX({'bg': 'ФЕСТИВАЛ', 'de': 'FESTIVAL', 'en': 'FESTIVAL'})[l]
        kd = (it.get('fk') or {}).get(l, '')
        return (f'<article class="gr"><div class="gr-media"><div class="yt gr-yt" data-yt="{e(v["id"])}"{cover_style(it)}><span class="gr-badge">{fl}</span>'
                f'<button type="button" class="yt-play">{e(g.get("playb") or u["play"])}</button><span class="yt-note">{e(u["ytnote"])}</span></div>{cr}</div>'
                f'<div class="gr-txt"><a href="{art_url(it, l)}"><h3>{e(it[l]["t"])}</h3></a>' + (f'<p class="gr-meta">{e(kd)}</p>' if kd else '') +
                f'<p class="gr-dek">{e(it[l]["d"])}</p><p class="gr-yt-src">{e(LX({"bg": "Видео", "de": "Video", "en": "Video"})[l])}: YouTube · {ch_html(v.get("ch", ""))}</p><a class="gr-more" href="{art_url(it, l)}">{e(LX({"bg": "Към статията →", "de": "Zum Artikel →", "en": "Read more →"})[l])}</a></div></article>')
    older = [it for it in its if it not in revs and it not in news and it not in fests and it not in mvids]
    mnav = _mtop = ''
    if mpage_url:   # alle Rubriken (Nedy 27.10.2026): nichts löschen, ältere Beiträge auf Seite 2, 3 …   # Genre-Seite: Seite 1 = die ersten 30 früheren Beiträge, Rest auf Seite 2, 3 … (games_page.rest)
        _ch = [older[i:i + MPER] for i in range(0, len(older), MPER)] or [[]]
        older = _ch[0]; games_page.rest = _ch[1:]
        mnav = mpager(l, 1, len(_ch), mpage_url)
        if kind in ('musik', 'history', 'games', 'film'): _mtop = mpager(l, 1, len(_ch), mpage_url, top=True)
    html = f'<div class="gp gp-{kind}"><div class="gp-head"><h1 class="gp-title">{e(title or SEC[l][kind][0])}</h1>{gp_slogan(l)}</div>'
    html += '<div class="gp-main"><div class="gp-panel">'
    if not its and not (kind in ('musik', 'games', 'film') and mgenre): html += f'<p class="gp-empty">{e(u["empty"])}</p>'
    # Breaking News des Tages dieser Rubrik ganz oben (Nedy 24.10.2026: Eilmeldung Binew auch oben unter BULGARIEN)
    brk_top = [it for it in today if it.get('live') and not it.get('yt')] if kind in ('welt', 'europa', 'deutschland', 'bulgarien') else []
    if brk_top:
        news = [it for it in news if it not in brk_top]; older = [it for it in older if it not in brk_top]
        def brk_card(it):
            im = it.get('img'); cr = f'<p class="gr-cr">{credit(im, l, True)}</p>' if im else ''
            return (f'<article class="gr"><div class="gr-media"><a href="{art_url(it, l)}"><div class="gs-img"{cover_style(it)}></div></a>{cr}</div>'
                    f'<div class="gr-txt"><a href="{art_url(it, l)}"><h3>{e(it[l]["t"])}</h3></a><p class="gr-meta">{e(it["time"])}{(" " + u["hour"]) if u["hour"] else ""}</p>'
                    f'<p class="gr-dek">{e(it[l]["d"])}</p><a class="gr-more" href="{art_url(it, l)}">{e(g["more"])}</a></div></article>')
        html += f'<h2 class="gp-h"><b class="brk">{e(u["brk"])}</b></h2>' + ''.join(brk_card(it) for it in brk_top)
    _mx = musik_extras(l, its, day0, mgenre) if kind == 'musik' and (title is None or mgenre) else games_extras(l, its, day0, mgenre) if kind == 'games' and (title is None or mgenre) else film_extras(l, its, day0, mgenre) if kind == 'film' and (title is None or mgenre) else ('', '')
    if kind == 'musik' and mgenre == 'mhistory': revs, news, mvids, older, mnav, _mtop = [], [], [], [], '', ''   # Music History: eigene Abschnitte (mh_page)
    html += _mx[0] + _mtop
    if mvids:
        def mv_card(it):
            v = it['yt'] if isinstance(it['yt'], dict) else it['yt'][0]
            im = it.get('img'); cr = f'<p class="gr-cr">{credit(im, l, True)}</p>' if im else ''
            return (f'<article class="gr"><div class="gr-media"><div class="yt gr-yt" data-yt="{e(v["id"])}"{cover_style(it)}><span class="gr-badge">VIDEO</span>'
                    f'<button type="button" class="yt-play">{e(g.get("playb") or u["play"])}</button><span class="yt-note">{e(u["ytnote"])}</span></div>{cr}</div>'
                    f'<div class="gr-txt"><a href="{art_url(it, l)}"><h3>{e(it[l]["t"])}</h3></a><p class="gr-dek">{e(it[l]["d"])}</p>'
                    f'<p class="gr-yt-src">YouTube · {ch_html(v.get("ch", ""))}</p><a class="gr-more" href="{art_url(it, l)}">{e(LX({"bg": "Към статията →", "de": "Zum Artikel →", "en": "Read more →"})[l])}</a></div></article>')
        html += f'<h2 class="gp-h">▶ {e(LX({"bg": "Музикални видеоклипове", "de": "Musikvideos", "en": "Music videos"})[l])}</h2>' + ''.join(mv_card(it) for it in mvids)
    if revs: html += f'<h2 class="gp-h">▶ {e((LX({"bg": "Ревюта на албуми", "de": "Album-Reviews", "en": "Album reviews"})[l]) if mgenre and kind == "musik" else GZU[l]["vids"] if mgenre and kind == "games" else FZU[l]["vids"] if mgenre and kind == "film" else g["rev"])}</h2>' + ''.join(review(it) for it in revs)
    html += _mx[1]
    if fests: html += f'<h2 class="gp-h">▶ {e((LX({"bg": "Филмови фестивали", "de": "Filmfestivals", "en": "Film festivals"}) if kind == "film" else LX({"bg": "Музикални фестивали", "de": "Musikfestivals", "en": "Music festivals"}))[l])}</h2>' + ''.join(fest_card(it) for it in fests)
    if len(_mx) > 2: html += _mx[2]   # Film: Festival-Kalender, Kino-Radar, Streaming-Kalender
    if news: html += f'<h2 class="gp-h">{e((LX({"bg": "Концерти и новини", "de": "Konzerte & News", "en": "Concerts & news"})[l]) if mgenre and kind == "musik" else g["news"])}</h2><div class="gs-grid">' + ''.join(small(it) for it in news) + '</div>'
    if older: html += f'<h2 class="gp-h">{e(g["older"])}</h2><div class="gs-grid">' + ''.join(small(it) for it in older) + '</div>'
    html += mnav
    html += f'</div><aside class="sec-side"><h2 class="list-h">{e(SX["other"])}</h2>{others}</aside></div></div>'
    return html

def media_article(it, l, paras, facts, noadv, rel, side, SX):
    """Artikel-/Review-Seite für Games, Film und Musik im Layout der Rubrikseite."""
    u = UI[l]; kind = it['s']; g = dict(GPU[l]); g.update(MPU.get(kind, {}).get(l, {}))
    T = it[l]; rv = it.get('rv', {}); im = it.get('img')
    sc = rv.get('score', {}).get(l) if isinstance(rv.get('score'), dict) else rv.get('score')
    meta = ' · '.join(x for x in [rv.get('pf'), (g['rel'] + ' ' + rv['rel']) if rv.get('rel') else '', ((g['devl'] + ' ' + rv['dev']) if g.get('devl') else rv['dev']) if rv.get('dev') else ''] if x)
    bg = f' style="background-image:url({im["f"]})"' if im else ''
    cvl = LX({'bg': 'Обложка', 'de': 'Albumcover', 'en': 'Album cover'})[l]
    cr = (f'<p class="gr-cr">{credit(im, l, True)}' + (f' · {cvl} {e(it["cover"].get("cr", ""))}' if it.get('cover') else '') + '</p>') if im else ''
    if it.get('yt'):
        v = it['yt'] if isinstance(it['yt'], dict) else it['yt'][0]
        cov = f'<img class="gr-cover" src="{e(it["cover"]["f"])}" alt="{e(it["cover"].get("alt", {}).get(l, ""))}" width="600" height="600">' if it.get('cover') else ''
        badge = f'<span class="gr-badge">{g["badge"]}</span>' if rv else ''
        media = (f'<div class="ga-media"><div class="yt gr-yt" data-yt="{e(v["id"])}"{bg}>{badge}{cov}<button type="button" class="yt-play">{e(g.get("playb") or u["play"])}</button>'
                 f'<span class="yt-note">{e(u["ytnote"])}</span></div>{cr}<p class="gr-yt-src">{e(LX({"bg": "Видео", "de": "Video", "en": "Video"})[l] if it.get("fest") else g["vid"])}: YouTube · {ch_html(v.get("ch", ""))} · <a href="https://www.youtube.com/watch?v={e(v["id"])}" rel="noopener nofollow" target="_blank">youtube.com</a></p></div>')
    elif im:
        alt = im.get('alt', {}).get(l, '')
        media = f'<div class="ga-media"><img class="ga-img" src="{im["f"]}" width="{im["w"]}" height="{im["h"]}" alt="{e(alt)}">{cr if im.get("cr") else ""}' + ('' if im.get('cr') else f'<p class="gr-cr">{cap_pre(alt, l)}{credit(im, l, True)}</p>') + '</div>'
    else:
        media = ''
    def small(x):
        st = f' style="background-image:url({x["img"]["f"]})"' if x.get('img') else ''
        return (f'<article class="gs"><a href="{art_url(x, l)}"><div class="gs-img"{st}>' + ('<span class="rt-play" aria-hidden="true">▶</span>' if x.get('yt') else '') +
                f'</div>{kick(x, l)}<h3>{e(x[l]["t"])}</h3></a></article>')
    single = f'<p class="gr-single">{e(g["single"])}: <b>{e(rv["single"])}</b></p>' if rv.get('single') else ''
    html = (f'<div class="gp gp-{kind} ga"><div class="gp-head"><a class="gp-title ga-sec" href="{sec_home(kind, l, it.get('sub'))}">{e(SEC[l][kind][0])}</a>{gp_slogan(l)}</div>'
            f'<div class="gp-main"><article class="gp-panel ga-panel{" spx" if it.get("special") else ""}">' + (f'<p class="spx-badge">{e(it["special"].get(l) or it["special"].get("en", ""))}</p>' if isinstance(it.get('special'), dict) else '') + f'{kick(it, l)}' + (f'<div class="gr-score">{e(sc)}</div>' if sc else '') +
            f'{(f'<p class="ov-line">{e(T["ov"])}</p>' if T.get("ov") else "")}<h1 class="ga-h1">{e(T["t"])}</h1>{(f'<p class="sub-h">{e(T["st"])}</p>' if T.get("st") else "")}' + (f'<p class="gr-meta">{e(meta)}</p>' if meta else '') + f'<p class="ga-dek">{e(T["d"])}</p>'
            f'<div class="byline meta ga-by"><span>{byline_html(it, l)}</span>{review_html(it, l)}<time datetime="{iso(it)}">{PUBL[l]}: {short_date(it["date"], l)}, {it["time"]}{(" " + u["hour"]) if u["hour"] else ""}</time><span>{u["read"].format(m=read_min(it, l))}</span></div>'
            f'{media}{single}{rv_box(it, l)}<div class="body ga-body">{paras}</div>{facts}{noadv}<div class="sources ga-src"><h2>{e(u["src"])}</h2><ul>{LI(it["src"])}</ul></div>'
            + (f'<h2 class="gp-h">{e(u["more"])}</h2><div class="gs-grid">{"".join(small(x) for x in rel)}</div>' if rel else '') +
            f'<p class="ga-back"><a href="{sec_home(kind, l, it.get('sub'))}">← {e(SEC[l][kind][0])}</a></p></article>'
            f'<aside class="sec-side"><h2 class="list-h">{e(SX["other"])}</h2>{side}</aside></div></div>')
    return html

# ---- Fußball: Ligen, Tabellen, Spieltage, Pokale (Daten: content/football/*.json, openfootball CC0 + Redaktion)
FB = {}
FB_ORDER = ['bundesliga', '2-bundesliga', 'premier-league', 'la-liga', 'ligue-1', 'serie-a', 'parva-liga']
def fb_order(l): return (['parva-liga'] + [k for k in FB_ORDER if k != 'parva-liga']) if l == 'bg' else FB_ORDER
FBU = {'bg': dict(season='Сезон', table='Класиране', next='Предстоящ кръг', done='Изиграни кръгове', md='{n}. кръг', cups='Купи', pos='#', team='Отбор', p='М', w='П', d='Р', l='З', g='Голове', gd='ГР', pts='Т',
                  leagues='Лиги', leader='Лидер', lead_pts='т.', ko='Начален час: българско време', noft='–', pp='отложен', src='Данни', open='Към лигата →', upcoming='Предстои', pens='дузпи', aet='след продълж.', tbd='Предстои жребий', nomatch='Все още няма мачове.'),
       'de': dict(season='Saison', table='Tabelle', next='Nächster Spieltag', done='Abgeschlossene Spieltage', md='{n}. Spieltag', cups='Pokale', pos='Pl.', team='Verein', p='Sp', w='S', d='U', l='N', g='Tore', gd='Diff', pts='Pkt',
                  leagues='Ligen', leader='Tabellenführer', lead_pts='Pkt.', ko='Anstoßzeiten: deutsche Zeit', noft='–', pp='verlegt', src='Daten', open='Zur Liga →', upcoming='Anstehend', pens='i.E.', aet='n.V.', tbd='Auslosung steht aus', nomatch='Noch keine Spiele.'),
       'en': dict(season='Season', table='Table', next='Next matchday', done='Completed matchdays', md='Matchday {n}', cups='Cups', pos='#', team='Club', p='P', w='W', d='D', l='L', g='Goals', gd='GD', pts='Pts',
                  leagues='Leagues', leader='Leader', lead_pts='pts', ko='Kick-off times: Central European Time', noft='–', pp='postponed', src='Data', open='Go to league →', upcoming='Upcoming', pens='pens', aet='a.e.t.', tbd='Draw pending', nomatch='No matches yet.')}
UEFA_SUB = {'champions-league': 'championsleague', 'europa-league': 'europaleague', 'conference-league': 'conferenceleague'}   # Datenschlüssel -> Unterrubrik
UEFAU = {'bg': dict(zones='Места 1–8: директно в осминафиналите · 9–24: плейофи · 25–36: отпадат', ko='Квалификации и елиминации', asof='Данни към', agg='Общ резултат', adv='продължава'),
         'de': dict(zones='Plätze 1–8: direkt im Achtelfinale · 9–24: K.-o.-Play-offs · 25–36: ausgeschieden', ko='Qualifikation und K.-o.-Runden', asof='Datenstand', agg='Gesamt', adv='weiter'),
         'en': dict(zones='Places 1–8: straight into the round of 16 · 9–24: knockout play-offs · 25–36: eliminated', ko='Qualifying and knockout rounds', asof='Data as of', agg='Aggregate', adv='through')}
FB_IMG = {}   # key -> img dict (Commons), aus content/football/_images.json

def fb_load():
    FB.clear(); FB_IMG.clear()
    d = os.path.join(HERE, 'content', 'football')
    for k in FB_ORDER:
        fp = os.path.join(d, f'{k}.json')
        if os.path.exists(fp): FB[k] = json.load(open(fp, encoding='utf-8'))
    ip = os.path.join(d, '_images.json')
    if os.path.exists(ip):
        for it in json.load(open(ip, encoding='utf-8')).get('items', []):
            im = it['img']
            if os.path.exists(os.path.join(HERE, 'static', im['f'].lstrip('/'))): FB_IMG[it['id']] = im
    for k in UEFA_SUB:   # Champions League / Europa League (seit 15.10.2026): eigene Unterrubriken unter Sport, Daten aus tools/uefa_import.py
        fp = os.path.join(d, f'{k}.json')
        if os.path.exists(fp): FB[k] = json.load(open(fp, encoding='utf-8'))
    hp = os.path.join(HERE, 'content', 'handball', 'handball-bundesliga.json')   # Handball-Bundesliga (seit 08.10.2026) – gleiche Logik wie Fußball, eigene Unterrubrik
    if os.path.exists(hp): FB['handball-bundesliga'] = json.load(open(hp, encoding='utf-8'))

def fb_url(k, l):
    if k in UEFA_SUB: return sub_url('sport', UEFA_SUB[k], l)
    return sub_url('sport', 'handball', l) if (FB.get(k) or {}).get('sport') == 'handball' else f"{sub_url('sport', 'fussball', l)}{k}/"

def fb_table(lg):
    t = {}
    for m in lg['matches']:
        for x in (m['t1'], m['t2']): t.setdefault(x, [0, 0, 0, 0, 0, 0, 0])  # Sp S U N T GT Pkt
        if m.get('ft') is None: continue
        a, b = m['ft']
        for team, gf, ga in ((m['t1'], a, b), (m['t2'], b, a)):
            r = t[team]; r[0] += 1; r[4] += gf; r[5] += ga
            if gf > ga: r[1] += 1; r[6] += lg.get('pw', 3)   # Handball: 2 Punkte pro Sieg
            elif gf == ga: r[2] += 1; r[6] += 1
            else: r[3] += 1
    return sorted(t.items(), key=lambda kv: (-kv[1][6], -(kv[1][4] - kv[1][5]), -kv[1][4], kv[0]))

def fb_dt(m, lg, l):
    import datetime as _d
    from zoneinfo import ZoneInfo
    try:
        h, mi = (m.get('time') or '00:00').split(':')[:2]
        dt = _d.datetime.fromisoformat(m['date']).replace(hour=int(h), minute=int(mi), tzinfo=ZoneInfo(lg.get('tz', 'Europe/Berlin')))
        loc = dt.astimezone(ZoneInfo('Europe/Sofia' if l == 'bg' else 'Europe/Berlin'))
        wd = WEEKDAYS[l][loc.weekday()][:2 if l != 'en' else 3].capitalize()
        return f'{wd} {loc.day:02d}.{loc.month:02d}.' + (f' {loc.hour:02d}:{loc.minute:02d}' if m.get('time') else '')
    except Exception:
        return '.'.join(reversed(m['date'].split('-')))

def fb_rounds(lg):
    rs = {}
    for m in lg['matches']: rs.setdefault(m['r'], []).append(m)
    return dict(sorted(rs.items()))

def fb_state(lg, today):
    rs = fb_rounds(lg)
    done = [r for r, ms in rs.items() if all(m.get('ft') is not None or m.get('status') == 'postponed' for m in ms) and any(m.get('ft') is not None for m in ms)]
    # Nächster Spieltag = Spieltag des frühesten noch offenen Spiels ab heute (Nedy 16.11.2026: ein verlegtes Nachholspiel
    # des 10. Spieltags im Dezember ließ die Parwa Liga „14. Spieltag ✓ · Nächster Spieltag: 10.“ anzeigen)
    op = [(m.get('date', ''), r) for r, ms in rs.items() for m in ms if m.get('ft') is None and m.get('status') != 'postponed']
    # Offene Spiele der letzten 3 Tage zählen mit (Nedy 06.12.2026: openfootball datiert alle Spiele eines Spieltags auf
    # den ersten Tag – liefen Sonntagsspiele noch, verschwand der 12. Spieltag: weder „abgeschlossen“ noch „nächster“)
    import datetime as _d
    try: lim = (_d.date.fromisoformat(today) - _d.timedelta(days=3)).isoformat() if today else ''
    except Exception: lim = today or ''
    fut = [x for x in op if x[0] >= lim]
    nxt = min(fut)[1] if fut else (min(r for _, r in op) if op else None)
    return rs, done, nxt

def fb_note(n, l):
    if not n: return ''
    n = n.replace('n.V.', FBU[l]['aet']).replace('i.E.', FBU[l]['pens'])
    return n.replace('Gesamt', UEFAU[l]['agg']).replace('weiter:', UEFAU[l]['adv'] + ':') if l != 'de' else n

def fb_match_row(m, lg, l, cup=False):
    a, b = (m.get('t1') or m.get('team1')), (m.get('t2') or m.get('team2'))
    ft = m.get('ft')
    sc = f'<b class="fb-sc">{ft[0]}:{ft[1]}</b>' if ft is not None else (f'<span class="fb-sc fb-open fb-pp">{e(FBU[l]["pp"])}</span>' if m.get('status') == 'postponed' else f'<span class="fb-sc fb-open">{e(FBU[l]["noft"])}</span>')
    when = fb_dt(m, lg, l) if not cup else ('.'.join(reversed(m['date'].split('-'))) if re.match(r'^\d{4}-\d{2}-\d{2}$', m.get('date', '')) else e(m.get('date', '')))
    note = f' <span class="fb-note">{e(fb_note(m.get("note"), l))}</span>' if m.get('note') else ''
    lv = f' data-day="{e(m["date"])}" data-a="{e(a)}" data-b="{e(b)}"' if ft is None and re.match(r'^\d{4}-\d{2}-\d{2}$', m.get('date', '')) else ''
    return f'<tr{lv}><td class="fb-when">{when}</td><td class="fb-t1">{e(a)}</td><td class="fb-scc">{sc}</td><td class="fb-t2">{e(b)}{note}</td></tr>'

# ---- Liebe & Beziehung: Kennenlern-Portale (seit 08.10.2026, Nedys Vorgabe) – Auswahl nach Similarweb-Ranking, keine Werbung/Provision
DATING_SRC = {'de': 'https://www.similarweb.com/top-websites/germany/community-and-society/romance-and-relationships/',
              'bg': 'https://www.similarweb.com/top-websites/bulgaria/community-and-society/romance-and-relationships/'}
DATING = [
 ('de', 'finya.de', 'https://www.finya.de/',
  {'de': 'Singlebörse aus Deutschland, seit über 20 Jahren am Markt. Nach eigenen Angaben komplett kostenlos, finanziert über Werbung; mit Suchfunktion und Partnervorschlägen.',
   'bg': 'Германски сайт за запознанства, на пазара от над 20 години. По собствени данни изцяло безплатен, финансира се от реклама; с търсене и предложения за партньори.',
   'en': 'German singles site, running for more than 20 years. According to the operator completely free, funded by advertising; with search and partner suggestions.'}),
 ('de', 'lablue.de', 'https://www.lablue.de/',
  {'de': 'Kostenlose Partnersuche mit nach eigenen Angaben über 500.000 Singles. Kontaktaufnahme per Chat oder Mail ohne Abo; optional werbefreie Plus-Mitgliedschaft.',
   'bg': 'Безплатно търсене на партньор с над 500 000 профила по данни на сайта. Контакт чрез чат или имейл без абонамент; по желание платено членство без реклами.',
   'en': 'Free partner search with more than 500,000 singles, according to the site. Contact via chat or mail without a subscription; optional ad-free Plus membership.'}),
 ('de', 'lebensfreunde.de', 'https://www.lebensfreunde.de/',
  {'de': 'Gemeinschaft für Menschen ab 50: Partnersuche, Freundschaften, Reisepartner und Live-Treffen. Nach eigenen Angaben über 300.000 Mitglieder in Deutschland.',
   'bg': 'Общност за хора над 50 г.: търсене на партньор, приятелства, спътници за пътуване и срещи на живо. По данни на сайта над 300 000 членове в Германия.',
   'en': 'Community for people over 50: partner search, friendships, travel companions and live meet-ups. More than 300,000 members in Germany, according to the site.'}),
 ('bg', 'elmaz.com', 'https://elmaz.com/',
  {'de': 'Bulgarisches Kennenlern-Portal mit Profilen, Suche und Chat. Laut Similarweb die meistbesuchte Dating-Website in Bulgarien.',
   'bg': 'Български сайт за запознанства с профили, търсене и чат. Според Similarweb – най-посещаваният сайт за запознанства в България.',
   'en': 'Bulgarian dating portal with profiles, search and chat. According to Similarweb the most visited dating website in Bulgaria.'}),
 ('bg', 'zapoznalnik.com', 'https://zapoznalnik.com/',
  {'de': 'Bulgarische Plattform für ernsthafte Bekanntschaften. Nach eigenen Angaben rund 175.000 Nutzer; Registrierung und alle Funktionen außer Profil-Werbung kostenlos.',
   'bg': 'Български сайт за сериозни запознанства. По собствени данни около 175 000 потребители; регистрацията и всички функции без промотирането са безплатни.',
   'en': 'Bulgarian platform for serious relationships. Around 175,000 users according to the site; registration and all features except profile promotion are free.'}),
 ('bg', 'badoo.com', 'https://badoo.com/',
  {'de': 'Internationales Dating-Netzwerk, 2006 in London gegründet und heute Teil von Bumble Inc. Als Website und App verfügbar, auch in Bulgarien stark genutzt.',
   'bg': 'Международна мрежа за запознанства, основана през 2006 г. в Лондон, днес част от Bumble Inc. Достъпна като сайт и приложение, широко използвана и в България.',
   'en': 'International dating network founded in London in 2006, now part of Bumble Inc. Available as website and app, also widely used in Bulgaria.'}),
]
DATU = {'bg': dict(h='Сайтове за запознанства', de='Германия', bg='България', go='Към сайта ↗', rank='Място',
                   note='Подбор: трите най-посещавани сайта за запознанства в съответната държава според Similarweb (категория „Запознанства и връзки“, септември 2026 г.), без еротични платформи. Без реклама, без препоръка и без комисиона. Мобилните приложения не са включени в класацията.',
                   src='Източник'),
        'de': dict(h='Kennenlern-Portale', de='Deutschland', bg='Bulgarien', go='Zur Website ↗', rank='Platz',
                   note='Auswahl: die drei meistbesuchten Dating-Websites im jeweiligen Land laut Similarweb (Kategorie „Dating and Relationships“, September 2026), ohne Erotik-Plattformen. Keine Werbung, keine Empfehlung, keine Provision. Reine App-Nutzung ist im Ranking nicht erfasst.',
                   src='Quelle'),
        'en': dict(h='Dating portals', de='Germany', bg='Bulgaria', go='Visit website ↗', rank='Rank',
                   note='Selection: the three most visited dating websites in each country according to Similarweb (category “Dating and Relationships”, September 2026), excluding adult platforms. No advertising, no endorsement, no commission. App-only use is not covered by the ranking.',
                   src='Source')}
def _dating_img():
    ip = os.path.join(HERE, 'content', 'dating', '_images.json')
    if not os.path.exists(ip): return {}
    return {x['id']: x['img'] for x in json.load(open(ip, encoding='utf-8')).get('items', []) if os.path.exists(os.path.join(HERE, 'static', x['img']['f'].lstrip('/')))}
def dating_block(l):
    DI = _dating_img(); crs = []
    U = DATU[l]; out = f'<section class="dt-sec"><h2 class="gp-h">♥ {e(U["h"])}</h2>'
    for c in ('de', 'bg'):
        cards = ''
        for i, (cc, name, url, txt) in enumerate([x for x in DATING if x[0] == c], start=1):
            _k = name.split('.')[0]; _im = DI.get(_k)
            if _im: crs.append((name, _im))
            _st = f' style="background-image:url({_im["f"]})" role="img" aria-label="{e(_im["alt"][l])}"' if _im else ''
            cards += (f'<article class="dt-card dt-{c}"><a href="{url}" target="_blank" rel="nofollow noopener noreferrer">'
                      f'<div class="dt-top{" dt-ph" if _im else ""}"{_st}><span class="dt-rank">{e(U["rank"])} {i}</span><span class="dt-name">{e(name)}</span></div>'
                      f'<div class="dt-txt"><p>{e(txt[l])}</p><span class="gr-more">{e(U["go"])}</span></div></a></article>')
        out += f'<h3 class="dt-h">{e(U[c])}</h3><div class="fb-grid dt-grid">{cards}</div>'
    out += grid_cr(crs, l)
    out += (f'<p class="dt-note">{e(U["note"])} {e(U["src"])}: <a href="{DATING_SRC["de"]}" target="_blank" rel="noopener">Similarweb DE</a> · '
            f'<a href="{DATING_SRC["bg"]}" target="_blank" rel="noopener">Similarweb BG</a></p></section>')
    return out

# ---- Mode: Block „Im Trend“ (seit 08.10.2026, Nedys Vorgabe) – Daten in content/mode/_trends.json, wöchentlich von der Mode-Aufgabe aktualisiert
TRU = {'bg': dict(h='На мода', asof='Към', src='Източници', more='Източник ↗'),
       'de': dict(h='Im Trend', asof='Stand', src='Quellen', more='Zur Quelle ↗'),
       'en': dict(h='Trending now', asof='As of', src='Sources', more='Source ↗')}
def trend_block(l):
    ip = os.path.join(HERE, 'content', 'mode', '_trends.json')
    if not os.path.exists(ip): return ''
    T = json.load(open(ip, encoding='utf-8')); U = TRU[l]
    _ip = os.path.join(HERE, 'content', 'mode', '_images.json')
    IMG = {x['id']: x['img'] for x in json.load(open(_ip, encoding='utf-8')).get('items', [])} if os.path.exists(_ip) else {}
    out = f'<section class="dt-sec tr-sec"><h2 class="gp-h">✦ {e(U["h"])} <span class="tr-asof">{e(U["asof"])}: {e(nice_date(T["updated"], l))}</span></h2>'
    crs, srcs = [], []
    for g in T.get('groups', []):
        cards = ''
        for it in g['items']:
            im = IMG.get(it['id']); im = im if im and os.path.exists(os.path.join(HERE, 'static', im['f'].lstrip('/'))) else None
            if im: crs.append((it['name'][l], im))
            for sx in it.get('src', []):
                if sx not in srcs: srcs.append(sx)
            st = f' style="background-image:url({im["f"]})" role="img" aria-label="{e(im["alt"][l])}"' if im else ''
            u = it.get('link') or (it['src'][0]['u'] if it.get('src') else '#')
            cards += (f'<article class="dt-card tr-card"><a href="{u}" target="_blank" rel="{"nofollow noopener noreferrer" if it.get("link") else "noopener"}">'
                      f'<div class="dt-top{" dt-ph" if im else ""}"{st}><span class="dt-rank">{e(g["t"][l])}</span><span class="dt-name">{e(it["name"][l])}</span></div>'
                      f'<div class="dt-txt"><p>{e(it["txt"][l])}</p><span class="gr-more">{e((it.get("linkt") or {}).get(l) or U["more"])}</span></div></a></article>')
        out += f'<h3 class="dt-h">{e(g["t"][l])}</h3><div class="fb-grid dt-grid">{cards}</div>'
    out += grid_cr(crs, l)
    out += f'<p class="dt-note">{e(U["src"])}: ' + ' · '.join(f'<a href="{e(x["u"])}" target="_blank" rel="noopener">{e(x["n"])}</a>' for x in srcs) + '</p></section>'
    return out

WOWU = {'bg': dict(rec='Рекорди', nat='Природа и животни', space='Космос', all='Всички', src='Видео'),
        'de': dict(rec='Rekorde', nat='Natur & Tiere', space='Raumfahrt', all='Alle', src='Video'),
        'en': dict(rec='Records', nat='Nature & animals', space='Space', all='All', src='Video')}
def wow_page(l, its, others, title='WOW', desc=None, kind='wow'):
    """WOW: reine Video-Wand – Kachel = Video (Klick lädt YouTube), kurzer Titel, Kanal, Datum."""
    u = UI[l]; W = WOWU[l]
    vids = [it for it in its if it.get('yt')][:36]
    tiles = ''; crs = []
    for it in vids:
        v = it['yt'] if isinstance(it['yt'], dict) else it['yt'][0]
        im = it.get('img'); st = f' style="background-image:url({im["f"]});background-size:cover;background-position:center"' if im and not im.get('own') else ''
        if st: crs.append((it[l]['t'], im))   # nur Commons-Fotos als Vorschaubild (keine Titelgrafik, keine YouTube-Thumbnails)
        cat = it.get('wc', '')
        tiles += (f'<article class="wow-t" data-wc="{e(cat)}"><div class="yt wow-yt" data-yt="{e(v["id"])}"{st}>'
                  + (f'<span class="gr-badge">{e(W.get(cat, ""))}</span>' if cat in ('rec', 'nat', 'space') else '') +
                  f'<button type="button" class="yt-play">▶</button><span class="yt-note">{e(u["ytnote"])}</span></div>'
                  f'<a href="{art_url(it, l)}"><h3>{e(it[l]["t"])}</h3></a><p class="wow-m">{e(W["src"])}: YouTube · {e(v.get("ch", ""))} · {num_date(it["date"])}</p></article>')
    if not tiles: tiles = f'<p class="note">{e(u["empty"])}</p>'
    return (f'<div class="gp gp-wow gp-{kind}"><div class="gp-head"><h1 class="gp-title">{e(title)}</h1>{gp_slogan(l)}</div>'
            f'<div class="gp-main"><div class="gp-panel"><p class="sec-desc">{e(desc or SEC_DESC["wow"][l])}</p><div class="wow-grid">{tiles}</div>{grid_cr(crs, l)}</div>'
            f'<aside class="sec-side"><h2 class="list-h">{e(LX({"bg": "Други рубрики", "de": "Aus anderen Ressorts", "en": "From other sections"})[l])}</h2>{others}</aside></div></div>')

# ---- Formel 1 + Tennis (seit 09.10.2026): Daten content/f1/<Saison>.json und content/tennis/rankings.json (Importer in tools/)
F1U = {'bg': dict(drv='Класиране при пилотите', tm='Класиране при конструкторите', cal='Календар', nxt='Следващо състезание', pos='#', name='Пилот', team='Отбор', wins='Поб.', pts='Т.', rd='Кр.', gp='Гран при', date='Дата', win='Победител', up='предстои', after='след {n} състезания', season='Сезон', src='Данни', tz='българско време'),
       'de': dict(drv='Fahrer-WM', tm='Konstrukteurs-WM', cal='Rennkalender', nxt='Nächstes Rennen', pos='Pl.', name='Fahrer', team='Team', wins='Siege', pts='Pkt', rd='Rd.', gp='Grand Prix', date='Datum', win='Sieger', up='anstehend', after='nach {n} Rennen', season='Saison', src='Daten', tz='deutsche Zeit'),
       'en': dict(drv='Drivers’ championship', tm='Constructors’ championship', cal='Race calendar', nxt='Next race', pos='#', name='Driver', team='Team', wins='Wins', pts='Pts', rd='Rd', gp='Grand Prix', date='Date', win='Winner', up='upcoming', after='after {n} races', season='Season', src='Data', tz='German time')}
F1NAT = {'German': ('DE', 'GER'), 'British': ('GB', 'GBR'), 'Italian': ('IT', 'ITA'), 'Dutch': ('NL', 'NED'), 'Spanish': ('ES', 'ESP'), 'Monegasque': ('MC', 'MON'), 'Australian': ('AU', 'AUS'), 'French': ('FR', 'FRA'), 'Canadian': ('CA', 'CAN'),
         'Mexican': ('MX', 'MEX'), 'Japanese': ('JP', 'JPN'), 'Thai': ('TH', 'THA'), 'Finnish': ('FI', 'FIN'), 'Brazilian': ('BR', 'BRA'), 'Argentine': ('AR', 'ARG'), 'New Zealander': ('NZ', 'NZL'), 'American': ('US', 'USA'), 'Chinese': ('CN', 'CHN'), 'Danish': ('DK', 'DEN')}
def _f1_load():
    fs = sorted(glob.glob(os.path.join(HERE, 'content', 'f1', '*.json')))
    return json.load(open(fs[-1], encoding='utf-8')) if fs else None
def _utc_local(date, time, l):
    import datetime as _d
    from zoneinfo import ZoneInfo
    try:
        h, m = (time or '12:00').split(':')[:2]
        dt = _d.datetime.fromisoformat(date).replace(hour=int(h), minute=int(m), tzinfo=ZoneInfo('UTC')).astimezone(ZoneInfo('Europe/Sofia' if l == 'bg' else 'Europe/Berlin'))
        return f'{WEEKDAYS[l][dt.weekday()][:2 if l != "en" else 3].capitalize()} {dt.day:02d}.{dt.month:02d}.' + (f' {dt.hour:02d}:{dt.minute:02d}' if time else '')
    except Exception: return date
def f1_page(l, today, news_html, others):
    F = _f1_load(); f = F1U[l]
    if not F: return ''
    im = SP_IMG.get('formel1')
    hero = (f'<div class="ga-media"><div class="fb-hero" style="background-image:url({im["f"]})"><span class="gr-badge">{e(f["season"])} {e(F["season"])}</span></div>'
            f'<p class="gr-cr">{cap_pre(im.get("alt", {}).get(l, ""), l)}{credit(im, l, True)}</p></div>') if im else ''
    drows = ''.join(f'<tr{" class=fb-top" if x["pos"] <= 3 else ""}{" data-hl=1" if x["nat"] == "German" else ""}><td class="n">{x["pos"]}</td><th scope="row">{e(x["name"])} <small class="f1-nat">{e(F1NAT.get(x["nat"], ("", x["nat"][:3].upper()))[1])}</small></th><td>{e(x["team"])}</td><td class="n">{x["wins"]}</td><td class="n fb-pts">{x["pts"]:g}</td></tr>' for x in F['drivers'])
    trows = ''.join(f'<tr{" class=fb-top" if x["pos"] <= 3 else ""}><td class="n">{x["pos"]}</td><th scope="row">{e(x["name"])}</th><td class="n">{x["wins"]}</td><td class="n fb-pts">{x["pts"]:g}</td></tr>' for x in F['teams'])
    nxt = next((r for r in F['races'] if not r.get('winner') and r['date'] >= today), None)
    nx = (f'<div class="f1-next"><span class="gr-badge">{e(f["nxt"])}</span><h3>{e(nxt["name"])}</h3><p>{e(nxt["circuit"])} · {e(nxt["locality"])}, {e(nxt["country"])}</p>'
          f'<p class="f1-when">{e(_utc_local(nxt["date"], nxt["time"], l))} <small>({e(f["tz"])})</small></p></div>') if nxt else ''
    crow = ''.join(f'<tr{" class=f1-nx" if r is nxt else ""}><td class="n">{r["round"]}</td><th scope="row">{e(r["name"])}<small class="f1-loc"> · {e(r["locality"])}</small></th><td class="fb-when">{e(_utc_local(r["date"], r["time"], l))}</td>'
                   f'<td>{(e(r["winner"]) + " <small>(" + e(r["winner_team"]) + ")</small>") if r.get("winner") else "<span class=f1-up>" + e(f["up"]) + "</span>"}</td></tr>' for r in F['races'])
    src = ' · '.join(f'<a href="{e(x["u"])}" target="_blank" rel="noopener">{e(x["n"])}</a>' for x in F.get('src', []))
    return (f'<div class="gp gp-sport fb-page f1-page"><div class="gp-head"><h1 class="gp-title">{e(SUB[l]["formel1"][0])}</h1><span class="fb-season">{e(f["season"])} {e(F["season"])}</span></div>'
            f'<div class="gp-main"><div class="gp-panel">{hero}{nx}<h2 class="gp-h">{e(f["drv"])} <small class="f1-after">{e(f["after"].format(n=F["round"]))}</small></h2>'
            f'<div class="tbl-wrap"><table class="fb-t f1-t"><thead><tr><th class="n">{f["pos"]}</th><th>{f["name"]}</th><th>{f["team"]}</th><th class="n">{f["wins"]}</th><th class="n">{f["pts"]}</th></tr></thead><tbody>{drows}</tbody></table></div>'
            f'<h2 class="gp-h">{e(f["tm"])}</h2><div class="tbl-wrap"><table class="fb-t f1-t"><thead><tr><th class="n">{f["pos"]}</th><th>{f["team"]}</th><th class="n">{f["wins"]}</th><th class="n">{f["pts"]}</th></tr></thead><tbody>{trows}</tbody></table></div>'
            f'<h2 class="gp-h">{e(f["cal"])} {e(F["season"])}</h2><div class="tbl-wrap"><table class="fb-t f1-cal"><thead><tr><th class="n">{f["rd"]}</th><th>{f["gp"]}</th><th>{f["date"]}</th><th>{f["win"]}</th></tr></thead><tbody>{crow}</tbody></table></div>'
            f'<p class="fb-ko">{e(f["src"])}: {src}</p>{news_html}</div>'
            f'<aside class="sec-side"><h2 class="list-h">{e(LX({"bg": "Други рубрики", "de": "Aus anderen Ressorts", "en": "From other sections"})[l])}</h2>{others}</aside></div></div>')

TNU = {'bg': dict(atp='ATP ранглиста (мъже)', wta='WTA ранглиста (жени)', ev='Текущи турнири', ours='Българи и германци в ранглистата', r='#', name='Играч', cc='Държава', pts='Точки', tr='±', asof='Към', top='Топ 20', src='Данни'),
       'de': dict(atp='ATP-Weltrangliste (Herren)', wta='WTA-Weltrangliste (Damen)', ev='Laufende Turniere', ours='Deutsche und Bulgaren im Ranking', r='Pl.', name='Spieler/in', cc='Land', pts='Punkte', tr='±', asof='Stand', top='Top 20', src='Daten'),
       'en': dict(atp='ATP rankings (men)', wta='WTA rankings (women)', ev='Current tournaments', ours='Germans and Bulgarians in the rankings', r='#', name='Player', cc='Country', pts='Points', tr='±', asof='As of', top='Top 20', src='Data')}
def tennis_page(l, today, news_html, others):
    fp = os.path.join(HERE, 'content', 'tennis', 'rankings.json')
    if not os.path.exists(fp): return ''
    T = json.load(open(fp, encoding='utf-8')); f = TNU[l]
    im = SP_IMG.get('tennis')
    hero = (f'<div class="ga-media"><div class="fb-hero" style="background-image:url({im["f"]})"></div><p class="gr-cr">{cap_pre(im.get("alt", {}).get(l, ""), l)}{credit(im, l, True)}</p></div>') if im else ''
    def trend(x):
        if not x.get('prev') or x['prev'] == x['r']: return '<span class="tn-eq">–</span>'
        d = x['prev'] - x['r']; return f'<span class="{"tn-up" if d > 0 else "tn-dn"}">{"▲" if d > 0 else "▼"}{abs(d)}</span>'
    def table(tour):
        R = T[tour]
        rows = ''.join(f'<tr{" class=fb-top" if x["r"] <= 3 else ""}{" data-hl=1" if x["cc"] in ("GER", "BUL") else ""}><td class="n">{x["r"]}</td><th scope="row">{e(x["name"])}</th><td>{e(x["cc"])}</td><td class="n">{trend(x)}</td><td class="n fb-pts">{x["pts"]:,}</td></tr>'.replace(',', '.' if l != 'en' else ',') for x in R['ranks'][:20])
        return (f'<h2 class="gp-h">{e(f[tour])} <small class="f1-after">{e(f["asof"])}: {e(nice_date(R["date"], l)) if R.get("date") else ""}</small></h2>'
                f'<div class="tbl-wrap"><table class="fb-t tn-t"><thead><tr><th class="n">{f["r"]}</th><th>{f["name"]}</th><th>{f["cc"]}</th><th class="n">{f["tr"]}</th><th class="n">{f["pts"]}</th></tr></thead><tbody>{rows}</tbody></table></div>')
    ours = [(t.upper(), x) for t in ('atp', 'wta') for x in T[t]['ranks'] if x['cc'] in ('GER', 'BUL')]
    ol = ''.join(f'<li><b>{x["r"]}.</b> {e(x["name"])} <small>({e(x["cc"])}, {tt})</small></li>' for tt, x in ours[:16])
    evs = [x for x in T.get('events', []) if x.get('end', '') >= today]
    el = ''.join(f'<li><span class="gr-badge">{e(x["tour"])}</span> <b>{e(x["name"])}</b> <small>{num_date(x["start"])} – {num_date(x["end"])}</small></li>' for x in evs)
    src = ' · '.join(f'<a href="{e(x["u"])}" target="_blank" rel="noopener">{e(x["n"])}</a>' for x in T.get('src', []))
    return (f'<div class="gp gp-sport fb-page tn-page"><div class="gp-head"><h1 class="gp-title">{e(SUB[l]["tennis"][0])}</h1>{gp_slogan(l)}</div>'
            f'<div class="gp-main"><div class="gp-panel">{hero}' + (f'<h2 class="gp-h">{e(f["ev"])}</h2><ul class="tn-ev">{el}</ul>' if el else '') +
            f'<div class="tn-two">{table("atp")}{table("wta")}</div>' + (f'<h2 class="gp-h">{e(f["ours"])}</h2><ul class="tn-ours">{ol}</ul>' if ol else '') +
            f'<p class="fb-ko">{e(f["src"])}: {src}</p>{news_html}</div>'
            f'<aside class="sec-side"><h2 class="list-h">{e(LX({"bg": "Други рубрики", "de": "Aus anderen Ressorts", "en": "From other sections"})[l])}</h2>{others}</aside></div></div>')

def fb_league_card(k, l, today):
    lg = FB[k]; f = FBU[l]
    tab = fb_table(lg); rs, done, nxt = fb_state(lg, today)
    lead = tab[0] if tab and tab[0][1][0] else None
    im = FB_IMG.get(k)
    st = f' style="background-image:url({im["f"]})"' if im else ''
    return (f'<article class="fb-card"><a href="{fb_url(k, l)}"><div class="fb-img"{st}><span class="gr-badge">{e(f["season"])} {e(lg["season"])}</span>'
            f'<span class="fb-name">{e(lg["name"][l])}</span></div>'
            f'<div class="fb-card-txt">' + (f'<p class="fb-lead">{e(f["leader"])}: <b>{e(lead[0])}</b> · {lead[1][6]} {e(f["lead_pts"])}</p>' if lead else '') +
            (f'<p class="gr-meta">{e(f["md"].format(n=done[-1]))} ✓' + (f' · {e(f["next"])}: {e(f["md"].format(n=nxt))}' if nxt else '') + '</p>' if done else '') +
            fb_cups_line(lg, l) +
            f'<span class="gr-more">{e(f["open"])}</span></div></a></article>')

def fb_cups_line(lg, l):   # Hinweis auf der Ligakachel, dass die Ligaseite auch die Pokale enthält (Nedy 03.12.2026)
    cs = [c['name'].get(l, c['name'].get('en', '')) for c in lg.get('cups', [])]
    if not cs: return ''
    lab = LX({'bg': '+ Купа' if len(cs) == 1 else '+ Купи', 'de': '+ Pokal' if len(cs) == 1 else '+ Pokale', 'en': '+ Cup' if len(cs) == 1 else '+ Cups',
              'es': '+ Copa' if len(cs) == 1 else '+ Copas', 'tr': '+ Kupa' if len(cs) == 1 else '+ Kupalar'})[l]
    return f'<p class="gr-meta fb-cups">🏆 <b>{e(lab)}:</b> {e(" · ".join(cs))}</p>'

LIVEU = {'bg': dict(h='На живо', today='Мачове днес', src='Данни на живо: API-Football', ht='Полувреме', ft='Край', ns='', pen='дузпа', og='автогол'),
         'de': dict(h='Live', today='Spiele heute', src='Live-Daten: API-Football', ht='Halbzeit', ft='Ende', ns='', pen='Elfmeter', og='Eigentor'),
         'en': dict(h='Live', today="Today's matches", src='Live data: API-Football', ht='Half-time', ft='Full-time', ns='', pen='pen', og='og')}
def live_box(l, kind, lg=None, empty=''):  # Live-Spielstände: wird per terra.js aus /api/live gefüllt, bleibt ohne Spiele ausgeblendet
    u = dict(LIVEU[l])
    if kind == 'hb': u['src'] = u['src'].replace('API-Football', 'API-Handball')
    ntm = {v[1]: (k if l == 'de' else v[0]) for k, v in NT.items()} if l in ('bg', 'de') else {}
    return (f'<section class="live-box" data-live="{kind}"{f' data-lg="{lg}"' if lg else ''} data-l="{l}"{f' data-empty="{e(empty)}"' if empty else ''} data-tx="{e(json.dumps(u, ensure_ascii=False))}" data-nt="{e(json.dumps(ntm, ensure_ascii=False))}" hidden>'
            f'<h2 class="gp-h"><span class="live-dot"></span> {e(u["h"])} · {e(u["today"])}</h2><div class="live-list"></div><p class="fb-ko live-src">{e(u["src"])}</p></section>')

# ---- Fußball heute im TV (Daten: content/tv/YYYY-MM-DD.json, täglich redaktionell recherchiert)
TVU = {'bg': dict(h='Футбол по телевизията днес', h2='Футбол по телевизията – резултати', lnk='⚽ Футбол по ТВ днес', ch='Канал', src='Източници', note='Без гаранция – часове и канали според телевизиите; възможни са промени.'),
       'de': dict(h='Fußball heute im TV', h2='Fußball im TV – Ergebnisse', lnk='⚽ Fußball heute im TV', ch='Sender', src='Quellen', note='Ohne Gewähr – Zeiten und Sender laut Programmangaben der Sender; Änderungen möglich.'),
       'en': dict(h='Football on TV today', h2='Football on TV – results', lnk='⚽ Football on TV today', ch='Channel', src='Sources', note='No guarantee – times and channels as announced by the broadcasters; subject to change.')}
def tv_today():
    try:
        import zoneinfo; return datetime.datetime.now(zoneinfo.ZoneInfo('Europe/Berlin')).date().isoformat()
    except Exception: return (datetime.datetime.utcnow() + datetime.timedelta(hours=1)).date().isoformat()
def tv_load(d=None):  # Datei des Tages; fehlt sie (z. B. nach Mitternacht), die des Vortags – dann mit Ergebnissen
    t = d or tv_today()
    for dd in (t, (datetime.date.fromisoformat(t) - datetime.timedelta(days=1)).isoformat()):
        fp = os.path.join(HERE, 'content', 'tv', f'{dd}.json')
        if os.path.exists(fp): return json.load(open(fp, encoding='utf-8'))
    return None
def tv_ft(x, date):  # Ergebnis: aus der TV-Datei ("ft") oder automatisch aus den Nations-League-Daten
    if x.get('ft'): return x['ft']
    m = x.get('m', {}); md = m.get('de', '') if isinstance(m, dict) else m
    if ' – ' not in md: return None
    a, b = [y.strip() for y in md.split(' – ', 1)]
    for g in NL.get('groups', []):
        for mm in g['matches']:
            if mm['date'] == date and mm['t1'] == a and mm['t2'] == b and mm.get('ft') is not None: return mm['ft']
    return None
def tv_rows(l):
    tv = tv_load()
    if not tv: return []
    out = []
    for x in sorted(tv.get('items', []), key=lambda x: x.get('time', '')):
        if l == 'en': ch = '; '.join(f'{c}: {", ".join(x[c.lower()])}' for c in ('DE', 'BG') if x.get(c.lower()))
        else: ch = ', '.join(x.get(l, []))
        if ch: out.append((x.get('time', ''), bx_t(x.get('comp', ''), l), bx_t(x.get('m', ''), l), ch, tv_ft(x, tv['date'])))
    return out
def tv_block(l):
    rows = tv_rows(l)
    if not rows: return ''
    u = TVU[l]; tv = tv_load()
    srcs = ' · '.join(f'<a href="{e(x["u"])}" rel="noopener nofollow" target="_blank">{e(x["n"])}</a>' for x in tv.get('src', []))
    tr = ''.join(f'<tr><td class="fb-when">{e(t)}</td><td class="tv-m"><b>{e(m)}</b><span class="tv-c">{e(c)}</span></td><td class="fb-scc">' + (f'<b class="fb-sc">{ft[0]}:{ft[1]}</b>' if ft else f'<span class="fb-sc fb-open">{e(FBU[l]["noft"])}</span>') + f'</td><td class="fb-note tv-ch">{e(ch)}</td></tr>' for t, c, m, ch, ft in rows)
    hh = u['h'] if tv['date'] == tv_today() else u['h2']
    return (f'<section class="tv-box" id="tv"><h2 class="gp-h">📺 {e(hh)} · {short_date(tv["date"], l)}</h2><div class="tbl-wrap"><table class="fb-m tv-t"><tbody>{tr}</tbody></table></div>'
            f'<p class="fb-ko">{e(u["note"])}' + (f' {e(u["src"])}: {srcs}' if srcs else '') + '</p></section>')

# ---- Service-Leiste (Startseite): Wetter + EZB-Kurse, per terra.js aus /api/svc
SVCU = {'bg': dict(wx='Времето', fx='Курс на еврото', cr='Времето: MET Norway (CC BY 4.0) · Курсове: ЕЦБ, референтни курсове от', cities={'sofia': 'София', 'plovdiv': 'Пловдив', 'varna': 'Варна', 'burgas': 'Бургас', 'berlin': 'Берлин', 'muenchen': 'Мюнхен', 'frankfurt': 'Франкфурт', 'hamburg': 'Хамбург'}, order=['sofia', 'plovdiv', 'varna', 'burgas', 'berlin', 'muenchen', 'frankfurt', 'hamburg']),
        'de': dict(wx='Wetter', fx='Euro-Kurse', cr='Wetter: MET Norway (CC BY 4.0) · Kurse: EZB-Referenzkurse vom', cities={'sofia': 'Sofia', 'plovdiv': 'Plowdiw', 'varna': 'Warna', 'burgas': 'Burgas', 'berlin': 'Berlin', 'muenchen': 'München', 'frankfurt': 'Frankfurt', 'hamburg': 'Hamburg'}, order=['berlin', 'muenchen', 'frankfurt', 'hamburg', 'sofia', 'plovdiv', 'varna', 'burgas']),
        'en': dict(wx='Weather', fx='Euro rates', cr='Weather: MET Norway (CC BY 4.0) · Rates: ECB euro reference rates of', cities={'sofia': 'Sofia', 'plovdiv': 'Plovdiv', 'varna': 'Varna', 'burgas': 'Burgas', 'berlin': 'Berlin', 'muenchen': 'Munich', 'frankfurt': 'Frankfurt', 'hamburg': 'Hamburg'}, order=['berlin', 'muenchen', 'frankfurt', 'hamburg', 'sofia', 'plovdiv', 'varna', 'burgas'])}
def _hist_item(x):
    """Historisches (Nedy 05.11.2026): History-Rubrik, Music History, Doku-Abend nie unter „Neueste Meldungen“ der Startseite – dort nur aktuelle News."""
    return (x.get('s') == 'history' or x.get('sub') == 'mhistory' or 'mhistory' in (x.get('subs') or [])
            or str(x.get('id', '')).startswith(('film-doku-', 'filmpartner24-history'))
            or 'History' in ((x.get('exk') or {}).get('de') or ''))
MRU = {'bg': 'Най-четени', 'de': 'Meistgelesen', 'en': 'Most read'}
# ---- Startseite v2 (Nedy 31.10.2026): Entdecken-Leiste, Service-Widgets, kompakte Rubrik-Blöcke
HOMEU = {'bg': dict(disc='Открийте TWN', mk='Пазари', mka='Цени при затваряне', bl='Бундеслига', ipo='Следващо IPO', all='Всички →', g_news='Новини', g_know='Икономика и знание', g_life='Живот и стил', g_ent='Развлечения и спорт'),
         'de': dict(disc='TWN entdecken', mk='Märkte', mka='Schlusskurse', bl='Bundesliga', ipo='Nächster Börsengang', all='Alle →', g_news='Nachrichten', g_know='Wirtschaft & Wissen', g_life='Leben & Stil', g_ent='Unterhaltung & Sport'),
         'en': dict(disc='Discover TWN', mk='Markets', mka='Closing prices', bl='Bundesliga', ipo='Next IPO', all='All →', g_news='News', g_know='Economy & knowledge', g_life='Life & style', g_ent='Entertainment & sport'),
         'es': dict(disc='Descubre TWN', mk='Mercados', mka='Precios de cierre', bl='Bundesliga', ipo='Próxima OPV', all='Todo →', g_news='Noticias', g_know='Economía y conocimiento', g_life='Vida y estilo', g_ent='Ocio y deporte'),
         'tr': dict(disc='TWN’yi keşfet', mk='Piyasalar', mka='Kapanış fiyatları', bl='Bundesliga', ipo='Sıradaki halka arz', all='Tümü →', g_news='Haberler', g_know='Ekonomi ve bilgi', g_life='Yaşam ve stil', g_ent='Eğlence ve spor')}
DISC = ['welt', 'europa', 'deutschland', 'bulgarien', 'wirtschaft', 'business', 'energie', 'ki', 'klima', 'auto', 'leben', 'mode', 'history', 'film', 'musik', 'games', 'sport']
def _coll(s):
    k = {'ki': 'ki'}.get(s, s)
    fp = os.path.join(HERE, 'content', 'leben', f'{k}-collage.json')
    try: return json.load(open(fp, encoding='utf-8')).get('f')
    except (FileNotFoundError, ValueError): return None
def disc_strip(l):
    if not SP_IMG: load_sp_img()
    H = HOMEU.get(l, HOMEU['en']); t = ''
    for s in DISC:
        if s not in SEC[l]: continue
        im = _coll(s)
        if not im and s == 'musik': im = (lambda d: d.get('f'))(json.load(open(os.path.join(HERE, 'content', 'musik', 'history-collage.json'), encoding='utf-8'))) if os.path.exists(os.path.join(HERE, 'content', 'musik', 'history-collage.json')) else None
        if not im and s == 'sport' and SP_IMG.get('fussball'): im = SP_IMG['fussball']['f']
        if not im and s in ('film', 'games'):   # Film/Games: Kopf-Collage der Rubrik (Nedy 04.11.2026 – Kacheln ohne Bild)
            try: im = json.load(open(os.path.join(HERE, 'content', s, 'collage.json'), encoding='utf-8')).get('f')
            except (FileNotFoundError, ValueError): im = None
        bg = f' style="--c:{SEC_COLOR.get(s, "#0f2f7a")};background-image:linear-gradient(180deg,rgba(5,10,25,.15),rgba(5,10,25,.88)),url({im})"' if im else f' style="--c:{SEC_COLOR.get(s, "#0f2f7a")};background-image:linear-gradient(135deg,#0b1430 0%,var(--c) 140%)"'
        t += f'<a class="ds-t" href="{sec_home(s, l)}"{bg}><span>{e(SEC[l][s][0])}</span></a>'
    return f'<section class="ds"><h2 class="ds-h">{e(H["disc"])}</h2><div class="ds-row">{t}</div></section>'
def home_widgets(l):
    H = HOMEU.get(l, HOMEU['en']); w = ''
    if BIZ:
        d = BIZ[max(BIZ)]; tk = {L(t['n'], 'de'): t for b in d.get('blocks', []) for t in b.get('ticker', [])}
        rows = ''.join(f'<li><b>{e(n)}</b><span>{fnum(tk[n]["v"], tk[n].get("dec", 2), l)}</span>{fchg(tk[n].get("chg"), 2, l)}</li>' for n in ['DAX', 'Dow Jones', 'Nasdaq', 'SOFIX'] if n in tk)
        if rows: w += f'<a class="hw hw-mk" href="{sec_home("business", l)}"><h3>📈 {e(H["mk"])}</h3><ul>{rows}</ul><p class="hw-n">{e(H["mka"])} · {num_date(d["date"])}</p></a>'
    if 'bundesliga' in FB:
        tab = fb_table(FB['bundesliga'])[:4]
        rows = ''.join(f'<li><b>{i + 1}. {e(t)}</b><span>{r[6]}</span></li>' for i, (t, r) in enumerate(tab))
        if rows: w += f'<a class="hw hw-bl" href="{fb_url("bundesliga", l)}"><h3>⚽ {e(H["bl"])}</h3><ul>{rows}</ul></a>'
    try: IPO = json.load(open(os.path.join(HERE, 'content', 'business-extra', 'ipo.json'), encoding='utf-8'))
    except (FileNotFoundError, ValueError): IPO = {}
    nx = next((x for x in IPO.get('items', []) if x.get('status') != 'erfolgt'), None)
    if nx:
        nt = nx.get('note', {}); nt = nt.get(l) or nt.get('en', '') if isinstance(nt, dict) else nt
        w += f'<a class="hw hw-ipo" href="{sec_home("business", l)}#bz-ipo"><h3>🔔 {e(H["ipo"])}</h3><p class="hw-big">{e(nx["name"])}</p><p class="hw-n">{e(nx.get("exchange", ""))} · {e(nx.get("date", ""))}</p><p class="hw-t">{e(nt)}</p></a>'
    return f'<section class="hw-row">{w}</section>' if w else ''
def svc_strip(l):
    u = SVCU[l]
    _tv = tv_load()
    tv = f'<a class="svc-tv" href="{sub_url("sport", "fussball", l)}#tv">{e(TVU[l]["lnk"])} →</a>' if tv_rows(l) and _tv and _tv['date'] == tv_today() else ''
    return (f'<section class="svc" id="svc" data-tx="{e(json.dumps(u, ensure_ascii=False))}" hidden><div class="svc-row"><span class="svc-l">{e(u["wx"])}</span><span class="svc-wx"></span></div>'
            f'<div class="svc-row"><span class="svc-l">{e(u["fx"])}</span><span class="svc-fx"></span>{tv}</div><p class="svc-cr"></p></section>')

# ---- Meistgelesen (Cloudflare Web Analytics, analytics/YYYY-MM-DD.json; Artikelaufrufe aller Sprachen der letzten 3 Tage)
def most_read(items_l, l, latest_date, n=5):
    views = {}
    for fp in sorted(glob.glob(os.path.join(HERE, 'analytics', '20*.json')))[-3:]:
        try: d = json.load(open(fp, encoding='utf-8'))
        except Exception: continue
        for p in d.get('paths', []):
            m = re.search(r'/(\d{4})/(\d{2})/(\d{2})/([^/]+?)(?:\.html)?/?$', p.get('k', ''))
            if m: k = (f'{m[1]}-{m[2]}-{m[3]}', m[4]); views[k] = views.get(k, 0) + p.get('views', 0)
    lim = (datetime.date.fromisoformat(latest_date) - datetime.timedelta(days=4)).isoformat()
    idx = {(it['date'], it['id']): it for it in items_l if it['date'] >= lim and it['s'] != 'business'}
    top = sorted([(v, idx[k]) for k, v in views.items() if k in idx and v > 0], key=lambda x: (-x[0], x[1]['date'], x[1]['time']))
    return [it for v, it in top[:n]] if len(top) >= 3 else []

def fb_overview(l, today, news_html, others):
    f = FBU[l]; title = f'{SEC[l]["sport"][0]} · {SUB[l]["fussball"][0]}'
    seasons = sorted({FB[k]['season'] for k in FB})
    cards = ''.join(fb_league_card(k, l, today) for k in fb_order(l) if k in FB) + nl_fb_card(l, today)   # Kachel Länderspiele (Nedy 16.11.2026)
    _cr = [(FB[k]["name"][l], FB_IMG.get(k)) for k in fb_order(l) if k in FB] + ([(SUB[l]['laenderspiele'][0], NL_IMG.get('liga-a'))] if NL else [])
    return (f'<div class="gp gp-sport"><div class="gp-head"><h1 class="gp-title">{e(title)}</h1><span class="gp-date">{e(f["season"])} {e(" / ".join(seasons))}</span></div>'
            f'<div class="gp-main"><div class="gp-panel"><h2 class="gp-h">{e(f["leagues"])}</h2><div class="fb-grid">{cards}</div>{grid_cr(_cr, l)}{live_box(l, "club")}{news_html}{tv_block(l)}</div>'
            f'<aside class="sec-side"><h2 class="list-h">{e(UI[l]["more"] if False else LX({"bg": "Други рубрики", "de": "Aus anderen Ressorts", "en": "From other sections"})[l])}</h2>{others}</aside></div></div>')

def uefa_empty(lg, l, today):   # CL/EL: Live-Block immer sichtbar – ohne Spiele heute Hinweis auf den nächsten Spieltag
    nx = sorted((m for m in lg['matches'] if m.get('ft') is None and m['date'] >= today), key=lambda m: (m['date'], m.get('time', '')))
    base = LX({'bg': 'Днес няма мачове.', 'de': 'Heute keine Spiele.', 'en': 'No matches today.'})[l]
    if not nx: return base
    if nx[0]['date'] == today:
        return LX({'bg': 'Днес: {md}, начало {t} ч. – резултатите на живо се появяват тук.', 'de': 'Heute: {md}, Anstoß {t} Uhr – die Live-Stände erscheinen hier.', 'en': 'Today: {md}, kick-off {t} – live scores will appear here.'})[l].format(md=FBU[l]['md'].format(n=nx[0]['r']), t=fb_dt(nx[0], lg, l).split(' ')[-1])
    return base + ' ' + LX({'bg': 'Следващ мач', 'de': 'Nächster Anstoß', 'en': 'Next kick-off'})[l] + ': ' + fb_dt(nx[0], lg, l) + ' · ' + FBU[l]['md'].format(n=nx[0]['r'])
FB_API = {'champions-league': 2, 'europa-league': 3, 'conference-league': 848, 'bundesliga': 78, '2-bundesliga': 79, 'premier-league': 39, 'la-liga': 140, 'serie-a': 135, 'ligue-1': 61, 'parva-liga': 172}   # API-Football-Liga-IDs für den Live-Block
def fb_league_page(k, l, today, others):
    lg = FB[k]; f = FBU[l]
    tab = fb_table(lg); rs, done, nxt = fb_state(lg, today)
    if lg.get('table'):   # UEFA: offizielle Tabelle (inkl. Tiebreaker) statt eigener Berechnung
        tab = [(x['team'], [x['p'], x['w'], x['d'], x['l'], x['gf'], x['ga'], x['pts']]) for x in lg['table']]
    uz = lambda i: (' class=fb-top' if i < 8 else ' class=fb-po' if i < 24 else ' class=fb-out') if lg.get('uefa') else (' class=fb-top' if i < 4 else '')
    rows = ''.join(f'<tr{uz(i)}><td class="n">{i + 1}</td><th scope="row">{e(t)}</th><td class="n">{r[0]}</td><td class="n">{r[1]}</td><td class="n">{r[2]}</td><td class="n">{r[3]}</td><td class="n">{r[4]}:{r[5]}</td><td class="n">{"+" if r[4] - r[5] > 0 else ""}{r[4] - r[5]}</td><td class="n fb-pts">{r[6]}</td></tr>'
                   for i, (t, r) in enumerate(tab))
    if lg.get('uefa'): rows = rows.replace('<tr class=fb-po>', '<tr class="fb-po">').replace('<tr class=fb-out>', '<tr class="fb-out">')
    table = (f'<div class="tbl-wrap"><table class="fb-t{" fb-uefa" if lg.get("uefa") else ""}"><thead><tr><th class="n">{f["pos"]}</th><th>{f["team"]}</th><th class="n">{f["p"]}</th><th class="n">{f["w"]}</th><th class="n">{f["d"]}</th><th class="n">{f["l"]}</th><th class="n">{f["g"]}</th><th class="n">{f["gd"]}</th><th class="n">{f["pts"]}</th></tr></thead><tbody>{rows}</tbody></table></div>')
    nx = ''
    if nxt:
        nx = (f'<h2 class="gp-h">{e(f["next"])}: {e(f["md"].format(n=nxt))}</h2><div class="tbl-wrap"><table class="fb-m"><tbody>' +
              ''.join(fb_match_row(m, lg, l) for m in sorted(rs[nxt], key=lambda m: (m['date'], m.get('time', '')))) + f'</tbody></table></div><p class="fb-ko">{e(f["ko"])}</p>')
    dn = ''
    for i, r in enumerate(reversed(done)):
        dn += (f'<details class="fb-md"{" open" if i == 0 else ""}><summary>{e(f["md"].format(n=r))}</summary><div class="tbl-wrap"><table class="fb-m"><tbody>' +
               ''.join(fb_match_row(m, lg, l) for m in sorted(rs[r], key=lambda m: (m['date'], m.get('time', '')))) + '</tbody></table></div></details>')
    cups = ''
    for c in lg.get('cups', []):
        body = ''
        for rd in c.get('rounds', []):
            ms = rd.get('matches', [])
            dt = rd.get('date', '')
            body += (f'<h4 class="fb-rd">{e(rd["name"].get(l, rd["name"].get("en", "")))}' + (f' <span class="fb-rdd">{e(dt)}</span>' if dt else '') + '</h4>' +
                     ((f'<div class="tbl-wrap"><table class="fb-m"><tbody>' + ''.join(fb_match_row(m, lg, l, cup=True) for m in ms) + '</tbody></table></div>') if ms else f'<p class="fb-ko">{e(f["nomatch"])}</p>'))
        csrc = ' · '.join(f'<a href="{e(x)}" rel="noopener nofollow" target="_blank">{e(re.sub(r"^https?://(www\\.)?", "", x).split("/")[0])}</a>' for x in c.get('src', [])[:6])
        cups += f'<details class="fb-md fb-cup"><summary>{e(c["name"].get(l, c["name"].get("en", "")))}</summary>{body}' + (f'<p class="fb-ko">{e(f["src"])}: {csrc}</p>' if csrc else '') + '</details>'
    im = FB_IMG.get(k)
    hero = (f'<div class="ga-media"><div class="fb-hero" style="background-image:url({im["f"]})"><span class="gr-badge">{e(f["season"])} {e(lg["season"])}</span></div>'
            f'<p class="gr-cr">{cap_pre(im.get("alt", {}).get(l, ""), l)}{credit(im, l, True)}</p></div>') if im else ''
    others_l = ''.join(f'<li><a href="{fb_url(x, l)}"{" aria-current=page" if x == k else ""}>{e(FB[x]["name"][l])}</a></li>' for x in ([y for y in UEFA_SUB if y in FB] if lg.get('uefa') else []) + fb_order(l) if x in FB)
    if lg.get('sport') == 'handball': others_l = f'<li><a href="{fb_url(k, l)}" aria-current=page>{e(lg["name"][l])}</a></li>'
    return (f'<div class="gp gp-sport fb-page"><div class="gp-head"><h1 class="gp-title">{e(lg["name"][l])}</h1><span class="fb-season">{e(f["season"])} {e(lg["season"])}</span></div>'
            f'<div class="gp-main"><div class="gp-panel">{hero}{live_box(l, "club", FB_API[k], uefa_empty(lg, l, today) if lg.get("uefa") else "") if k in FB_API else ""}<h2 class="gp-h">{e(f["table"])}</h2>{table}{nx}'
            + (f'<p class="fb-ko fb-zones">{e(UEFAU[l]["zones"])}</p>' if lg.get('uefa') else '')
            + (f'<h2 class="gp-h">{e(UEFAU[l]["ko"] if lg.get("uefa") else f["cups"])}</h2>{cups}' if cups else '') +
            (f'<h2 class="gp-h">{e(f["done"])}</h2>{dn}' if dn else '') +
            f'<p class="fb-ko">{e(f["src"])}: <a href="{e(lg["src"][0]["u"])}" rel="noopener nofollow" target="_blank">{e(lg["src"][0]["n"])}</a>' + (f' · {e(UEFAU[l]["asof"])} {num_date(lg["asof"])}' if lg.get('asof') else '') + '</p></div>'
            f'<aside class="sec-side"><h2 class="list-h">{e(f["leagues"])}</h2><ul class="fb-ll">{others_l}</ul>'
            f'<h2 class="list-h">{e(LX({"bg": "Други рубрики", "de": "Aus anderen Ressorts", "en": "From other sections"})[l])}</h2>{others}</aside></div></div>')

# ---- Basketball (Nedy 31.10.2026): Tabellen, nächste Spiele, Ergebnisse für BBL, Liga ACB, NBA – ohne Live-Ticker. Daten: content/basketball/<key>.json
BB = {}; BB_ORDER = ['bbl', 'acb', 'nba']
def bb_load():
    BB.clear(); d = os.path.join(HERE, 'content', 'basketball')
    for k in BB_ORDER:
        fp = os.path.join(d, f'{k}.json')
        if os.path.exists(fp):
            try: BB[k] = json.load(open(fp, encoding='utf-8'))
            except ValueError: pass
BBU = {'bg': dict(table='Класиране', next='Следващи мачове', res='Последни резултати', team='Отбор', p='М', w='П', l='З', pf='Точки', diff='+/−', pct='%', tip='Начален час: българско време', src='Данни', asof='към', leagues='Лиги', none='Скоро тук.'),
       'de': dict(table='Tabelle', next='Nächste Spiele', res='Letzte Ergebnisse', team='Team', p='Sp', w='S', l='N', pf='Punkte', diff='+/−', pct='Quote', tip='Spielbeginn: deutsche Zeit', src='Daten', asof='Stand', leagues='Ligen', none='Demnächst hier.'),
       'en': dict(table='Standings', next='Upcoming games', res='Latest results', team='Team', p='GP', w='W', l='L', pf='Points', diff='+/−', pct='Pct', tip='Tip-off: German time', src='Data', asof='as of', leagues='Leagues', none='Coming soon.'),
       'es': dict(table='Clasificación', next='Próximos partidos', res='Últimos resultados', team='Equipo', p='PJ', w='G', l='P', pf='Puntos', diff='+/−', pct='%', tip='Hora de inicio: hora alemana', src='Datos', asof='a', leagues='Ligas', none='Próximamente.'),
       'tr': dict(table='Puan durumu', next='Sıradaki maçlar', res='Son sonuçlar', team='Takım', p='O', w='G', l='M', pf='Sayı', diff='+/−', pct='%', tip='Başlama saati: Almanya saati', src='Veri', asof='itibarıyla', leagues='Ligler', none='Yakında.')}
def bb_rows(rows, z=0):
    out = ''
    for i, x in enumerate(rows):
        g = x['w'] + x['l']; pct = f'{x["w"] / g:.3f}'.lstrip('0') if g else '–'
        d = x.get('pf', 0) - x.get('pa', 0) if 'pf' in x else None
        out += (f'<tr{" class=fb-top" if i < z else ""}><td class="n">{i + 1}</td><th scope="row">{e(x["team"])}</th><td class="n">{g}</td><td class="n">{x["w"]}</td><td class="n">{x["l"]}</td>'
                + (f'<td class="n">{x["pf"]}:{x["pa"]}</td><td class="n">{"+" if d > 0 else ""}{d}</td>' if d is not None else '<td class="n">–</td><td class="n">–</td>') + f'<td class="n"><b>{pct}</b></td></tr>')
    return out
def bb_block(k, l, today):
    lg = BB[k]; U = BBU.get(l, BBU['en'])
    head = f'<thead><tr><th class="n">#</th><th>{U["team"]}</th><th class="n">{U["p"]}</th><th class="n">{U["w"]}</th><th class="n">{U["l"]}</th><th class="n">{U["pf"]}</th><th class="n">{U["diff"]}</th><th class="n">{U["pct"]}</th></tr></thead>'
    tabs = ''
    for t in lg.get('tables', []):
        nm = t.get('name', {}); nm = nm.get(l) or nm.get('en', '') if isinstance(nm, dict) else nm
        tb = f'<div class="tbl-wrap"><table class="fb-t bb-t">{head}<tbody>{bb_rows(t["rows"], t.get("z", 0))}</tbody></table></div>'
        if not any('pf' in x for x in t['rows']):   # ohne Punktsummen: Spalten weglassen
            import re as _re
            tb = tb.replace(f'<th class="n">{U["pf"]}</th><th class="n">{U["diff"]}</th>', '').replace('<td class="n">–</td><td class="n">–</td>', '')
        tabs += (f'<h3 class="bb-th">{e(nm)}</h3>' if nm else '') + tb
    def mrow(m):
        sc = f'{m["ft"][0]}:{m["ft"][1]}' if m.get('ft') else (m.get('time') or '–')
        return (f'<tr><td class="fb-dt">{e(num_date(m["date"]))}</td><td class="fb-h">{e(m["t1"])}</td><td class="fb-sc">{e(sc)}</td><td class="fb-a">{e(m["t2"])}</td></tr>')
    ms = lg.get('matches', [])
    up = sorted([m for m in ms if not m.get('ft') and m['date'] >= today], key=lambda m: (m['date'], m.get('time', '')))[:10]
    dn = sorted([m for m in ms if m.get('ft')], key=lambda m: (m['date'], m.get('time', '')), reverse=True)[:10]
    nxt = (f'<h3 class="bb-th">{e(U["next"])}</h3><div class="tbl-wrap"><table class="fb-m"><tbody>' + ''.join(mrow(m) for m in up) + f'</tbody></table></div><p class="fb-ko">{e(U["tip"])}</p>') if up else ''
    res = (f'<h3 class="bb-th">{e(U["res"])}</h3><div class="tbl-wrap"><table class="fb-m"><tbody>' + ''.join(mrow(m) for m in dn) + '</tbody></table></div>') if dn else ''
    src = lg.get('src') or []
    sl = ' · '.join(f'<a href="{e(x["u"])}" rel="noopener nofollow" target="_blank">{e(x["n"])}</a>' for x in src[:3])
    nm = lg['name'].get(l) or lg['name'].get('en')
    return (f'<details class="bb-lg" id="bb-{k}"{" open" if k == BB_ORDER[0] else ""}><summary><span class="bb-lg-n">{e(nm)}</span><span class="bb-lg-s">{e(lg.get("season", ""))}</span></summary>'
            f'<div class="bb-lg-b"><div class="bb-col">{tabs or "<p class=fb-ko>" + e(U["none"]) + "</p>"}</div><div class="bb-col">{nxt}{res}</div></div>'
            + (f'<p class="fb-ko">{e(U["src"])}: {sl}' + (f' · {e(U["asof"])} {num_date(lg["asof"])}' if lg.get('asof') else '') + '</p>' if sl else '') + '</details>')
def bb_url(k, l): return f"{sub_url('sport', 'basketball', l)}{k}/"
def bb_card(k, l, today):
    lg = BB[k]; U = BBU.get(l, BBU['en']); F = FBU.get(l, FBU['en'])
    ts = lg.get('tables') or []
    lead = ts[0]['rows'][0] if ts and ts[0].get('rows') else None
    im = lg.get('img'); st = f' style="background-image:url({im["f"]})"' if im and os.path.exists(os.path.join(HERE, 'static', im['f'].lstrip('/'))) else ''
    ms = lg.get('matches', []); dn = max((m['date'] for m in ms if m.get('ft')), default=None)
    up = min((m['date'] for m in ms if not m.get('ft') and m['date'] >= today), default=None)
    nm = lg['name'].get(l) or lg['name'].get('en')
    ld = (f'<p class="fb-lead">{e(F["leader"])}: <b>{e(lead["team"])}</b> · {lead["w"]}–{lead["l"]}</p>' if lead and len(ts) == 1 else
          f'<p class="fb-lead">' + ' · '.join(f'<b>{e(t["rows"][0]["team"])}</b> {t["rows"][0]["w"]}–{t["rows"][0]["l"]}' for t in ts if t.get('rows')) + '</p>' if lead else '')
    meta = ' · '.join(x for x in [f'{U["res"]}: {num_date(dn)}' if dn else '', f'{U["next"]}: {num_date(up)}' if up else ''] if x)
    return (f'<article class="fb-card"><a href="{bb_url(k, l)}"><div class="fb-img"{st}><span class="gr-badge">{e(F["season"])} {e(lg.get("season", ""))}</span><span class="fb-name">{e(nm)}</span></div>'
            f'<div class="fb-card-txt">{ld}' + (f'<p class="gr-meta">{e(meta)}</p>' if meta else '') + f'<span class="gr-more">{e(F["open"])}</span></div></a></article>')
def bb_cards(l, today):
    if not BB: bb_load()
    if not BB: return ''
    ks = [k for k in BB_ORDER if k in BB]
    return (f'<h2 class="gp-h">{e(FBU.get(l, FBU["en"])["leagues"])}</h2><div class="fb-grid">' + ''.join(bb_card(k, l, today) for k in ks) + '</div>'
            + grid_cr([((BB[k]['name'].get(l) or BB[k]['name']['en']), BB[k].get('img')) for k in ks if BB[k].get('img')], l))
def bb_league_page(k, l, today, others):
    lg = BB[k]; F = FBU.get(l, FBU['en']); nm = lg['name'].get(l) or lg['name'].get('en')
    blk = bb_block(k, l, today).replace('<details class="bb-lg"', '<details class="bb-lg bb-solo" open', 1)
    oth = ''.join(f'<li><a href="{bb_url(x, l)}"{" aria-current=page" if x == k else ""}>{e(BB[x]["name"].get(l) or BB[x]["name"]["en"])}</a></li>' for x in BB_ORDER if x in BB)
    return (f'<div class="gp gp-sport fb-page"><div class="gp-head"><h1 class="gp-title">{e(nm)}</h1><span class="fb-season">{e(F["season"])} {e(lg.get("season", ""))}</span></div>'
            f'<div class="gp-main"><div class="gp-panel">{blk}</div><aside class="sec-side"><h2 class="list-h">{e(F["leagues"])}</h2><ul class="fb-ll">{oth}</ul>'
            f'<h2 class="list-h">{e(LX({"bg": "Други рубрики", "de": "Aus anderen Ressorts", "en": "From other sections"})[l])}</h2>{others}</aside></div></div>')
def bb_section(l, today):
    if not BB: bb_load()
    if not BB: return ''
    U = BBU.get(l, BBU['en'])
    return '<section class="bb-wrap"><h2 class="gp-h">🏀 ' + e(U['leagues']) + '</h2>' + ''.join(bb_block(k, l, today) for k in BB_ORDER if k in BB) + '</section>'

# ---- Länderspiele: Nations League (Daten: content/nations-league/<saison>.json, UEFA-Daten redaktionell geprüft)
NL = {}
NT = {'Deutschland': ('Германия', 'Germany'), 'Niederlande': ('Нидерландия', 'Netherlands'), 'Griechenland': ('Гърция', 'Greece'), 'Serbien': ('Сърбия', 'Serbia'),
      'Frankreich': ('Франция', 'France'), 'Belgien': ('Белгия', 'Belgium'), 'Italien': ('Италия', 'Italy'), 'Türkei': ('Турция', 'Türkiye'),
      'Spanien': ('Испания', 'Spain'), 'England': ('Англия', 'England'), 'Kroatien': ('Хърватия', 'Croatia'), 'Tschechien': ('Чехия', 'Czechia'),
      'Portugal': ('Португалия', 'Portugal'), 'Dänemark': ('Дания', 'Denmark'), 'Norwegen': ('Норвегия', 'Norway'), 'Wales': ('Уелс', 'Wales'),
      'Schweiz': ('Швейцария', 'Switzerland'), 'Slowenien': ('Словения', 'Slovenia'), 'Schottland': ('Шотландия', 'Scotland'), 'Nordmazedonien': ('Северна Македония', 'North Macedonia'),
      'Nordirland': ('Северна Ирландия', 'Northern Ireland'), 'Ukraine': ('Украйна', 'Ukraine'), 'Ungarn': ('Унгария', 'Hungary'), 'Georgien': ('Грузия', 'Georgia'),
      'Österreich': ('Австрия', 'Austria'), 'Kosovo': ('Косово', 'Kosovo'), 'Irland': ('Ирландия', 'Republic of Ireland'), 'Israel': ('Израел', 'Israel'),
      'Schweden': ('Швеция', 'Sweden'), 'Bosnien und Herzegowina': ('Босна и Херцеговина', 'Bosnia and Herzegovina'), 'Polen': ('Полша', 'Poland'), 'Rumänien': ('Румъния', 'Romania'),
      'Bulgarien': ('България', 'Bulgaria')}
def nt(n, l): return n if l == 'de' or n not in NT else NT[n][0 if l == 'bg' else 1]
NLU = {'bg': dict(name='Лига на нациите', grp='Лига {L} · Група {n}', ger='Германия: всички мачове', news='Новини за националния отбор на Германия', hl='Обобщения на мачовете от Лигата на нациите', groups='Групи', open='Към групата →', comp={'nl': 'Лига на нациите', 'fr': 'Приятелски', 'q': 'Квалификации'}, h='домакин', a='гост', venue='Стадион', fmt='Формат', res='Последни резултати – всички групи', up='Предстоящи мачове – всички групи', allg='Всички групи: класиране, резултати и програма', grs='Резултати', fix='Предстоящи'),
       'de': dict(name='Nations League', grp='Liga {L} · Gruppe {n}', ger='Deutschland: alle Spiele', news='News zur Nationalmannschaft', hl='Nations League: Spielzusammenfassungen', groups='Gruppen', open='Zur Gruppe →', comp={'nl': 'Nations League', 'fr': 'Freundschaftsspiel', 'q': 'Qualifikation'}, h='Heim', a='Auswärts', venue='Spielort', fmt='Modus', res='Letzte Ergebnisse – alle Gruppen', up='Nächste Spiele – alle Gruppen', allg='Alle Gruppen: Tabellen, Ergebnisse und Spielplan', grs='Ergebnisse', fix='Anstehende Spiele'),
       'en': dict(name='Nations League', grp='League {L} · Group {n}', ger='Germany: all fixtures', news='Germany national team news', hl='Nations League: match highlights', groups='Groups', open='Go to group →', comp={'nl': 'Nations League', 'fr': 'Friendly', 'q': 'Qualifier'}, h='home', a='away', venue='Venue', fmt='Format', res='Latest results – all groups', up='Upcoming fixtures – all groups', allg='All groups: standings, results and fixtures', grs='Results', fix='Upcoming')}
NL_IMG = {}
def nl_load():
    NL.clear(); NL_IMG.clear()
    d = os.path.join(HERE, 'content', 'nations-league')
    fs = sorted(glob.glob(os.path.join(d, '20*.json')))
    if fs: NL.update(json.load(open(fs[-1], encoding='utf-8')))
    ip = os.path.join(d, '_images.json')
    if os.path.exists(ip):
        for it in json.load(open(ip, encoding='utf-8')).get('items', []):
            im = it['img']
            if os.path.exists(os.path.join(HERE, 'static', im['f'].lstrip('/'))): NL_IMG[it['id']] = im
def nl_lg(g, l):  # Gruppe im Format der Fußball-Ligen (für fb_table/fb_state/fb_match_row), Teamnamen lokalisiert
    return {'tz': NL.get('tz', 'Europe/Berlin'), 'matches': [dict(m, t1=nt(m['t1'], l), t2=nt(m['t2'], l)) for m in g['matches']]}
def nl_gname(g, l): return NLU[l]['grp'].format(L=g['g'][0], n=g['g'][1:])
def nl_url(g, l): return f"{sub_url('sport', 'laenderspiele', l)}{g['g'].lower()}/"
def nl_table(lg, l, hl=None, nz=2):   # nz: Plätze mit Viertelfinale/Aufstieg (Liga A: 2, Liga B: 1)
    f = FBU[l]; tab = fb_table(lg)
    rows = ''.join(f'<tr{" class=fb-top" if i < nz else ""}{" style=font-weight:700" if hl and t == hl else ""}><td class="n">{i + 1}</td><th scope="row">{e(t)}</th><td class="n">{r[0]}</td><td class="n">{r[1]}</td><td class="n">{r[2]}</td><td class="n">{r[3]}</td><td class="n">{r[4]}:{r[5]}</td><td class="n">{"+" if r[4] - r[5] > 0 else ""}{r[4] - r[5]}</td><td class="n fb-pts">{r[6]}</td></tr>' for i, (t, r) in enumerate(tab))
    return (f'<div class="tbl-wrap"><table class="fb-t"><thead><tr><th class="n">{f["pos"]}</th><th>{ LX({"bg": "Отбор", "de": "Team", "en": "Team"})[l] }</th><th class="n">{f["p"]}</th><th class="n">{f["w"]}</th><th class="n">{f["d"]}</th><th class="n">{f["l"]}</th><th class="n">{f["g"]}</th><th class="n">{f["gd"]}</th><th class="n">{f["pts"]}</th></tr></thead><tbody>{rows}</tbody></table></div>')
NLZ = {'bg': {'A': 'Места 1–2: четвъртфинал', 'B': 'Място 1: влиза в Лига A'},   # Zonen laut Modus-Text der Daten (Liga A: 1–2 Viertelfinale, Liga B: Sieger steigt auf)
       'de': {'A': 'Platz 1–2: Viertelfinale', 'B': 'Platz 1: Aufstieg in Liga A'},
       'en': {'A': 'Places 1–2: quarter-finals', 'B': 'Place 1: promoted to League A'}}
def nl_zone(g, i): return i < 2 if g['g'][0] == 'A' else i < 1
def nl_fb_card(l, today):   # Kachel „Länderspiele“ auf der Fußball-Übersicht (Nedy 16.11.2026)
    if not NL: return ''
    f = FBU[l]; u = NLU[l]; ger = nt('Deutschland', l)
    im = NL_IMG.get('liga-a'); st = f' style="background-image:url({im["f"]})"' if im else ''
    txt = ''
    a2 = next((g for g in NL.get('groups', []) if any('Deutschland' in (m['t1'], m['t2']) for m in g['matches'])), None)
    if a2:
        tab = fb_table(nl_lg(a2, l)); pos = next((i for i, (t, r) in enumerate(tab) if t == ger), None)
        if pos is not None:
            txt += f'<p class="fb-lead">{e(ger)}: <b>{LX({"bg": "{n}. място", "de": "Platz {n}", "en": "place {n}"})[l].format(n=pos + 1)}</b> · {e(nl_gname(a2, l))} · {tab[pos][1][6]} {e(f["lead_pts"])}</p>'
    nx = sorted((m for m in NL.get('dfb', []) if m.get('ft') is None and m['date'] >= today), key=lambda m: (m['date'], m.get('time', '')))
    if nx:
        m = nx[0]; t1, t2 = (ger, nt(m['opp'], l)) if m.get('ha') == 'h' else (nt(m['opp'], l), ger)
        when = fb_dt(m, {'tz': NL.get('tz', 'Europe/Berlin')}, l)
        txt += f'<p class="gr-meta">{e(LX({"bg": "Следващ мач", "de": "Nächstes Spiel", "en": "Next match"})[l])}: {e(when)} · {e(t1)} – {e(t2)}</p>'
    return (f'<article class="fb-card"><a href="{sub_url("sport", "laenderspiele", l)}"><div class="fb-img"{st}><span class="gr-badge">{e(u["name"])} {e(NL.get("season", ""))}</span>'
            f'<span class="fb-name">{e(SUB[l]["laenderspiele"][0])}</span></div><div class="fb-card-txt">{txt}'
            f'<span class="gr-more">{e(LX({"bg": "Към мачовете →", "de": "Zu den Länderspielen →", "en": "Go to internationals →"})[l])}</span></div></a></article>')
def nl_card(g, l, today):
    f = FBU[l]; lg = nl_lg(g, l); tab = fb_table(lg); rs, done, nxt = fb_state(lg, today)
    im = NL_IMG.get('liga-' + g['g'][0].lower())
    st = f' style="background-image:url({im["f"]})"' if im else ''
    ger = nt('Deutschland', l)
    mini = ''.join(f'<li class="{"nl-q" if nl_zone(g, i) else ""}{" nl-ger" if t == ger else ""}"><span>{i + 1}. {e(t)}</span><b>{r[6]}</b></li>' for i, (t, r) in enumerate(tab))
    return (f'<article class="fb-card"><a href="{nl_url(g, l)}"><div class="fb-img"{st}><span class="gr-badge">{e(NLU[l]["name"])} {e(NL.get("season", ""))}</span><span class="fb-name">{e(nl_gname(g, l))}</span></div>'
            f'<div class="fb-card-txt"><ul class="nl-mini">{mini}</ul>' + (f'<p class="gr-meta">{e(f["md"].format(n=done[-1]))} ✓' + (f' · {e(f["next"])}: {e(f["md"].format(n=nxt))}' if nxt else '') + '</p>' if done else '') +
            f'<span class="gr-more">{e(NLU[l]["open"])}</span></div></a></article>')
def nl_dfb_rows(l):
    u = NLU[l]; out = ''
    lg = {'tz': NL.get('tz', 'Europe/Berlin')}
    for m in sorted(NL.get('dfb', []), key=lambda x: (x['date'], x.get('time', ''))):
        ger = nt('Deutschland', l); opp = nt(m['opp'], l)
        t1, t2 = (ger, opp) if m.get('ha') == 'h' else (opp, ger)
        ft = m.get('ft'); sc = None if ft is None else (ft if m.get('ha') == 'h' else [ft[1], ft[0]])
        row = fb_match_row({'date': m['date'], 'time': m.get('time'), 't1': t1, 't2': t2, 'ft': sc}, lg, l)
        row = row.replace('</tr>', f'<td class="fb-note nl-comp">{e(u["comp"].get(m.get("comp"), m.get("comp", "")))} · {e(m.get("venue", ""))}</td></tr>')
        out += row
    return f'<div class="tbl-wrap"><table class="fb-m nl-dfb"><tbody>{out}</tbody></table></div><p class="fb-ko">{e(FBU[l]["ko"])}</p>' if out else ''
def nl_gorder():  # deutsche Gruppe zuerst (Nedys Vorgabe), dann Datenreihenfolge
    gs = NL.get('groups', [])
    return sorted(gs, key=lambda g: (0 if any('Deutschland' in (m['t1'], m['t2']) for m in g['matches']) else 1, gs.index(g)))
def nl_mrow(m, g, l, lg, md=True):
    note = (f'{FBU[l]["md"].format(n=m["r"])} · ' if md and m.get('r') else '') + m.get('city', '')
    return fb_match_row(dict(m, t1=nt(m['t1'], l), t2=nt(m['t2'], l)), lg, l).replace('</tr>', f'<td class="fb-note nl-comp">{e(note)}</td></tr>')
def nl_window(l, today, played):  # alle Gruppen: letzte Ergebnisse bzw. nächste Spiele des aktuellen Länderspielfensters, nach Datum
    u = NLU[l]; lg = {'tz': NL.get('tz', 'Europe/Berlin')}; gs = nl_gorder()
    ms = [(m, g) for g in gs for m in g['matches'] if (m.get('ft') is not None) == played and m.get('status') != 'postponed']
    if not played: ms = [(m, g) for m, g in ms if m['date'] >= today] or ms
    if not ms: return ''
    ds = sorted({m['date'] for m, g in ms})
    ref = datetime.date.fromisoformat(ds[-1] if played else ds[0])
    win = sorted({d for d in ds if abs((datetime.date.fromisoformat(d) - ref).days) <= 3}, reverse=played)
    out = f'<h2 class="gp-h">{e(u["res" if played else "up"])}</h2>'
    for d in win:
        rows = ''.join(f'<tr class="nl-grow"><td colspan="5"><a href="{nl_url(g, l)}">{e(nl_gname(g, l))}</a></td></tr>' + ''.join(nl_mrow(m, g, l, lg) for m in sorted(xs, key=lambda m: m.get('time', '')))
                       for g in gs for xs in [[m for m, gg in ms if gg is g and m['date'] == d]] if xs)
        out += f'<h3 class="nl-day">{e(WEEKDAYS[l][datetime.date.fromisoformat(d).weekday()].capitalize())}, {short_date(d, l)}</h3><div class="tbl-wrap"><table class="fb-m nl-dfb"><tbody>{rows}</tbody></table></div>'
    return out
def nl_group_block(g, l, hl=None, table=True):  # Tabelle + alle Ergebnisse + anstehende Spiele einer Gruppe
    u = NLU[l]; lg = nl_lg(g, l); raw = {'tz': lg['tz']}
    ms = sorted(g['matches'], key=lambda m: (m['date'], m.get('time', '')))
    done = [m for m in ms if m.get('ft') is not None]; todo = [m for m in ms if m.get('ft') is None]
    h = (nl_table(lg, l, hl, 2 if g['g'][0] == 'A' else 1) if table else '')
    # Reihenfolge (Nedy 16.11.2026): erst anstehende Spiele, dann Ergebnisse (neueste zuerst)
    if todo: h += f'<h3 class="nl-day">{e(u["fix"])}</h3><div class="tbl-wrap"><table class="fb-m nl-dfb"><tbody>{"".join(nl_mrow(m, g, l, raw) for m in todo)}</tbody></table></div>'
    if done: h += f'<h3 class="nl-day">{e(u["grs"])}</h3><div class="tbl-wrap"><table class="fb-m nl-dfb"><tbody>{"".join(nl_mrow(m, g, l, raw) for m in reversed(done))}</tbody></table></div>'
    return h
def nl_overview(l, today, news, hls, others):
    u = NLU[l]; f = FBU[l]; title = f'{SEC[l]["sport"][0]} · {SUB[l]["laenderspiele"][0]}'
    gs = NL.get('groups', [])
    a2 = next((g for g in gs if any('Deutschland' in (m['t1'], m['t2']) for m in g['matches'])), None)
    cards = ''.join(nl_card(g, l, today) for g in gs)
    srcs = ' · '.join(f'<a href="{e(x["u"])}" rel="noopener nofollow" target="_blank">{e(x["n"])}</a>' for x in NL.get('src', []))
    html = (f'<div class="gp gp-sport"><div class="gp-head"><h1 class="gp-title">{e(title)}</h1><span class="gp-date">{e(u["name"])} {e(NL.get("season", ""))}</span></div>'
            f'<div class="gp-main"><div class="gp-panel">')
    html += live_box(l, 'nat') + f'<h2 class="gp-h">{e(u["ger"])}</h2>{nl_dfb_rows(l)}'
    if a2: html += f'<h2 class="gp-h">{e(u["name"])} · {e(nl_gname(a2, l))}</h2>{nl_table(nl_lg(a2, l), l, nt("Deutschland", l))}'
    # Gruppen auf einen Blick, nach Liga sortiert (Nedy 16.11.2026: „viel besser sortiert, übersichtlicher“)
    if gs:
        html += f'<h2 class="gp-h">{e(u["name"])} · {e(LX({"bg": "Всички групи с един поглед", "de": "Alle Gruppen auf einen Blick", "en": "All groups at a glance"})[l])}</h2>'
        for L_ in sorted({g['g'][0] for g in gs}):
            gl = sorted((g for g in gs if g['g'][0] == L_), key=lambda g: g['g'])
            html += (f'<h3 class="nl-lh">{e(LX({"bg": "Лига", "de": "Liga", "en": "League"})[l])} {L_}<span class="nl-zl">{e(NLZ[l].get(L_, ""))}</span></h3>'
                     f'<div class="fb-grid">{"".join(nl_card(g, l, today) for g in gl)}</div>')
        html += grid_cr([(f'{u["name"]} {x.upper()}', NL_IMG.get("liga-" + x)) for x in ("a", "b")], l)
    html += nl_window(l, today, True) + nl_window(l, today, False)   # Nedys Vorgabe: Ergebnisse und nächste Spiele ALLER Gruppen
    if news: html += f'<h2 class="gp-h">{e(u["news"])}</h2>{bx_news_grid(news, l)}'
    if hls:  # Spielzusammenfassungen nach Spieltag-Datum (Feld "mdate", sonst Veröffentlichungsdatum), neueste zuerst
        html += f'<h2 class="gp-h">▶ {e(u["hl"])}</h2>'
        _by = {}
        for x in sorted(hls, key=lambda x: (x.get('mdate') or x['date'], x['time']), reverse=True): _by.setdefault(x.get('mdate') or x['date'], []).append(x)
        for dd, xs in _by.items():
            html += f'<h3 class="nl-day">{e(WEEKDAYS[l][datetime.date.fromisoformat(dd).weekday()].capitalize())}, {short_date(dd, l)}</h3>{bx_news_grid(xs, l)}'
    if gs:   # Details aller Gruppen: nach Liga A/B und Gruppennummer sortiert, aufklappbar; Gruppe mit Deutschland offen
        html += f'<h2 class="gp-h">{e(u["name"])} · {e(u["allg"])}</h2>'
        ger = nt('Deutschland', l)
        for L_ in sorted({g['g'][0] for g in gs}):
            html += f'<h3 class="nl-lh">{e(LX({"bg": "Лига", "de": "Liga", "en": "League"})[l])} {L_}</h3>'
            for g in sorted((g for g in gs if g['g'][0] == L_), key=lambda g: g['g']):
                tab = fb_table(nl_lg(g, l)); lead = tab[0] if tab and tab[0][1][0] else None
                sm = f'<span class="nl-sl">{e(FBU[l]["leader"])}: {e(lead[0])} · {lead[1][6]} {e(FBU[l]["lead_pts"])}</span>' if lead else ''
                html += (f'<details class="fb-md nl-det"{" open" if g is a2 else ""}><summary>{e(nl_gname(g, l))}{sm}</summary>'
                         + nl_group_block(g, l, ger if g is a2 else None) + f'<p class="fb-ko"><a href="{nl_url(g, l)}">{e(u["open"])}</a></p></details>')
    html += tv_block(l)   # TV-Liste ganz unten (Nedys Vorgabe 06.10.2026: News und Fakten zuerst)
    if NL.get('format'): html += f'<p class="fb-ko"><b>{e(u["fmt"])}:</b> {e(NL["format"].get(l) or NL["format"].get("en", ""))}</p>'
    html += (f'<p class="fb-ko">{e(f["src"])}: {srcs}</p></div>'
             f'<aside class="sec-side"><h2 class="list-h">{e(LX({"bg": "Други рубрики", "de": "Aus anderen Ressorts", "en": "From other sections"})[l])}</h2>{others}</aside></div></div>')
    return html
def nl_group_page(g, l, today, others):
    u = NLU[l]; f = FBU[l]; lg = nl_lg(g, l); rs, done, nxt = fb_state(lg, today)
    im = NL_IMG.get('liga-' + g['g'][0].lower())
    hero = (f'<div class="ga-media"><div class="fb-hero" style="background-image:url({im["f"]})"><span class="gr-badge">{e(u["name"])} {e(NL.get("season", ""))}</span></div>'
            f'<p class="gr-cr">{cap_pre(im.get("alt", {}).get(l, ""), l)}{credit(im, l, True)}</p></div>') if im else ''
    md = ''
    for r, ms in rs.items():
        md += (f'<h2 class="gp-h">{e(f["md"].format(n=r))}</h2><div class="tbl-wrap"><table class="fb-m"><tbody>' +
               ''.join(fb_match_row(m, lg, l).replace('</tr>', f'<td class="fb-note">{e(m.get("city", ""))}</td></tr>') for m in sorted(ms, key=lambda m: (m['date'], m.get('time', '')))) + '</tbody></table></div>')
    side = ''.join(f'<li><a href="{nl_url(x, l)}"{" aria-current=page" if x is g else ""}>{e(nl_gname(x, l))}</a></li>' for x in NL.get('groups', []))
    srcs = ' · '.join(f'<a href="{e(x["u"])}" rel="noopener nofollow" target="_blank">{e(x["n"])}</a>' for x in NL.get('src', []))
    return (f'<div class="gp gp-sport fb-page"><div class="gp-head"><h1 class="gp-title">{e(u["name"])} · {e(nl_gname(g, l))}</h1><span class="fb-season">{e(f["season"])} {e(NL.get("season", ""))}</span></div>'
            f'<div class="gp-main"><div class="gp-panel">{hero}<h2 class="gp-h">{e(f["table"])}</h2>{nl_table(lg, l, None, 2 if g["g"][0] == "A" else 1)}<p class="fb-ko">{e(NLZ[l].get(g["g"][0], ""))}</p>{md}<p class="fb-ko">{e(f["ko"])}</p><p class="fb-ko">{e(f["src"])}: {srcs}</p></div>'
            f'<aside class="sec-side"><h2 class="list-h">{e(u["groups"])}</h2><ul class="fb-ll">{side}</ul>'
            f'<h2 class="list-h">{e(LX({"bg": "Други рубрики", "de": "Aus anderen Ressorts", "en": "From other sections"})[l])}</h2>{others}</aside></div></div>')

# ---- Boxen: Verbände WBC/WBA/IBF/WBO (Daten: content/boxing/*.json, redaktionell recherchiert)
BX = {}; BX_IMG = {}
BX_ORDER = ['wbc', 'wba', 'ibf', 'wbo']
MM_ORDER = ['ufc', 'pfl', 'one', 'oktagon']
BX_SPORT = {'boxen': BX_ORDER, 'mma': MM_ORDER}
MMU = {'bg': dict(orgs='Организации', champs='Шампиони', champ='Шампион', res='Последни главни мачове', open='Към организацията →'),
       'de': dict(orgs='Organisationen', champs='Champions', champ='Champion', res='Letzte Hauptkämpfe', open='Zur Organisation →'),
       'en': dict(orgs='Promotions', champs='Champions', champ='Champion', res='Recent main events', open='Go to promotion →')}
def bxu(l, sp):
    d = dict(BXU[l])
    if sp == 'mma': d.update(MMU[l]); d['side'] = MMU[l]['orgs']
    return d
BXU = {'bg': dict(orgs='Световни боксови организации', champs='Световни шампиони', div='Категория', champ='Шампион', up='Предстоящи мачове', res='Последни мачове за титли', news='Новини', asof='Към', vac='вакантна', open='Към организацията →', next='Следващ мач', side='Организации', src='Източници'),
       'de': dict(orgs='Weltverbände', champs='Weltmeister', div='Gewichtsklasse', champ='Champion', up='Anstehende Kämpfe', res='Letzte Titelkämpfe', news='News', asof='Stand', vac='vakant', open='Zum Verband →', next='Nächster Kampf', side='Verbände', src='Quellen'),
       'en': dict(orgs='World sanctioning bodies', champs='World champions', div='Division', champ='Champion', up='Upcoming fights', res='Recent title fights', news='News', asof='As of', vac='vacant', open='Go to organisation →', next='Next fight', side='Organisations', src='Sources')}

def bx_load():
    BX.clear(); BX_IMG.clear()
    for dn, order in (('boxing', BX_ORDER), ('mma', MM_ORDER)):
      d = os.path.join(HERE, 'content', dn)
      for k in order:
        fp = os.path.join(d, f'{k}.json')
        if os.path.exists(fp):
            BX[k] = json.load(open(fp, encoding='utf-8')); BX[k].setdefault('sp', 'mma' if dn == 'mma' else 'boxen')
      ip = os.path.join(d, '_images.json')
      if os.path.exists(ip):
        for it in json.load(open(ip, encoding='utf-8')).get('items', []):
            if os.path.exists(os.path.join(HERE, 'static', it['img']['f'].lstrip('/'))): BX_IMG[it['id']] = it['img']

def bx_url(k, l): return f"{sub_url('sport', BX[k].get('sp', 'boxen') if k in BX else 'boxen', l)}{k}/"
def grid_cr(pairs, l):  # Bildnachweise für Karten-Raster (Rubrik-/Liga-/Verbandskarten) – rechtlich vollständig
    xs = [(n, im) for n, im in pairs if im]
    if not xs: return ''
    lab = LX({'bg': 'Снимки', 'de': 'Bilder', 'en': 'Images'})[l]
    return f'<p class="gr-cr grid-cr">{lab}: ' + ' | '.join(f'{e(n)}: {credit(im, l, True)}' for n, im in xs) + '</p>'
def bx_d(s): return '.'.join(reversed(s.split('-'))) if re.match(r'^\d{4}-\d{2}-\d{2}$', s or '') else e(s or '')
def bx_t(x, l): return (x.get(l) or x.get('en') or x.get('de') or '') if isinstance(x, dict) else (x or '')

def bx_card(k, l, today):
    o = BX[k]; f = bxu(l, o.get('sp')); im = BX_IMG.get(k)
    st = f' style="background-image:url({im["f"]})"' if im else ''
    up = sorted([x for x in o.get('upcoming', []) if x.get('date', '') >= today], key=lambda x: x['date'])
    nx = f'<p class="gr-meta">{e(f["next"])}: {bx_d(up[0]["date"])} · {e(up[0]["f1"])} – {e(up[0]["f2"])}</p>' if up else ''
    n = sum(1 for c in o.get('champions', []) if c.get('name'))
    return (f'<article class="fb-card"><a href="{bx_url(k, l)}"><div class="fb-img"{st}><span class="gr-badge">{e(f["asof"])} {bx_d(o.get("asof", ""))}</span><span class="fb-name">{e(bx_t(o["name"], l))}</span></div>'
            f'<div class="fb-card-txt"><p class="fb-lead"><b>{e(bx_t(o["full"], l))}</b> · {n} {e(f["champs"])}</p>{nx}<span class="gr-more">{e(f["open"])}</span></div></a></article>')

SP_ALL = {'bg': 'Всички', 'de': 'Übersicht', 'en': 'Overview'}
SP_LIMIT = {'fussball': 6, 'laenderspiele': 6, 'boxen': 3, 'mma': 3}   # Nedys Vorgabe: 12 Sport-News am Tag (6 Fußball, 3 Boxen, 3 MMA)
SP_U = {'bg': dict(subs='Рубрики', open='Отвори →', n='новини днес', news={'fussball': 'Футболни новини', 'championsleague': 'Шампионска лига – новини', 'europaleague': 'Лига Европа – новини', 'conferenceleague': 'Лига на конференциите – новини', 'laenderspiele': 'Национални отбори', 'boxen': 'Бокс новини', 'mma': 'ММА новини', 'handball': 'Хандбал новини', 'basketball': 'Баскетбол новини', 'formel1': 'Формула 1 новини', 'tennis': 'Тенис новини', 'extremsport': 'Екстремни спортове'}, all='Всички →'),
        'de': dict(subs='Rubriken', open='Öffnen →', n='News heute', news={'fussball': 'Fußball-News', 'championsleague': 'Champions-League-News', 'europaleague': 'Europa-League-News', 'conferenceleague': 'Conference-League-News', 'laenderspiele': 'Länderspiel-News', 'boxen': 'Box-News', 'mma': 'MMA-News', 'handball': 'Handball-News', 'basketball': 'Basketball-News', 'formel1': 'Formel-1-News', 'tennis': 'Tennis-News', 'extremsport': 'Extremsport im Video'}, all='Alle →'),
        'en': dict(subs='Sections', open='Open →', n='stories today', news={'fussball': 'Football news', 'championsleague': 'Champions League news', 'europaleague': 'Europa League news', 'conferenceleague': 'Conference League news', 'laenderspiele': 'Internationals news', 'boxen': 'Boxing news', 'mma': 'MMA news', 'handball': 'Handball news', 'basketball': 'Basketball news', 'formel1': 'Formula 1 news', 'tennis': 'Tennis news', 'extremsport': 'Extreme sports on video'}, all='All →')}

SP_IMG = {}
def load_sp_img():
    ip = os.path.join(HERE, 'content', 'sport', '_images.json')
    if os.path.exists(ip):
        for it in json.load(open(ip, encoding='utf-8')).get('items', []):
            im = it.get('img')
            if im and os.path.exists(os.path.join(HERE, 'static', im['f'].lstrip('/'))): SP_IMG[it['id']] = im

def sport_overview(l, its, s, others):
    if not SP_IMG: load_sp_img()
    f = SP_U[l]; cards = ''; news = ''
    for k in SUBS[s]:
        xs = sorted([x for x in its if x.get('sub') == k or (k in UEFA_SUB.values() and x.get('uc') == k)], key=lambda x: (x['date'], x['time']), reverse=True)
        top = xs[:SP_LIMIT.get(k, 6)]
        im = SP_IMG.get(k) or next((x['img'] for x in top if x.get('img')), None)   # feste Rubrikbilder (content/sport/_images.json)
        st = f' style="background-image:url({im["f"]})"' if im else ''
        nt = sum(1 for x in xs if xs and x['date'] == xs[0]['date'])
        cards += (f'<article class="fb-card"><a href="{sub_url(s, k, l)}"><div class="fb-img"{st}><span class="fb-name">{e(SUB[l][k][0])}</span></div>'
                  f'<div class="fb-card-txt"><p class="fb-lead"><b>{nt}</b> {e(f["n"])}</p><span class="gr-more">{e(f["open"])}</span></div></a></article>')
        if top and not (k in UEFA_SUB.values() and not any(x.get('sub') == k for x in top)): news += f'<h2 class="gp-h">{e(f["news"][k])} <a class="sp-all" href="{sub_url(s, k, l)}">{e(f["all"])}</a></h2>{bx_news_grid(top, l)}'
    return (f'<div class="gp gp-sport"><div class="gp-head"><h1 class="gp-title">{e(SEC[l][s][0])}</h1>{gp_slogan(l)}</div>'
            f'<div class="gp-main"><div class="gp-panel"><h2 class="gp-h">{e(f["subs"])}</h2><div class="fb-grid sp-grid">{cards}</div>{grid_cr([(SUB[l][k][0], SP_IMG.get(k)) for k in SUBS[s]], l)}{news}</div>'
            f'<aside class="sec-side"><h2 class="list-h">{e(LX({"bg": "Други рубрики", "de": "Aus anderen Ressorts", "en": "From other sections"})[l])}</h2>{others}</aside></div></div>')

def bx_news_grid(items, l):
    def small(x):
        st = f' style="background-image:url({x["img"]["f"]})"' if x.get('img') else ''
        pl = '<span class="rt-play" aria-hidden="true">▶</span>' if x.get('yt') else ''
        return f'<article class="gs"><a href="{art_url(x, l)}"><div class="gs-img"{st}>{pl}</div>{kick(x, l)}<h3>{e(x[l]["t"])}</h3></a></article>'
    return f'<div class="gs-grid">{"".join(small(x) for x in items)}</div>' if items else ''

def bx_overview(l, today, news, others, sp='boxen'):
    f = bxu(l, sp); title = f'{SEC[l]["sport"][0]} · {SUB[l][sp][0]}'
    cards = ''.join(bx_card(k, l, today) for k in BX_SPORT[sp] if k in BX)
    fj = [x for x in news if x.get('fj')]
    rest = [x for x in news if not x.get('fj')]
    fjh = ''
    if fj:
        import datetime as _d
        dd = (_d.date(2026, 12, 11) - _d.date.fromisoformat(today)).days
        cd = LX({'bg': f'още {dd} дни', 'de': f'noch {dd} Tage', 'en': f'{dd} days to go'})[l] if dd > 0 else ''
        fjh = (f'<section class="bx-fj"><h2 class="gp-h">Fury vs. Joshua <span class="fb-rdd">{e(LX({"bg": "11.12.2026 · Кардиф", "de": "11.12.2026 · Cardiff", "en": "11 Dec 2026 · Cardiff"})[l])}</span>'
               + (f' <span class="bx-cd">{e(cd)}</span>' if cd else '') + f'</h2>{bx_news_grid(fj[:6], l)}</section>')
    nh = fjh + (f'<h2 class="gp-h">{e(f["news"])}</h2>{bx_news_grid(rest[:9], l)}' if rest else '')
    return (f'<div class="gp gp-sport"><div class="gp-head"><h1 class="gp-title">{e(title)}</h1>{gp_slogan(l)}</div>'
            f'<div class="gp-main"><div class="gp-panel"><h2 class="gp-h">{e(f["orgs"])}</h2><div class="fb-grid bx-grid">{cards}</div>{grid_cr([(bx_t(BX[k]["name"], l), BX_IMG.get(k)) for k in BX_SPORT[sp] if k in BX], l)}{nh}</div>'
            f'<aside class="sec-side"><h2 class="list-h">{e(LX({"bg": "Други рубрики", "de": "Aus anderen Ressorts", "en": "From other sections"})[l])}</h2>{others}</aside></div></div>')

def bx_fight_rows(xs, l, res=False):
    out = ''
    for x in xs:
        mid = f'<span class="bx-res">{e(bx_t(x.get("res"), l))}</span>' if res else '<span class="bx-vs">vs.</span>'
        sub = ' · '.join(y for y in [bx_t(x.get('div'), l), bx_t(x.get('title'), l), x.get('place', '')] if y)
        nt = f'<div class="bx-note">{e(x["note"])}</div>' if x.get('note') and l == 'de' else ''
        out += (f'<div class="bx-fight"><div class="bx-date">{bx_d(x.get("date"))}</div><div class="bx-main"><div class="bx-names"><b>{e(x["f1"])}</b> {mid} <b>{e(x["f2"])}</b></div>'
                f'<div class="bx-sub">{e(sub)}</div>{nt}</div></div>')
    return out

def bx_org_page(k, l, today, news, others):
    o = BX[k]; f = bxu(l, o.get('sp')); im = BX_IMG.get(k)
    rows = ''
    for c in o.get('champions', []):
        nm = e(c['name']) if c.get('name') else f'<i class="bx-vac">{e(f["vac"])}</i>'
        extra = ' · '.join(y for y in [c.get('country', '') if l == 'de' else '', bx_t(c.get('note'), l)] if y)
        lim = f'<div class="bx-lim">{e(c.get("limit", ""))}</div>' if l == 'de' and c.get('limit') else ''
        rows += f'<tr><th scope="row">{e(bx_t(c["div"], l))}{lim}</th><td><b class="bx-champ">{nm}</b>' + (f'<div class="bx-lim">{e(extra)}</div>' if extra else '') + '</td></tr>'
    table = f'<div class="tbl-wrap"><table class="fb-t bx-t"><thead><tr><th>{e(f["div"])}</th><th>{e(f["champ"])}</th></tr></thead><tbody>{rows}</tbody></table></div>'
    up = sorted([x for x in o.get('upcoming', []) if x.get('date', '') >= today], key=lambda x: x['date'])
    rs = sorted(o.get('results', []), key=lambda x: x.get('date', ''), reverse=True)
    hero = (f'<div class="ga-media"><div class="fb-hero" style="background-image:url({im["f"]})"><span class="gr-badge">{e(f["asof"])} {bx_d(o.get("asof", ""))}</span></div>'
            f'<p class="gr-cr">{cap_pre(im.get("alt", {}).get(l, ""), l)}{credit(im, l, True)}</p></div>') if im else ''
    srcs = ''.join(f'<li><a href="{e(s["u"])}" rel="noopener nofollow" target="_blank">{e(s["n"])}</a></li>' for s in o.get('src', []))
    side = ''.join(f'<li><a href="{bx_url(x, l)}"{" aria-current=page" if x == k else ""}>{e(bx_t(BX[x]["name"], l))} <small>{e(bx_t(BX[x]["full"], l))}</small></a></li>' for x in BX_SPORT[o.get('sp', 'boxen')] if x in BX)
    return (f'<div class="gp gp-sport fb-page"><div class="gp-head"><h1 class="gp-title">{e(bx_t(o["name"], l))}</h1><span class="fb-season">{e(bx_t(o["full"], l))}</span></div>'
            f'<div class="gp-main"><div class="gp-panel">{hero}'
            + (f'<h2 class="gp-h">{e(f["up"])}</h2>{bx_fight_rows(up, l)}' if up else '')
            + (f'<h2 class="gp-h">{e(f["news"])}</h2>{bx_news_grid(news, l)}' if news else '')
            + f'<h2 class="gp-h">{e(f["champs"])} <span class="fb-rdd">{e(f["asof"])} {bx_d(o.get("asof", ""))}</span></h2>{table}'
            + (f'<h2 class="gp-h">{e(f["res"])}</h2>{bx_fight_rows(rs, l, True)}' if rs else '')
            + f'<div class="sources ga-src"><h2>{e(f["src"])}</h2><ul>{srcs}</ul></div></div>'
            f'<aside class="sec-side"><h2 class="list-h">{e(f["side"])}</h2><ul class="fb-ll">{side}</ul>'
            f'<h2 class="list-h">{e(LX({"bg": "Други рубрики", "de": "Aus anderen Ressorts", "en": "From other sections"})[l])}</h2>{others}</aside></div></div>')

ORG = {"@type": "NewsMediaOrganization", "@id": SITE + "/#org", "name": "TERRA WORLD NEWS", "slogan": "NEWS. FACTS. CONTEXT.", "alternateName": ["Terra World News", "TWN", "TWN – World News", "TWN World News"], "description": "Terra World News (TWN) is an independent online news portal publishing daily news from around the world in Bulgarian, German and English.", "foundingDate": "2026", "url": SITE + "/",
       "logo": {"@type": "ImageObject", "url": SITE + "/assets/logo.png", "width": 600, "height": 600},
       "parentOrganization": {"@type": "Organization", "name": "FILMPARTNER 24 EOOD", "legalName": "„ФИЛМПАРТНЕР 24“ ЕООД", "url": "https://filmpartner24.com/", "vatID": "BG208477411"},
       "founder": {"@type": "Person", "name": "Nedy John Cross", "url": "https://nedyjcross.com/"},
       "publishingPrinciples": SITE + "/redaktsionni-printsipi", "correctionsPolicy": SITE + "/redaktsionni-printsipi#korekcii",
       "email": "media@filmpartner24.com", "areaServed": "Worldwide", "knowsLanguage": ["bg", "de", "en", "tr", "es", "it"],
       "sameAs": [u for _, u in SOCIAL]}   # offizielle TWN-Profile (Nedy 23.12.2026) – FilmPartner24-Kanäle nicht hier, nur beim Herausgeber

TICKER = {}
GTRL = {'bg': 'Трейлъри към ревютата', 'de': 'Trailer zu den Reviews', 'en': 'Review trailers'}
KEEP_DAYS = {'welt': 3, 'europa': 3, 'deutschland': 3, 'bulgarien': 3, 'klima': 5, 'leben': 5, 'wirtschaft': 5, 'energie': 5, 'ki': 5, 'ai': 5, 'games': 5, 'film': 5, 'musik': 5, 'sport': 5, 'auto': 7, 'mode': 5, 'wow': 21}   # Rubrikseite zeigt nur die letzten N Ausgabetage
ALL_L = {'bg': 'Всички', 'de': 'Alle', 'en': 'All'}
GPREF = {'bg': 'Добавете TWN като предпочитан източник в Google', 'de': 'TWN in Google als bevorzugte Quelle', 'en': 'Add TWN as a preferred source on Google'}
WXT = {'bg': 'Времето: MET Norway (CC BY 4.0)', 'de': 'Wetterdaten: MET Norway (CC BY 4.0)', 'en': 'Weather data: MET Norway (CC BY 4.0)'}
BIZ = {}   # Datum -> Business-Datei
ARCH = {}            # Artikel älter als STATIC_DAYS: gebündelt in /_arch/<l>/<datum>/<bucket>.json, ausgeliefert von functions/
STATIC_DAYS = 5      # (Nedy 08.11.2026: 10 → 5, damit ES/TR unter die Cloudflare-Grenze von 20.000 Dateien passen; ältere Artikel kommen aus dem Archiv, gleiche Adresse) so viele Tage liegen Artikel als einzelne HTML-Dateien vor
ARCH_BUCKETS = 8
STATIC_ARTS = []     # (datum, sprache, slug, datei) aller als Einzeldatei geschriebenen Artikel – für trim_static()
STATIC_FROM = '0000-00-00'
def arch_spool_dir(): return OUT.rstrip('/\\') + '-archspool'   # Zwischenablage auf der Platte, wird nicht veröffentlicht
def arch_put(key, slug, html):
    """Speicher sparen (Nedy 30.12.2026): Der Bau hielt alle Archiv-Artikel als fertiges HTML im Arbeitsspeicher (über 15 GB),
    der GitHub-Runner wurde deshalb abgeschossen. Jetzt wird jeder Archiv-Artikel sofort als JSON-Zeile auf die Platte geschrieben
    und erst am Ende Bündel für Bündel zusammengesetzt – Ergebnis identisch."""
    fp = ARCH.get(key)
    if fp is None:
        fp = os.path.join(arch_spool_dir(), f'{len(ARCH)}.jsonl')
        ARCH[key] = fp
    with open(fp, 'a', encoding='utf-8') as fh:
        fh.write(json.dumps([slug, html], ensure_ascii=False) + '\n')
def arch_pages(fp):
    pages = {}
    with open(fp, encoding='utf-8') as fh:
        for line in fh:
            slug, html = json.loads(line)
            pages[slug] = html
    return pages
def arch_bucket(slug):
    h = 2166136261
    for b in slug.encode('utf-8'):
        h ^= b; h = (h * 16777619) & 0xffffffff
    return h % ARCH_BUCKETS
SEARCH_SLUG = {'bg': 'tarsene', 'de': 'suche', 'en': 'search'}
SUI = {
 'bg': dict(title='Търсене', ph='Име, държава, събитие или дата …', btn='Търси', all='Всички рубрики', any='По всяко време', d1='Днес', d7='Последните 7 дни', d30='Последните 30 дни',
            hint='Търсете по имена, държави, събития или дата (напр. 2 октомври или 02.10.2026). Всички думи трябва да се срещат в статията.', found='{n} резултата', none='Няма намерени статии. Опитайте с друга дума или по-широк период.', loading='Търсене …', more='Още резултати'),
 'de': dict(title='Suche', ph='Name, Land, Ereignis oder Datum …', btn='Suchen', all='Alle Rubriken', any='Gesamter Zeitraum', d1='Heute', d7='Letzte 7 Tage', d30='Letzte 30 Tage',
            hint='Suchen Sie nach Namen, Ländern, Ereignissen oder einem Datum (z. B. 2. Oktober oder 02.10.2026). Alle Wörter müssen im Artikel vorkommen.', found='{n} Treffer', none='Keine Artikel gefunden. Versuchen Sie ein anderes Wort oder einen größeren Zeitraum.', loading='Suche läuft …', more='Weitere Treffer'),
 'en': dict(title='Search', ph='Name, country, event or date …', btn='Search', all='All sections', any='Any time', d1='Today', d7='Last 7 days', d30='Last 30 days',
            hint='Search for names, countries, events or a date (e.g. 2 October or 02.10.2026). All words must appear in the article.', found='{n} results', none='No articles found. Try another word or a wider time range.', loading='Searching …', more='More results')}
SEC_CODE = {k: chr(97 + i) for i, k in enumerate(['welt', 'europa', 'deutschland', 'bulgarien', 'usa', 'ki', 'wirtschaft', 'klima', 'kultur', 'leben', 'business', 'games', 'film', 'musik', 'sport', 'energie', 'ai', 'auto', 'mode', 'wow', 'history'])}   # neue Rubriken nur hinten anhängen (Codes bleiben stabil)
SEC_DESC = {'wow': {'de': 'WOW – nur Videos: Weltrekorde, spektakuläre Natur und Tiere, Raumfahrt – von offiziellen Kanälen wie Guinness World Records, BBC Earth, National Geographic, NASA und ESA.',
         'bg': 'WOW – само видеа: световни рекорди, впечатляваща природа и животни, космос – от официални канали като Guinness World Records, BBC Earth, National Geographic, NASA и ESA.',
         'en': 'WOW – videos only: world records, spectacular nature and wildlife, space – from official channels such as Guinness World Records, BBC Earth, National Geographic, NASA and ESA.'},
 'klima': {'bg': 'Климатът на Земята: затопляне, екстремно време и природни бедствия, свързани с климатичните промени – всеки ден, с видео.',
                     'de': 'Das Klima unserer Erde: Erwärmung, Extremwetter und Naturkatastrophen im Klimawandel – täglich, mit Video.',
                     'en': "Our planet's climate: warming, extreme weather and climate-driven disasters – daily, with video."},
            'leben': {'bg': 'Какво движи живота ти: пари, жилище, работа, пътувания, дигитална сигурност и климат – разбираемо обяснени. Плюс всеки ден най-красивата природа на света във видео.',
                      'de': 'Was dein Leben bewegt: Geld, Wohnen, Arbeit, Reisen, digitale Sicherheit und Klima – verständlich erklärt. Dazu täglich die schönste Natur der Welt im Video.',
                      'en': "What moves your life: money, housing, work, travel, digital safety and climate – clearly explained. Plus the world's most beautiful nature on video every day."}}
NOADV = {'bg': 'Тази статия има информационен характер и не представлява правна, данъчна, финансова или медицинска консултация. Данните са към посочената дата.',
         'de': 'Dieser Beitrag dient der Information und ist keine Rechts-, Steuer-, Finanz- oder medizinische Beratung. Angaben mit dem genannten Datenstand.',
         'en': 'This article is for information only and is not legal, tax, financial or medical advice. Figures as of the date stated.'}
DOC_CHUNK = 400
STOP = {'de': set('der die das den dem des ein eine einen einem einer eines und oder aber in im ins an am auf aus bei mit nach von vom zu zum zur für über unter vor wie als auch es er sie wir ihr ist sind war wird werden wurde hat haben nicht noch nur so dass sich bis um durch gegen'.split()),
        'en': set('the a an and or but in on at of for to from by with as is are was were be been has have had it its this that these those not no will would can could after over into about than'.split()),
        'bg': set('и в на за с от по до да се е са не че като който която което които при към след без или но той тя те то ще би беше са'.split())}
def snorm(t):
    import unicodedata
    t = unicodedata.normalize('NFD', (t or '').lower()).replace('ß', 'ss')
    return ''.join(c for c in t if not ('\u0300' <= c <= '\u036f'))
def stoks(t, l):
    import re as _r
    return [w for w in _r.findall(r'[^\W_]+', snorm(t)) if len(w) >= 2 and w not in STOP.get(l, ())]
SHARDS = 128   # Suchindex: feste Zahl von Teilen pro Sprache und Jahr (seit 27.10.2026; vorher je Wortanfang ~1.400 Dateien – Cloudflare-Grenze 20.000 Dateien)
def shard_key(w):
    h = 2166136261
    for b in w[:2].encode('utf-8'):
        h = ((h ^ b) * 16777619) & 0xFFFFFFFF
    return f'b{h % SHARDS}'
def search_url(l): return f"{pre(l)}{SEARCH_SLUG[l]}"

def build():
    eds = load()
    REMOVED_SUBS = {'dessous'}   # Nedy 08.11.2026: Rubrik Dessous entfernt
    for _d in eds:
        _d['items'] = [x for x in _d['items'] if x.get('sub') not in REMOVED_SUBS]
        for x in _d['items']:
            if x.get('sub') == 'sexualitaet': x['sub'] = 'liebe'   # Nedy 08.11.2026: Sexualität-Artikel stehen jetzt unter Liebe & Beziehung
    fb_load(); bx_load(); nl_load()
    act = active_langs(eds)
    ORG['knowsLanguage'] = act
    if os.path.exists(OUT): shutil.rmtree(OUT)
    _ext = os.environ.get('TWN_IMAGES_EXTERNAL') == '1'   # Fotos kommen aus R2 → nicht ins Paket kopieren (spart Zeit; Nedy 03.12.2026)
    shutil.copytree(os.path.join(HERE, 'static'), OUT,
                    ignore=(lambda d, names: ['news'] if _ext and os.path.abspath(d) == os.path.join(HERE, 'static', 'assets') else []))
    shutil.copy(os.path.join(HERE, 'terra.js'), os.path.join(OUT, 'assets', 'terra.js'))
    shutil.copy(os.path.join(HERE, 'search.js'), os.path.join(OUT, 'assets', 'search.js'))
    # Versionierte Dateinamen (seit 07.10.2026): der Cloudflare-Cache ignoriert ?v= – neuer Name = garantiert frische Datei
    for _n in ('fonts.css', 'terra.css', 'terra.js', 'search.js'):
        _b, _x = _n.rsplit('.', 1)
        shutil.copy(os.path.join(OUT, 'assets', _n), os.path.join(OUT, 'assets', f'{_b}.{ASSET_V[_n]}.{_x}'))
    allitems = [it for d in eds for it in d['items']]
    latest = eds[-1]
    global STATIC_FROM
    import datetime as _dt
    STATIC_FROM = (_dt.date.fromisoformat(latest['date']) - _dt.timedelta(days=STATIC_DAYS - 1)).isoformat()
    STATIC_FROM_X = (_dt.date.fromisoformat(latest['date']) - _dt.timedelta(days=lang_extra.static_days(STATIC_DAYS) - 1)).isoformat()   # Türkisch/Spanisch: kürzer statisch (Dateigrenze Cloudflare)
    ARCH.clear()
    shutil.rmtree(arch_spool_dir(), ignore_errors=True)
    os.makedirs(arch_spool_dir(), exist_ok=True)
    STATIC_ARTS.clear()
    urls = []  # (url, alternates, lastmod)
    def write(path, content):
        fp = os.path.join(OUT, path.lstrip('/'))
        if fp.endswith('/'): fp += 'index.html'
        elif not os.path.splitext(fp)[1]: fp += '.html'   # Adressen ohne .html (Cloudflare leitet .html sonst per 301 um – Search Console 08.11.2026), Datei bleibt .html
        os.makedirs(os.path.dirname(fp), exist_ok=True)
        open(fp, 'w', encoding='utf-8').write(content)
        return fp

    for l in act:
        u = UI[l]
        items_l = [it for it in allitems if l in it]
        today = [it for it in latest['items'] if l in it]
        if not today:   # Absicherung (Nedy 03.12.2026): fehlen z. B. TR/ES-Übersetzungen der neuesten Ausgabe, letzte Ausgabe mit Texten dieser Sprache nehmen statt abzustürzen
            today = next(([it for it in d['items'] if l in it] for d in reversed(eds) if any(l in it for it in d['items'])), [])
        ticker = [{"t": it[l]['t'], "u": art_url(it, l), "time": it['time'], "b": it.get('live')} for it in sorted(today, key=lambda x: (bool(x.get('live')), x['time']), reverse=True)]
        TICKER[l] = ticker  # LIVE-Laufband auf allen Seiten
        # ---- home
        lead = next((it for it in today if it.get('lead')), next((it for it in today if it['s'] != 'business'), today[0]))
        rest = sorted([it for it in today if it is not lead and not it.get("live")], key=lambda x: x['time'], reverse=True)
        def rthumb(it):
            hasv = bool(it.get('yt'))
            play = f'<span class="rt-play" aria-label="{e(u["vid"])}">▶</span>' if hasv else ''
            im = it.get('img')
            if im:
                alt = im.get('alt', {}).get(l, '')
                return f'<a class="rt" href="{art_url(it, l)}" tabindex="-1"><img src="{im["f"]}" width="{im["w"]}" height="{im["h"]}" alt="{e(alt)}" loading="lazy" decoding="async">{play}</a>'
            if hasv:
                return f'<a class="rt rt-v" href="{art_url(it, l)}" tabindex="-1">{play}<span class="rt-l">{e(u["vid"])}</span></a>'
            return f'<a class="rt rt-x" href="{art_url(it, l)}" tabindex="-1" aria-hidden="true" style="--c:{SEC_COLOR[it["s"]]}"></a>'
        ranked = ''.join(f'<div class="rank"><span class="n">{i + 1}</span>{rthumb(it)}<a href="{art_url(it, l)}">{kick(it, l)}<h3>{e(it[l]["t"])}</h3></a></div>' for i, it in enumerate([x for x in rest if x['s'] != 'business' and not _hist_item(x)][:5]))  # Business-Berichte und Historisches nie unter „Neueste Meldungen“
        order = ['bulgarien', 'deutschland', 'welt', 'europa', 'wirtschaft', 'business', 'auto', 'klima', 'ki', 'ai', 'energie', 'film', 'musik', 'mode', 'sport', 'games'] if l == 'bg' else ['welt', 'europa', 'deutschland', 'bulgarien', 'wirtschaft', 'business', 'auto', 'klima', 'ki', 'ai', 'energie', 'film', 'musik', 'mode', 'sport', 'games'] if l == 'en' else ['deutschland', 'bulgarien', 'welt', 'europa', 'wirtschaft', 'business', 'auto', 'klima', 'ki', 'ai', 'energie', 'film', 'musik', 'mode', 'sport', 'games']
        lv = sorted([it for it in items_l if it['s'] == 'leben'], key=lambda x: (x['date'], x['time']), reverse=True)[:4]
        def hrail(s2, lst):   # Startseite v2: dunkler Kopf in Rubrikfarbe, 1 großer + 3 kleine Beiträge, ohne Quellen
            big, sm = lst[0], lst[1:4]
            def th(it, cls):
                im = it.get('img'); st = f' style="background-image:url({im["f"]})"' if im else ''
                pl = '<span class="rt-play" aria-hidden="true">▶</span>' if it.get('yt') else ''
                return f'<a class="{cls}" href="{art_url(it, l)}"><span class="hr-img"{st}>{pl}</span><span class="hr-tx"><span class="hr-tm">{e(it["time"])}</span><b>{e(it[l]["t"])}</b></span></a>'
            return (f'<section class="hrail" style="--c:{SEC_COLOR[s2]}"><div class="hr-h"><h2><a href="{sec_home(s2, l)}">{e(SEC[l][s2][0])}</a></h2><a class="hr-all" href="{sec_home(s2, l)}">{e(HOMEU.get(l, HOMEU["en"])["all"])}</a></div>'
                    f'<div class="hr-b">{th(big, "hr-big")}<div class="hr-sm">{"".join(th(x, "hr-s") for x in sm)}</div></div></section>')
        def mrail(s2, lst, desc=''):  # Mix: farbiger Rubrik-Kopf wie im Games-Layout, Karten hell darunter
            return (f'<section class="rail mrail" style="--c:{SEC_COLOR[s2]}"><div class="gp gp-{s2} mr-head"><div class="gp-head"><h2 class="gp-title"><a href="{sec_home(s2, l)}">{e(SEC[l][s2][0])}</a></h2>'
                    f'<a class="mr-all" href="{sec_home(s2, l)}">{e(u["all"])}</a></div></div>' + (f'<p class="sec-desc">{e(desc)}</p>' if desc else '') +
                    f'<div class="cards">{"".join(card(it, l) for it in lst)}</div></section>')
        _H = HOMEU.get(l, HOMEU['en'])
        _grp = [('g_news', ['bulgarien', 'deutschland', 'welt', 'europa'] if l == 'bg' else ['welt', 'europa', 'deutschland', 'bulgarien']), ('g_know', ['wirtschaft', 'business', 'energie', 'ki', 'ai', 'klima', 'auto']), ('g_life', ['leben', 'mode']), ('g_ent', ['film', 'musik', 'games', 'sport'])]
        rails = ''
        _used = set()
        def _rail_items(s):   # aktuelle Beiträge der Rubrik; fehlen welche, mit den neuesten älteren auffüllen (Nedy 16.11.2026: keine Lücken)
            its = lv if s == 'leben' else [it for it in rest if it['s'] == s]
            if len(its) < 4:
                _ids = {x['id'] for x in its}
                its = list(its) + [x for x in sorted([it for it in items_l if it['s'] == s], key=lambda x: (x['date'], x['time']), reverse=True) if x['id'] not in _ids][:4 - len(its)]
            return its
        for gk, gs in _grp:
            blocks = []
            for s in gs:
                its = _rail_items(s)
                if len(its) >= 2: blocks.append(hrail(s, its[:4])); _used.add(s)
            if len(blocks) % 2:   # immer paarweise (2 Kästen pro Reihe): erst Füll-Rubrik, sonst den letzten Kasten weglassen
                for fs in ('history', 'kultur'):
                    if fs in SEC[l] and fs in SEC_COLOR and fs not in _used:
                        its = _rail_items(fs)
                        if len(its) >= 2: blocks.append(hrail(fs, its[:4])); _used.add(fs); break
                if len(blocks) % 2: blocks.pop()
            if blocks: rails += f'<h2 class="hgrp"><span>{e(_H[gk])}</span></h2><div class="hgrp-b">{"".join(blocks)}</div>'
        _vids = [it for it in sorted(items_l, key=lambda x: (x['date'], x['time']), reverse=True) if it.get('yt') and not it.get('ex') and it['s'] != 'business' and it['date'] >= (rest[-1]['date'] if rest else latest['date'])][:24]
        _seen, vsel = set(), []
        for it in _vids:  # höchstens 2 Videos pro Rubrik, damit das Band gemischt bleibt
            if sum(1 for x in vsel if x['s'] == it['s']) < 2: vsel.append(it)
            if len(vsel) == 6: break
        def vtile(it):
            st = f' style="background-image:url({it["img"]["f"]})"' if it.get('img') else ''
            return (f'<article class="gs vt"><a href="{art_url(it, l)}"><div class="gs-img"{st}><span class="rt-play" aria-hidden="true">▶</span><span class="vt-k">{e(SEC[l][it["s"]][0])}</span></div>'
                    f'{kick(it, l)}<h3>{e(it[l]["t"])}</h3></a></article>')
        VBT = LX({'bg': 'Видео на деня', 'de': 'Videos des Tages', 'en': 'Videos of the day'})
        vband = (f'<section class="vband gp gp-home"><div class="gp-head"><h2 class="gp-title">▶ {e(VBT[l])}</h2>{gp_slogan(l)}</div>'
                 f'<div class="gp-panel vb-panel"><div class="gs-grid">{"".join(vtile(it) for it in vsel)}</div></div></section>') if len(vsel) >= 3 else ''
        cur = [it for it in today if it.get('live')]
        if any(x.get('pos') for x in cur): cur = sorted(cur, key=lambda x: x.get('pos', 99))  # feste Reihenfolge der Breaking-Plätze (seit 04.10.2026)
        elif l == 'bg': cur = sorted(cur, key=lambda x: x['s'] != 'bulgarien')
        if cur and len(cur) < 8:  # Eilmeldung zwischen den Slots (Nedy 24.10.2026): Block mit den Meldungen des vorigen Updates auffüllen
            _ids = {x['id'] for x in cur}
            _prev = sorted([it for it in today if it.get('brk') and not it.get('live') and it['id'] not in _ids],
                           key=lambda x: (x['time'], -x.get('pos', 99)), reverse=True)
            for _t in sorted({x['time'] for x in _prev}, reverse=True):
                cur += sorted([x for x in _prev if x['time'] == _t], key=lambda x: x.get('pos', 99))[:8 - len(cur)]
                if len(cur) >= 8: break
        cur = cur[:8]
        bkh = ''
        if cur:
            last = cur[0]['time']
            bkh = bk_block(cur, l, last)
        _exl = sorted([it for it in items_l if it.get('ex') and not it.get('nohome') and it['date'] >= (datetime.date.fromisoformat(latest['date']) - datetime.timedelta(days=7)).isoformat()], key=lambda x: (x['date'], x['time']), reverse=True)
        exh = ex_block(_exl[0], l) if _exl else ''
        # „Im Fokus“ (Nedy 21.12.2026): Beitrag mit "feat": {"until": "JJJJ-MM-TT"} steht bis dahin als großer Kasten unter Exklusiv
        _ft = sorted([it for it in items_l if (it.get('feat') or {}).get('until', '') >= latest['date'] >= it['date']], key=lambda x: (x['date'], x['time']), reverse=True)
        if _ft: exh += ex_block(_ft[0], l, LX({'bg': 'На фокус', 'de': 'Im Fokus', 'en': 'In focus', 'es': 'En el foco', 'tr': 'Odakta'})[l])
        popular = ''.join(f'<div class="rank"><span class="n">{i + 1}</span>{rthumb(it)}<a href="{art_url(it, l)}">{kick(it, l)}<h3>{e(it[l]["t"])}</h3></a></div>' for i, it in enumerate(most_read(items_l, l, latest['date'])))
        # Reihenfolge (Nedy 23.12.2026): Breaking News → Wetter/Kurse → TWN entdecken → Exklusiv/Im Fokus
        # FilmPartner24-Shorts wieder entfernt (Nedy 23.12.2026: TWN bleibt seriös und neutral, keine Vermischung mit FilmPartner24)
        body = bkh + svc_strip(l) + disc_strip(l) + exh + home_widgets(l) + (f'<section class="lead"><div class="lead-main"><a href="{art_url(lead, l)}">{plate(lead, l, eager=True)}</a>{kick(lead, l, e(u["lead"]) + " · ")}'
                f'<a href="{art_url(lead, l)}"><h1>{e(lead[l]["t"])}</h1></a><p class="dek">{e(lead[l]["d"])}</p><span class="src">{u["src"]}: {e(SNAMES(lead["src"]))}</span></div>'
                + (f'<div class="ranked rk-tabs"><input type="radio" name="rk" id="rk1" checked><input type="radio" name="rk" id="rk2"><h2 class="rh rk-h"><label for="rk1">{e(u["most"])}</label><label for="rk2">{e(MRU[l])}</label></h2><div class="rk-p rk-p1">{ranked}</div><div class="rk-p rk-p2">{popular}</div></div>' if popular else f'<div class="ranked"><h2 class="rh">{e(u["most"])}</h2>{ranked}</div>') + f'</section>{vband}{rails}')
        alts = {x: home(x) for x in act}
        ld = {"@context": "https://schema.org", "@graph": [ORG, {"@type": "WebSite", "@id": SITE + "/#website", "url": SITE + "/", "name": "TERRA WORLD NEWS", "alternateName": ["Terra World News", "TWN", "TWN World News"], "publisher": {"@id": SITE + "/#org"}, "inLanguage": act},
              {"@type": "ItemList", "itemListElement": [{"@type": "ListItem", "position": i + 1, "url": SITE + art_url(it, l)} for i, it in enumerate([lead] + rest)]}, site_nav(l)]}
        write(home(l), page(l, act, u['title_home'], u['desc_home'], home(l), body, alts, ld, issue=latest.get('issue', 1), date=latest['date'], ticker=ticker))
        urls.append((home(l), alts, latest['date']))
        # ---- sections (Ressortseite: Aufmacher + Top-Teaser, Tagesblöcke der letzten 7 Tage, Seitenleiste, Archivseiten)
        SX = LX({'bg': dict(latest='Последни новини', other='Други рубрики', older='По-стари новини', page='Страница', prev='← По-нови', next='По-стари →', arch='Архив'),
              'de': dict(latest='Alle Meldungen', other='Aus anderen Ressorts', older='Ältere Meldungen', page='Seite', prev='← Neuere', next='Ältere →', arch='Archiv'),
              'en': dict(latest='All stories', other='From other sections', older='Older stories', page='Page', prev='← Newer', next='Older →', arch='Archive')})[l]
        def row(it):
            T = it[l]
            return (f'<article class="row"><a class="row-img" href="{art_url(it, l)}" tabindex="-1">{plate(it, l)}</a>'
                    f'<div class="row-txt">{kick(it, l)}<a href="{art_url(it, l)}"><h3>{e(T["t"])}</h3></a><p>{e(T["d"])}</p>'
                    f'<span class="src">{u["src"]}: {e(SNAMES(it["src"]))}</span></div></article>')
        def daylist(lst):
            out, cur = '', None
            for it in lst:
                if it['date'] != cur:
                    if cur is not None: out += '</div>'
                    cur = it['date']
                    out += f'<h3 class="day-h">{e(nice_date(cur, l))}</h3><div class="rows">'
                out += row(it)
            return out + ('</div>' if cur else '')
        def mini(it):
            im = it.get('img')
            th = f'<img src="{im["f"]}" width="{im["w"]}" height="{im["h"]}" alt="" loading="lazy" decoding="async">' if im else ''
            return f'<li><a href="{art_url(it, l)}"><span class="mi">{th}</span><span>{e(it[l]["t"])}</span></a></li>'
        PER = 60
        for s in SECTIONS:
            its = sorted([it for it in items_l if it['s'] == s or s in also_secs(it)], key=lambda x: (x['date'], x['time']), reverse=True)   # Doppel-Rubrik (z. B. Deutschland–Bulgarien auch unter Bulgarien), Startseite zeigt nur die Hauptrubrik
            if s == 'musik':  # TWN MUSIC: Genre-Seiten zeigen die letzten 30 Ausgabetage (Zähler, Tour-Radar, Genre-Listen)
                _kd = sorted({it['date'] for it in its}, reverse=True)[:SUB_KEEP]
                MUSIK['all'] = [it for it in its if it['date'] in _kd]
                MUSIK['hist'] = list(its)   # Genre-Seiten: komplette Sammlung, nichts fällt heraus (Nedy 26.10.2026)
            if s == 'games': GAMES['hist'] = list(its)
            if s == 'film': FILM['hist'] = list(its)   # TWN FILM: Kategorie-Zähler und -Seiten aus der kompletten Sammlung (Nedy 28.10.2026)   # TWN GAMES: Kategorie-Zähler und -Seiten aus der kompletten Sammlung (Nedy 28.10.2026)
            its_all = list(its)   # komplette Sammlung (Seitenzahlen, Nedy 27.10.2026)
            _main_rest = []
            if s in KEEP_DAYS:  # z. B. Games: nur die letzten 5 Ausgabetage auf der Rubrikseite (Artikel bleiben über Suche/Archiv erreichbar)
                _keep = sorted({it['date'] for it in its}, reverse=True)[:KEEP_DAYS[s]]
                its = [it for it in its if it['date'] in _keep]
            salts = {x: sec_url(s, x) for x in act}
            def _others(s):
                o = ''
                for s2 in SECTIONS:
                    if s2 == s: continue
                    ox = sorted([it for it in items_l if it['s'] == s2], key=lambda x: (x['date'], x['time']), reverse=True)[:3]
                    if ox: o += f'<div class="side-sec" style="--c:{SEC_COLOR[s2]}"><h3><a href="{sec_home(s2, l)}">{e(SEC[l][s2][0])}</a></h3><ul>{"".join(mini(it) for it in ox)}</ul></div>'
                return o
            if not its and s in MEDIA:
                body = games_page(l, [], latest['date'], _others(s), SX, s)
            elif not its and s == 'business' and BIZ:   # ES/TR (Nedy 31.10.2026): Business-Hub auch ohne übersetzte Detailberichte
                _d0 = max(BIZ)
                _pool = [x for x in items_l if x['s'] in ('business', 'wirtschaft', 'ki', 'ai', 'energie') and x['date'] >= (__import__('datetime').date.fromisoformat(_d0) - __import__('datetime').timedelta(days=30)).isoformat()]
                _na = LX({'bg': BZ['bg']['noadv'], 'de': BZ['de']['noadv'], 'en': BZ['en']['noadv'], 'es': 'Información solo con fines informativos; no es asesoramiento de inversión. Precios de cierre, no en tiempo real.', 'tr': 'Bilgiler yalnızca bilgilendirme amaçlıdır, yatırım tavsiyesi değildir. Kapanış fiyatları, gerçek zamanlı değildir.'})[l]
                # Detailberichte + Business-News gibt es nur auf BG/DE/EN – auf ES/TR die englische Fassung mit Hinweis (Nedy 31.10.2026)
                _bd = BIZ[_d0]; _ens = {x['id']: x for x in allitems if x['s'] == 'business' and x['date'] == _d0 and 'en' in x}
                _bl = ''
                for b in [b for b in _bd.get('blocks', []) if 'en' in b]:
                    _bit = _ens.get(b['id'])
                    _bl += biz_block(b, 'en', art_url(_bit, 'en') if _bit else '#', (f'<a href="{art_url(_bit, "en")}" class="biz-fig">' + plate(_bit, 'en') + '</a>') if _bit and _bit.get('img') else '')
                _ennews = sorted([x for x in allitems if x['s'] == 'business' and 'en' in x and not x.get('biz')], key=lambda x: (x['date'], x['time']), reverse=True)[:12]
                _nl = ''.join(f'<li><a href="{art_url(x, "en")}" hreflang="en" lang="en">{e(x["en"]["t"])}</a> <span class="meta">{e(nice_date(x["date"], l))}</span></li>' for x in _ennews)
                _note = LX({'es': ('Informes detallados del día (en inglés)', 'Los informes detallados con tablas y gráficos se elaboran a diario en búlgaro, alemán e inglés. Aquí se muestra la versión en inglés con los mismos datos; los enlaces llevan a los artículos completos en inglés.', 'Últimas noticias de negocios (en inglés)'),
                            'tr': ('Günün ayrıntılı raporları (İngilizce)', 'Tablo ve grafikli ayrıntılı raporlar her gün Bulgarca, Almanca ve İngilizce hazırlanıyor. Burada aynı verilerle İngilizce sürüm gösteriliyor; bağlantılar İngilizce tam makalelere gider.', 'Son iş dünyası haberleri (İngilizce)')}).get(l)
                _det = (f'<section class="bz-en" lang="en"><div class="bz-en-h" lang="{l}"><h2>{e(_note[0])}</h2><p>{e(_note[1])}</p></div><div class="biz-blocks">{_bl}</div>'
                        + (f'<div class="bz-en-news"><h2 lang="{l}">{e(_note[2])}</h2><ul>{_nl}</ul></div>' if _nl else '') + '</section>') if _note and _bl else ''
                body = f'<div class="sec-page" style="--c:{SEC_COLOR[s]}"><h1 class="sr-only">{e(SEC[l][s][0])}</h1>' + business_hub(l, [], _bd, _pool, full=bool(_det)).replace('href="#biz-all"', 'href="#bz-en"') + _det.replace('<section class="bz-en"', '<section class="bz-en" id="bz-en"', 1) + f'<p class="noadv">{e(_na)}</p></div>'
            elif not its:
                body = f'<section class="rail" style="--c:{SEC_COLOR[s]}"><div class="rail-h"><h1 class="sec-title">{e(SEC[l][s][0])}</h1></div>' + (f'<p class="sec-desc">{e(SEC_DESC[s][l])}</p>' if s in SEC_DESC else '') + f'<p class="note">{e(u["empty"])}</p></section>'
            else:
                day0 = its[0]['date']
                today_s = [it for it in its if it['date'] == day0]
                if s == 'leben': today_s = [it for it in today_s if not it.get('nat')] or [it for it in its if not it.get('nat')][:5] or today_s  # Natur: Aufmacher = Klima-Thema, Naturvideos im eigenen Block
                top0 = next((it for it in today_s if it.get('live')), None) or next((it for it in today_s if it.get('lead')), None) or next((it for it in today_s if it.get('img')), today_s[0])
                tops = [top0] + [it for it in today_s if it is not top0 and it.get('img')][:4]
                tops += [it for it in today_s if it not in tops][:5 - len(tops)]
                T0 = top0[l]
                side4 = ''.join(f'<article class="st"><a href="{art_url(it, l)}">{plate(it, l)}{kick(it, l)}<h3>{e(it[l]["t"])}</h3></a></article>' for it in tops[1:5])
                head = (f'<div class="rail-h sec-head"><h1 class="sec-title">{e(SEC[l][s][0])}</h1><span class="meta">{len(its)} {u["items"]}</span></div>'
                        + (f'<p class="sec-desc">{e(SEC_DESC[s][l])}</p>' if s in SEC_DESC else '') +
                        f'<section class="sec-top"><div class="sec-lead"><a href="{art_url(top0, l)}">{plate(top0, l, eager=True)}</a>{kick(top0, l)}'
                        f'<a href="{art_url(top0, l)}"><h2>{e(T0["t"])}</h2></a><p class="dek">{e(T0["d"])}</p><span class="src">{u["src"]}: {e(SNAMES(top0["src"]))}</span></div>'
                        f'<div class="sec-four">{side4}</div></section>')
                extra = ''
                if s == 'business':
                    bd = BIZ.get(day0) or {}
                    blocks = [b for b in bd.get('blocks', []) if l in b]
                    kp = ''.join(f'<li><a href="#{e(b["id"])}">{e(b[l]["t"])}</a></li>' for b in blocks)
                    bl = ''
                    for b in blocks:
                        bit = next((x for x in its if x['id'] == b['id'] and x['date'] == day0), None)
                        bl += biz_block(b, l, art_url(bit, l) if bit else '#', (f'<a href="{art_url(bit, l)}" class="biz-fig">' + plate(bit, l) + '</a>') if bit and bit.get('img') else '')
                    if blocks:
                        def _tile(b):
                            k = (b.get('kpi') or [None])[0]
                            kv = (f'<span class="bt-l">{e(L(k["l"], l))}</span><b class="bt-v">{fnum(k["v"], k.get("dec", 2), l)} <small>{e(LU(k.get("u", ""), l))}</small></b>'
                                  + (fchg(k["chg"], 2, l) if k.get("chg") is not None else '')) if k else ''
                            return f'<a class="bz-tile" href="#{e(b["id"])}">{kv}<span class="bt-t">{e(b[l]["t"])}</span></a>'
                        _pool = [x for x in items_l if x['s'] in ('business', 'wirtschaft', 'ki', 'ai', 'energie') and x['date'] >= (__import__('datetime').date.fromisoformat(day0) - __import__('datetime').timedelta(days=30)).isoformat()]
                        head = (f'<h1 class="sr-only">{e(SEC[l][s][0])}</h1>' + business_hub(l, its, bd, _pool) + f'<div class="gp gp-business bz-top" id="biz-all">'
                                f'<div class="gp-panel bz-panel"><p class="bz-desc">{e(BZ[l]["desc"])} <span class="bz-date">{e(BZ[l]["asof"])}: {e(nice_date(day0, l))}</span></p>'
                                f'<h2 class="gp-h">{e(BZ[l]["overview"])}</h2><nav class="bz-tiles" aria-label="{e(BZ[l]["jump"])}">{"".join(_tile(b) for b in blocks)}</nav></div></div>'
                                f'<div class="biz-blocks">{bl}</div><p class="noadv">{e(BZ[l]["noadv"])}</p>')
                        tops = [x for x in its if x['date'] == day0]
                    elif bd:   # ES/TR (Nedy 31.10.2026): Hub, Märkte, IPO-Kalender und Radar auch ohne übersetzte Detailberichte
                        _pool = [x for x in items_l if x['s'] in ('business', 'wirtschaft', 'ki', 'ai', 'energie') and x['date'] >= (__import__('datetime').date.fromisoformat(day0) - __import__('datetime').timedelta(days=30)).isoformat()]
                        _na = LX({'bg': BZ['bg']['noadv'], 'de': BZ['de']['noadv'], 'en': BZ['en']['noadv'], 'es': 'Información solo con fines informativos; no es asesoramiento de inversión. Precios de cierre, no en tiempo real.', 'tr': 'Bilgiler yalnızca bilgilendirme amaçlıdır, yatırım tavsiyesi değildir. Kapanış fiyatları, gerçek zamanlı değildir.'})[l]
                        head = f'<h1 class="sr-only">{e(SEC[l][s][0])}</h1>' + business_hub(l, its, bd, _pool) + f'<p class="noadv">{e(_na)}</p>' + head.replace('<h1 class="sec-title">', '<h2 class="sec-title">', 1).replace('</h1><span class="meta">', '</h2><span class="meta">', 1)
                if s == 'leben':  # Natur: oben "Die schönste Natur der Welt" (mit Video), darunter Klima-Themen
                    nat = sorted([it for it in its if it.get('nat')], key=lambda x: (x['date'], x['time']), reverse=True)[:6]
                    if nat: head = head.replace('<section class="sec-top">', f'<section class="trl-day nat-day"><h2 class="trl-h">▶ {e(u["nat"])}</h2><div class="cards">{"".join(card(it, l) for it in nat)}</div></section><section class="sec-top">', 1)
                if s == 'kultur':
                    trl = [it for it in its if it['date'] == latest['date'] and it.get('yt') and it.get('trl')][:3] or [it for it in its if it['date'] == latest['date'] and it.get('yt') and not it.get('mv')][:3]
                    mvs = [it for it in its if it['date'] == latest['date'] and it.get('yt') and it.get('mv')][:3]
                    if trl: extra += f'<section class="trl-day"><h2 class="trl-h">▶ {e(u["trl"])}</h2><div class="cards">{"".join(card(it, l) for it in trl)}</div></section>'
                    if mvs: extra += f'<section class="trl-day"><h2 class="trl-h">▶ {e(u["mvd"])}</h2><div class="cards">{"".join(card(it, l) for it in mvs)}</div></section>'
                    tours = [it for it in its if it['date'] == latest['date'] and it.get('tour')][:4]
                    if tours: extra += f'<section class="trl-day"><h2 class="trl-h">♫ {e(u["tours"])}</h2><div class="cards">{"".join(card(it, l) for it in tours)}</div></section>'
                import datetime as _d7
                cut = (_d7.date.fromisoformat(day0) - _d7.timedelta(days=6)).isoformat()
                rest = [it for it in its if it not in tops]
                front = [it for it in rest if it['date'] >= cut][:80]
                older = [it for it in rest if it not in front]
                others = ''
                for s2 in SECTIONS:
                    if s2 == s: continue
                    o = sorted([it for it in items_l if it['s'] == s2], key=lambda x: (x['date'], x['time']), reverse=True)[:3]
                    if o: others += f'<div class="side-sec" style="--c:{SEC_COLOR[s2]}"><h3><a href="{sec_home(s2, l)}">{e(SEC[l][s2][0])}</a></h3><ul>{"".join(mini(it) for it in o)}</ul></div>'
                _per = PER
                if s == 'business':   # Business (Nedy 31.10.2026): kurze erste Seite, danach Seitenzahlen statt endlos scrollen
                    front, older, _per = rest[:8], rest[8:], 12
                pages = [older[i:i + _per] for i in range(0, len(older), _per)]
                def purl(n): return sec_url(s, l) + (f'{"stranitsa" if l == "bg" else "seite" if l == "de" else "page"}-{n}/' if n > 1 else '')
                def numpager(cur, tot):
                    if tot < 2: return ''
                    ks = sorted({1, tot, cur - 1, cur, cur + 1, 2, 3} & set(range(1, tot + 1))); h = ''; prev = 0
                    for k in ks:
                        if k - prev > 1: h += '<span class="pg-gap">…</span>'
                        h += f'<span class="pg-cur">{k}</span>' if k == cur else f'<a href="{purl(k)}">{k}</a>'; prev = k
                    return (f'<nav class="pager pager-num">' + (f'<a class="pg-pn" href="{purl(cur - 1)}">← {e(SX["prev"]).strip("←→ ")}</a>' if cur > 1 else '') + h
                            + (f'<a class="pg-pn" href="{purl(cur + 1)}">{e(SX["next"]).strip("←→ ")} →</a>' if cur < tot else '') + '</nav>')
                more = (numpager(1, len(pages) + 1) if s == 'business' else f'<p class="sec-more"><a href="{purl(2)}">{e(SX["older"])} →</a></p>') if pages else ''
                body = (f'<div class="sec-page" style="--c:{SEC_COLOR[s]}">{head}{extra}<div class="sec-main"><div class="sec-list"><h2 class="list-h">{e(SX["latest"])}</h2>{daylist(front)}{more}</div>'
                        f'<aside class="sec-side"><h2 class="list-h">{e(SX["other"])}</h2>{others}</aside></div></div>')
                if s in MEDIA:
                    games_page.rest = []
                    body = games_page(l, [x for x in its_all if not (s in MOVE_SUBS and x.get('sub') in LSUBS.get(s, ())) and not (s == 'musik' and (x.get('pfk') or x.get('gk')))] or its_all, day0, others, SX, s, mpage_url=(lambda n, _s=s: spage_url(_s, None, n, l)))   # Pop-Folk-Meldungen (eigene Aufgabe) nur als Block auf der Musik-Seite
                    _main_rest = list(getattr(games_page, 'rest', []) or [])   # vor den Unterseiten sichern
                    if s == 'mode': body = body.replace('<div class="gp-panel">', '<div class="gp-panel">' + trend_block(l), 1)   # „Im Trend“ oben auf der Mode-Seite
                    pages = []
                for n, pit in enumerate(pages, start=2):
                    nav = numpager(n, len(pages) + 1) if s == 'business' else f'<nav class="pager"><a href="{purl(n - 1)}">{e(SX["prev"])}</a><span>{e(SX["page"])} {n} / {len(pages) + 1}</span>' + (f'<a href="{purl(n + 1)}">{e(SX["next"])}</a>' if n <= len(pages) else '<span></span>') + '</nav>'
                    pb = (f'<div class="sec-page" style="--c:{SEC_COLOR[s]}"><div class="rail-h sec-head"><h1 class="sec-title">{e(SEC[l][s][0])} · {e(SX["arch"])}</h1><span class="meta">{e(SX["page"])} {n}</span></div>'
                          f'<div class="sec-list wide">{daylist(pit)}</div>{nav}</div>')
                    write(purl(n), page(l, act, f'{SEC[l][s][0]} – {SX["page"]} {n} | TWN – World News', f'{SEC[l][s][0]}: {u["desc_home"]}', purl(n), pb, None, {"@context": "https://schema.org", "@graph": [ORG, {"@type": "CollectionPage", "name": f'{SEC[l][s][0]} {n}', "url": SITE + purl(n), "inLanguage": l}]}, issue=latest.get('issue', 1), date=latest['date']))
            if s == 'wow': body = wow_page(l, its, _others(s))   # WOW: reine Video-Wand
            if s in SUBS:
                tabs = lambda cur: (f'<nav class="subnav" aria-label="{e(SEC[l][s][0])}"><a href="{sec_url(s, l)}"{CUR_P if cur is None else ""}>{e(SP_ALL[l])}</a>'
                                    + ''.join(f'<a href="{sub_url(s, k, l)}"{CUR_P if cur == k else ""}>{e(SUB[l][k][0])}</a>' for k in SUBS[s]) + '</nav>')
                for k in SUBS[s]:
                    sits = [it for it in its if it.get('sub') == k]
                    su = sub_url(s, k, l); title = f'{SEC[l][s][0]} · {SUB[l][k][0]}'
                    if s == 'sport' and k == 'fussball' and FB:
                        nh = games_page(l, sits, sits[0]['date'], '', SX, s) if sits else ''
                        nh = nh.split('<div class="gp-panel">', 1)[1].split('</div><aside', 1)[0] if nh else ''
                        for _o, _n in (('Предишни', 'Футболни новини'), ('Frühere Beiträge', 'Fußball-News'), ('Earlier stories', 'Football news')): nh = nh.replace(f'>{_o}<', f'>{_n}<')
                        sb = tabs(k) + fb_overview(l, latest['date'], nh, _others(s))
                        for fk in FB_ORDER:
                            if fk not in FB: continue
                            fu = fb_url(fk, l); ft = f'{FB[fk]["name"][l]} {FB[fk]["season"]} | TWN – World News'
                            falts = {x: fb_url(fk, x) for x in act}
                            write(fu, page(l, act, ft, f'{FB[fk]["name"][l]} {FB[fk]["season"]}: {FBU[l]["table"]}, {FBU[l]["next"]}, {FBU[l]["done"]}', fu, tabs(k) + fb_league_page(fk, l, latest['date'], _others(s)), falts,
                                           {"@context": "https://schema.org", "@graph": [ORG, {"@type": "CollectionPage", "name": FB[fk]["name"][l], "url": SITE + fu, "inLanguage": l}]}, issue=latest.get('issue', 1), date=latest['date']))
                            urls.append((fu, falts, latest['date']))
                    elif s == 'sport' and k == 'laenderspiele' and NL:
                        _ln = sorted(sits, key=lambda x: (x['date'], x['time']), reverse=True)
                        _hl = [x for x in _ln if x.get('hl')]
                        _nw = [x for x in _ln if not x.get('hl')][:6]
                        sb = tabs(k) + nl_overview(l, latest['date'], _nw, _hl, _others(s))
                        for g in NL.get('groups', []):
                            gu = nl_url(g, l); gt = f'{NLU[l]["name"]} {NL.get("season", "")} · {nl_gname(g, l)} | TWN – World News'
                            galts = {x: nl_url(g, x) for x in act}
                            write(gu, page(l, act, gt, f'{NLU[l]["name"]} {nl_gname(g, l)}: {FBU[l]["table"]}, {FBU[l]["next"]}', gu, tabs(k) + nl_group_page(g, l, latest['date'], _others(s)), galts,
                                           {"@context": "https://schema.org", "@graph": [ORG, {"@type": "CollectionPage", "name": f'{NLU[l]["name"]} {nl_gname(g, l)}', "url": SITE + gu, "inLanguage": l}]}, issue=latest.get('issue', 1), date=latest['date']))
                            urls.append((gu, galts, latest['date']))
                    elif s == 'sport' and k in BX_SPORT and any(x in BX for x in BX_SPORT[k]):
                        bn = sorted(sits, key=lambda x: (x['date'], x['time']), reverse=True)
                        sb = tabs(k) + bx_overview(l, latest['date'], bn, _others(s), k)
                        for bk in BX_SPORT[k]:
                            if bk not in BX: continue
                            bu = bx_url(bk, l); bt = f'{bx_t(BX[bk]["name"], l)} – {bx_t(BX[bk]["full"], l)} | TWN – World News'
                            balts = {x: bx_url(bk, x) for x in act}
                            bnews = [x for x in bn if bk in (x.get('org') or [])][:6]
                            write(bu, page(l, act, bt, f'{bx_t(BX[bk]["full"], l)}: {bxu(l, k)["champs"]}, {bxu(l, k)["up"]}, {bxu(l, k)["res"]}', bu, tabs(k) + bx_org_page(bk, l, latest['date'], bnews, _others(s)), balts,
                                           {"@context": "https://schema.org", "@graph": [ORG, {"@type": "CollectionPage", "name": bx_t(BX[bk]["full"], l), "url": SITE + bu, "inLanguage": l}]}, issue=latest.get('issue', 1), date=latest['date']))
                            urls.append((bu, balts, latest['date']))
                    elif s == 'sport' and k in ('formel1', 'tennis'):   # Formel 1 / Tennis: Tabellen + News/Videos (Aufbau wie Fußball)
                        nh = games_page(l, sits, sits[0]['date'], '', SX, s, title=SUB[l][k][0]) if sits else ''
                        nh = nh.split('<div class="gp-panel">', 1)[1].split('</div><aside', 1)[0] if nh else ''
                        sb = tabs(k) + (f1_page if k == 'formel1' else tennis_page)(l, latest['date'], nh, _others(s))
                    elif s == 'sport' and k == 'extremsport':   # Extremsport: Video-Wand wie WOW
                        sb = tabs(k) + wow_page(l, sits, _others(s), title=SUB[l][k][0], desc=SUB_DESC[k][l], kind='sport')
                    elif s == 'sport' and k in UEFA_SUB.values() and any(UEFA_SUB.get(x) == k for x in FB):   # Champions League / Europa League (seit 15.10.2026)
                        uk = next(x for x in FB if UEFA_SUB.get(x) == k)
                        sb = tabs(k) + fb_league_page(uk, l, latest['date'], _others(s))
                        un = sorted([x for x in its if x.get('sub') == k or x.get('uc') == k], key=lambda x: (x['date'], x['time']), reverse=True)
                        if un: sb += games_page(l, un, un[0]['date'], '', SX, s, title=LX({'bg': 'Новини', 'de': 'News', 'en': 'News'})[l] + ' · ' + SUB[l][k][0])
                    elif s == 'sport' and k == 'basketball':   # Basketball (Nedy 31.10.2026): Ligen mit Tabellen/Spielen + News
                        sb = tabs(k) + games_page(l, sits, sits[0]['date'] if sits else latest['date'], _others(s), SX, s, title=title)
                        _bbs = bb_cards(l, latest['date'])   # Ligen als Karten ganz oben, eigene Ligaseiten (Nedy 31.10.2026)
                        if _bbs: sb = sb.replace('<div class="gp-panel">', '<div class="gp-panel">' + _bbs, 1)
                        for bk in [x for x in BB_ORDER if x in BB]:
                            bu = bb_url(bk, l); bn = BB[bk]['name'].get(l) or BB[bk]['name']['en']
                            balts = {x: bb_url(bk, x) for x in act}
                            write(bu, page(l, act, f'{bn} {BB[bk].get("season", "")} | TWN – World News', f'{bn}: {BBU.get(l, BBU["en"])["table"]}, {BBU.get(l, BBU["en"])["next"]}, {BBU.get(l, BBU["en"])["res"]}', bu, tabs(k) + bb_league_page(bk, l, latest['date'], _others(s)), balts,
                                           {"@context": "https://schema.org", "@graph": [ORG, {"@type": "CollectionPage", "name": bn, "url": SITE + bu, "inLanguage": l}]}, issue=latest.get('issue', 1), date=latest['date']))
                            urls.append((bu, balts, latest['date']))
                    elif s == 'sport' and k == 'handball' and 'handball-bundesliga' in FB:   # Handball-Bundesliga: Tabelle/Spieltage wie Fußball
                        HBK = LX({'bg': 'Начален час: българско време', 'de': 'Anwurfzeiten: deutsche Zeit', 'en': 'Throw-off times: German time'})
                        sb = tabs(k) + fb_league_page('handball-bundesliga', l, latest['date'], _others(s)).replace(e(FBU[l]['ko']), e(HBK[l]))
                        sb = sb.replace('<div class="gp-panel">', '<div class="gp-panel">' + live_box(l, 'hb'), 1)
                        if sits: sb += games_page(l, sits, sits[0]['date'], '', SX, s, title=SUB[l][k][0])
                    elif s in MEDIA:
                        sb = tabs(k) + games_page(l, sits, sits[0]['date'] if sits else latest['date'], _others(s), SX, s, title=title)
                    else:
                        sb = (f'{tabs(k)}<div class="sec-page" style="--c:{SEC_COLOR[s]}"><div class="rail-h sec-head"><h1 class="sec-title">{e(title)}</h1><span class="meta">{len(sits)} {u["items"]}</span></div>'
                              + (f'<div class="sec-list wide">{daylist(sits[:120])}</div>' if sits else f'<p class="note">{e(u["empty"])}</p>') + '</div>')
                    _shown = {x['id'] for x in sits}   # Sport-Unterseiten: ältere Beiträge (nicht mehr auf der Seite) im Archiv mit Seitenzahlen (Nedy 27.10.2026)
                    _old = [x for x in sorted([x for x in its_all if x.get('sub') == k or (k in UEFA_SUB.values() and x.get('uc') == k)], key=lambda x: (x['date'], x['time']), reverse=True) if x['id'] not in _shown]
                    _sch = [_old[i:i + MPER] for i in range(0, len(_old), MPER)]
                    if _sch:
                        _tot = len(_sch) + 1; _pl = LX({'bg': 'Страница', 'de': 'Seite', 'en': 'Page'})[l]
                        _nav1 = mpager(l, 1, _tot, lambda m, _k=k: spage_url(s, _k, m, l))
                        _anc = next((x for x in ('</div><aside class="sec-side">', '</div>\n<aside class="sec-side">') if x in sb), None)
                        sb = sb.replace(_anc, _nav1 + _anc, 1) if _anc else sb + _nav1
                        for _n, _chunk in enumerate(_sch, start=2):
                            _pu = spage_url(s, k, _n, l)
                            _cards = ''.join(f'<article class="gs"><a href="{art_url(x, l)}"><div class="gs-img"' + (f' style="background-image:url({x["img"]["f"]})"' if x.get('img') else '') + '>' + ('<span class="rt-play" aria-hidden="true">▶</span>' if x.get('yt') else '') + f'</div>{kick(x, l)}<h3>{e(x[l]["t"])}</h3></a></article>' for x in _chunk)
                            _pb = (tabs(k) + f'<div class="gp gp-{s}"><div class="gp-head"><h1 class="gp-title">{e(SUB[l][k][0])} – {_pl} {_n}</h1>{gp_slogan(l)}</div><div class="gp-main"><div class="gp-panel">'
                                   + mpager(l, _n, _tot, lambda m, _k=k: spage_url(s, _k, m, l), top=True) + f'<div class="gs-grid">{_cards}</div>' + mpager(l, _n, _tot, lambda m, _k=k: spage_url(s, _k, m, l))
                                   + f'</div><aside class="sec-side"><h2 class="list-h">{e(SX["other"])}</h2>{_others(s)}</aside></div></div>')
                            _pal = {x: spage_url(s, k, _n, x) for x in act}
                            write(_pu, page(l, act, f'{title} – {_pl} {_n} | TWN – World News', (SUB_DESC[k][l] if k in SUB_DESC else title), _pu, _pb, _pal, {"@context": "https://schema.org", "@graph": [ORG, {"@type": "CollectionPage", "name": f'{title} – {_pl} {_n}', "url": SITE + _pu, "inLanguage": l}]}, issue=latest.get('issue', 1), date=latest['date']))
                            urls.append((_pu, _pal, latest['date']))
                    subalts = {x: sub_url(s, k, x) for x in act}
                    write(su, page(l, act, f'{title} | TWN – World News', (SUB_DESC[k][l] if k in SUB_DESC else f'{title}: {u["desc_home"]}'), su, sb, subalts, {"@context": "https://schema.org", "@graph": [ORG, {"@type": "CollectionPage", "name": title, "url": SITE + su, "inLanguage": l}, crumbs(l, [(SEC[l][s][0], sec_home(s, l)), (SUB[l][k][0], su)] if su != sec_home(s, l) else [(SEC[l][s][0], su)])]}, issue=latest.get('issue', 1), date=latest['date']))
                    urls.append((su, subalts, latest['date']))
            if s in SUBS:  # Übersichtsseite: Karten zu den Unterrubriken + die Tages-News aller Unterrubriken
                _su = sec_url(s, l)
                write(_su, page(l, act, f'{SEC[l][s][0]} · {" · ".join(SUB[l][k][0] for k in SUBS[s])} | TWN – World News', sec_desc(s, l, f'{SEC[l][s][0]}: {u["desc_home"]}'), _su,
                                tabs(None) + sport_overview(l, its, s, _others(s)), salts,
                                {"@context": "https://schema.org", "@graph": [ORG, {"@type": "CollectionPage", "name": SEC[l][s][0], "url": SITE + _su, "inLanguage": l}, crumbs(l, [(SEC[l][s][0], _su)])]}, issue=latest.get('issue', 1), date=latest['date']))
                urls.append((_su, salts, latest['date']))
                continue
            if s in KWHUB and '<div class="gp-panel">' in body:   # Wirtschaft/Energie/Auto/Klima im Hub-Design (Nedy 31.10.2026)
                body = body.replace('<div class="gp-panel">', '<div class="gp-panel">' + kw_block(l, s, [it for it in items_l if it['s'] == s or (s == 'history' and s in also_secs(it))]), 1)
            if s in LSUBS:  # leichte Unterrubriken: Reiter über der Rubrikseite + eigene Unterseite
                ltabs = lambda cur: (f'<nav class="subnav" aria-label="{e(SEC[l][s][0])}"><a href="{sec_url(s, l)}"{CUR_P if cur is None else ""}>{e(SP_ALL[l])}</a>'
                                     + ''.join(f'<a href="{sec_url(x, l)}">{e(SEC[l][x][0])}</a>' for x in NAV_DD_EXTRA.get(s, []))
                                     + ''.join(f'<a href="{sub_url(s, k, l)}"{CUR_P if cur == k else ""}>{e(SUB[l][k][0])}</a>' for k in LSUBS[s]) + '</nav>')
                if s not in ('musik', 'games', 'film'): body = ltabs(None) + body   # Musik/Games: Kategorie-Raster statt Reiter (seit 26.10.2026)
                if s in ('leben', 'mode', 'ki') and '<div class="gp-panel">' in body:   # Leben & Alltag / Mode / Technologie im Fitness-Design (Nedy 31.10.2026)
                    _si = [it for it in items_l if it['s'] == s]
                    _hb = leben_block(l, _si) if s == 'leben' else mode_block(l, _si) if s == 'mode' else ki_block(l, _si, [it for it in items_l if it['s'] == 'ai'])
                    body = body.replace('<div class="gp-panel">', '<div class="gp-panel">' + _hb, 1)
                for k in LSUBS[s]:
                    _pool = [it for it in items_l if (it['s'] == s or s in also_secs(it)) and it.get('sub') == k]   # komplette Sammlung, Seitenzahlen unten (Nedy 27.10.2026)
                    if s == 'musik': _pool = MUSIK.get('hist') or its
                    if s == 'games': _pool = GAMES.get('hist') or its
                    if s == 'film': _pool = FILM.get('hist') or its
                    if k in DEVIRT: _pool = [it for it in items_l if devirt(it, k)]
                    sits = sorted([it for it in _pool if (k in m_genres(it) if s == 'musik' else k in g_genres(it) if s == 'games' else k in f_genres(it) if s == 'film' else (devirt(it, k) if k in DEVIRT else it.get('sub') == k))], key=lambda x: (x['date'], x['time']), reverse=True)
                    su = sub_url(s, k, l); title = f'{SEC[l][s][0]} · {SUB[l][k][0]}'
                    games_page.rest = []; popfolk_page.rest = []
                    if s in ('games', 'film'): sb = games_page(l, sits, day0, _others(s), SX, s, title=SUB[l][k][0], mgenre=k, mpage_url=(lambda n, _k=k, _s=s: spage_url(_s, _k, n, l)))   # TWN GAMES-Kategorie (Nedy 28.10.2026)
                    else: sb = (popfolk_page(l, sits, day0, _others(s), SX) if k == 'popfolk' else games_page(l, sits, sits[0]['date'] if sits else day0, _others(s), SX, s, title=SUB[l][k][0], mgenre=k, mpage_url=(lambda n, _k=k: mpage_url(_k, n, l)))) if s == 'musik' else ltabs(k) + (wow_page(l, sits, _others(s), title=SUB[l][k][0], desc=SUB_DESC[k][l], kind='guinness') if k == 'guinness' else games_page(l, sits, sits[0]['date'], _others(s), SX, s, title=SUB[l][k][0], mpage_url=(lambda n, _k=k: spage_url(s, _k, n, l))) if sits else
                                     f'<div class="sec-page" style="--c:{SEC_COLOR[s]}"><div class="rail-h sec-head"><h1 class="sec-title">{e(title)}</h1></div><p class="note">{e(u["empty"])}</p></div>')
                    if k in ('fitness', 'gesundheit'):   # Fitness & Bewegung / Gesundheit (Nedy 31.10.2026): Eye-Catcher + Themenkacheln oben
                        _hb = fitness_block(l, sits) if k == 'fitness' else gesundheit_block(l, sits)
                        sb = sb.replace('<div class="gp-panel">', '<div class="gp-panel">' + _hb, 1) if '<div class="gp-panel">' in sb else sb.replace('<p class="note">', _hb + '<p class="note">', 1)
                    if k == 'liebe' and '<div class="gp-panel">' in sb:  # Kennenlern-Portale oben auf „Liebe & Beziehung“
                        sb = sb.replace('<div class="gp-panel">', '<div class="gp-panel">' + dating_block(l), 1)
                    if s in MOVE_SUBS:  # Überschriften auf der Unterseite: „Berlin im Video“ statt „Deutschland im Video“
                        _sn = SUB[l][k][0]
                        for _o, _n in LX({'bg': (('Германия във видео', f'{_sn} във видео'), ('Новини от Германия', f'Новини от {_sn}')),
                                       'de': (('Deutschland im Video', f'{_sn} im Video'), ('Deutschland-News', f'{_sn}-News')),
                                       'en': (('Germany on video', f'{_sn} on video'), ('Germany news', f'{_sn} news'))})[l]:
                            sb = sb.replace(f'>{_o}<', f'>{_n}<').replace(f'▶ {_o}<', f'▶ {_n}<')
                    subalts = {x: sub_url(s, k, x) for x in act}
                    write(su, page(l, act, f'{title} | TWN – World News', (SUB_DESC[k][l] if k in SUB_DESC else f'{title}: {u["desc_home"]}'), su, sb, subalts, {"@context": "https://schema.org", "@graph": [ORG, {"@type": "CollectionPage", "name": title, "url": SITE + su, "inLanguage": l}, crumbs(l, [(SEC[l][s][0], sec_url(s, l)), (SUB[l][k][0], su)])]}, issue=latest.get('issue', 1), date=latest['date']))
                    urls.append((su, subalts, latest['date']))
                    if k != 'guinness':   # Seite 2, 3 …: ältere Videos und Artikel – die Sammlung wächst, nichts wird gelöscht (Musik 26.10., alle Unterrubriken 27.10.2026)
                        _rest = popfolk_page.rest if k == 'popfolk' else games_page.rest; _tot = len(_rest) + 1
                        for _n, _chunk in enumerate(_rest, start=2):
                            _pu = spage_url(s, k, _n, l); _pl = LX({'bg': 'Страница', 'de': 'Seite', 'en': 'Page'})[l]
                            _cards = ''.join(f'<article class="gs"><a href="{art_url(x, l)}"><div class="gs-img"' + (f' style="background-image:url({x["img"]["f"]})"' if x.get('img') else '') + '>' + ('<span class="rt-play" aria-hidden="true">▶</span>' if x.get('yt') else '') + f'</div>{kick(x, l)}<h3>{e(x[l]["t"])}</h3></a></article>' for x in _chunk)
                            _pb = (('' if s in ('musik', 'games', 'film') else ltabs(k)) + f'<div class="gp gp-{s}"><div class="gp-head"><h1 class="gp-title">{e(SUB[l][k][0])} – {_pl} {_n}</h1>{gp_slogan(l)}</div><div class="gp-main"><div class="gp-panel">'
                                   + (musik_grid(l, k) if s == 'musik' else games_grid(l, k) if s == 'games' else film_grid(l, k) if s == 'film' else '') + mpager(l, _n, _tot, lambda m, _k=k: spage_url(s, _k, m, l), top=True) + f'<h2 class="gp-h">{e(LX({"bg": "Видеа и статии от архива", "de": "Videos und Artikel aus dem Archiv", "en": "Videos and stories from the archive"})[l])} · {_pl} {_n} / {_tot}</h2>'
                                   + f'<div class="gs-grid">{_cards}</div>' + mpager(l, _n, _tot, lambda m, _k=k: spage_url(s, _k, m, l))
                                   + f'</div><aside class="sec-side"><h2 class="list-h">{e(SX["other"])}</h2>{_others(s)}</aside></div></div>')
                            _pal = {x: spage_url(s, k, _n, x) for x in act}
                            write(_pu, page(l, act, f'{title} – {_pl} {_n} | TWN – World News', (SUB_DESC[k][l] if k in SUB_DESC else title), _pu, _pb, _pal, {"@context": "https://schema.org", "@graph": [ORG, {"@type": "CollectionPage", "name": f'{title} – {_pl} {_n}', "url": SITE + _pu, "inLanguage": l}]}, issue=latest.get('issue', 1), date=latest['date']))
                            urls.append((_pu, _pal, latest['date']))
            if s == 'ai':   # KI ist Unterpunkt von Technologie (27.10.2026): Reiter oben
                body = (f'<nav class="subnav" aria-label="{e(SEC[l]["ki"][0])}"><a href="{sec_url("ki", l)}">{e(SEC[l]["ki"][0])}</a><a href="{sec_url("ai", l)}"{CUR_P}>{e(SEC[l]["ai"][0])}</a>'
                        + ''.join(f'<a href="{sub_url("ki", k, l)}">{e(SUB[l][k][0])}</a>' for k in LSUBS['ki']) + '</nav>') + body
            write(sec_url(s, l), page(l, act, f'{SEC[l][s][0]} | TWN – World News', (BZ[l]['desc'] if s == 'business' else sec_desc(s, l, f'{SEC[l][s][0]}: {u["desc_home"]}')), sec_url(s, l), body, salts, {"@context": "https://schema.org", "@graph": [ORG, {"@type": "CollectionPage", "name": SEC[l][s][0], "url": SITE + sec_url(s, l), "inLanguage": l}, crumbs(l, [(SEC[l][s][0], sec_url(s, l))])]}, issue=latest.get('issue', 1), date=latest['date'],
                  ticker2=(boerse_ticker(BIZ[max(BIZ)], l) if s == 'business' and BIZ else '')))
            urls.append((sec_url(s, l), salts, latest['date']))
            if s in MEDIA:   # Archiv jeder Rubrik: Seite 2, 3 … mit Seitenzahlen – die Sammlung wächst, nichts wird gelöscht (Nedy 27.10.2026)
                _rest = _main_rest; _tot = len(_rest) + 1
                for _n, _chunk in enumerate(_rest, start=2):
                    _pu = spage_url(s, None, _n, l); _pl = LX({'bg': 'Страница', 'de': 'Seite', 'en': 'Page'})[l]
                    _cards = ''.join(f'<article class="gs"><a href="{art_url(x, l)}"><div class="gs-img"' + (f' style="background-image:url({x["img"]["f"]})"' if x.get('img') else '') + '>' + ('<span class="rt-play" aria-hidden="true">▶</span>' if x.get('yt') else '') + f'</div>{kick(x, l)}<h3>{e(x[l]["t"])}</h3></a></article>' for x in _chunk)
                    _pb = ((ltabs(None) if s in LSUBS and s not in ('musik', 'games', 'film') else '') + f'<div class="gp gp-{s}"><div class="gp-head"><h1 class="gp-title">{e(SEC[l][s][0])} – {_pl} {_n}</h1>{gp_slogan(l)}</div><div class="gp-main"><div class="gp-panel">'
                           + (musik_grid(l) if s == 'musik' else games_grid(l) if s == 'games' else film_grid(l) if s == 'film' else '') + mpager(l, _n, _tot, lambda m: spage_url(s, None, m, l), top=True) + f'<div class="gs-grid">{_cards}</div>' + mpager(l, _n, _tot, lambda m: spage_url(s, None, m, l))
                           + f'</div><aside class="sec-side"><h2 class="list-h">{e(SX["other"])}</h2>{_others(s)}</aside></div></div>')
                    _pal = {x: spage_url(s, None, _n, x) for x in act}
                    write(_pu, page(l, act, f'{SEC[l][s][0]} – {_pl} {_n} | TWN – World News', sec_desc(s, l, SEC[l][s][0]), _pu, _pb, _pal, {"@context": "https://schema.org", "@graph": [ORG, {"@type": "CollectionPage", "name": f'{SEC[l][s][0]} – {_pl} {_n}', "url": SITE + _pu, "inLanguage": l}]}, issue=latest.get('issue', 1), date=latest['date']))
                    urls.append((_pu, _pal, latest['date']))
        # ---- articles
        MSIDE = {}
        for it in items_l:
            T = it[l]
            _b = T.get('body') or [T['d']]
            if isinstance(_b, str): _b = [p.strip() for p in _b.replace('\r', '').split('\n') if p.strip()]  # Schutz: Text als ein Block
            def _fig(p):   # Bausteine im Text (Nedy 04.12.2026): [[fig:src|Unterschrift]], [[pair:src|cap||src|cap]], [[gallery:src|cap;;…]], [[info:Titel||Label|Wert;;…]], [[box:Titel||Text]], [[cta:url|Text;;…]]
                kind, _, arg = p[2:-2].partition(':')
                def im(src, cap, cls=''):
                    return f'<figure class="bfig{cls}"><img src="{e(src.strip())}" alt="{e(cap.strip())}" width="1200" height="675" loading="lazy" decoding="async"><figcaption>{e(cap.strip())}</figcaption></figure>'
                if kind == 'fig':
                    s, _, c = arg.partition('|'); return im(s, c)
                if kind == 'pair':
                    return '<div class="bpair">' + ''.join(im(*(x.split('|', 1) + [''])[:2]) for x in arg.split('||')) + '</div>'
                if kind == 'gallery':
                    its = [(x.split('|', 1) + [''])[:2] for x in arg.split(';;') if x.strip()]
                    def _th(s):   # kleines Vorschaubild <name>-s.webp, falls vorhanden
                        t = s.strip().replace('.webp', '-s.webp')
                        return t if os.path.exists(os.path.join(HERE, 'static', t.lstrip('/'))) else s.strip()
                    return '<div class="bgal">' + ''.join(f'<a class="bgal-i" href="{e(s.strip())}" data-cap="{e(c.strip())}"><img src="{e(_th(s))}" alt="{e(c.strip())}" width="640" height="360" loading="lazy" decoding="async"></a>' for s, c in its) + '</div>'
                if kind == 'info':
                    t, _, rows = arg.partition('||')
                    dl = ''.join(f'<dt>{e(a.strip())}</dt><dd>{e(b.strip())}</dd>' for a, _, b in (r.partition('|') for r in rows.split(';;') if r.strip()))
                    return f'<aside class="binfo"><h3>{e(t.strip())}</h3><dl>{dl}</dl></aside>'
                if kind == 'box':
                    t, _, txt = arg.partition('||')
                    return f'<aside class="bbox"><h3>{e(t.strip())}</h3>' + ''.join(f'<p>{e(x.strip())}</p>' for x in txt.split(';;') if x.strip()) + '</aside>'
                if kind == 'cta':
                    return '<p class="bcta">' + ''.join(f'<a class="bcta-b" href="{e(u.strip())}" target="_blank" rel="noopener">{e(t.strip())} ↗</a>' for u, _, t in (x.partition('|') for x in arg.split(';;') if x.strip())) + '</p>'
                return f'<p>{e(p)}</p>'
            paras = ''.join((_fig(p) if p.startswith('[[') and p.endswith(']]') and ':' in p[:12] else f'<h2 class="bh">{e(p[3:])}</h2>' if p.startswith('## ') else f'<li>{e(p[2:])}</li>' if p.startswith('• ') else f'<p>{e(p)}</p>') for p in _b).replace('</li><li>', '</li>\n<li>')   # eigene Artikel: Zwischenüberschriften (## ) und Aufzählungen (• )
            paras = re.sub(r'((?:<li>.*?</li>\n?)+)', r'<ul class="bl">\1</ul>', paras)
            trailer = ''
            for v in ([it['yt']] if isinstance(it.get('yt'), dict) else it.get('yt') or []):
                vid = e(v['id']); ttl = e(v.get('t', {}).get(l) or T['t'])
                isv = v.get('kind') == 'video' or it.get('brk') or it.get('mv')
                trailer += (f'<section class="trailer"><h2>{e(u["vid"] if isv else u["trailer"])}: {ttl}</h2>'
                            f'<div class="yt" data-yt="{vid}"><button type="button" class="yt-play">{e(u["playv"] if isv else u["play"])}</button><span class="yt-note">{e(u["ytnote"])}</span></div>'
                            f'<p class="src">YouTube · {ch_html(v.get("ch", ""))} · <a href="https://www.youtube.com/watch?v={vid}" rel="noopener nofollow" target="_blank">youtube.com</a></p></section>')
            noadv = f'<p class="noadv">{e(NOADV[l])}</p>' if it['s'] == 'leben' and not it.get('_kl') else f'<p class="noadv">{e(BZ[l]["noadv"])}</p>' if it.get('biz') else ''
            if it.get('biz'):
                _bz = it['biz']
                paras = biz_asof(_bz, l) + biz_kpis(_bz, l) + paras + biz_explain(_bz, l) + biz_tables(_bz, l)
            facts = f'<aside class="facts"><h2>{e(u["facts"])}</h2><ul>{LI(T["facts"])}</ul></aside>' if T.get('facts') else ''
            # Korrekturhinweise (Nedy 22.12.2026): Feld "korr": [{"date":"YYYY-MM-DD","t":{"bg":…,"de":…,"en":…}}] – sichtbar unter dem Artikel
            _kr = [k for k in (it.get('korr') or []) if isinstance(k, dict) and k.get('date') and (k.get('t') or {}).get(l)]
            if _kr:
                facts += (f'<aside class="korr" style="border-left:3px solid #d4161c;padding:6px 12px;margin:16px 0;background:#fdf3f3"><h2 style="font-size:1rem;margin:0 0 4px">{e(KORR.get(l, KORR["en"]))}</h2>'
                          + ''.join(f'<p style="margin:4px 0"><b>{e(num_date(k["date"]))}:</b> {e(k["t"][l])}</p>' for k in _kr) + '</aside>')
            rel = [x for x in items_l if x['s'] == it['s'] and x is not it][:3]
            relh = f'<section class="rail" style="--c:{SEC_COLOR[it["s"]]}"><div class="rail-h"><h2>{e(u["more"])}</h2><a href="{sec_home(it["s"], l, it.get('sub'))}">{e(SEC[l][it["s"]][0])} →</a></div><div class="cards">{"".join(card(x, l) for x in rel)}</div></section>' if rel else ''
            body = (f'<article class="article"><a class="back" href="{sec_home(it["s"], l, it.get('sub'))}">← {e(SEC[l][it["s"]][0])}</a>{kick(it, l)}{(f'<p class="ov-line">{e(T["ov"])}</p>' if T.get("ov") else "")}<h1>{e(T["t"])}</h1>{(f'<p class="sub-h">{e(T["st"])}</p>' if T.get("st") else "")}<p class="dek">{e(T["d"])}</p>'
                    f'<div class="byline meta"><span>{byline_html(it, l)}</span>{review_html(it, l)}<time datetime="{iso(it)}">{PUBL[l]}: {short_date(it["date"], l)}, {it["time"]}{(" " + u["hour"]) if u["hour"] else ""}</time><span>{u["read"].format(m=read_min(it, l))}</span></div>'
                    f'{plate(it, l, cap=True, eager=True)}<div class="body">{paras}</div>{trailer}{facts}{noadv}<div class="sources"><h2>{e(u["src"])}</h2><ul>{LI(it["src"])}</ul></div></article>{relh}')
            if it['s'] in MEDIA:  # Games/Film/Musik: Artikel im dunklen Medien-Layout mit Seitenleiste
                if it['s'] not in MSIDE:
                    MSIDE[it['s']] = ''.join(f'<div class="side-sec" style="--c:{SEC_COLOR[s2]}"><h3><a href="{sec_home(s2, l)}">{e(SEC[l][s2][0])}</a></h3><ul>{"".join(mini(x) for x in sorted([x for x in items_l if x["s"] == s2], key=lambda x: (x["date"], x["time"]), reverse=True)[:3])}</ul></div>'
                                             for s2 in SECTIONS if s2 != it['s'] and any(x['s'] == s2 for x in items_l))
                body = media_article(it, l, paras, facts, noadv, [x for x in items_l if x['s'] == it['s'] and x is not it and x['date'] >= it['date']][:3] or rel, MSIDE[it['s']], SX)
            aalts = {x: art_url(it, x) for x in act if x in it}
            ld = {"@context": "https://schema.org", "@graph": [ORG, {"@type": "NewsArticle", "@id": SITE + art_url(it, l) + "#article", "mainEntityOfPage": SITE + art_url(it, l), "headline": T['t'][:110], "description": T['d'],
                  "datePublished": iso(it), "dateModified": iso(it), "inLanguage": l, "articleSection": SEC[l][it['s']][0], "isAccessibleForFree": True,
                  "image": [SITE + (it["img"]["f"] if it.get("img") else "/assets/og-image-v4.jpg")], "author": ({"@type": "Person", "name": au_name(it, l), **({"url": SITE + au_url(author_of(it), l)} if author_of(it) else {})} if it.get("au") else {"@type": "Organization", "name": u['by'], "url": SITE + legal_url('principles', l)}), "publisher": {"@id": SITE + "/#org"},
                  "citation": CIT(it['src'])},
                  {"@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": 1, "name": u['home'], "item": SITE + home(l)}, {"@type": "ListItem", "position": 2, "name": SEC[l][it['s']][0], "item": SITE + sec_home(it['s'], l, it.get('sub'))}, {"@type": "ListItem", "position": 3, "name": T['t']}]}]}
            extra = f'<meta property="article:published_time" content="{iso(it)}"><meta property="article:section" content="{e(SEC[l][it["s"]][0])}">'
            _thin = is_thin(it, l)
            if _thin: extra += '<meta name="robots" content="noindex, follow">'
            _html = page(l, act, f'{T["t"]} | TWN', T['d'], art_url(it, l), body, aalts, ld, og_type='article', issue=latest.get('issue', 1), date=it['date'], extra_head=extra, og_img=(it['img']['f'] if it.get('img') else None))
            if it['date'] >= (STATIC_FROM_X if l in lang_extra.EXTRA else STATIC_FROM): STATIC_ARTS.append((it['date'], l, it['id'], write(art_url(it, l), _html)))
            else: arch_put((l, it['date'], arch_bucket(it['id'])), it['id'], _html)
            if not _thin: urls.append((art_url(it, l), aalts, it['date']))
        # ---- legal
        for k in ('about', 'imprint', 'privacy', 'principles'):
            txt = open(os.path.join(HERE, 'legal', f'{k}.{l}.html'), encoding='utf-8').read()
            lalts = {x: legal_url(k, x) for x in act}
            if k == 'about' and AUTHORS:   # Team mit Links zu den Autorenseiten (Nedy 08.11.2026)
                txt += f'<h2 id="team">{e(AU_TEAM[l])}</h2>' + ''.join(f'<div class="au-card"><a href="{au_url(a, l)}"><img src="{a["img"]}" width="168" height="192" alt="{e(au_txt(a, "name", l))}" loading="lazy"></a><div><h3><a href="{au_url(a, l)}">{e(au_txt(a, "name", l))}</a></h3><p class="au-role">{e(au_txt(a, "role", l))}</p><p>{e(au_txt(a, "bio", l))}</p><ul class="au-tops">{"".join(f"<li>{e(t)}</li>" for t in (a["topics"].get(l) or a["topics"].get("en") or []))}</ul></div></div>' for a in AUTHORS)   # vollständige Autorenprofile auf „Über uns“ (Nedy 08.11.2026)
            write(legal_url(k, l), page(l, act, f'{u[k]} | TWN – World News', f'{u[k]} – TWN – World News (Terra World News)', legal_url(k, l), f'<article class="legal">{txt}</article>', lalts, issue=latest.get('issue', 1), date=latest['date']))
            urls.append((legal_url(k, l), lalts, latest['date']))
        # ---- Autorenseiten (Nedy 08.11.2026)
        for a in AUTHORS:
            nm, rl, bio = au_txt(a, 'name', l), au_txt(a, 'role', l), au_txt(a, 'bio', l)
            mine = sorted([x for x in items_l if author_of(x) is a or author2_of(x) is a], key=lambda x: (x['date'], x['time']), reverse=True)
            aalts = {x: au_url(a, x) for x in act}
            tops = ''.join(f'<li>{e(t)}</li>' for t in (a['topics'].get(l) or a['topics'].get('en') or []))
            con = f'<p class="au-con"><b>{e(AU_CON[l])}:</b> <a href="mailto:{a["email"]}">{a["email"]}</a></p>' if a.get('email') else ''
            arts = f'<section class="au-arts"><h2>{e(AU_ART[l])}</h2><div class="cards">{"".join(card(x, l) for x in mine[:60])}</div></section>' if mine else ''
            # Profile im Netz (Nedy 22.12.2026): "links": [{"n":"Wikipedia","u":"https://…"}] – sichtbar und als sameAs für Google
            if a.get('links'): con += '<p class="au-links">' + ' · '.join(f'<a href="{e(x["u"])}" rel="me noopener" target="_blank">{e(x.get("n") or x["u"])}</a>' for x in a['links'] if x.get('u')) + '</p>'
            body = (f'<article class="author"><div class="au-head"><img class="au-ph" src="{a["img"]}" width="336" height="384" alt="{e(nm)}"><div><p class="au-k">{e(AU_T[l])}</p><h1>{e(nm)}</h1><p class="au-role">{e(rl)}</p>'
                    f'<p class="au-bio">{e(bio)}</p>{(f"<h2 class=au-th>{e(AU_TOP[l])}</h2><ul class=au-tops>{tops}</ul>") if tops else ""}{con}</div></div>{arts}</article>')
            ld = {"@context": "https://schema.org", "@type": "ProfilePage", "url": SITE + au_url(a, l), "inLanguage": l, "mainEntity": {"@type": "Person", "name": nm, "jobTitle": rl, "description": bio, "image": SITE + a['img'], "url": SITE + au_url(a, l), "knowsAbout": a['topics'].get(l) or a['topics'].get('en') or [], "worksFor": {"@id": SITE + "/#org"}, **({"sameAs": [x['u'] for x in a['links'] if x.get('u')]} if a.get('links') else {})}}
            write(au_url(a, l), page(l, act, f'{nm} – {rl} | TWN', bio[:155], au_url(a, l), body, aalts, ld, og_type='profile', issue=latest.get('issue', 1), date=latest['date'], og_img=a['img']))
            urls.append((au_url(a, l), aalts, (mine[0]['date'] if mine else latest['date'])))
        # ---- search index: inverted index sharded by token prefix (scales over years) + search page
        docs = sorted(items_l, key=lambda x: (x['date'], x['time'], x['id']))
        post = {}
        days = {}
        secs = ''
        for n, it in enumerate(docs):
            T = it[l]
            body = T.get('body', '')
            body = ' '.join(body) if isinstance(body, list) else body
            y, m, d = it['date'].split('-')
            days.setdefault(it['date'], n)
            secs += SEC_CODE[it['s']]
            tt = set(stoks(T['t'], l))
            other = set(stoks(' '.join([T['d'], body, ' '.join(T.get('facts') or []), ' '.join(x.get('n', '') for x in it.get('src', [])), SEC[l][it['s']][0]]), l))
            other |= {f'd{y}{m}{d}', f'md{m}{d}', f'ym{y}{m}'}
            for w in tt | other:
                post.setdefault(w, []).append(n * 2 + (1 if w in tt else 0))
        shards = {}
        years = sorted({it['date'][:4] for it in docs}, reverse=True)
        for w, ps in post.items():
            for pp in ps:
                shards.setdefault((docs[pp >> 1]['date'][:4], shard_key(w)), {}).setdefault(w, []).append(pp)
        for (yr, k), v in shards.items():
            write(f'{pre(l)}search/t/{yr}/{k}.json', json.dumps(v, ensure_ascii=False, separators=(',', ':')))
        for c in range(0, len(docs), DOC_CHUNK):
            write(f'{pre(l)}search/d/{c // DOC_CHUNK}.json', json.dumps([[art_url(it, l), it[l]['t'], it[l]['d'], it['s'], it['date'], it['time']] for it in docs[c:c + DOC_CHUNK]], ensure_ascii=False, separators=(',', ':')))
        write(f'{pre(l)}search/meta.json', json.dumps({'n': len(docs), 'chunk': DOC_CHUNK, 'sec': secs, 'codes': {SEC_CODE[k]: k for k in SEC[l]}, 'names': {k: SEC[l][k][0] for k in SEC[l]}, 'days': days,
                                                       'months': {snorm(mn): i + 1 for i, mn in enumerate(MONTHS[l])}, 'stop': sorted(STOP.get(l, ())), 'years': years}, ensure_ascii=False, separators=(',', ':')))
        su = SUI[l]
        opts = ''.join(f'<option value="{k}">{e(SEC[l][k][0])}</option>' for k in SECTIONS if k in SEC[l])
        sbody = (f'<section class="search-page"><h1 class="sec-h">{e(su["title"])}</h1>'
                 f'<form class="sform" role="search" data-base="{pre(l)}search/" data-lang="{l}" data-found="{e(su["found"])}" data-none="{e(su["none"])}" data-loading="{e(su["loading"])}" data-more="{e(su["more"])}" data-hour="{u["hour"]}">'
                 f'<div class="srow"><input type="search" name="q" id="sq" placeholder="{e(su["ph"])}" aria-label="{e(su["title"])}" autocomplete="off"><button type="submit">{e(su["btn"])}</button></div>'
                 f'<div class="sfil"><select name="s" aria-label="{e(su["all"])}"><option value="">{e(su["all"])}</option>{opts}</select>'
                 f'<select name="p" aria-label="{e(su["any"])}"><option value="">{e(su["any"])}</option><option value="1">{e(su["d1"])}</option><option value="7">{e(su["d7"])}</option><option value="30">{e(su["d30"])}</option></select></div>'
                 f'<p class="shint">{e(su["hint"])}</p></form><p class="sstat" aria-live="polite"></p><ol class="sres"></ol><button class="smore" type="button" hidden>{e(su["more"])}</button></section>'
                 f'<script src="/assets/search.{ASSET_V["search.js"]}.js" defer></script>')
        salts2 = {x: search_url(x) for x in act}
        write(search_url(l), page(l, act, f'{su["title"]} | TWN – World News', f'{su["title"]} – TWN – World News (Terra World News)', search_url(l), sbody, salts2, issue=latest.get('issue', 1), date=latest['date'],
              extra_head='<meta name="robots" content="noindex,follow">'))
        # ---- RSS
        rss_items = ''
        for it in sorted(items_l, key=lambda x: (x['date'], x['time']), reverse=True)[:100]:
            dt = datetime.datetime.fromisoformat(iso(it))
            rss_items += f'<item><title>{e(it[l]["t"])}</title><link>{SITE}{art_url(it, l)}</link><guid>{SITE}{art_url(it, l)}</guid><pubDate>{format_datetime(dt)}</pubDate><category>{e(SEC[l][it["s"]][0])}</category><description>{e(it[l]["d"])}</description></item>'
        write(pre(l) + 'rss.xml', f'<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel><title>TWN – World News ({l.upper()})</title><link>{SITE}{home(l)}</link><description>{e(u["desc_home"])}</description><language>{l}</language>{rss_items}</channel></rss>')
        # ---- Social-Feed (Nedy 23.12.2026): nur ausgewählte Beiträge für Facebook & Co. (Aufmacher, Exklusiv, hervorgehoben) – automatisches Posten über IFTTT/Buffer
        # Breaking News (Nedy 23.12.2026): je Ausgabe die Top-Meldung (pos 1) – nur social.xml (Facebook, Threads); social-ig.xml (Instagram/Zapier) ohne Breaking, damit das Gratis-Kontingent reicht
        # Mehr Artikel (Nedy 24.12.2026): je Tagesausgabe die 5 wichtigsten Meldungen (Reihenfolge der Ausgabe = höchste Uhrzeit zuerst),
        # über den Tag verteilt freigegeben – Platz 1 sofort, dann je eine zu den Breaking-Ausgaben 08:00, 11:00, 15:30, 18:30 (keine Post-Flut am Morgen)
        import datetime as _sdt, zoneinfo as _szi
        _now = _sdt.datetime.now(_szi.ZoneInfo('Europe/Berlin')).strftime('%Y-%m-%d %H:%M')
        _slots = ('00:00', '08:00', '11:00', '15:30', '18:30')
        _daily = {}
        _all3 = lambda x: all((x.get(k) or {}).get('t') for k in ('bg', 'de', 'en'))   # Nedy 24.12.2026: auf allen Seiten dieselben Beiträge – nur Artikel, die es in allen drei Sprachen gibt
        for it in sorted([x for x in items_l if not x.get('brk') and x.get('img') and _all3(x) and x['date'] >= '2026-12-24'], key=lambda x: x['time'], reverse=True):
            _r = len(_daily.setdefault(it['date'], []))
            if _r < len(_slots) and _now >= f"{it['date']} {_slots[_r]}": _daily[it['date']].append(it['id'])
            elif _r < len(_slots): _daily[it['date']].append(None)
        _dids = {i for v in _daily.values() for i in v if i}
        def _soc_pick(brk):
            return [it for it in sorted(items_l, key=lambda x: (x['date'], x['time']), reverse=True)
                    if it.get('img') and _all3(it) and (it.get('lead') or it.get('ex') or it.get('feat') or it.get('featfilm') or (brk and it['id'] in _dids) or (brk and it.get('brk') and it.get('pos') == 1 and (it['date'], it['time']) >= ('2026-12-23', '18:30')))][:25]   # ältere Breaking nicht nachträglich (sonst postet IFTTT alle auf einmal)
        def _soc_items(soc): return ''.join(
            f'<item><title>{e(it[l]["t"])}</title><link>{SITE}{art_url(it, l)}</link><guid>{SITE}{art_url(it, l)}</guid>'
            f'<pubDate>{format_datetime(datetime.datetime.fromisoformat(iso(it)))}</pubDate><description>{e(it[l]["t"] + chr(10) + chr(10) + it[l]["d"] + ("" if it["img"].get("own") else chr(10) + chr(10) + "📷 " + (it["img"].get("art") or "Wikimedia Commons") + " / Wikimedia Commons" + (", " + it["img"]["lic"] if it["img"].get("lic") else "")))}</description>'   # Bildnachweis im Text, damit er bei Instagram (Zapier) mitkommt
            f'<enclosure url="{SITE}{e(it["img"]["f"])}" type="image/{"webp" if it["img"]["f"].endswith(".webp") else "jpeg"}" length="0"/>'
            f'<media:credit>{e("TERRA WORLD NEWS" if it["img"].get("own") else ("Photo: " + (it["img"].get("art") or "Wikimedia Commons") + " / Wikimedia Commons" + (", " + it["img"]["lic"] if it["img"].get("lic") else "")))}</media:credit></item>' for it in soc)   # Bildnachweis für Instagram-Text (CC BY/BY-SA verlangt Namensnennung)
        for _fn, _brk in (('social.xml', True), ('social-ig.xml', True)):   # Nedy 24.12.2026: Instagram dieselben Beiträge wie Facebook (vorher ohne Breaking)
            write(pre(l) + _fn, f'<?xml version="1.0" encoding="UTF-8"?><rss version="2.0" xmlns:media="http://search.yahoo.com/mrss/"><channel><title>TERRA WORLD NEWS ({l.upper()})</title><link>{SITE}{home(l)}</link><description>{e(u["desc_home"])}</description><language>{l}</language>{_soc_items(_soc_pick(_brk))}</channel></rss>')

    # ---- 404 page (needed so that missing files return 404 and the archive function can step in)
    l0 = 'bg' if 'bg' in act else act[0]
    nf = ('<section class="search-page"><h1 class="sec-h">404</h1>'
          '<p>Страницата не е намерена. · Seite nicht gefunden. · Page not found.</p>'
          f'<p><a href="/bg/">TWN – Начало</a> · <a href="/de/">TWN – Start</a> · <a href="/en/">TWN – Home</a></p></section>')
    open(os.path.join(OUT, '404.html'), 'w', encoding='utf-8').write(page(l0, act, '404 | TWN – World News', 'Page not found', '/404.html', nf, extra_head='<meta name="robots" content="noindex">'))
    # ---- "/" sprachneutral: Besucher leitet functions/index.js weiter; diese Datei ist nur Rückfall (Nedy 31.10.2026: Google soll nicht Bulgarisch als Hauptseite zeigen)
    _root_alts = ''.join(f'<link rel="alternate" hreflang="{x}" href="{SITE}{home(x)}">' for x in act) + f'<link rel="alternate" hreflang="x-default" href="{SITE}/en/">'
    open(os.path.join(OUT, 'index.html'), 'w', encoding='utf-8').write(
        '<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
        '<title>TWN – Terra World News</title><meta name="robots" content="noindex, follow">'
        f'<link rel="canonical" href="{SITE}/en/">{_root_alts}<meta http-equiv="refresh" content="0; url=/en/"></head>'
        '<body><p><a href="/en/">English</a> · <a href="/de/">Deutsch</a> · <a href="/bg/">Български</a> · <a href="/es/">Español</a> · <a href="/tr/">Türkçe</a></p></body></html>')
    # ---- archive bundles for older articles
    for (al, ad, ab), spool in ARCH.items():
        pages = arch_pages(spool)
        fp = os.path.join(OUT, '_arch', al, ad, f'{ab}.json')
        os.makedirs(os.path.dirname(fp), exist_ok=True)
        open(fp, 'w', encoding='utf-8').write(json.dumps(pages, ensure_ascii=False, separators=(',', ':')))
        del pages
    shutil.rmtree(arch_spool_dir(), ignore_errors=True)
    # ---- sitemaps
    # Sitemap in Teilen (06.11.2026): eine einzige sitemap.xml überschritt die Cloudflare-Grenze von 25 MiB pro Datei
    # und ließ alle Veröffentlichungen scheitern. Jetzt sitemap.xml = Sitemap-Index + sitemap-1.xml, sitemap-2.xml … (je 4.000 URLs).
    SM_CHUNK = 4000
    _parts = []
    for _i in range(0, len(urls), SM_CHUNK):
        sm = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">\n'
        _lm_max = ''
        for url, alts, lm in urls[_i:_i + SM_CHUNK]:
            if any(h == url for a, h in alts.items() if a in NOINDEX_LANGS) or any(url.startswith(pre(x)) for x in NOINDEX_LANGS): continue   # Übersetzungsseiten nicht in die Sitemap (22.12.2026)
            alts = {a: h for a, h in alts.items() if a not in NOINDEX_LANGS}
            _xd = alts.get('en') or alts.get('bg')   # x-default wie in den Seiten-Köpfen (Nedy 29.10.2026)
            sm += f'  <url><loc>{SITE}{url}</loc><lastmod>{lm}</lastmod>' + ''.join(f'<xhtml:link rel="alternate" hreflang="{a}" href="{SITE}{h}"/>' for a, h in alts.items()) + (f'<xhtml:link rel="alternate" hreflang="x-default" href="{SITE}{_xd}"/>' if _xd else '') + '</url>\n'
            _lm_max = max(_lm_max, lm or '')
        sm += '</urlset>\n'
        _fn = f'sitemap-{len(_parts) + 1}.xml'
        open(os.path.join(OUT, _fn), 'w', encoding='utf-8').write(sm)
        _parts.append((_fn, _lm_max))
    open(os.path.join(OUT, 'sitemap.xml'), 'w', encoding='utf-8').write(
        '<?xml version="1.0" encoding="UTF-8"?>\n<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + ''.join(f'  <sitemap><loc>{SITE}/{fn}</loc>' + (f'<lastmod>{lm}</lastmod>' if lm else '') + '</sitemap>\n' for fn, lm in _parts) + '</sitemapindex>\n')
    newest = max(d['date'] for d in eds)
    recent = [it for it in allitems if (datetime.date.fromisoformat(newest) - datetime.date.fromisoformat(it['date'])).days <= 1]
    ns = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:news="http://www.google.com/schemas/sitemap-news/0.9">\n'
    _nn = 0
    for it in sorted(recent, key=lambda x: (x['date'], x['time']), reverse=True):   # neueste zuerst, max. 1000 URLs (Google-News-Sitemap-Grenze)
        for l in act:
            if l in it and _nn < 1000 and l not in NOINDEX_LANGS and not is_thin(it, l):
                _nn += 1
                ns += f'  <url><loc>{SITE}{art_url(it, l)}</loc><news:news><news:publication><news:name>TERRA WORLD NEWS</news:name><news:language>{l}</news:language></news:publication><news:publication_date>{iso(it)}</news:publication_date><news:title>{e(it[l]["t"])}</news:title></news:news></url>\n'
    ns += '</urlset>\n'
    open(os.path.join(OUT, 'news-sitemap.xml'), 'w', encoding='utf-8').write(ns)
    _ai = ['GPTBot', 'CCBot', 'ClaudeBot', 'anthropic-ai', 'Google-Extended', 'Applebot-Extended', 'Bytespider', 'meta-externalagent', 'FacebookBot', 'cohere-ai', 'cohere-training-data-crawler', 'Diffbot', 'Omgilibot', 'ImagesiftBot', 'Timpibot', 'PanguBot', 'AI2Bot']   # KI-Trainings-Crawler (Nedy 01.11.2026) – Suchmaschinen bleiben erlaubt
    open(os.path.join(OUT, 'robots.txt'), 'w').write('# TERRA WORLD NEWS – Text- und Data-Mining-Vorbehalt nach § 44b UrhG / Art. 4 DSM-Richtlinie: Nutzung der Inhalte zum Training von KI-Modellen nicht gestattet.\n'
        + ''.join(f'User-agent: {b}\n' for b in _ai) + 'Disallow: /\n\n'
        + 'User-agent: *\nAllow: /\nDisallow: /_arch/\nDisallow: /search/\n' + ''.join(f'Disallow: {pre(x)}search/\n' for x in act if x != 'bg') + f'\nSitemap: {SITE}/sitemap.xml\nSitemap: {SITE}/news-sitemap.xml\n')
    os.makedirs(os.path.join(OUT, '.well-known'), exist_ok=True)   # maschinenlesbarer TDM-Vorbehalt (W3C TDMRep)
    open(os.path.join(OUT, '.well-known', 'tdmrep.json'), 'w').write(json.dumps([{"location": "/*", "tdm-reservation": 1}]))
    n = count_files()
    print(f'built {len(urls)} pages, {n} files, languages: {act}')
    return n

lang_extra.apply(globals())   # Türkisch + Spanisch: Tabellen ergänzen (seit 27.10.2026, Nedy)

def count_files():
    """Dateien im Webseiten-Paket. Kommen die Artikelfotos aus R2 (TWN_IMAGES_EXTERNAL=1, gesetzt in der GitHub Action;
    tools/r2_images.py nimmt out/assets/news danach aus dem Paket), zählen sie nicht mit (Nedy 03.12.2026)."""
    skip = os.path.join(OUT, 'assets', 'news') + os.sep if os.environ.get('TWN_IMAGES_EXTERNAL') == '1' else None   # (wird seit 03.12. gar nicht mehr kopiert; Schutz bleibt)
    return sum(1 for _ in glob.glob(OUT + '/**/*', recursive=True) if os.path.isfile(_) and not (skip and _.startswith(skip)))

FILE_LIMIT = 19500   # Cloudflare Pages: 20.000 Dateien je Veröffentlichung (95.000 am 08.11.2026 getestet → Cloudflare-Bau fehlgeschlagen, zurück)

def trim_static(n):
    """Dateigrenze ohne Neubau einhalten (27.11.2026): Cloudflare brach Builds nach >35 Min. ab, weil build() bei
    zu vielen Dateien bis zu dreimal neu lief. Jetzt werden nach EINEM Durchlauf die ältesten Einzel-Artikeldateien
    in die Archiv-Bündel /_arch/<l>/<datum>/<bucket>.json verschoben (fnlib/arch.js liefert sie unter derselben
    Adresse aus), bis die Grenze eingehalten ist – notfalls auch der neueste Tag (bis die Fotos ausgelagert sind)."""
    if n <= FILE_LIMIT or not STATIC_ARTS: return n
    days = sorted({d for d, *_ in STATIC_ARTS})
    for day in days:
        groups = {}
        for d, l, slug, fp in STATIC_ARTS:
            if d == day and os.path.isfile(fp): groups.setdefault((l, arch_bucket(slug)), []).append((slug, fp))
        for (l, b), arts in groups.items():
            bp = os.path.join(OUT, '_arch', l, day, f'{b}.json')
            os.makedirs(os.path.dirname(bp), exist_ok=True)
            pages = json.load(open(bp, encoding='utf-8')) if os.path.isfile(bp) else {}
            for slug, fp in arts:
                pages[slug] = open(fp, encoding='utf-8').read()
                os.remove(fp)
            open(bp, 'w', encoding='utf-8').write(json.dumps(pages, ensure_ascii=False, separators=(',', ':')))
        n = count_files()
        print(f'Dateigrenze: Artikel vom {day} ins Archiv verschoben – jetzt {n} Dateien')
        if n <= FILE_LIMIT: break
    return n

if __name__ == '__main__':
    n = build()
    n = trim_static(n)   # erst ältere Einzelartikel ins Archiv verschieben (kein Neubau, alle Sprachen bleiben)
    # Schutz (27.10.2026): Zusatzsprachen (tr/es/it) dürfen die Seite nie über die Dateigrenze bringen –
    # erst kürzer statisch (ältere Artikel ins Archiv), notfalls ohne Zusatzsprachen bauen.
    if n > FILE_LIMIT:
        print(f'WARNUNG: {n} Dateien > {FILE_LIMIT} – Zusatzsprachen diesmal ausgelassen'); lang_extra.PUBLISH = False; n = trim_static(build())
    if n > FILE_LIMIT:
        print(f'FEHLER: {n} Dateien > {FILE_LIMIT} – Cloudflare wird die Veröffentlichung ablehnen')
