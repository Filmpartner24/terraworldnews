#!/usr/bin/env python3
"""Neue Beiträge aus dem englischen Social-Feed automatisch auf Instagram posten (Nedy 23.12.2026).

Läuft im Workflow NACH dem Deploy (die JPEG-Bilder müssen öffentlich erreichbar sein).
Nutzt die offizielle Instagram-API (Instagram-Login, graph.instagram.com):
  Secret IG_TOKEN   – langlebiger Zugangsschlüssel (60 Tage, wird hier bei jedem Lauf verlängert)
  Secret IG_USER_ID – optional; sonst über /me ermittelt
Bereits gepostete Links stehen in ~/.cache/twn/instagram-posted.json (actions/cache).
Beim allerersten Lauf wird nichts gepostet, nur der aktuelle Stand gemerkt (sonst 20 Posts auf einmal).
Höchstens MAX_RUN Posts pro Lauf und MAX_DAY pro Tag."""
import datetime, json, os, sys, time, urllib.parse, urllib.request, xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FEED = os.path.join(HERE, 'out', 'en', 'social.xml')
STATE = os.path.expanduser('~/.cache/twn/instagram-posted.json')   # über actions/cache von Lauf zu Lauf
API = 'https://graph.instagram.com/v21.0'
MAX_RUN, MAX_DAY = 2, 8
MEDIA = '{http://search.yahoo.com/mrss/}credit'

def call(url, data=None):
    req = urllib.request.Request(url, data=urllib.parse.urlencode(data).encode() if data else None)
    try:
        with urllib.request.urlopen(req, timeout=60) as r: return json.load(r)
    except urllib.error.HTTPError as ex:
        body = ex.read().decode('utf-8', 'replace')[:400]
        raise RuntimeError(f'HTTP {ex.code}: {body}')

def main():
    tok = os.environ.get('IG_TOKEN', '').strip()
    if not tok: print('instagram: kein IG_TOKEN – übersprungen'); return 0
    if not os.path.exists(FEED): print('instagram: kein Feed'); return 0
    items = []
    for it in ET.parse(FEED).getroot().iter('item'):
        enc = it.find('enclosure')
        if enc is None or enc.get('type') != 'image/jpeg': continue   # Instagram nimmt nur JPEG
        items.append({'t': it.findtext('title', ''), 'u': it.findtext('link', ''), 'd': it.findtext('description', ''),
                      'img': enc.get('url'), 'cr': it.findtext(MEDIA, '')})
    st = json.load(open(STATE)) if os.path.exists(STATE) else None
    first = st is None
    st = st or {'posted': {}, 'refreshed': ''}
    today = datetime.date.today().isoformat()
    # Zugangsschlüssel verlängern (höchstens einmal am Tag)
    if st.get('refreshed') != today:
        try:
            call(f'{API.rsplit("/", 1)[0]}/refresh_access_token?grant_type=ig_refresh_token&access_token={urllib.parse.quote(tok)}')
            st['refreshed'] = today
        except Exception as ex: print('instagram: Verlängerung fehlgeschlagen:', ex)
    if first:
        for x in items: st['posted'][x['u']] = 'start'
        print(f'instagram: erster Lauf – {len(items)} vorhandene Beiträge gemerkt, nichts gepostet')
    else:
        uid = os.environ.get('IG_USER_ID', '').strip() or call(f'{API}/me?fields=user_id&access_token={urllib.parse.quote(tok)}')['user_id']
        done_today = sum(1 for v in st['posted'].values() if v.startswith(today))
        new = [x for x in reversed(items) if x['u'] not in st['posted']]   # älteste zuerst
        n = 0
        for x in new:
            if n >= MAX_RUN or done_today + n >= MAX_DAY: break
            cap = f"{x['t']}\n\n{x['d']}\n\n🔗 Full story: link in bio · terraworldnews.com" + (f"\n📷 {x['cr']}" if x['cr'] else '') + "\n\n#news #worldnews #terraworldnews"
            try:
                c = call(f'{API}/{uid}/media', {'image_url': x['img'], 'caption': cap[:2200], 'access_token': tok})
                for _ in range(10):   # warten, bis Instagram das Bild verarbeitet hat
                    s = call(f"{API}/{c['id']}?fields=status_code&access_token={urllib.parse.quote(tok)}").get('status_code')
                    if s in ('FINISHED', 'ERROR', 'EXPIRED'): break
                    time.sleep(6)
                if s != 'FINISHED': raise RuntimeError(f'Status {s}')
                call(f'{API}/{uid}/media_publish', {'creation_id': c['id'], 'access_token': tok})
                st['posted'][x['u']] = datetime.datetime.now().isoformat(timespec='minutes'); n += 1
                print('instagram: gepostet –', x['t'])
            except Exception as ex:
                print('instagram: Fehler bei', x['u'], '–', ex)
                if 'HTTP 4' in str(ex) and ('token' in str(ex).lower() or 'OAuth' in str(ex)): break
        print(f'instagram: {n} gepostet, {max(0, len(new) - n)} warten')
    # nur die letzten 300 merken
    st['posted'] = dict(sorted(st['posted'].items(), key=lambda kv: kv[1])[-300:])
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    json.dump(st, open(STATE, 'w'), ensure_ascii=False, indent=1)
    return 0

if __name__ == '__main__':
    sys.exit(main())
