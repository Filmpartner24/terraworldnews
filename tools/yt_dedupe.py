#!/usr/bin/env python3
"""Einmalig (Nedy 02.01.2027, „ok“): doppelte YouTube-Shorts vom 02.01. löschen – jeweils die zweite Kopie
aus dem Lauf 08:32–08:36 UTC. Sicherheitsprüfung: gelöscht wird nur, wenn die Status-Abfrage genau ein
YouTube-Video liefert; vorher und nachher wird alles protokolliert."""
import json, os, sys
from upload_post import UploadPostClient

JOBS = [('default', 'f0b619b9f6164116adcf623b03c47ede'), ('default', 'a9d77d4d33704242a6c04eed983a562d'),
        ('default', 'e8a02c300706455ea07d10be844aaac1'), ('default', 'c35bfe3293754e5eb9ad4c2be3989632'),
        ('Filmpartner24', 'c9ae7af9448e4897ae688c1e8aa1b1bd'), ('Filmpartner24', '2e8217d5a6d142858329b80cd2ab9ac6'),
        ('Filmpartner24', 'd3521ba7e2ab4673bdef2c66e521f5d7'), ('PlanetEarthFilms', 'ef06a65280714b158d089d9d02797ae5'),
        ('PlanetEarthFilms', '0f25c4b5d4f64ef7af072f3085b59035'), ('PlanetEarthFilms', '53a9593497124ad4a7653e8f42d60386')]

c = UploadPostClient(os.environ['UPLOADPOST_API_KEY'])
ok = 0
for user, rid in JOBS:
    try:
        s = c.get_status(rid)
        yt = [x for x in s.get('results') or [] if x.get('platform') == 'youtube' and x.get('success')]
        if len(yt) != 1:
            print('ÜBERSPRUNGEN', user, rid, json.dumps(s)[:300]); continue
        pid = yt[0].get('platform_post_id') or (yt[0].get('post_url') or '').rsplit('=', 1)[-1]
        print('Lösche', user, yt[0].get('post_url'), yt[0].get('post_title'))
        r = c.unpublish_post(user, 'youtube', pid)
        print('  →', json.dumps(r)[:200]); ok += 1
    except Exception as ex:
        print('FEHLER', user, rid, str(ex)[:300])
print(f'{ok} von {len(JOBS)} gelöscht')
