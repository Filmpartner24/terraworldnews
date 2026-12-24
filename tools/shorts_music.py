#!/usr/bin/env python3
"""Leise, selbst erzeugte Hintergrundmusik für die Kurzvideos (Nedy 24.12.2026) – keine fremden Rechte.
Ruhige Akkordflächen (Pad) mit weichem Puls, 4 Varianten. Ergebnis: tools/shorts_music/music-<n>.m4a (je 60 s).
  python3 tools/shorts_music.py
"""
import math, os, struct, subprocess, tempfile, wave

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SR = 44100
LEN = 60.0
# Akkordfolgen (Frequenzen der Grundtöne in Hz), je 4 Takte à 3,75 s
NOTE = lambda n: 440.0 * 2 ** ((n - 69) / 12)
PROG = [
    [(57, 60, 64), (53, 57, 60), (48, 52, 55), (55, 59, 62)],   # Am F C G
    [(50, 53, 57), (46, 50, 53), (48, 52, 55), (45, 48, 52)],   # Dm Bb C Am
    [(48, 52, 55), (55, 59, 62), (57, 60, 64), (53, 57, 60)],   # C G Am F
    [(52, 55, 59), (48, 52, 55), (55, 59, 62), (50, 54, 57)],   # Em C G D
]

def render(prog, path):
    n = int(SR * LEN)
    bar = 3.75
    out = []
    for i in range(n):
        t = i / SR
        k = int(t // bar) % len(prog)
        pos = (t % bar) / bar
        env = min(1.0, pos * 6) * min(1.0, (1 - pos) * 6)          # weiche Übergänge
        s = 0.0
        for j, m in enumerate(prog[k]):
            f = NOTE(m)
            s += 0.22 * math.sin(2 * math.pi * f * t + j) + 0.06 * math.sin(2 * math.pi * f * 2 * t)
        bass = 0.25 * math.sin(2 * math.pi * NOTE(prog[k][0] - 12) * t)
        pulse = 0.5 + 0.5 * math.sin(2 * math.pi * (t * 2.0))          # sanfter Puls (120 bpm)
        v = (s * env * (0.8 + 0.2 * pulse) + bass * env) * 0.35
        g = min(1.0, t / 2.0, (LEN - t) / 2.0)                       # Ein-/Ausblenden
        out.append(int(max(-1, min(1, v * g)) * 32767))
    tmp = tempfile.mktemp(suffix='.wav')
    with wave.open(tmp, 'w') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(struct.pack(f'<{len(out)}h', *out))
    subprocess.check_call(['ffmpeg', '-y', '-loglevel', 'error', '-i', tmp, '-af', 'lowpass=f=2500,aecho=0.8:0.7:60:0.25',
                           '-ac', '2', '-c:a', 'aac', '-b:a', '96k', path])
    os.remove(tmp)

if __name__ == '__main__':
    d = os.path.join(HERE, 'tools', 'shorts_music')
    os.makedirs(d, exist_ok=True)
    for i, p in enumerate(PROG):
        render(p, os.path.join(d, f'music-{i + 1}.m4a'))
        print('music', i + 1)
