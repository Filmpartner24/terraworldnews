#!/usr/bin/env python3
"""Tägliche englische Kurzvideos (Nedy 24.12.2026): zu jeder Meldung im englischen Social-Feed
(dieselben Beiträge wie auf Facebook/Instagram/X) ein Hochformat-Video mit Stimme, hochgeladen über
Upload-Post auf TikTok, YouTube Shorts, Instagram Reels, Facebook (Terra World News - English) und X.

Secrets: UPLOADPOST_API_KEY, ELEVENLABS_API_KEY. Gemerkt wird in shorts/posted.json (vom Workflow eingecheckt).
Beim allerersten Lauf: nur die neueste Meldung als Test, die übrigen werden als erledigt gemerkt.
  python3 tools/shorts_publish.py [--dry]
"""
import argparse, re, datetime as dt, email.utils, glob, json, os, sys, tempfile, urllib.request, xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, 'tools'))
FEED = 'https://terraworldnews.com/en/social.xml'
STATE = os.path.join(HERE, 'shorts', 'posted.json')
PLATFORMS = ['tiktok', 'youtube', 'x', 'bluesky']   # Bluesky seit 25.12.2026 (Nedy: regelmäßig wie die anderen) – Instagram und Facebook PAUSIERT: Meta-Konten am 24.12.2026 gesperrt, Einsprüche laufen (Nedy) – erst nach Freigabe langsam wieder
USER = os.environ.get('UPLOADPOST_USER', 'default')
MAX_RUN, MAX_AGE_H, MAX_TRIES = 4, 40, 2
IG_FROM = '2026-12-25'   # Instagram nach Sperre: 25.–27.12. je 3 Reels, ab 28.12. wie alle Kanäle 6 (Nedy 24.12.2026)
FB_FROM, FB_MAX = '2026-12-25', 2   # Facebook (englische TWN-Seite) nach Sperre wieder: ab 25.12. 2 Videos pro Tag (Nedy 24.12.2026)
DAILY_MAX = 6   # neue Videos pro Tag, überall gleich (Nedy 24.12.2026)
TAGS = '#news #worldnews #breakingnews #terraworldnews'

def get(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'TWN-Shorts/1.0'})
    with urllib.request.urlopen(req, timeout=60) as r: return r.read()

def feed_items():
    root = ET.fromstring(get(FEED))
    out = []
    for it in root.iter('item'):
        enc = it.find('enclosure')
        out.append({'t': it.findtext('title', '').strip(), 'u': it.findtext('link', '').strip(),
                    'date': email.utils.parsedate_to_datetime(it.findtext('pubDate')),
                    'img': enc.get('url') if enc is not None else None})
    return out

def title_graphic(it):
    """Platzhalter-Titelgrafik statt Foto (wird von der Fotosuche später ersetzt) – damit nie ein Video ohne Foto entsteht (Nedy 24.12.2026)."""
    im = it.get('img') or {}
    return im.get('f', '').endswith('-tg.webp') or str((im.get('alt') or {}).get('de', '')).startswith('Titelgrafik')

def content_by_title():
    m = {}
    since = (dt.date.today() - dt.timedelta(days=4)).isoformat()
    for f in sorted(glob.glob(os.path.join(HERE, 'content', '20*.json'))):
        if os.path.basename(f)[:10] < since: continue
        try: d = json.load(open(f, encoding='utf-8'))
        except Exception: continue
        for it in (d['items'] if isinstance(d, dict) and 'items' in d else d if isinstance(d, list) else []):
            if isinstance(it, dict) and (it.get('en') or {}).get('t') and it.get('img'):
                m[it['en']['t'].strip()] = it
    return m

def caption(it, url):
    T = it['en']
    im = it['img']
    cr = '' if im.get('own') else f"\n📷 {im.get('art') or 'Wikimedia Commons'} / Wikimedia Commons" + (f", {im['lic']}" if im.get('lic') else '')
    return f"{T['t']}\n\n{T['d']}\n\nFull story: {url}{cr}\n\n{TAGS}"

def fb_page_id(client):
    if os.environ.get('UPLOADPOST_FB_PAGE_ID'): return os.environ['UPLOADPOST_FB_PAGE_ID']
    try:
        r = client.get_facebook_pages(USER)
        pages = r.get('pages') or r.get('data') or []
        for p in pages:
            if 'english' in (p.get('name') or p.get('page_name') or '').lower():
                return str(p.get('id') or p.get('page_id'))
        print('Facebook-Seiten:', json.dumps(r)[:400])
    except Exception as ex: print('Facebook-Seiten nicht abrufbar:', ex)
    return None

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--dry', action='store_true'); a = ap.parse_args()
    st = json.load(open(STATE)) if os.path.exists(STATE) else None
    first = st is None
    st = st or {'posted': {}}
    now = dt.datetime.now(dt.timezone.utc)
    items = [x for x in feed_items() if (now - x['date']).total_seconds() < MAX_AGE_H * 3600]
    items.sort(key=lambda x: x['date'])                     # älteste zuerst = Reihenfolge wie auf Facebook
    if first and items:
        for x in items[:-1]: st['posted'][x['u']] = {'at': 'start'}
        print(f'Erster Lauf: {len(items) - 1} ältere Meldungen übersprungen, Test mit der neuesten')
    # YouTube nur im Zeitfenster 08:15–12:00 UTC: Upload-Posts gemeinsames YouTube-Tageskontingent ist sonst meist aufgebraucht (Nedy 24.12.2026)
    yt_ok = (now.hour, now.minute) >= (8, 15) and now.hour < 12
    capped_now = {p for p, until in st.setdefault('capped', {}).items() if until > now.isoformat()}
    later_ok = lambda r: any(q not in capped_now for q in r.get('later', []))
    todo = [x for x in items if (yt_ok and st['posted'].get(x['u'], {}).get('yt_wait')) or later_ok(st['posted'].get(x['u'], {})) or st['posted'].get(x['u'], {}).get('retry') or x['u'] not in st['posted'] or (not st['posted'][x['u']].get('ok') and st['posted'][x['u']].get('tries', 0) < MAX_TRIES and st['posted'][x['u']].get('at') != 'start')]
    cmap = content_by_title()
    client = None
    if not a.dry:
        from upload_post import UploadPostClient
        client = UploadPostClient(os.environ['UPLOADPOST_API_KEY'])
        page = fb_page_id(client)
        # Ergebnis früherer Uploads je Plattform nachsehen (Upload-Post arbeitet im Hintergrund)
        for u, rec in list(st['posted'].items())[-30:]:
            if rec.get('request_id') and not rec.get('result'):
                try:
                    s = client.get_status(rec['request_id'])
                    print('Status', u, json.dumps(s)[:900])
                    if str(s.get('status', '')).lower() in ('completed', 'finished', 'done', 'success', 'failed', 'error'):
                        rec['result'] = {k: v for k, v in s.items() if k in ('status', 'results', 'platforms')}
                        bad = [x.get('platform') for x in (s.get('results') or []) if not x.get('success')]
                        for x in (s.get('results') or []): print(' ', x.get('platform'), 'OK' if x.get('success') else 'FEHLER', x.get('post_url') or (x.get('error_message') or '')[:160])
                        if bad and rec.get('retries', 0) < 12:
                            rec.pop('request_id', None)
                            if set(bad) == {'youtube'}: rec['yt_wait'] = True; rec['retries'] = rec.get('retries', 0) + 1   # nur YouTube fehlt: im nächsten Zeitfenster
                            else: rec['retry'] = bad
                except Exception as ex: print('Status nicht abrufbar:', ex)
    # Instagram-Artikel als Foto-Post (Nedy 24.12.2026: statt Zapier, im Upload-Post-Plan enthalten)
    ph = st.setdefault('photos', {})
    if not ph.get('_init'):
        for x in items: ph[x['u']] = 'start'                # bis hierhin hat Zapier gepostet
        ph['_init'] = True
        print(f'Instagram-Fotos: {len(items)} vorhandene Meldungen als erledigt gemerkt (Zapier)')
    pn = 99   # Instagram-Fotoposts PAUSIERT (Konto gesperrt 24.12.2026)
    for x in items:
        if x['u'] in ph or pn >= 3: continue
        it = cmap.get(x['t'])
        if not it or not x['img']: ph[x['u']] = 'skip'; continue
        if title_graphic(it): continue   # erst posten, wenn das echte Foto da ist
        if a.dry: print('DRY Foto', x['t']); pn += 1; continue
        try:
            T = it['en']; im = it['img']
            cr = '' if im.get('own') else f"\n📷 {im.get('art') or 'Wikimedia Commons'} / Wikimedia Commons" + (f", {im['lic']}" if im.get('lic') else '')
            cap = f"{T['t']}\n\n{T['d']}\n\n🔗 Full story: link in bio · terraworldnews.com{cr}\n\n{TAGS}"
            r = client.upload_photos([x['img']], title=T['t'][:100], user=USER, platforms=['instagram'], instagram_title=cap, description=cap, async_upload=True)
            print('Instagram-Foto:', x['t'], json.dumps(r)[:200])
            ph[x['u']] = now.isoformat(timespec='minutes'); pn += 1
        except Exception as ex: print('Fehler Instagram-Foto', x['t'], '–', str(ex)[:300])
    import shorts
    done = 0
    # Höchstens 6 neue Videos pro Tag (Berliner Datum), auf allen Kanälen gleich (Nedy 24.12.2026)
    import zoneinfo
    today = now.astimezone(zoneinfo.ZoneInfo('Europe/Berlin')).date().isoformat()
    new_today = sum(1 for r in st['posted'].values() if r.get('day') == today)
    for x in todo:
        if done >= MAX_RUN: break
        if not st['posted'].get(x['u'], {}).get('ok'):
            if new_today >= DAILY_MAX: print(f'Tagesgrenze {DAILY_MAX} erreicht – kein neues Video:', x['t']); continue
            if (now - x['date']).total_seconds() > 20 * 3600: continue   # nichts Veraltetes nachschieben
        it = cmap.get(x['t'])
        if not it:
            print('Kein Artikel zum Titel:', x['t']); st['posted'][x['u']] = {'at': now.isoformat(timespec='minutes'), 'skip': 'kein Artikel'}; continue
        if title_graphic(it): print('Wartet auf echtes Foto:', x['t']); continue
        rec = st['posted'].setdefault(x['u'], {})
        rec['tries'] = rec.get('tries', 0) + 1
        tmp = tempfile.mkdtemp()
        try:
            img = None
            if x['img'] and not os.path.exists(os.path.join(HERE, 'static', it['img']['f'].lstrip('/'))):
                img = os.path.join(tmp, 'img.jpg'); open(img, 'wb').write(get(x['img']))
            voice = None if a.dry else shorts.tts_file(it, 'en')
            mp4 = shorts.render(it, 'en', os.path.join(tmp, 'short.mp4'), voice, img_path=img)
            if a.dry: print('DRY', x['t'], mp4); done += 1; continue
            cap = caption(it, x['u'])
            kw = dict(description=cap, youtube_title=it['en']['t'][:100], youtube_description=cap,
                      instagram_title=cap, facebook_title=it['en']['t'], facebook_description=cap, tiktok_title=cap[:2200],
                      x_title=(it['en']['t'][:220] + ' ' + x['u']),
                      bluesky_title=(it['en']['t'][:180] + ' ' + x['u'] + ' #news'),   # Bluesky: max. 300 Zeichen
                      privacyStatus='public', categoryId='25', tags=['news', 'world news', 'TERRA WORLD NEWS'],
                      privacy_level='PUBLIC_TO_EVERYONE', is_aigc=True,
                      media_type='REELS', share_to_feed=True, facebook_media_type='REELS', async_upload=True)
            if page: kw['facebook_page_id'] = page
            plats = rec.pop('retry', None) or PLATFORMS   # bei Teil-Fehlern (z. B. YouTube-Tageslimit) nur die fehlenden Plattformen nachholen
            if rec.get('ok') and plats is PLATFORMS:   # schon veröffentlicht: nur nachholen, was noch fehlt (Tageslimit / YouTube-Zeitfenster)
                plats = [q for q in rec.get('later', []) if q not in capped_now]
                rec['later'] = [q for q in rec.get('later', []) if q in capped_now]
            if yt_ok and rec.pop('yt_wait', None): plats = sorted(set(list(plats if plats is not PLATFORMS else []) + ['youtube']))
            if not yt_ok and 'youtube' in plats:
                plats = [p for p in plats if p != 'youtube']; rec['yt_wait'] = True
                if not plats: print('YouTube wartet aufs Zeitfenster:', x['t']); continue
            if plats is not PLATFORMS: rec['retries'] = rec.get('retries', 0) + 1; rec.pop('result', None)
            skipped = [p for p in plats if p in capped_now]
            plats = [p for p in plats if p not in capped_now]
            if skipped: rec['later'] = sorted(set(rec.get('later', []) + skipped))
            # Instagram nach der Sperre vorsichtig wieder: 25.–27.12. höchstens 3 Reels pro Tag, ab 28.12. 6, keine Foto-Serien (Nedy 24.12.2026)
            ig_today = sum(1 for r2 in st['posted'].values() if r2.get('ig_day') == today)
            if not rec.get('ok') and today >= IG_FROM and ig_today < (3 if today < '2026-12-28' else DAILY_MAX) and 'instagram' not in plats:
                plats = plats + ['instagram']; rec['ig_day'] = today
            fb_today = sum(1 for r2 in st['posted'].values() if r2.get('fb_day') == today)
            if not rec.get('ok') and page and today >= FB_FROM and fb_today < FB_MAX and 'facebook' not in plats:
                plats = plats + ['facebook']; rec['fb_day'] = today
            if not plats: print('Alle Plattformen am Tageslimit:', x['t']); rec['tries'] -= 1; continue
            while True:
                try:
                    r = client.upload_video(mp4, title=it['en']['t'][:100], user=USER, platforms=plats, **kw); break
                except Exception as ex:
                    m = re.search(r'daily posting cap on (\w+)', str(ex))
                    if not m or m.group(1) not in plats or len(plats) == 1: raise
                    # Tageslimit einer Plattform (z. B. X: 10 in 24 h) – die übrigen Kanäle sofort bedienen, diese Plattform 6 h aussetzen (Nedy 24.12.2026)
                    p = m.group(1); plats = [q for q in plats if q != p]
                    st['capped'][p] = (now + dt.timedelta(hours=6)).isoformat()
                    capped_now.add(p); rec['later'] = sorted(set(rec.get('later', []) + [p]))
                    print(f'{p}: Tageslimit erreicht – ohne {p} weiter:', x['t'])
            print('Hochgeladen:', x['t'], json.dumps(r)[:300])
            if not rec.get('ok'): rec['day'] = today; new_today += 1
            rec.update(ok=True, at=now.isoformat(timespec='minutes'), request_id=r.get('request_id'))
            done += 1
        except Exception as ex:
            print('Fehler bei', x['t'], '–', str(ex)[:400]); rec['err'] = str(ex)[:300]
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    st['posted'] = dict(list(st['posted'].items())[-400:])
    st['photos'] = dict([('_init', True)] + [kv for kv in st['photos'].items() if kv[0] != '_init'][-400:])
    if not a.dry: json.dump(st, open(STATE, 'w'), ensure_ascii=False, indent=1)
    print(f'{done} Videos, {max(0, len(todo) - done)} warten')

if __name__ == '__main__':
    main()
