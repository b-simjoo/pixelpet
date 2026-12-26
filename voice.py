"""The cat's voice, made here instead of recorded: purring, mews, trills, a yawn, a small hiss. All of it soft."""
import array
import io
import math
import random
import wave
from functools import lru_cache

RATE = 22050
BLOCK = 32
BREATHS = ((1.0, 25.5, 0.7), (1.4, 22.5, 1.0)) * 2     # of the purr: seconds, beats per second, loudness
# name -> how many different ones there are
VARIANTS = {"mew": 4, "meow": 3, "trill": 3, "giggle": 2, "yawn": 1, "hiss": 1, "purr": 1}


def _wav(out, peak):
    top = max(map(abs, out)) or 1
    data = array.array("h", (int(32767 * peak * v / top) for v in out))
    f = io.BytesIO()
    with wave.open(f, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(data.tobytes())
    return f.getvalue()


def _at(points, u):
    """Smoothly between (place 0..1, value...) points."""
    for a, b in zip(points, points[1:]):
        if u <= b[0]:
            k = max(0.0, (u - a[0]) / (b[0] - a[0]))
            k = k * k * (3 - 2 * k)
            return [p + (q - p) * k for p, q in zip(a[1:], b[1:])]
    return list(points[-1][1:])


def _call(r, secs, pitch, mouth, loud, breath=0.03, flutter=0.0):
    """One cry: the pitch, the two resonances of the mouth and the loudness along the way."""
    out, phase, air, old = [], 0.0, 0.0, []
    n = int(secs * RATE / BLOCK)
    for i in range(n):
        u, t = i / n, i * BLOCK / RATE
        f0 = _at(pitch, u)[0] * (1 + 0.012 * math.sin(2 * math.pi * 6.5 * t))
        f1, f2 = _at(mouth, u)
        level = _at(loud, u)[0] * (1 - flutter * (0.5 + 0.5 * math.cos(2 * math.pi * 24 * t)))
        new = []
        for h in range(1, int(5500 / f0) + 1):
            f = h * f0
            new.append(level * (0.12 + 1 / (1 + ((f - f1) / 260) ** 2) + 0.45 / (1 + ((f - f2) / 380) ** 2)) / h ** 0.9)
        old += [0.0] * (len(new) - len(old))
        new += [0.0] * (len(old) - len(new))
        step = 2 * math.pi * f0 / RATE
        for j in range(BLOCK):
            phase += step
            k = j / BLOCK
            air += (r.uniform(-1, 1) - air) * 0.35
            out.append(sum((a + (b - a) * k) * math.sin((h + 1) * phase) for h, (a, b) in enumerate(zip(old, new)))
                       + breath * level * air)
        old = new
    return out


def _purr(r):
    out, low, lower, phase = [], 0.0, 0.0, 0.0
    for secs, pace, loud in BREATHS:
        n, beat = int(secs * RATE), 0.0
        for i in range(n):
            beat += pace * (1 + 0.04 * math.sin(i / 2900)) / RATE
            pulse = (0.5 - 0.5 * math.cos(2 * math.pi * beat)) ** 1.6       # round, no knock
            low += (r.uniform(-1, 1) - low) * 0.07
            lower += (low - lower) * 0.07
            phase += 2 * math.pi * 210 / RATE
            tone = 0.05 * math.sin(phase) + 0.025 * math.sin(1.5 * phase)
            out.append((lower + tone) * (0.15 + 0.85 * pulse) * math.sin(math.pi * i / n) ** 0.8 * loud)
    return out


def _hiss(r):
    out, last, low = [], 0.0, 0.0
    n = int(0.45 * RATE)
    for i in range(n):
        x = r.uniform(-1, 1)
        low += (x - last - low) * 0.5             # neither rumbling nor sharp
        last = x
        out.append(low * math.sin(math.pi * (i / n) ** 0.6) ** 1.5)
    return out


@lru_cache(None)
def sound(name, variant=0):
    """A WAV file. The purr can be played over and over: it begins and ends in silence."""
    r = random.Random(f"{name}{variant}")
    p = r.uniform(0.92, 1.1)
    if name == "purr":
        return _wav(_purr(r), 0.5)
    if name == "hiss":
        return _wav(_hiss(r), 0.25)
    if name == "mew":                             # a kitten's: short and high
        out = _call(r, r.uniform(0.3, 0.42), [(0, 720 * p), (0.3, 980 * p), (1, 760 * p)],
                    [(0, 500, 2300), (0.35, 950, 2500), (1, 700, 1500)], [(0, 0), (0.2, 0.9), (0.45, 1), (1, 0)])
        return _wav(out, 0.5)
    if name == "meow":
        out = _call(r, r.uniform(0.6, 0.75), [(0, 560 * p), (0.3, 830 * p), (0.6, 780 * p), (1, 520 * p)],
                    [(0, 350, 2300), (0.25, 600, 2500), (0.55, 1050, 1700), (1, 480, 950)], [(0, 0), (0.15, 0.6), (0.45, 1), (1, 0)])
        return _wav(out, 0.5)
    if name == "yawn":
        out = _call(r, 1.1, [(0, 480), (0.35, 690), (1, 330)], [(0, 500, 2000), (0.45, 1050, 1700), (1, 450, 1000)],
                    [(0, 0), (0.35, 1), (1, 0)], breath=0.35)
        return _wav(out, 0.35)
    if name == "trill":                           # "mrrp?"
        out = _call(r, r.uniform(0.34, 0.44), [(0, 430 * p), (0.55, 560 * p), (1, 860 * p)], [(0, 380, 1500), (1, 800, 2300)],
                    [(0, 0), (0.25, 0.8), (0.75, 1), (1, 0)], flutter=0.75)
        return _wav(out, 0.45)
    out = []                                      # giggle: a few tiny ones in a row
    for i in range(3):
        q = p * (1 + 0.07 * i)
        out += _call(r, 0.13, [(0, 760 * q), (0.5, 1050 * q), (1, 820 * q)], [(0, 600, 2300), (1, 800, 2300)],
                     [(0, 0), (0.4, 1), (1, 0)], flutter=0.4) + [0.0] * int(0.05 * RATE)
    return _wav(out, 0.4)
