#!/usr/bin/env python3
"""Englische Kurzvideos für Planet Earth Films / Planet Earth Filmfestival (Nedy 24.12.2026).

Aus der TWN-Rubrik FILM: 3 Videos pro Tag (08:00, 13:00, 18:00), Nachrufe auf Schauspieler zuerst und lang (bis ~2,5 min),
Oben TWN + Planet-Earth-Films-Logo, Abspann Festival-Werbung „presented by TERRA WORLD NEWS“, Planet Earth Films LLC.
(Ursprünglich aus shorts_fp24.py.)

Alt:

3 Videos pro Tag (Zeitfenster 08:00, 13:00, 18:00 Berliner Zeit), nur Deutschland-Themen der TWN-Tagesausgabe
und der Breaking News, deutsche Stimme, echtes Foto, beide Logos (TERRA WORLD NEWS + FilmPartner24),
am Ende „Mehr auf terraworldnews.com“. Hochgeladen über das Upload-Post-Profil „filmpartner24“
auf YouTube (@FilmPartner24), TikTok, Instagram und die Facebook-Seite FilmPartner24.
YouTube nur 08:15–12:00 UTC (gemeinsames Upload-Post-Kontingent), sonst am nächsten Vormittag.
Gemerkt wird in shorts/pef.json.   python3 tools/shorts_pef.py [--dry]
"""
import argparse, datetime as dt, glob, json, os, re, sys, tempfile, zoneinfo

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, 'tools'))
STATE = os.path.join(HERE, 'shorts', 'pef.json')
USER = os.environ.get('UPLOADPOST_PEF_USER', 'PlanetEarthFilms')
PLATFORMS = ['youtube', 'tiktok', 'instagram', 'facebook', 'x']
SLOTS = ('08:00', '13:00', '18:00')          # je Slot ein Video → höchstens 3 pro Tag
MAX_AGE_H = 20                               # keine alten Meldungen nachschieben
SITE = 'https://terraworldnews.com'
TAGS = '#film #movies #cinema #filmfestival #planetearthfilmfestival #terraworldnews'
OUTRO = 'Planet Earth Filmfestival, July 2027 in Bayreuth, Germany. Presented by Terra World News.'
OBIT = re.compile(r'\\b(dies|died|dead at|has died|passed away|obituary|in memoriam|nachruf|gestorben)\\b', re.I)
BERLIN = zoneinfo.ZoneInfo('Europe/Berlin')


def title_graphic(it):
    im = it.get('img') or {}
    return im.get('f', '').endswith('-tg.webp') or str((im.get('alt') or {}).get('de', '')).startswith('Titelgrafik')


def is_obit(it):
    return bool(OBIT.search(it['id'].replace('-', ' ')) or OBIT.search(it['en']['t']) or OBIT.search(it.get('de', {}).get('t', '')))


def candidates(today):
    out = []
    for p in sorted(glob.glob(os.path.join(HERE, 'content', f'{today}*.json'))):
        try: d = json.load(open(p, encoding='utf-8'))
        except ValueError: continue
        for it in (d.get('items', []) if isinstance(d, dict) else d):
            if not isinstance(it, dict) or not isinstance(it.get('en'), dict): continue
            film = it.get('s') == 'film' or p.endswith('-film.json')
            en = it['en']
            if not (en.get('t') and en.get('d') and it.get('img')) or title_graphic(it): continue
            if not (film or (it.get('s') in ('kultur', 'welt', 'deutschland') and is_obit(it) and re.search(r'actor|actress|schauspieler|director|regisseur|film', json.dumps(en).lower()))): continue
            if not os.path.exists(os.path.join(HERE, 'static', it['img']['f'].lstrip('/'))): continue
            it = dict(it, date=it.get('date') or d.get('date') or today)
            out.append((0 if is_obit(it) else 1, it.get('time') or '00:00', it))   # Nachrufe zuerst, dann die neuesten
    out.sort(key=lambda x: (x[0], [-int(c) for c in x[1].split(':')]))
    return [x[2] for x in out]


def url(it):
    y, m, d = it['date'].split('-')
    return f"{SITE}/en/news/{y}/{m}/{d}/{it['id']}"


def caption(it):
    T, im = it['en'], it['img']
    cr = '' if im.get('own') else f"\n📷 Photo: {im.get('art') or 'Wikimedia Commons'} / Wikimedia Commons" + (f", {im['lic']}" if im.get('lic') else '')
    return (f"{T['t']}\n\n{T['d']}\n\nFull story: {url(it)}\n\n🎬 Planet Earth Filmfestival · July 19–24, 2027 · Bayreuth, Germany · planet-earth.net\n"
            f"Submit your film: https://filmfreeway.com/PlanetEarthFestival\nPresented by TERRA WORLD NEWS · Planet Earth Films LLC{cr}\n\n{TAGS}")


def fb_page(client):
    if os.environ.get('UPLOADPOST_PEF_FB_PAGE_ID'): return os.environ['UPLOADPOST_PEF_FB_PAGE_ID']
    try:
        r = client.get_facebook_pages(USER)
        for p in r.get('pages') or r.get('data') or []:
            if 'planet earth' in (p.get('name') or p.get('page_name') or '').lower(): return str(p.get('id') or p.get('page_id'))
        print('Facebook-Seiten (PEF):', json.dumps(r)[:400])
    except Exception as ex: print('Facebook-Seiten PEF nicht abrufbar:', ex)
    return None


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--dry', action='store_true'); a = ap.parse_args()
    if not os.path.exists(os.path.join(HERE, 'shorts', 'pef.enabled')) and not a.dry:
        print('Planet-Earth-Videos noch nicht eingeschaltet (shorts/pef.enabled fehlt)'); return
    if not os.environ.get('UPLOADPOST_API_KEY') and not a.dry: print('UPLOADPOST_API_KEY fehlt'); return
    global PLATFORMS   # welche Kanäle verbunden sind, steht in shorts/pef.enabled (eine Plattform pro Zeile)
    try:
        en = [l.strip() for l in open(os.path.join(HERE, 'shorts', 'pef.enabled')) if l.strip() and not l.startswith('#')]
        if en: PLATFORMS = [p for p in PLATFORMS if p in en]
    except FileNotFoundError: pass
    st = json.load(open(STATE)) if os.path.exists(STATE) else {'posted': {}}
    now = dt.datetime.now(dt.timezone.utc); nb = now.astimezone(BERLIN)
    today = nb.date().isoformat()
    yt_ok = (now.hour, now.minute) >= (8, 15) and now.hour < 12
    client = None
    if not a.dry:
        from upload_post import UploadPostClient
        client = UploadPostClient(os.environ['UPLOADPOST_API_KEY'])
    # 1) Ergebnisse früherer Uploads prüfen (YouTube-Fehler → nächstes Zeitfenster)
    for k, r in list(st['posted'].items())[-20:]:
        if client and r.get('request_id') and not r.get('checked'):
            try:
                s = client.get_status(r['request_id'])
                if str(s.get('status', '')).lower() in ('completed', 'finished', 'done', 'success', 'failed', 'error'):
                    r['checked'] = True
                    for x in s.get('results') or []:
                        print(' ', k, x.get('platform'), 'OK' if x.get('success') else 'FEHLER', x.get('post_url') or (x.get('error_message') or '')[:140])
                        if not x.get('success') and x.get('platform') == 'youtube' and r.get('yt_tries', 0) < 4: r['yt_wait'] = True
            except Exception as ex: print('Status PEF nicht abrufbar:', ex)
    import shorts
    page = fb_page(client) if client else None
    # 2) YouTube nachholen (im Zeitfenster), dann höchstens ein neues Video pro erreichtem Slot
    jobs = []
    if yt_ok:
        jobs += [(k, ['youtube']) for k, r in st['posted'].items() if r.get('yt_wait')][:3]
    due = sum(1 for s in SLOTS if nb.strftime('%H:%M') >= s)
    done_today = sum(1 for r in st['posted'].values() if r.get('day') == today)
    if done_today < due:
        for it in candidates(today):
            if it['id'] in st['posted']: continue
            t = dt.datetime.fromisoformat(f"{it['date']}T{it.get('time') or '00:00'}").replace(tzinfo=BERLIN)
            if (now - t).total_seconds() > MAX_AGE_H * 3600: continue
            jobs.append((it['id'], PLATFORMS if yt_ok else [p for p in PLATFORMS if p != 'youtube'])); break
    items = {it['id']: it for it in candidates(today)}
    # Einzelne ältere Film-Artikel von Hand nachreichen (Nedy 25.12.2026: Nachruf Clint Eastwood): IDs in shorts/pef.queue
    try: queue = [l.strip() for l in open(os.path.join(HERE, 'shorts', 'pef.queue')) if l.strip() and not l.startswith('#')]
    except FileNotFoundError: queue = []
    want = [q for q in queue if q not in st['posted'] or st['posted'][q].get('yt_wait')]
    if want:
        for p in sorted(glob.glob(os.path.join(HERE, 'content', '2*.json')))[-60:]:
            try: d = json.load(open(p, encoding='utf-8'))
            except ValueError: continue
            for it in (d.get('items', []) if isinstance(d, dict) else d):
                if isinstance(it, dict) and it.get('id') in want and isinstance(it.get('en'), dict):
                    items[it['id']] = dict(it, date=it.get('date') or d.get('date') or os.path.basename(p)[:10])
    for q in want:
        if q in items and q not in st['posted']: jobs.insert(0, (q, PLATFORMS if yt_ok else [x for x in PLATFORMS if x != 'youtube'])); break
    for k, plats in jobs:
        it = items.get(k) or next((x for x in candidates((nb - dt.timedelta(days=1)).date().isoformat()) if x['id'] == k), None)
        if not it: st['posted'].get(k, {}).pop('yt_wait', None); continue
        tmp = tempfile.mkdtemp()
        try:
            long = is_obit(it)
            text = shorts.speech(it, 'en', outro=OUTRO, long=long)
            voice = None if a.dry else shorts.tts_file(it, 'en', text=text)
            mp4 = shorts.render(it, 'en', os.path.join(tmp, 'pef.mp4'), voice, brand='pef', script=(text.rsplit(OUTRO, 1)[0].split('. ', 1)[-1] if long else None))
            if a.dry: print('DRY', it['en']['t'], plats, mp4, 'lang' if long else ''); continue
            cap = caption(it)
            kw = dict(description=cap, youtube_title=it['en']['t'][:100], youtube_description=cap, instagram_title=cap,
                      facebook_title=it['en']['t'], facebook_description=cap, tiktok_title=cap[:2200],
                      x_title=(it['en']['t'][:200] + ' ' + url(it)),
                      privacyStatus='public', categoryId='25', tags=['film', 'movies', 'cinema', 'film festival', 'Planet Earth Filmfestival', 'TERRA WORLD NEWS'],
                      privacy_level='PUBLIC_TO_EVERYONE', is_aigc=True, media_type='REELS', share_to_feed=True,
                      facebook_media_type='REELS', async_upload=True)
            if page: kw['facebook_page_id'] = page
            r = client.upload_video(mp4, title=it['en']['t'][:100], user=USER, platforms=plats, **kw)
            print('PEF hochgeladen:', it['en']['t'], plats, json.dumps(r)[:200])
            rec = st['posted'].setdefault(k, {})
            if plats == ['youtube']: rec.pop('yt_wait', None); rec['yt_tries'] = rec.get('yt_tries', 0) + 1
            else:
                rec.update(day=('extra-' + today) if k in queue else today, at=now.isoformat(timespec='minutes'))   # Nachgereichtes zählt nicht zu den 3 pro Tag
                if 'youtube' not in plats: rec['yt_wait'] = True
            rec.update(request_id=r.get('request_id')); rec.pop('checked', None)
        except Exception as ex:
            print('PEF Fehler bei', it['en']['t'], '–', str(ex)[:400])
            if plats != ['youtube']: st['posted'][k] = {'day': today, 'err': str(ex)[:300]}   # nicht endlos wiederholen
    st['posted'] = dict(list(st['posted'].items())[-300:])
    if not a.dry:
        os.makedirs(os.path.dirname(STATE), exist_ok=True); json.dump(st, open(STATE, 'w'), ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main()
