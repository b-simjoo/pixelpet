"""How a piece of music feels: calm or lively, and, much less surely, minor or major. Sound in memory only; see beat.py.

The weights come from Apple's GarageBand loops, labelled "Relaxed" and "Intense" (mixes of drums, bass and a tune).
On loops it had not seen it was right about three times in four. Major or minor is hardly better than a guess (two in
three) and says little about how glad a song is, so dance.py lets it change next to nothing.
"""
from collections import deque

import numpy as np

RATE = 22050               # as in beat.py
WIN, HOP = 4096, 2048
KEEP = int(10 * RATE / HOP)     # ten seconds
ENOUGH = int(4 * RATE / HOP)
WEIGHTS = ((0.67, 0.115, 0.204),        # weight, mean, spread: tempo, in octaves above 110
           (0.36, 0.379, 0.235),        # share of the bass
           (0.52, 0.726, 0.100))        # how full: usual loudness against the loudest moments
MAJOR = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])      # Krumhansl and Kessler
MINOR = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])


class Mood:
    def __init__(self):
        f = np.fft.rfftfreq(WIN, 1 / RATE)
        self.window = np.hanning(WIN)
        self.low, self.use = (f > 30) & (f < 160), (f > 30) & (f < 10000)
        tone = (f > 110) & (f < 2000)
        self.tones = np.zeros((12, len(f)))
        self.tones[np.round(12 * np.log2(f[tone] / 440)).astype(int) % 12, np.flatnonzero(tone)] = 1
        self.keys = np.array([np.roll((k - k.mean()) / k.std(), i) for k in (MAJOR, MINOR) for i in range(12)])
        self.reset()

    def reset(self):
        self.tail, self.rows, self.chroma = np.zeros(0), deque(maxlen=KEEP), deque(maxlen=KEEP)
        self.lively = self.major = None

    def feed(self, samples):
        data = np.concatenate([self.tail, samples])
        while len(data) >= WIN:
            self._frame(data[:WIN])
            data = data[HOP:]
        self.tail = data

    def _frame(self, x):
        rms = float(np.sqrt(np.mean(x ** 2)))
        if rms < 1e-4:
            return
        power = np.abs(np.fft.rfft(x * self.window)) ** 2 + 1e-9
        self.rows.append((power[self.low].sum() / power[self.use].sum(), rms))
        c = self.tones @ np.sqrt(power)
        self.chroma.append(c / (c.sum() + 1e-9))

    def judge(self, bpm):
        """(lively 0..1, major -1..1), changing slowly; None while there is too little to go by."""
        if len(self.rows) < ENOUGH or not bpm:
            return None
        bass, rms = np.array(self.rows).T
        seen = (np.log2(bpm / 110), bass.mean(), rms.mean() / (np.percentile(rms, 95) + 1e-9))
        lively = float(1 / (1 + np.exp(-sum(w * (v - m) / s for v, (w, m, s) in zip(seen, WEIGHTS)))))
        c = np.mean(self.chroma, 0)
        fits = self.keys @ ((c - c.mean()) / (c.std() + 1e-9)) / 12
        major = float(np.clip((fits[:12].max() - fits[12:].max() + 0.03) / 0.3, -1, 1))
        if self.lively is None:
            self.lively, self.major = lively, major
        self.lively += 0.15 * (lively - self.lively)
        self.major += 0.15 * (major - self.major)
        return self.lively, self.major
