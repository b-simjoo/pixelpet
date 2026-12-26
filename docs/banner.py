#!/usr/bin/env python3
"""Draws docs/banner.gif, the picture on top of the README, with the pet's own cat. Needs Pillow. Run: python3 docs/banner.py"""
import math
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402
from PyQt6.QtCore import QRect, Qt  # noqa: E402
from PyQt6.QtGui import QColor, QGuiApplication, QImage, QPainter  # noqa: E402

import fine  # noqa: E402
import portal  # noqa: E402
import sprites  # noqa: E402

W, H, ZOOM, FPS = 420, 112, 2, 20
GROUND, CELL, GAP, R = 99, 6, 9, 8    # R: the ball, which is also the dot of the i
IN, OUT, HALF = 396, 24, 26           # the middles of the two portals; half the cat
SKY, FLOOR, EDGE = "#cfe8f3", "#b4d6e5", "#9cc4d6"
CREAM, TEAL, LINE = "#fff3df", "#37c2b8", "#3b2530"
FONT = {
    "P": ["####.", "#...#", "#...#", "####.", "#....", "#....", "#...."],
    "i": [".", ".", "#", "#", "#", "#", "#"],
    "x": [".....", ".....", "#...#", ".#.#.", "..#..", ".#.#.", "#...#"],
    "e": [".....", ".....", ".###.", "#...#", "#####", "#....", ".####"],
    "l": ["#.", "#.", "#.", "#.", "#.", "#.", ".#"],
    "t": [".#..", ".#..", "####", ".#..", ".#..", ".#..", "..##"],
}
WORD = "PixelPet"


class Letter:
    def __init__(self, ch, x, colour):
        rows = FONT[ch]
        self.x, self.wide = x, len(rows[0]) * CELL
        self.mid = x + self.wide / 2
        self.top = GROUND - (7 - next(i for i, r in enumerate(rows) if "#" in r)) * CELL - 2      # where paws stand
        self.hits = []                # (when, how hard)
        full = lambda a, b: 0 <= b < 7 * CELL and 0 <= a < self.wide and rows[b // CELL][a // CELL] == "#"
        self.image = img = QImage(self.wide + 4, 7 * CELL + 4, QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(Qt.GlobalColor.transparent)
        light, dark = fine.mix(colour, "#ffffff", .55), fine.mix(colour, LINE, .22)
        for b in range(-2, 7 * CELL + 2):
            for a in range(-2, self.wide + 2):
                if full(a, b):
                    c = light if not full(a, b - 2) else dark if not full(a, b + 2) else colour
                elif any(full(a + i, b + j) for i in (-2, -1, 0, 1, 2) for j in (-2, -1, 0, 1, 2) if abs(i) + abs(j) < 4):
                    c = LINE
                else:
                    continue
                img.setPixelColor(a + 2, b + 2, QColor(c))

    def dip(self, t):
        """Gives way like a key of a piano, and comes back."""
        return round(sum(f * math.exp(-6 * (t - s)) * math.sin(15 * (t - s)) for s, f in self.hits if t >= s))


def ball(angle):
    img = QImage(2 * R + 1, 2 * R + 1, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(Qt.GlobalColor.transparent)
    co, si = math.cos(angle), math.sin(angle)
    for y in range(-R, R + 1):
        for x in range(-R, R + 1):
            d = math.hypot(x, y)
            if d > R + .3:
                continue
            u, v = x * co + y * si, y * co - x * si
            thread = math.hypot(u + 7, v + 3) % 4 < 1.3 if u + v < 2 else math.hypot(u - 3, v - 9) % 4 < 1.3
            c = LINE if d > R - 1.2 else "#a93149" if thread else "#f0798a" if x + y < -6 else "#d9485f"
            img.setPixelColor(x + R, y + R, QColor(c))
    return img


class Story:
    """Every frame: where the cat is (its feet), how it looks, where the ball is. It ends in one portal and begins at the
    other, so that nobody sees where the film starts again."""

    def __init__(self):
        x = (W - (sum(len(FONT[c][0]) for c in WORD) * CELL + (len(WORD) - 1) * GAP)) // 2
        self.letters = []
        for n, ch in enumerate(WORD):
            self.letters.append(Letter(ch, x, CREAM if n < 5 else TEAL))
            x += self.letters[-1].wide + GAP
        self.cat, self.balls, self.icons, self.opened = [], {}, [], 0.0
        self.dot = self.letters[1].mid, self.letters[1].top - R + 1

    @property
    def now(self):
        return len(self.cat) / FPS

    def stay(self, secs, look):
        """look(t) gives the arguments for sprites.cat()."""
        x, y, facing = self.at
        for i in range(round(secs * FPS)):
            self.cat.append((x, y, {**look(i / FPS), "facing": facing}))

    def walk(self, to, speed=80, eyes="open"):
        x, y, _ = self.at
        n = round(abs(to - x) / speed * FPS)
        facing = 1 if to > x else -1
        for i in range(n):
            self.cat.append((x + (to - x) * i / n, y, dict(pose="walk", frame=int(i / FPS * 11), eyes=eyes, facing=facing)))
        self.at = to, y, facing

    def leap(self, to, foot, secs, high, on=None, eyes="wide"):
        x, y, _ = self.at
        facing, n = 1 if to > x else -1, round(secs * FPS)
        for i in range(n):
            k = i / n
            self.cat.append((x + (to - x) * k, y + (foot - y) * k - 4 * high * k * (1 - k),
                             dict(pose="leap", frame=int(k > .6), eyes=eyes, facing=facing)))
        self.at = to, foot, facing
        if on:
            on.hits.append((self.now, 6))

    def fly(self, start, hops):
        """The ball: hops are (x, y, seconds, height, letter it lands on). Returns when it lies still."""
        (x, y), t, turn = self.dot if not self.balls else self.balls[max(self.balls)][:2], start, 0
        for to, foot, secs, high, on in hops:
            n = round(secs * FPS)
            for i in range(1, n + 1):
                k = i / n
                self.balls[round(t * FPS) + i] = (x + (to - x) * k, y + (foot - y) * k - 4 * high * k * (1 - k),
                                                  turn + (to - x) * k / R)
            turn += (to - x) / R
            x, y, t = to, foot, t + n / FPS
            if on:
                on.hits.append((t, 4))
        return t

    def tell(self):
        P, i, x, e, l, P2, e2, t = self.letters
        low = GROUND - R
        self.at = OUT + HALF, GROUND, 1
        self.stay(.8, lambda s: dict(pose="sit", frame=int(s * 3), eyes="open" if s < .3 else "1,-1"))
        self.stay(.8, lambda s: dict(pose="crouch", frame=int(s * 9), eyes="wide"))
        start = self.now
        self.leap(x.mid, x.top, .6, 30, x)
        self.fly(start + .4, [(P2.mid, P2.top - R + 1, .6, 26, P2), (t.mid + 4, t.top - R + 1, .35, 14, t),
                              (341, low, .45, 10, None), (346, low, .2, 5, None), (347, low, .15, 0, None)])
        self.stay(.2, lambda s: dict(pose="crouch", eyes="wide"))
        for letter, high in ((l, 16), (P2, 10), (e2, 8), (t, 12)):
            self.leap(letter.mid, letter.top, .3, high, letter)
        self.stay(.35, lambda s: dict(pose="crouch", frame=int(s * 9), eyes="wide"))
        self.leap(370, GROUND, .5, 14)
        self.at = 370, GROUND, -1
        self.stay(.6, lambda s: dict(pose="crouch", frame=int(s * 9), eyes="wide"))
        self.stay(.15, lambda s: dict(pose="paw", frame=0, eyes="wide"))
        start = self.now
        home = self.fly(start, [(*self.dot, 1.0, 46, i), (*self.dot, .3, 7, i), (*self.dot, .2, 2, None)])
        self.stay(.25, lambda s: dict(pose="paw", frame=1, eyes="wide"))
        self.stay(home - self.now, lambda s: dict(pose="sit", frame=int(s * 3), eyes="-1,-1"))
        self.icons += [("heart", self.now + d, 370 + a, GROUND - 42) for d, a in ((0, -8), (.35, 6))]
        self.stay(1.3, lambda s: dict(pose="sit", frame=int(s * 3), eyes="happy"))
        self.stay(1.4, lambda s: dict(pose="groom", frame=int(s * 5) % 2, eyes="closed"))
        self.stay(.2, lambda s: dict(pose="sit", eyes="open"))
        self.at = IN - HALF, GROUND, 1
        self.stay(.5, lambda s: dict(pose="sit", eyes="glow"))
        self.opened = self.now
        self.stay(.4, lambda s: dict(pose="sit", eyes="glow"))
        self.walk(IN + HALF, eyes="glow")

    def frame(self, n):
        now = n / FPS
        img = QImage(W, H, QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(QColor(SKY))
        p = QPainter(img)
        p.fillRect(0, GROUND - 1, W, H, QColor(FLOOR))
        p.fillRect(0, GROUND - 1, W, 1, QColor(EDGE))
        age = (now - self.opened) % (len(self.cat) / FPS)
        gate = portal.disc(age)
        gate = gate.scaled(gate.width() * 2, gate.height() * 2)
        for x in (IN, OUT):
            p.drawImage(x - gate.width() // 2, GROUND - 24 - gate.height() // 2, gate)
        for letter in self.letters:
            p.drawImage(letter.x - 2, GROUND - 7 * CELL - 2 + letter.dip(now), letter.image)
        x, y, turn = self.balls.get(n) or ((*self.dot, 0) if n < min(self.balls) or n > max(self.balls)
                                           else self.balls[max(k for k in self.balls if k <= n)])
        if (x, y) == self.dot:
            y += self.letters[1].dip(now)
        p.drawImage(round(x) - R, round(y) - R, ball(turn))
        x, y, look = self.cat[n]
        under = next((c for c in self.letters if c.top == y and c.x - 4 <= x <= c.x + c.wide + 4), None)
        cat = fine.plain(sprites.cat(**look))
        left, top = round(x) - HALF, round(y) - cat.height() + 1 + (under.dip(now) if under else 0)
        gone = max(0, left + 2 * HALF - IN) if y == GROUND and look["pose"] == "walk" else 0     # so much is through already
        p.drawImage(left, top, cat, 0, 0, 2 * HALF - gone, -1)
        if gone:
            p.drawImage(OUT, top, cat, 2 * HALF - gone, 0, gone, -1)
        for name, since, x, y in self.icons:
            if 0 <= now - since < .9:
                p.drawImage(x, round(y - 14 * (now - since)), fine.plain(sprites.icon(name)))
        round_corners(p, W, H)
        p.end()
        return img


def pixels(img):
    img = img.convertToFormat(QImage.Format.Format_RGBA8888)
    w, h = img.width(), img.height()
    return np.frombuffer(img.constBits().asstring(w * h * 4), np.uint8).reshape(h, w, 4)


def round_corners(p, w, h):
    p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear)
    for i, cut in enumerate((5, 3, 2, 1, 1)):
        for x, y in ((0, i), (w - cut, i), (0, h - 1 - i), (w - cut, h - 1 - i)):
            p.fillRect(QRect(x, y, cut, 1), Qt.GlobalColor.transparent)


def save(pictures, path, zoom=ZOOM):
    """A film that starts again and again. One palette for all of it, else the colours flicker; the last entry is see-through."""
    pictures = np.stack([pixels(img) for img in pictures])
    colours, which, often = np.unique(pictures[..., :3] @ np.array([1 << 16, 1 << 8, 1]), return_inverse=True, return_counts=True)
    colours = (colours[:, None] >> [16, 8, 0]) & 255
    best = np.argsort(-often)[:255]                 # more only where things shine or turn, all rare
    near = np.array([np.argmin(((c - colours[best]) ** 2).sum(1)) for c in colours])
    which = np.where(pictures[..., 3] > 0, near[which.reshape(pictures.shape[:3])], 255).astype(np.uint8)
    out = []
    for rows in which.repeat(zoom, 1).repeat(zoom, 2):
        out.append(Image.fromarray(rows, "P"))
        out[-1].putpalette(colours[best].astype(np.uint8).tobytes().ljust(768, b"\0"))
    out[0].save(path, save_all=True, append_images=out[1:], duration=1000 // FPS, loop=0, transparency=255, disposal=1, optimize=False)
    print(f"{path.name}: {len(out) / FPS:.1f} s, {path.stat().st_size // 1024} KB")


def main():
    app = QGuiApplication([])  # noqa: F841
    story = Story()
    story.tell()
    save([story.frame(n) for n in range(len(story.cat))], HERE / "banner.gif")


if __name__ == "__main__":
    main()
