#!/usr/bin/env python3
"""FilmPartner24-Shorts für die Startseite (Nedy 23.12.2026).

Holt die neuesten Shorts des YouTube-Kanals @FilmPartner24 und legt sie ab in
static/fp24/shorts.json (Titel, Datum) und static/fp24/<id>.jpg (Hochformat-Vorschaubild).
Die Bilder liegen bei uns, damit vor dem Klick nichts von YouTube/Google geladen wird.
Schlägt der Abruf fehl, bleibt der letzte Stand unverändert.
"""
import json, os, re, sys, io, html, urllib.request
import xml.etree.ElementTree as ET

CHANNEL = 'UCOCWZOLEbYAO6Nw_EdEFS2w'
SHORTS_PLAYLIST = 'UUSH' + CHANNEL[2:]          # YouTube-Liste „nur Shorts“ des Kanals
N = 4
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIR = os.path.join(HERE, 'static', 'fp24')
UA = {'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36',
      'Accept-Language': 'de-DE,de;q=0.9,en;q=0.8'}


def get(url, timeout=20):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return r.read()


def from_feed():
    raw = get(f'https://www.youtube.com/feeds/videos.xml?playlist_id={SHORTS_PLAYLIST}')
    ns = {'a': 'http://www.w3.org/2005/Atom', 'yt': 'http://www.youtube.com/xml/schemas/2015'}
    out = []
    for en in ET.fromstring(raw).findall('a:entry', ns):
        vid = en.findtext('yt:videoId', '', ns)
        t = en.findtext('a:title', '', ns).strip()
        d = en.findtext('a:published', '', ns)[:10]
        if vid and t: out.append({'id': vid, 't': t, 'date': d})
    out.sort(key=lambda x: x['date'], reverse=True)
    return out


def from_page():
    """Ersatzweg: die Shorts-Seite des Kanals (falls der Feed ausfällt)."""
    h = get('https://www.youtube.com/@FilmPartner24/shorts').decode('utf-8', 'replace')
    out, seen = [], set()
    for m in re.finditer(r'"reelWatchEndpoint":\{"videoId":"([\w-]{11})"', h):
        vid = m.group(1)
        if vid in seen: continue
        seen.add(vid)
        win = h[max(0, m.start() - 4000):m.start() + 4000]
        tm = re.search(r'"accessibilityText":"(.*?)(?:, \d|\")', win) or re.search(r'"title":\{"simpleText":"(.*?)"\}', win)
        if tm:
            t = json.loads('"' + tm.group(1) + '"')
            out.append({'id': vid, 't': html.unescape(t), 'date': ''})
    return out


def thumb(vid):
    from PIL import Image
    for name, crop in (('oardefault', False), ('oar2', False), ('hq720', True), ('hqdefault', True)):
        try: raw = get(f'https://i.ytimg.com/vi/{vid}/{name}.jpg')
        except Exception: continue
        im = Image.open(io.BytesIO(raw)).convert('RGB')
        w, h = im.size
        if w < 120: continue
        if crop or w > h:   # Querformat-Vorschau: Mitte im Hochformat 9:16 ausschneiden
            cw = int(h * 9 / 16)
            if crop and name == 'hqdefault':   # 4:3 mit schwarzen Balken: innere 16:9-Fläche nehmen
                top = int((h - w * 9 / 16) / 2); im = im.crop((0, top, w, h - top)); w, h = im.size; cw = int(h * 9 / 16)
            im = im.crop(((w - cw) // 2, 0, (w - cw) // 2 + cw, h))
        im = im.resize((360, 640), Image.LANCZOS)
        im.save(os.path.join(DIR, vid + '.jpg'), 'JPEG', quality=82, progressive=True)
        return True
    return False


def main():
    os.makedirs(DIR, exist_ok=True)
    fp = os.path.join(DIR, 'shorts.json')
    old = []
    if os.path.exists(fp):
        try: old = json.load(open(fp, encoding='utf-8'))
        except ValueError: old = []
    items = []
    for fn in (from_feed, from_page):
        try: items = fn()
        except Exception as ex: print(f'::warning::FilmPartner24-Shorts ({fn.__name__}): {ex}')
        if items: print(f'{fn.__name__}: {len(items)} Shorts'); break
    if not items:
        print('Keine Shorts abrufbar – alter Stand bleibt.'); return 0
    olds = {x['id']: x for x in old}
    sel = []
    for it in items:
        if not it['date'] and it['id'] in olds: it['date'] = olds[it['id']].get('date', '')
        if os.path.exists(os.path.join(DIR, it['id'] + '.jpg')) or thumb(it['id']): sel.append(it)
        if len(sel) == N: break
    if len(sel) < 3:
        print('Weniger als 3 Shorts mit Vorschaubild – alter Stand bleibt.'); return 0
    keep = {x['id'] + '.jpg' for x in sel}
    for f in os.listdir(DIR):
        if f.endswith('.jpg') and f not in keep: os.remove(os.path.join(DIR, f))
    if sel != old:
        json.dump(sel, open(fp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('Neu:', ', '.join(x['t'] for x in sel))
    else:
        print('Unverändert.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
