#!/usr/bin/env python3
"""Artikelfotos (static/assets/news) über Cloudflare R2 ausliefern (Nedy 03.12.2026).

Hintergrund: Cloudflare Pages erlaubt höchstens 20.000 Dateien je Veröffentlichung; allein die Fotos
sind ~14.000. Die Fotos bleiben im Repo (Quelle, Aufgaben prüfen weiter static<img.f>), werden aber
zusätzlich in den R2-Bucket twn-bilder kopiert und von https://bilder.terraworldnews.com ausgeliefert.

Aufruf in der GitHub Action NACH build.py (erwartet out/):
  1. Neue/geänderte Fotos nach R2 hochladen (aws s3 sync, nur Unterschiede).
  2. Prüfen: JEDE lokale Fotodatei liegt mit gleicher Größe in R2, und Stichproben sind über
     https://bilder.terraworldnews.com abrufbar.
  3. Nur wenn beides stimmt: out/assets/news aus dem Webseiten-Paket nehmen, Bildadressen in
     out/ auf bilder.terraworldnews.com umschreiben und eine Weiterleitung für alte Adressen setzen.
  Schlägt etwas fehl, bleibt das Paket wie bisher (Fotos im Paket) – die Seite geht trotzdem online.
Benötigt die Secrets R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY, R2_ACCOUNT_ID; fehlen sie, passiert nichts.
"""
import os, sys, random, subprocess, urllib.request

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(HERE, 'static', 'assets', 'news')
OUT = os.path.join(HERE, 'out')
BUCKET = os.environ.get('R2_BUCKET', 'twn-bilder')
HOST = os.environ.get('R2_PUBLIC_HOST', 'bilder.terraworldnews.com')
PREFIX = 'assets/news'


def log(*a):
    print('[r2]', *a, flush=True)


def aws(args, capture=False):
    env = dict(os.environ,
               AWS_ACCESS_KEY_ID=os.environ['R2_ACCESS_KEY_ID'],
               AWS_SECRET_ACCESS_KEY=os.environ['R2_SECRET_ACCESS_KEY'],
               AWS_DEFAULT_REGION='auto',
               AWS_REQUEST_CHECKSUM_CALCULATION='when_required',
               AWS_RESPONSE_CHECKSUM_VALIDATION='when_required')
    endpoint = f"https://{os.environ['R2_ACCOUNT_ID']}.r2.cloudflarestorage.com"
    cmd = ['aws', '--endpoint-url', endpoint] + args
    r = subprocess.run(cmd, env=env, text=True, capture_output=capture)
    if r.returncode != 0:
        raise RuntimeError(f"aws {' '.join(args[:3])} fehlgeschlagen: {(r.stderr or '')[-500:]}")
    return r.stdout if capture else ''


def local_files():
    files = {}
    for root, _, names in os.walk(SRC):
        for n in names:
            p = os.path.join(root, n)
            files[PREFIX + '/' + os.path.relpath(p, SRC).replace(os.sep, '/')] = os.path.getsize(p)
    return files


def remote_files():
    files = {}
    out = aws(['s3', 'ls', f's3://{BUCKET}/{PREFIX}/', '--recursive'], capture=True)
    for line in out.splitlines():
        parts = line.split(None, 3)   # Datum Zeit Größe Schlüssel
        if len(parts) == 4 and parts[2].isdigit():
            files[parts[3]] = int(parts[2])
    return files


def public_ok(keys):
    for k in keys:
        url = f'https://{HOST}/{k}'
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'TWN-R2-Check/1.0'}), timeout=30) as r:
                ct = r.headers.get('Content-Type', '')
                if r.status != 200 or not ct.startswith('image/'):
                    log('Stichprobe fehlgeschlagen:', url, r.status, ct)
                    return False
        except Exception as ex:
            log('Stichprobe nicht erreichbar:', url, ex)
            return False
    return True


def switch_output():
    import shutil
    shutil.rmtree(os.path.join(OUT, 'assets', 'news'), ignore_errors=True)   # build.py kopiert sie seit 03.12. gar nicht mehr
    base = f'https://{HOST}/{PREFIX}/'
    ebase = base.replace('/', '\\/')
    repl = [('https:\\/\\/terraworldnews.com\\/assets\\/news\\/', ebase),
            ('https:\\/\\/www.terraworldnews.com\\/assets\\/news\\/', ebase),
            ('https://terraworldnews.com/assets/news/', base),
            ('https://www.terraworldnews.com/assets/news/', base),
            ('"/assets/news/', '"' + base), ("'/assets/news/", "'" + base),
            ('(/assets/news/', '(' + base), ('=/assets/news/', '=' + base),
            (' /assets/news/', ' ' + base), (',/assets/news/', ',' + base),
            ('"\\/assets\\/news\\/', '"' + ebase)]
    changed = 0
    for root, _, names in os.walk(OUT):
        for n in names:
            if not n.endswith(('.html', '.js', '.json', '.xml', '.css', '.webmanifest')):
                continue
            p = os.path.join(root, n)
            try:
                s = open(p, encoding='utf-8').read()
            except UnicodeDecodeError:
                continue
            if 'assets' not in s:
                continue
            t = s
            for a, b in repl:
                t = t.replace(a, b)
            if t != s:
                open(p, 'w', encoding='utf-8').write(t)
                changed += 1
    red = os.path.join(OUT, '_redirects')
    rule = f'/assets/news/* https://{HOST}/{PREFIX}/:splat 301\n'
    old = open(red, encoding='utf-8').read() if os.path.exists(red) else ''
    open(red, 'w', encoding='utf-8').write(rule + old)
    log(f'Umgestellt: {changed} Dateien umgeschrieben, Fotos aus dem Paket genommen, Weiterleitung gesetzt.')


FILE_LIMIT = 19500   # wie build.py (Cloudflare: 20.000 Dateien je Veröffentlichung)


def fallback(reason):
    """R2 nicht nutzbar: Fotos wieder ins Paket legen – die neuesten zuerst, nur so viele, wie unter die
    Dateigrenze passen. So geht die Seite trotzdem online (ältere Fotos fehlen dann vorübergehend)."""
    import shutil
    dst = os.path.join(OUT, 'assets', 'news')
    if os.path.isdir(dst):
        return   # Fotos liegen schon im Paket (ohne R2 gebaut)
    n = sum(len(f) for _, _, f in os.walk(OUT))
    budget = FILE_LIMIT - n
    days = sorted((d for d in os.listdir(SRC) if os.path.isdir(os.path.join(SRC, d))), reverse=True)
    copied = 0
    for d in days:
        files = os.listdir(os.path.join(SRC, d))
        if copied + len(files) > budget:
            break
        shutil.copytree(os.path.join(SRC, d), os.path.join(dst, d))
        copied += len(files)
    for f in os.listdir(SRC):   # lose Dateien direkt in assets/news
        p = os.path.join(SRC, f)
        if os.path.isfile(p) and copied < budget:
            os.makedirs(dst, exist_ok=True); shutil.copy(p, dst); copied += 1
    total = sum(len(f) for _, _, f in os.walk(SRC))
    log(f'::warning::NOTBETRIEB ({reason}): {copied} von {total} Fotos ins Paket gelegt (neueste zuerst), ältere fehlen bis R2 wieder geht.')


def main():
    if not all(os.environ.get(k) for k in ('R2_ACCESS_KEY_ID', 'R2_SECRET_ACCESS_KEY', 'R2_ACCOUNT_ID')):
        log('R2-Secrets fehlen – Fotos bleiben im Paket.')
        return 0
    if not os.path.isdir(OUT):
        log('out/ fehlt – erst build.py ausführen.')
        return 1
    try:
        aws(['s3', 'sync', SRC, f's3://{BUCKET}/{PREFIX}', '--size-only', '--only-show-errors',
             '--cache-control', 'public, max-age=31536000, immutable'])
        loc, rem = local_files(), remote_files()
    except Exception as ex:
        log('R2-Upload/Abfrage fehlgeschlagen:', ex)
        fallback('R2 nicht erreichbar')
        return 0
    missing = [k for k, size in loc.items() if rem.get(k) != size]
    log(f'lokal {len(loc)} Fotos, in R2 {len(rem)}, fehlend/abweichend {len(missing)}')
    if missing:
        log('Nicht alle Fotos in R2. Beispiele:', missing[:5])
        fallback(f'{len(missing)} Fotos fehlen in R2')
        return 0
    sample = random.sample(sorted(loc), min(5, len(loc)))
    if not public_ok(sample):
        fallback('bilder.terraworldnews.com liefert nicht aus')
        return 0
    switch_output()
    return 0


if __name__ == '__main__':
    sys.exit(main())
