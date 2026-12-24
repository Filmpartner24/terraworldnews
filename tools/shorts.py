#!/usr/bin/env python3
"""TERRA-Kurzvideos (Nedy 24.12.2026): Hochformat 1080x1920 für YouTube Shorts, TikTok, Reels.
Pro Meldung: Artikelfoto mit langsamem Zoom, Rubrik, Schlagzeile, Kurztext in Abschnitten, Bildnachweis,
Abspann mit Logo und terraworldnews.com. Optional Sprecherstimme (ElevenLabs, wie Audio-Bulletin), sonst stumm.

  python3 tools/shorts.py --id <artikel-id> --lang de --out out.mp4 [--voice voice.mp3]
"""
import argparse, glob, json, os, re, subprocess, sys, tempfile, textwrap
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W, H, FPS = 1080, 1920, 30
RED = (200, 16, 30)
FONT_LAT = os.path.join(HERE, 'tools', 'fonts', 'Poppins-Bold.ttf')
FONT_CYR = [p for p in ('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', '/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf') if os.path.exists(p)]
FONT_CYR_R = [p for p in ('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', '/usr/share/fonts/dejavu/DejaVuSans.ttf') if os.path.exists(p)]
SEC = {'de': {'deutschland': 'DEUTSCHLAND', 'welt': 'WELT', 'bulgarien': 'BULGARIEN', 'europa': 'EUROPA', 'ki': 'WISSEN & TECHNIK', 'wirtschaft': 'WIRTSCHAFT',
              'leben': 'LEBEN', 'klima': 'KLIMA', 'energie': 'ENERGIE', 'kultur': 'KULTUR', 'sport': 'SPORT', 'film': 'FILM'},
       'en': {'deutschland': 'GERMANY', 'welt': 'WORLD', 'bulgarien': 'BULGARIA', 'europa': 'EUROPE', 'ki': 'SCIENCE & TECH', 'wirtschaft': 'BUSINESS',
              'leben': 'LIFE', 'klima': 'CLIMATE', 'energie': 'ENERGY', 'kultur': 'CULTURE', 'sport': 'SPORTS', 'film': 'FILM'},
       'bg': {'deutschland': 'ГЕРМАНИЯ', 'welt': 'СВЯТ', 'bulgarien': 'БЪЛГАРИЯ', 'europa': 'ЕВРОПА', 'ki': 'НАУКА И ТЕХНОЛОГИИ', 'wirtschaft': 'ИКОНОМИКА',
              'leben': 'ЖИВОТ', 'klima': 'КЛИМАТ', 'energie': 'ЕНЕРГИЯ', 'kultur': 'КУЛТУРА', 'sport': 'СПОРТ', 'film': 'КИНО'}}
MORE = {'de': 'Mehr auf', 'en': 'Full story at', 'bg': 'Още на'}
PHOTO = {'de': 'Foto', 'en': 'Photo', 'bg': 'Снимка'}

def font(size, lang, bold=True):
    if lang == 'bg':
        return ImageFont.truetype((FONT_CYR if bold else FONT_CYR_R or FONT_CYR)[0], size)
    return ImageFont.truetype(FONT_LAT, size)

def find(item_id):
    for f in sorted(glob.glob(os.path.join(HERE, 'content', '*.json')), reverse=True):
        try: d = json.load(open(f, encoding='utf-8'))
        except Exception: continue
        its = d['items'] if isinstance(d, dict) and 'items' in d else d if isinstance(d, list) else []
        for it in its:
            if isinstance(it, dict) and it.get('id') == item_id: return it
    sys.exit(f'Artikel {item_id} nicht gefunden')

def wrap(draw, text, fnt, width):
    words, lines, cur = text.split(), [], ''
    for w in words:
        t = (cur + ' ' + w).strip()
        if draw.textlength(t, font=fnt) <= width: cur = t
        else: lines.append(cur); cur = w
    if cur: lines.append(cur)
    return lines

def chunks(text, n_max=140):
    import re
    parts, cur = re.split(r'(?<=[.!?])\s+', text.strip()), ''
    out = []
    for p in parts:
        if len(cur) + len(p) < n_max: cur = (cur + ' ' + p).strip()
        else:
            if cur: out.append(cur)
            cur = p
    if cur: out.append(cur)
    return out[:3]

def cover(img, w, h):
    r = max(w / img.width, h / img.height)
    im = img.resize((int(img.width * r) + 1, int(img.height * r) + 1), Image.LANCZOS)
    x, y = (im.width - w) // 2, (im.height - h) // 2
    return im.crop((x, y, x + w, y + h))

def shadow_text(d, xy, text, fnt, fill=(255, 255, 255)):
    x, y = xy
    d.text((x + 3, y + 3), text, font=fnt, fill=(0, 0, 0))
    d.text((x, y), text, font=fnt, fill=fill)

OUTRO = {'de': 'Mehr auf terraworldnews.com.', 'en': 'More at terraworldnews.com.', 'bg': 'Още на terraworldnews.com.'}

def speech(it, lang, outro=None, long=False):
    """Sprechtext: genau Schlagzeile + Kurztext des Artikels (geprüfte Texte, keine neuen Fakten) + Hinweis auf die Website.
    long=True (Nachrufe, Planet Earth): zusätzlich die ersten Absätze des Artikels, bis etwa 2,5 Minuten Sprechzeit."""
    T = it[lang]
    dot = lambda s: s.strip() if s.strip()[-1:] in '.!?…' else s.strip() + '.'
    body = ''
    if long:
        for p in (T.get('body') or []):
            p = re.sub(r'<[^>]+>', '', p if isinstance(p, str) else str(p.get('t', '') if isinstance(p, dict) else '')).strip()
            if not p or len(body) + len(p) > 2100: continue
            body += ' ' + dot(p)
    return f"{dot(T['t'])} {dot(T['d'])}{body} {outro or OUTRO[lang]}"

def tts_file(it, lang, text=None):
    sys.path.insert(0, os.path.join(HERE, 'tools'))
    import audio_bulletin as ab
    dest = os.path.join(tempfile.mkdtemp(), 'voice.mp3')
    ab.tts(text or speech(it, lang), lang, dest)
    return dest

def media_seconds(path):
    """Dauer einer Audio-/Videodatei in Sekunden – mit ffprobe, sonst aus der Ausgabe von ffmpeg."""
    try:
        return float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', path], stderr=subprocess.DEVNULL).decode().strip())
    except Exception:
        pass
    r = subprocess.run(['ffmpeg', '-hide_banner', '-i', path, '-f', 'null', '-'], capture_output=True, text=True)
    ts = re.findall(r'time=(\d+):(\d+):(\d+(?:\.\d+)?)', r.stderr) or re.findall(r'Duration: (\d+):(\d+):(\d+(?:\.\d+)?)', r.stderr)
    if not ts: raise RuntimeError('Länge nicht messbar: ' + path)
    h, m, sec = ts[-1]
    return int(h) * 3600 + int(m) * 60 + float(sec)

BRAND_LOGO = {'fp24': 'fp24-video-logo.png', 'pef': 'pe-films-logo.png'}
GOLD = (168, 118, 22)

def render(it, lang, out, voice=None, seconds=None, img_path=None, brand=None, script=None):
    T = it[lang]
    src = img_path or os.path.join(HERE, 'static', it['img']['f'].lstrip('/'))
    photo = Image.open(src).convert('RGB')
    bg = cover(photo, W, H).filter(ImageFilter.GaussianBlur(40))
    bg = Image.blend(bg, Image.new('RGB', (W, H), (0, 0, 0)), 0.55)
    logo = Image.open(os.path.join(HERE, 'static', 'assets', 'terra-masthead5-master.png')).convert('RGBA')
    fp = None
    if brand in BRAND_LOGO:   # FilmPartner24 / Planet Earth Films (Nedy 24.12.2026): beide Logos – TWN und Partner
        fp = Image.open(os.path.join(HERE, 'static', 'assets', BRAND_LOGO[brand])).convert('RGBA')
        # beide Logos gleich hoch, oben und unten auf einer Linie (Nedy 24.12.2026)
        r_t, r_f = logo.height / logo.width, fp.width / fp.height
        tw = int((W - 50 - 40 - 40) / (1 + r_t * r_f)); th = int(tw * r_t)
        logo = logo.resize((tw, th), Image.LANCZOS)
        fp_big = fp
        fp = fp.resize((int(th * r_f), th), Image.LANCZOS)
    else:
        logo = logo.resize((760, int(logo.height * 760 / logo.width)), Image.LANCZOS)
    texts = chunks(script or T['d'])   # bei langen Videos (Nachrufe) läuft der ganze gesprochene Text mit
    dur = seconds or (4.0 + 4.5 * len(texts) + 3.0)
    if voice:
        # Länge richtet sich nach der Stimme (Nedy 24.12.2026: Videos wurden bei 16 s abgeschnitten, weil ffprobe fehlte).
        # Ohne messbare Stimmlänge wird kein Video gebaut – lieber keins als ein abgeschnittenes.
        vlen = media_seconds(voice)
        dur = max(16.0, dur, vlen + 0.6 + 2.0)
    n = int(dur * FPS)
    end_at = dur - 3.0
    seg = (end_at - 4.0) / max(1, len(texts))
    f_sec, f_head, f_txt, f_small, f_url = font(38, lang), font(68, lang), font(48, lang), font(26, lang, False), font(46, lang)
    sec = SEC.get(lang, {}).get(it.get('s'), '')
    credit = 'TERRA WORLD NEWS' if it['img'].get('own') else f"{PHOTO[lang]}: {it['img'].get('art', 'Wikimedia Commons')} / Wikimedia Commons" + (f", {it['img']['lic']}" if it['img'].get('lic') else '')
    tmp = tempfile.mkdtemp()
    PH = 720   # Bildbereich oben
    end_card = None
    for i in range(n):
        t = i / FPS
        fr = bg.copy()
        d = ImageDraw.Draw(fr)
        if t < end_at:
            z = 1.0 + 0.08 * (t / end_at)   # langsamer Zoom
            pw, ph = int(W * z), int(PH * z)
            ph_img = cover(photo, pw, ph)
            ph_img = ph_img.crop(((pw - W) // 2, (ph - PH) // 2, (pw - W) // 2 + W, (ph - PH) // 2 + PH))
            fr.paste(ph_img, (0, 300))
            d.rectangle((0, 300 + PH, W, 300 + PH + 10), fill=RED)
            d.rectangle((0, 0, W, 300), fill=(255, 255, 255))   # weißer Kopf, damit das schwarze TERRA lesbar ist
            if fp:
                fr.paste(logo, (50, (300 - logo.height) // 2), logo)
                fr.paste(fp, (W - fp.width - 40, (300 - logo.height) // 2), fp)
            else:
                fr.paste(logo, ((W - logo.width) // 2, 50), logo)
            if sec:
                tw = d.textlength(sec, font=f_sec)
                d.rectangle((60, 1050, 60 + tw + 40, 1110), fill=RED)
                d.text((80, 1056), sec, font=f_sec, fill=(255, 255, 255))
            y = 1140
            for line in wrap(d, T['t'], f_head, W - 120)[:4]:
                shadow_text(d, (60, y), line, f_head); y += 84
            k = min(len(texts) - 1, int(max(0, t - 4.0) // seg)) if t >= 4.0 else -1
            if k >= 0:
                y += 30
                for line in wrap(d, texts[k], f_txt, W - 120)[:5]:
                    shadow_text(d, (60, y), line, f_txt, (235, 235, 235)); y += 64
            for j, line in enumerate(wrap(d, credit, f_small, W - 120)[:2]):
                d.text((60, H - 120 + j * 34), line, font=f_small, fill=(190, 190, 190))
        else:
            fr = Image.new('RGB', (W, H), (255, 255, 255))
            d = ImageDraw.Draw(fr)
            if brand == 'pef':   # Abspann Planet Earth: Festival-Werbung, präsentiert von TERRA WORLD NEWS (Nedy 24.12.2026)
                if end_card is None:
                    ec = Image.new('RGB', (W, H), (255, 255, 255)); de = ImageDraw.Draw(ec)
                    fl = Image.open(os.path.join(HERE, 'static', 'assets', 'pe-festival-logo.png')).convert('RGBA')
                    fl = fl.resize((900, int(fl.height * 900 / fl.width)), Image.LANCZOS)
                    ec.paste(fl, ((W - fl.width) // 2, 230), fl)
                    y0 = 230 + fl.height + 50
                    for txt, fnt, col, dy in (('JULY 19–24, 2027', f_url, GOLD, 70), ('BAYREUTH, GERMANY & PLOVDIV, BULGARIA', f_sec, (60, 60, 60), 70),
                                              ('planet-earth.net', f_url, GOLD, 130), ('presented by', f_sec, (90, 90, 90), 60)):
                        de.text(((W - de.textlength(txt, font=fnt)) / 2, y0), txt, font=fnt, fill=col); y0 += dy
                    tl = logo.resize((620, int(logo.height * 620 / logo.width)), Image.LANCZOS)
                    ec.paste(tl, ((W - tl.width) // 2, y0), tl); y0 += tl.height + 20
                    u = 'terraworldnews.com'; de.text(((W - de.textlength(u, font=f_txt)) / 2, y0), u, font=f_txt, fill=RED)
                    c = 'Planet Earth Films LLC'; de.text(((W - de.textlength(c, font=f_sec)) / 2, H - 150), c, font=f_sec, fill=(110, 110, 110))
                    end_card = ec
                fr = end_card
                fr.save(os.path.join(tmp, f'{i:05d}.jpg'), quality=90); continue
            big = logo.resize((960, int(logo.height * 960 / logo.width)), Image.LANCZOS)
            fr.paste(big, ((W - big.width) // 2, 640 if not fp else 420), big)
            if fp:
                fb = fp_big.resize((int(fp_big.width * 300 / fp_big.height), 300), Image.LANCZOS)
                fr.paste(fb, ((W - fb.width) // 2, 1300), fb)
                h2 = 'filmpartner24.com'
                d.text(((W - d.textlength(h2, font=f_url)) / 2, 1630), h2, font=f_url, fill=RED)
            m = MORE[lang]
            ty = 1000 if not fp else 780
            d.text(((W - d.textlength(m, font=f_txt)) / 2, ty), m, font=f_txt, fill=(40, 40, 40))
            u = 'terraworldnews.com'
            d.text(((W - d.textlength(u, font=f_url)) / 2, ty + 80), u, font=f_url, fill=RED)
        fr.save(os.path.join(tmp, f'{i:05d}.jpg'), quality=90)
    # Ton: nur Stimme (ab 0,6 s), keine Musik (Nedy 24.12.2026: „alle ohne Musik, nur Sprache“)
    cmd = ['ffmpeg', '-y', '-loglevel', 'error', '-framerate', str(FPS), '-i', os.path.join(tmp, '%05d.jpg')]
    if voice:
        cmd += ['-i', voice, '-filter_complex', f'[1:a]adelay=600|600,apad,atrim=0:{dur:.2f}[a]', '-map', '0:v', '-map', '[a]']
    else:
        cmd += ['-f', 'lavfi', '-i', 'anullsrc=r=44100:cl=stereo', '-map', '0:v', '-map', '1:a']
    cmd += ['-t', f'{dur:.2f}', '-c:a', 'aac', '-b:a', '160k', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', out]
    subprocess.check_call(cmd)
    if voice:   # Endkontrolle: Stimme muss vollständig drin sein, sonst kein Upload
        got = media_seconds(out)
        if got + 0.05 < vlen + 0.6 + 0.8: raise RuntimeError(f'Video zu kurz ({got:.1f} s) für die Stimme ({vlen:.1f} s)')
    return out

if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--id', required=True); ap.add_argument('--lang', default='de'); ap.add_argument('--out', required=True)
    ap.add_argument('--voice'); ap.add_argument('--seconds', type=float)
    ap.add_argument('--tts', action='store_true', help='Stimme über ElevenLabs erzeugen (ELEVENLABS_API_KEY)')
    ap.add_argument('--brand', default='', help="'fp24' oder 'pef' (Planet Earth Films)")
    a = ap.parse_args()
    it = find(a.id)
    text, script = None, None
    if a.brand == 'pef':   # Vorschau genau wie im Planet-Earth-Betrieb (Festival-Schluss, Nachrufe lang)
        sys.path.insert(0, os.path.join(HERE, 'tools')); import shorts_pef as pe
        lng = pe.is_obit(it); text = speech(it, a.lang, outro=pe.OUTRO, long=lng)
        script = text.rsplit(pe.OUTRO, 1)[0].split('. ', 1)[-1] if lng else None
    if a.tts and not a.voice:
        print(len(text or speech(it, a.lang)), 'Zeichen')
        a.voice = tts_file(it, a.lang, text=text)
    print(render(it, a.lang, a.out, a.voice, a.seconds, brand=a.brand or None, script=script))
