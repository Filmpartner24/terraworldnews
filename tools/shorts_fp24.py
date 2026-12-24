#!/usr/bin/env python3
"""Deutsche Kurzvideos für FilmPartner24 (Nedy 24.12.2026).

3 Videos pro Tag (Zeitfenster 08:00, 13:00, 18:00 Berliner Zeit), nur Deutschland-Themen der TWN-Tagesausgabe
und der Breaking News, deutsche Stimme, echtes Foto, beide Logos (TERRA WORLD NEWS + FilmPartner24),
am Ende „Mehr auf terraworldnews.com“. Hochgeladen über das Upload-Post-Profil „filmpartner24“
auf YouTube (@FilmPartner24), TikTok, Instagram und die Facebook-Seite FilmPartner24.
YouTube nur 08:15–12:00 UTC (gemeinsames Upload-Post-Kontingent), sonst am nächsten Vormittag.
Gemerkt wird in shorts/fp24.json.   python3 tools/shorts_fp24.py [--dry]
"""
import argparse, datetime as dt, glob, json, os, sys, tempfile, zoneinfo

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, 'tools'))
STATE = os.path.join(HERE, 'shorts', 'fp24.json')
USER = os.environ.get('UPLOADPOST_FP24_USER', 'Filmpartner24')
PLATFORMS = ['youtube', 'tiktok', 'instagram', 'facebook', 'bluesky']   # Bluesky seit 25.12.2026 (Nedy)
SLOTS = ('08:00', '13:00', '18:00')          # je Slot ein Video → höchstens 3 pro Tag
MAX_AGE_H = 14                               # keine alten Meldungen nachschieben
SITE = 'https://terraworldnews.com'
TAGS = '#nachrichten #deutschland #news #terraworldnews #filmpartner24'
BERLIN = zoneinfo.ZoneInfo('Europe/Berlin')


def title_graphic(it):
    im = it.get('img') or {}
    return im.get('f', '').endswith('-tg.webp') or str((im.get('alt') or {}).get('de', '')).startswith('Titelgrafik')


def candidates(today):
    out = []
    for f in (f'{today}.json', f'{today}-breaking.json'):
        p = os.path.join(HERE, 'content', f)
        if not os.path.exists(p): continue
        d = json.load(open(p, encoding='utf-8'))
        for it in (d.get('items', []) if isinstance(d, dict) else d):
            if not isinstance(it, dict) or it.get('s') != 'deutschland': continue
            de = it.get('de') or {}
            if not (de.get('t') and de.get('d') and it.get('img')) or title_graphic(it): continue
            if not os.path.exists(os.path.join(HERE, 'static', it['img']['f'].lstrip('/'))): continue
            it = dict(it, date=it.get('date') or d.get('date') or today)
            # Breaking (pos 1) und Aufmacher zuerst, dann die neuesten
            prio = 0 if (it.get('brk') or 'breaking' in f) and it.get('pos') in (1, None) else (1 if it.get('lead') or it.get('ex') else 2)
            out.append((prio, it.get('time') or '00:00', it))
    out.sort(key=lambda x: (x[0], [-int(c) for c in x[1].split(':')]))
    return [x[2] for x in out]


def url(it):
    y, m, d = it['date'].split('-')
    return f"{SITE}/de/nachrichten/{y}/{m}/{d}/{it['id']}"


def caption(it):
    T, im = it['de'], it['img']
    cr = '' if im.get('own') else f"\n📷 Foto: {im.get('art') or 'Wikimedia Commons'} / Wikimedia Commons" + (f", {im['lic']}" if im.get('lic') else '')
    return f"{T['t']}\n\n{T['d']}\n\nGanzer Artikel: {url(it)}\nTERRA WORLD NEWS · präsentiert von FilmPartner24{cr}\n\n{TAGS}"


def fb_page(client):
    if os.environ.get('UPLOADPOST_FP24_FB_PAGE_ID'): return os.environ['UPLOADPOST_FP24_FB_PAGE_ID']
    try:
        r = client.get_facebook_pages(USER)
        for p in r.get('pages') or r.get('data') or []:
            if 'filmpartner' in (p.get('name') or p.get('page_name') or '').lower(): return str(p.get('id') or p.get('page_id'))
        print('Facebook-Seiten (FP24):', json.dumps(r)[:400])
    except Exception as ex: print('Facebook-Seiten FP24 nicht abrufbar:', ex)
    return None


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--dry', action='store_true'); a = ap.parse_args()
    if not os.path.exists(os.path.join(HERE, 'shorts', 'fp24.enabled')) and not a.dry:
        print('FilmPartner24-Videos noch nicht eingeschaltet (shorts/fp24.enabled fehlt)'); return
    if not os.environ.get('UPLOADPOST_API_KEY') and not a.dry: print('UPLOADPOST_API_KEY fehlt'); return
    global PLATFORMS   # welche Kanäle verbunden sind, steht in shorts/fp24.enabled (eine Plattform pro Zeile)
    try:
        en = [l.strip() for l in open(os.path.join(HERE, 'shorts', 'fp24.enabled')) if l.strip() and not l.startswith('#')]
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
            except Exception as ex: print('Status FP24 nicht abrufbar:', ex)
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
    for k, plats in jobs:
        it = items.get(k) or next((x for x in candidates((nb - dt.timedelta(days=1)).date().isoformat()) if x['id'] == k), None)
        if not it: st['posted'].get(k, {}).pop('yt_wait', None); continue
        tmp = tempfile.mkdtemp()
        try:
            voice = None if a.dry else shorts.tts_file(it, 'de')
            mp4 = shorts.render(it, 'de', os.path.join(tmp, 'fp24.mp4'), voice, brand='fp24')
            if a.dry: print('DRY', it['de']['t'], plats, mp4); continue
            cap = caption(it)
            kw = dict(description=cap, youtube_title=it['de']['t'][:100], youtube_description=cap, instagram_title=cap,
                      facebook_title=it['de']['t'], facebook_description=cap, tiktok_title=cap[:2200],
                      privacyStatus='public', categoryId='25', tags=['Nachrichten', 'Deutschland', 'TERRA WORLD NEWS', 'FilmPartner24'],
                      privacy_level='PUBLIC_TO_EVERYONE', is_aigc=True, media_type='REELS', share_to_feed=True,
                      facebook_media_type='REELS', async_upload=True,
                      bluesky_title=(it['de']['t'][:200] + ' ' + url(it))[:300], bluesky_langs='de')
            if page: kw['facebook_page_id'] = page
            r = client.upload_video(mp4, title=it['de']['t'][:100], user=USER, platforms=plats, **kw)
            print('FP24 hochgeladen:', it['de']['t'], plats, json.dumps(r)[:200])
            rec = st['posted'].setdefault(k, {})
            if plats == ['youtube']: rec.pop('yt_wait', None); rec['yt_tries'] = rec.get('yt_tries', 0) + 1
            else:
                rec.update(day=today, at=now.isoformat(timespec='minutes'))
                if 'youtube' not in plats: rec['yt_wait'] = True
            rec.update(request_id=r.get('request_id')); rec.pop('checked', None)
        except Exception as ex:
            print('FP24 Fehler bei', it['de']['t'], '–', str(ex)[:400])
            if plats != ['youtube']: st['posted'][k] = {'day': today, 'err': str(ex)[:300]}   # nicht endlos wiederholen
    # 3) Bluesky: zusätzlich deutsche Deutschland-Artikel als Link-Beitrag (Nedy 25.12.2026: „auch Artikel“)
    #    höchstens 1 pro Lauf, 12 pro Tag, 7–22 Uhr, mindestens 40 Minuten Abstand; Artikel mit Video werden nicht doppelt gepostet
    if 'bluesky' in PLATFORMS and client and 7 <= nb.hour < 22:
        arts = st.setdefault('arts', {})
        n_today = sum(1 for r in arts.values() if r.get('day') == today)
        last = max([r.get('at', '') for r in arts.values()] or [''])
        gap_ok = not last or (now - dt.datetime.fromisoformat(last)).total_seconds() > 40 * 60
        if n_today < 12 and gap_ok:
            for it in candidates(today):
                if it['id'] in arts or it['id'] in st['posted']: continue
                t = dt.datetime.fromisoformat(f"{it['date']}T{it.get('time') or '00:00'}").replace(tzinfo=BERLIN)
                if (now - t).total_seconds() > 8 * 3600: continue
                T = it['de']; txt = T['t'].strip()
                rest = 295 - len(txt) - 2
                if rest > 40: txt += '\n\n' + (T['d'].strip() if len(T['d'].strip()) <= rest else T['d'].strip()[:rest - 1].rsplit(' ', 1)[0] + '…')
                try:
                    r = client.upload_text(title=txt, user=USER, platforms=['bluesky'], bluesky_link_url=url(it), bluesky_langs='de')
                    print('FP24 Bluesky-Artikel:', T['t'], json.dumps(r)[:160])
                    arts[it['id']] = {'day': today, 'at': now.isoformat(timespec='minutes'), 'request_id': r.get('request_id')}
                except Exception as ex:
                    print('FP24 Bluesky-Artikel Fehler:', T['t'], str(ex)[:300]); arts[it['id']] = {'day': today, 'at': now.isoformat(timespec='minutes'), 'err': str(ex)[:200]}
                break
        st['arts'] = dict(list(arts.items())[-300:])
    st['posted'] = dict(list(st['posted'].items())[-300:])
    if not a.dry:
        os.makedirs(os.path.dirname(STATE), exist_ok=True); json.dump(st, open(STATE, 'w'), ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main()
