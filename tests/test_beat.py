"""Offline check of the beat tracker on synthetic music. Run: python3 tests/run.py beat"""
import numpy as np

from beat import RATE, BeatTracker

rng = np.random.default_rng(1)


def song(bpm, secs=20, start=0.3, swing=False):
    n = int(secs * RATE)
    out = rng.normal(0, 0.004, n)
    beat = 60 / bpm
    env = lambda d, k: np.exp(-np.arange(int(d * RATE)) / RATE * k)

    def add(t, s):
        i = int(t * RATE)
        if i < n:
            out[i:i + len(s)] += s[:n - i]
    tk = np.arange(int(.18 * RATE)) / RATE
    kick = np.sin(2 * np.pi * (50 * tk + 6 * (1 - np.exp(-tk * 30)))) * env(.18, 18) * .6
    snare = rng.normal(0, 1, int(.12 * RATE)) * env(.12, 30) * .25
    hat = np.diff(rng.normal(0, 1, int(.04 * RATE) + 1)) * env(.04, 90) * .08
    for b in range(int(secs / beat) + 1):
        t = start + b * beat
        add(t, kick if b % 2 == 0 else kick * .5)
        if b % 2:
            add(t, snare)
        add(t, hat)
        add(t + beat * (.66 if swing else .5), hat)
        tt = np.arange(int(beat * .9 * RATE)) / RATE
        f = [110, 131, 98, 147][b // 4 % 4]
        add(t, sum(np.sin(2 * np.pi * f * m * tt) for m in (1, 2, 3)) * .05)
    return out


def run(x):
    tr = BeatTracker()
    for i in range(0, len(x), 441):
        c = x[i:i + 441]
        tr.feed(c, (i + len(c)) / RATE)
    return tr


bad = 0
for bpm in (72, 85, 96, 110, 120, 128, 140, 150, 174):
    for swing in (False, True):
        for vol in (1, .05):
            t = run(song(bpm, swing=swing) * vol)
            if not t.bpm:
                print(bpm, swing, vol, "NOT LOCKED", t.confidence); bad += 1; continue
            # half tempo is a fine way to nod along to fast songs
            true = bpm / 2 if abs(t.bpm / (bpm / 2) - 1) < .02 else bpm
            err = ((20 - .3) * bpm / 60 - t.phase(20) * bpm / t.bpm + .5) % 1 - .5
            ms = err * 60000 / bpm
            ok = abs(t.bpm / true - 1) < .02 and abs(ms) < 40
            bad += not ok
            print(f"{bpm:4} swing={swing!s:5} vol={vol:<4} -> {t.bpm:6.1f} "
                  f"conf={t.confidence:.2f} phase err={ms:+.0f}ms {'ok' if ok else 'BAD'}")


def busy(bpm, seed, secs=20):
    """Messier: loud pads and voice-like noise, human timing, syncopated kick, quiet drums."""
    r = np.random.default_rng(seed)
    n = int(secs * RATE)
    t = np.arange(n) / RATE
    out = np.zeros(n)
    for f in (110, 165, 220, 277, 330, 440):
        out += .05 * np.sin(2 * np.pi * f * t + 3 * np.sin(2 * np.pi * r.uniform(.1, 5) * t)) * (
            1 + .5 * np.sin(2 * np.pi * r.uniform(.2, 3) * t))
    p = 0
    while p < n - RATE:
        d = int(r.uniform(.1, .5) * RATE)
        out[p:p + d] += np.convolve(r.normal(0, .25, d), np.ones(8) / 8, "same") * np.hanning(d)
        p += d + int(r.exponential(.15) * RATE)
    step = 60 / bpm / 4
    for i in range(int(secs / step) - 4):
        at = int((i * step + max(0, r.normal(.012, .008))) * RATE)
        k = np.arange(int(.15 * RATE)) / RATE
        if i % 16 in (0, 6, 8, 11):
            out[at:at + len(k)] += .16 * np.sin(2 * np.pi * 55 * k) * np.exp(-18 * k)
        if i % 8 == 4:
            out[at:at + len(k)] += .10 * r.normal(0, 1, len(k)) * np.exp(-28 * k)
        if i % 2 == 0:
            out[at:at + len(k)] += .02 * r.normal(0, 1, len(k)) * np.exp(-80 * k)
    return out


good = total = 0
for bpm in (75, 92, 105, 118, 128, 145):
    for seed in range(4):
        t = run(busy(bpm, seed))
        total += 1
        hit = bool(t.bpm) and min(abs(t.bpm / bpm / m - 1) for m in (.5, 1, 2)) < .03
        good += hit
        print(f"busy {bpm:4} -> {t.bpm and round(t.bpm, 1)} conf={t.confidence:.2f} {'ok' if hit else 'miss'}")
print(f"busy mixes: {good}/{total}")
bad += good < total * .8
# things that must not make the cat nod
n = 20 * RATE
t = run(np.zeros(n)); print("silence locked:", t.locked); bad += t.locked
t = run(rng.normal(0, .1, n)); print("noise locked:", t.locked, round(t.confidence, 2)); bad += t.locked
x = rng.normal(0, .001, n)
p = 0
while p < n - RATE:  # speech-like: irregular syllables
    d = int(rng.uniform(.08, .3) * RATE)
    x[p:p + d] += rng.normal(0, .1, d) * np.hanning(d)
    p += d + int(rng.exponential(.12) * RATE)
t = run(x); print("speech-like locked:", t.locked, round(t.confidence, 2)); bad += t.locked
wrong = []
for seed in range(12):
    r = np.random.default_rng(100 + seed)
    x, p = r.normal(0, .001, n), 0
    while p < n - RATE:
        d = int(r.uniform(.08, .3) * RATE)
        x[p:p + d] += r.normal(0, .1, d) * np.hanning(d)
        p += d + int(r.exponential(.12) * RATE)
    t = run(x)
    wrong.append((bool(t.locked), round(t.confidence, 2)))
print("speech variants:", wrong)
bad += sum(w[0] for w in wrong) > 1
# sounds that begin after a silence, for the sleeping cat: three beeps, then talk without a long pause counts once; hiss never
t, x = BeatTracker(), np.zeros(n); tone = .05 * np.sin(np.arange(RATE // 5) * .2)
for at in (2, 5, 8): x[at * RATE:at * RATE + len(tone)] = tone
for at in np.arange(11, 16, .5): x[int(at * RATE):int(at * RATE) + len(tone)] = tone
heard = []
for i in range(0, n, 512):
    t.feed(x[i:i + 512], 100 + (i + 512) / RATE)
    if t.noises > len(heard): heard.append(round(i / RATE))
t = BeatTracker(); [t.feed(rng.normal(0, .0005, 512), i * 512 / RATE) for i in range(400)]
print("sounds heard at", heard, "in hiss:", t.noises); bad += heard != [2, 5, 8, 11] or t.noises > 0
print("FAILED" if bad else "all good", bad)
raise SystemExit(bool(bad))
