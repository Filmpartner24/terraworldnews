#!/usr/bin/env python3
"""Englische TWN-Artikel als Link-Beitrag auf Bluesky (terraworldnews.bsky.social) – Nedy 25.12.2026.

Zusätzlich zu den Videos (tools/shorts_publish.py): Schlagzeile + Kurztext, darunter die Vorschaukarte des Artikels.
Höchstens 1 Beitrag pro Lauf, 16 pro Tag, 7–23 Uhr Berlin, mindestens 30 Minuten Abstand.
Nur Artikel mit echtem Foto, höchstens 8 Stunden alt, nicht die, die schon ein Video bekommen haben.
Gemerkt wird in shorts/bsky_twn.json.   python3 tools/bsky_twn.py [--dry]
"""
import argparse, datetime as dt, glob, json, os, zoneinfo

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATE = os.path.join(HERE, 'shorts', 'bsky_twn.json')
USER = os.environ.get('UPLOADPOST_USER', 'default')
SITE = 'https://terraworldnews.com'
BERLIN = zoneinfo.ZoneInfo('Europe/Berlin')
PER_DAY, GAP_MIN, MAX_AGE_H = 16, 30, 8


def title_graphic(it):
    im = it.get('img') or {}
    return im.get('f', '').endswith('-tg.webp') or str((im.get('alt') or {}).get('de', '')).startswith('Titelgrafik')


def url(it):
    y, m, d = it['date'].split('-')
    return f"{SITE}/en/news/{y}/{m}/{d}/{it['id']}"


def candidates(today):
    out = []
    for p in sorted(glob.glob(os.path.join(HERE, 'content', f'{today}*.json'))):
        try: d = json.load(open(p, encoding='utf-8'))
        except ValueError: continue
        main = os.path.basename(p) in (f'{today}.json', f'{today}-breaking.json')
        for it in (d.get('items', []) if isinstance(d, dict) else d):
            if not isinstance(it, dict) or not isinstance(it.get('en'), dict): continue
            en = it['en']
            if not (en.get('t') and en.get('d') and it.get('img')) or title_graphic(it): continue
            it = dict(it, date=it.get('date') or d.get('date') or today)
            prio = 0 if (it.get('brk') or 'breaking' in p) else (1 if (it.get('lead') or it.get('ex')) else (2 if main else 3))
            out.append((prio, it.get('time') or '00:00', it))
    out.sort(key=lambda x: (x[0], [-int(c) for c in x[1].split(':')]))
    return [x[2] for x in out]


def text(it):
    T = it['en']; txt = T['t'].strip(); d = T['d'].strip()
    rest = 295 - len(txt) - 2
    if rest > 40: txt += '\n\n' + (d if len(d) <= rest else d[:rest - 1].rsplit(' ', 1)[0] + '…')
    return txt


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--dry', action='store_true'); a = ap.parse_args()
    st = json.load(open(STATE)) if os.path.exists(STATE) else {'arts': {}}
    arts = st.setdefault('arts', {})
    now = dt.datetime.now(dt.timezone.utc); nb = now.astimezone(BERLIN); today = nb.date().isoformat()
    if not (7 <= nb.hour < 23) and not a.dry: return
    if sum(1 for r in arts.values() if r.get('day') == today) >= PER_DAY: return
    last = max([r.get('at', '') for r in arts.values()] or [''])
    if last and (now - dt.datetime.fromisoformat(last)).total_seconds() < GAP_MIN * 60 and not a.dry: return
    try: videos = set(json.load(open(os.path.join(HERE, 'shorts', 'posted.json'))).get('posted', {}))
    except (OSError, ValueError): videos = set()
    for it in candidates(today):
        if it['id'] in arts or url(it) in videos: continue
        t = dt.datetime.fromisoformat(f"{it['date']}T{it.get('time') or '00:00'}").replace(tzinfo=BERLIN)
        if (now - t).total_seconds() > MAX_AGE_H * 3600: continue
        if a.dry: print('DRY', repr(text(it)), url(it)); return
        from upload_post import UploadPostClient
        client = UploadPostClient(os.environ['UPLOADPOST_API_KEY'])
        try:
            r = client.upload_text(title=text(it), user=USER, platforms=['bluesky'], bluesky_link_url=url(it), bluesky_langs='en')
            print('TWN Bluesky-Artikel:', it['en']['t'], json.dumps(r)[:160])
            arts[it['id']] = {'day': today, 'at': now.isoformat(timespec='minutes'), 'request_id': r.get('request_id')}
        except Exception as ex:
            print('TWN Bluesky-Artikel Fehler:', it['en']['t'], str(ex)[:300])
            arts[it['id']] = {'day': today, 'at': now.isoformat(timespec='minutes'), 'err': str(ex)[:200]}
        break
    st['arts'] = dict(list(arts.items())[-400:])
    if not a.dry:
        os.makedirs(os.path.dirname(STATE), exist_ok=True); json.dump(st, open(STATE, 'w'), ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main()
