#!/usr/bin/env python3
"""Instagram nimmt über IFTTT nur JPEG-Bilder an (Nedy 23.12.2026).
Läuft nach build.py: wandelt die WebP-Bilder in out/*/social.xml in JPEG (1080 px breit, out/assets/social/)
und schreibt die enclosure-URLs um. Fehlt ein Bild, bleibt der Eintrag unverändert."""
import glob, hashlib, os, re
from PIL import Image

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'out')
DST = os.path.join(OUT, 'assets', 'social')
SITE = 'https://terraworldnews.com'
done = {}

def jpg(path):
    if path in done: return done[path]
    src = os.path.join(OUT, path.lstrip('/'))
    if not os.path.exists(src): src = os.path.join(OUT, '..', 'static', path.lstrip('/'))
    if not os.path.exists(src): done[path] = None; return None
    name = hashlib.sha1(path.encode()).hexdigest()[:16] + '.jpg'
    os.makedirs(DST, exist_ok=True)
    im = Image.open(src).convert('RGB')
    if im.width > 1080: im = im.resize((1080, round(im.height * 1080 / im.width)), Image.LANCZOS)
    im.save(os.path.join(DST, name), 'JPEG', quality=86, optimize=True, progressive=True)
    done[path] = '/assets/social/' + name
    return done[path]

def fix(m):
    p = m.group(1)
    if not p.endswith('.webp'): return m.group(0)
    j = jpg(p)
    return f'<enclosure url="{SITE}{j}" type="image/jpeg"' if j else m.group(0)

n = 0
for f in glob.glob(os.path.join(OUT, '**', 'social*.xml'), recursive=True):
    s = open(f, encoding='utf-8').read()
    t = re.sub(r'<enclosure url="' + re.escape(SITE) + r'([^"]+)" type="image/webp"', fix, s)
    if t != s: open(f, 'w', encoding='utf-8').write(t); n += 1
print(f'social_jpg: {sum(1 for v in done.values() if v)} JPEG, {n} Feeds')
