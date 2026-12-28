#!/usr/bin/env python3
"""Films what the pet can do, for the README: docs/<name>.gif. The real brain acts on a small made-up desktop, and the real
windows of the pet draw it; only the pointer, the windows and the clock are played. Needs Pillow.
Run: python3 docs/scenes.py [name ...]"""
import math
import os
import random
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE)]

from PyQt6.QtCore import QRect  # noqa: E402
from PyQt6.QtGui import QColor, QImage, QPainter  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

import fine  # noqa: E402
import portal  # noqa: E402
import sprites  # noqa: E402
import toys  # noqa: E402
from banner import FPS, round_corners, save  # noqa: E402
from brain import Brain  # noqa: E402
from customize import PRESETS  # noqa: E402
from pet import Figure, House  # noqa: E402
from world import World  # noqa: E402

W, H = 340, 190
BAR = H - 26                 # the top edge of the panel, where the cat stands
SKY, HILL, PANEL, LINE = "#cfe8f3", "#bfe0ea", "#e9eef4", "#3b2530"
NEAR = (85, 80, 170, 95, 4)   # a part of the desktop, and how much larger it is shown
STEPS = 3                    # of the brain, for every picture
AWAY = (W / 2, -400)         # the pointer is somewhere else
ARROW = ["K.........", "KK........", "KWK.......", "KWWK......", "KWWWK.....", "KWWWWK....", "KWWWWWK...", "KWWWWWWK..", "KWWWWWWWK.",
         "KWWWWWKKKK", "KWWKWWK...", "KWK.KWWK..", "KK..KWWK..", ".....KWWK.", ".....KKK.."]
FONT = dict(zip("0123456789:", ("###/#.#/#.#/#.#/###", ".#./##./.#./.#./###", "###/..#/###/#../###", "###/..#/.##/..#/###", "#.#/#.#/###/..#/..#",
                                "###/#../###/..#/###", "###/#../###/#.#/###", "###/..#/.#./.#./.#.", "###/#.#/###/#.#/###", "###/#.#/###/..#/###",
                                ".../.#./.../.#./...")))


def box(p, x, y, w, h, colour):
    p.fillRect(QRect(round(x), round(y), round(w), round(h)), QColor(colour))


def digits(p, x, y, text, colour, size=1):
    for ch in text:
        for j, row in enumerate(FONT[ch].split("/")):
            for i, c in enumerate(row):
                if c == "#":
                    box(p, x + i * size, y + j * size, size, size, colour)
        x += 4 * size


def text(p, x, y, w, lines, seed=1, colour="#b9c3cf"):
    """Something that looks like writing."""
    r = random.Random(seed)
    for n in range(lines):
        at = x
        while at < x + w * (0.6 if n % 4 == 3 else 1) - 8:
            long = min(r.randint(6, 26), x + w - at)
            box(p, at, y + n * 8, long, 3, colour)
            at += long + 4


def window(wid, x, y, w, h, body=None, tone="#7f9cc0", active=False, **more):
    g = [x, y, w, h]
    return dict(id=wid, pid=3, g=g, cg=g, kind="win", full=False, active=active, movable=True, body=body, tone=tone, **more)


class Stage(Figure):
    """A desktop with a cat on it, and a camera."""

    def __init__(self, wins=(), x=60.0, on=None, seed=1, home=None, view=(0, 0, W, H, 2)):
        random.seed(seed)
        self.world = World()
        self.view = view
        super().__init__(Brain(self.world))
        b = self.brain
        self.wins = [*wins, dict(id="panel", pid=2, g=[-8, BAR - 8, W + 16, H - BAR + 16], cg=[-8, BAR - 8, W + 16, 40], kind="dock",
                                 full=False, active=False, movable=False)]
        self.cursor, self.film, self.now, self.time = AWAY, [], 0.0, "10:00"
        self.press_until = -1.0
        b.magic = b.hunt = b.web = False
        b.ways = dict.fromkeys(b.ways, False)
        b.likes = dict.fromkeys(b.likes, False)
        b.rest = b.whim = b.zoom_rest = b.wash_rest = 1e9
        b.spell = 0.0
        b._decide = lambda: b.enter("sit", 3)          # nothing of its own accord
        b.house = home
        self.den = House(self) if home else None
        self.update_world()
        b.known = {w["id"] for w in self.wins if w["kind"] != "dock"}
        ledge = self.world.ledge(on or "panel", x)
        b.x = x
        b.land(ledge)
        b.left = 60
        b.cry = None

    def update_world(self):
        self.world.update({"w": self.wins, "s": [[0, 0, W, H]], "c": self.cursor})

    def win(self, wid):
        return next(w for w in self.wins if w["id"] == wid)

    # --- playing -------------------------------------------------------------------
    def run(self, secs, to=None, path=None, each=None, until=None):
        """Let time go by. to: the pointer goes there; path(t) says where it is; each(t) before every step."""
        start, b = self.cursor, self.brain
        for n in range(round(secs * FPS)):
            for k in range(STEPS):
                t = (n + (k + 1) / STEPS) / FPS
                if to:
                    u = min(1, t / secs)
                    u = u * u * (3 - 2 * u)
                    self.cursor = tuple(p + (q - p) * u for p, q in zip(start, to))
                elif path:
                    self.cursor = path(t)
                self.update_world()
                if each:
                    each(t)
                b.step(1 / FPS / STEPS)
                self.now += 1 / FPS / STEPS
                c = b.take_command()
                if c:
                    self.win(c["id"])["g"][0] += c["dx"]
                    self.update_world()
            self.film.append(self.picture())
            if until and until():
                return self
        assert not until, ("never happened", b.state)
        return self

    def click(self):
        self.press_until = self.now + 0.12

    # --- the picture -----------------------------------------------------------------
    def picture(self):
        b = self.brain
        img = QImage(W, H, QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(QColor(SKY))
        p = QPainter(img)
        for y in range(70, H):
            x = 150 - round(math.sqrt((y - 69) * 330))
            box(p, x, y, 2 * (150 - x), 1, HILL)
        for w in self.wins:
            self.panel(p) if w["kind"] == "dock" else self.window(p, w)
        for toy in b.toys:
            pic = toys.lying(toy.kind, toy.tint, round(toy.angle / 15) % 24)
            p.drawImage(round(toy.x - pic.width() / 2), round(toy.y - pic.height() / 2), pic)
        for x, y, birth, _ in b.portals:
            disc = portal.disc(b.clock - birth).scaled(portal.SIZE, portal.SIZE)
            p.drawImage(round(x - portal.SIZE / 2), round(y - portal.SIZE / 2), disc)
        if self.den:
            self.den.draw()
            p.drawImage(b.house[0], b.house[1] - House.PAD * 2, self.den.frame)
        if b.state not in ("home", "away") and b.scale > 0.06:
            self.draw()
            self.place()
            p.drawImage(self.x(), self.y(), self.frame)
            if self.rest and b.twin:
                p.drawImage(round(b.twin[0] - self.width() / 2), round(b.twin[1] - self.height()), self.rest)
        if b.ball:
            pic = toys.lying(b.ball.kind, b.ball.tint, 0 if b.ball.mouth else round(b.ball.angle / 15) % 24)
            p.drawImage(round(b.ball.x - pic.width() / 2), round(b.ball.y - pic.height() / 2), pic)
        self.pointer(p)
        p.end()
        img = img.copy(*self.view[:4])
        p = QPainter(img)
        round_corners(p, *self.view[2:4])
        p.end()
        return img

    def pointer(self, p):
        x, y = map(round, self.cursor)
        for j, row in enumerate(ARROW):
            for i, c in enumerate(row):
                if c != ".":
                    box(p, x + i, y + j, 1, 1, LINE if c == "K" else "#ffd23f" if self.now < self.press_until else "#ffffff")

    def panel(self, p):
        box(p, 0, BAR, W, H - BAR, PANEL)
        box(p, 0, BAR, W, 1, "#aebccb")
        for n, c in enumerate(("#5b8def", "#f29a4a", "#6cc08b", "#a58be0")):
            box(p, 10 + n * 20, BAR + 7, 12, 12, c)
            box(p, 10 + n * 20, BAR + 7, 12, 2, fine.mix(c, "#ffffff", .4))
        digits(p, W - 48, BAR + 8, self.time, "#5a6675", 2)

    def window(self, p, w):
        x, y, ww, h = w["g"]
        box(p, x + 3, y + 3, ww, h, "#a9cbd9")
        box(p, x, y, ww, h, "#5f6f85")
        box(p, x + 1, y + 1, ww - 2, 11, w["tone"])
        box(p, x + 1, y + 1, ww - 2, 1, fine.mix(w["tone"], "#ffffff", .4))
        for n, c in enumerate(("#f2c14e", "#6cc08b", "#e4576b")):
            box(p, x + ww - 27 + n * 8, y + 4, 5, 5, c)
        box(p, x + 1, y + 12, ww - 2, h - 13, "#ffffff")
        p.save()
        p.setClipRect(QRect(round(x) + 1, round(y) + 12, round(ww) - 2, round(h) - 13))
        w["body"](p, x + 1, y + 12, ww - 2, h - 13) if w["body"] else text(p, x + 9, y + 21, ww - 18, int((h - 28) / 8), len(w["id"]) + int(ww))
        p.restore()


# --- the films --------------------------------------------------------------------------
def windows():
    s = Stage([window("a", 14, 112, 104, 70), window("bb", 118, 78, 112, 110, tone="#6fae9a"), window("ccc", 236, 104, 92, 80, tone="#b48ac9")], 50, "a")
    b = s.brain
    s.run(.8)
    for wid, x, walk in (("bb", 142, 200), ("ccc", 262, 300), ("bb", 208, 150), ("a", 90, 50)):
        b.jump(s.world.ledge(wid, x), x)
        s.run(3, until=lambda: b.ledge == wid and b.state == "sit")
        b.left = 60
        s.run(.25)
        b.walk_to(walk)
        s.run(4, until=lambda: b.state == "sit")
        b.left = 60
        s.run(.4)
    return s


def hunt():
    s = Stage([window("a", 196, 58, 126, 90)], 70)
    b = s.brain
    s.run(.5, to=(270, 30))
    s.run(.7, to=(190, 96))
    b.hunt, b.rest, b.facing = True, 0, 1
    s.run(6, path=lambda t: (188 + 26 * math.sin(t * 5), 98 + 9 * math.sin(t * 7)), until=lambda: b.state == "stalk")
    s.run(3, path=lambda t, c=s.cursor: (c[0] + 5 * math.sin(t * 9), c[1]), until=lambda: b.state == "hang")
    x, y = s.cursor
    s.run(.5)
    s.run(3.4, path=lambda t: (x + 62 * math.sin(t * 3.4) * min(1, t * 2), y - 34 * min(1, t) + 10 * math.sin(t * 2.2)))
    s.run(.5)
    s.click()
    s.run(.1)
    b.hunt = False
    b.let_go()
    s.run(3, until=lambda: b.state == "sit")
    b.left = 60
    s.run(1, to=(270, 30))
    return s


def petting():
    s = Stage([], 170, view=NEAR)
    b = s.brain
    s.run(.5)
    s.run(.6, to=(186, 128))
    last = [0]

    def rub(t):
        if t - last[0] > .13:
            last[0] = t
            b.stroke()
    s.run(7.6, path=lambda t: (182 + 9 * math.sin(t * 6), 130 + (16 if b.purr > 4.5 else 0) * min(1, max(0, t - 4.5) * 2)), each=rub)
    s.run(1.2, to=(280, 60))
    s.run(3, until=lambda: b.state not in ("petted",))
    s.run(.8)
    return s


def carry():
    home = (250, BAR - sprites.HOUSE_H * 2)
    s = Stage([window("a", 16, 44, 120, 84)], 70, home=home)
    b = s.brain
    s.run(.4)
    s.run(.6, to=(72, BAR - 34))
    b.grab(s.cursor)
    s.click()

    def go(t):
        b.held = s.cursor
    s.run(1, to=(110, 70), each=go)
    s.run(1.3, to=(200, 60), each=go)
    s.run(1, to=(home[0] + 36, BAR - 40), each=go)
    s.run(.3, each=go)
    b.drop()
    assert b.state == "home", b.state
    s.run(1.2, to=(180, 40))
    b._home("nap", 60)
    s.run(4)
    return s


def ball():
    s = Stage([window("a", 214, 74, 110, 80)], 60)
    b = s.brain
    s.run(.4, to=(90, 70))
    b.give()
    b.ball.tint = 0
    s.run(1.2, path=lambda t: (90 + 24 * math.sin(t * 6), 70 + 8 * math.sin(t * 9)))
    x, y = s.cursor
    s.run(.18, to=(x + 34, y - 16))
    s.click()
    b.throw_ball(330, -260)
    b.bats = 0
    s.run(.8, to=(130, 90))
    s.run(9, until=lambda: b.state == "offer")
    s.run(1.6)
    return s


def tricks():
    s = Stage([], 170)
    b = s.brain
    b.likes["tricks"] = True
    s.run(.3)
    s.run(.6, to=(176, 134))
    for _ in range(2):
        s.click()
        b.poke()
        s.run(.25)
    s.run(3, until=lambda: b.state != "flip")
    s.run(1, to=(240, 120))
    s.run(5, path=lambda t: (170 + 70 * math.cos(t * 6.5), 126 + 44 * math.sin(t * 6.5) - 6 * min(1, t)), until=lambda: b.state == "dizzy")
    s.run(5, to=(300, 60), until=lambda: b.state != "dizzy")
    s.run(.6)
    return s


def music():
    beat = 60 / 126

    def player(p, x, y, w, h):
        box(p, x, y, w, h, "#2b2440")
        t = s.now if s else 0
        for n in range(11):
            up = 8 + 30 * abs(math.sin(n * 1.7 + int(t / beat * 2) * 1.3)) * math.exp(-1.6 * (t / beat % 1))
            box(p, x + 10 + n * 10, y + h - 18 - up, 7, up, ("#5ce1e6", "#a45cff", "#ff4d6d")[n % 3])
        box(p, x + 10, y + h - 10, w - 20, 3, "#51477a")
        box(p, x + 10, y + h - 10, (w - 20) * (.2 + t / 40), 3, "#e9d8ff")
    s = None
    s = Stage([window("a", 186, 70, 132, 80, player, tone="#6d5bd0")], 100)
    b = s.brain

    def hear(t):
        b.beat = (126, s.now / beat % 1, beat)
    b.beats = 5
    s.run(16 * beat, each=hear)
    return s


def portals():
    s = Stage([window("a", 14, 104, 112, 50), window("bb", 206, 110, 120, 46, tone="#6fae9a")], 50, "a", seed=3)
    b = s.brain
    b.magic = True
    s.run(.6)
    for wid, x in (("bb", 262), ("a", 76)):
        p = s.world.ledge(wid, x)
        b.facing = 1 if b.x < x else -1
        b.spell = 0
        assert b.travel([(p, x)])
        s.run(6, until=lambda: b.state == "sit" and b.ledge == wid)
        b.left = 60
        s.run(1)
    return s


def writer(s, wid="a"):
    """A text that grows. Returns (what draws it, type one letter, where the caret is)."""
    r = random.Random(4)
    words, lines = [], [[]]

    def paint(p, x, y, w, h):
        for n, line in enumerate(lines):
            for a, long in line:
                box(p, x + 10 + a, y + 12 + n * 11, long, 4, "#8a97a8")
        a, c = here()
        box(p, x + 10 + a, y + 9 + c * 11, 1, 9, LINE)

    def here():
        line = lines[-1]
        return (line[-1][0] + line[-1][1] + 2 if line else 0), len(lines) - 1

    def letter(width):
        if not words or words[-1] == 0:
            words.append(r.randint(2, 7))
            a = here()[0] + (3 if lines[-1] else 0)
            if a + words[-1] * 4 > width:
                lines.append([])
                a = 0
            lines[-1].append([a, 0])
        words[-1] -= 1
        lines[-1][-1][1] += 4
    return paint, letter, here


def typing():
    paint, letter, here = writer(None)
    s = Stage([window("a", 18, 22, 206, 130, paint, active=True)], 300)
    b = s.brain
    b.may["typist"] = True
    b.pause["typist"] = 0
    last, r = [0], random.Random(2)

    def key(t):
        if t > last[0]:
            last[0] = t + r.uniform(.07, .16)
            letter(180)
            a, n = here()
            b.typed((28 + a, 43 + n * 11, 9))
    s.run(.4)
    s.run(8.5, each=key)
    last[0] = 0
    s.run(1)
    return s


def washing():
    s = Stage([], 170, view=NEAR)
    b = s.brain
    s.run(.4)
    t, bath = 0, []
    for view, side, secs in (("side paw", 1, 1.9), ("ear", 1, 1.7), ("side chest", -1, 1.7), ("back flank", 1, 1.8), ("side leg", 1, 2),
                             ("lying leg", -1, 2), ("lying belly", 1, 1.9), ("tail", 1, 1.8)):
        t += secs
        bath.append((view, t, side))
    b.bath = bath
    b.enter("groom", t)
    s.run(t + 1, until=lambda: b.state == "sit")
    b.left = 60
    s.run(.6)
    return s


def tug():
    s = Stage([window("a", 128, 66, 150, 74)], 60)
    b = s.brain
    b.may["tug"] = True
    s.run(.4)
    b._go(("tug", "a", -1))
    s.run(9, until=lambda: b.state == "tug")
    b.left = 2.1
    s.run(5, until=lambda: b.state not in ("roam", "tug"))
    s.run(.5)
    b._go(("tug", "a", 1))
    s.run(9, until=lambda: b.state == "tug")
    b.left = 2.1
    s.run(5, until=lambda: b.state not in ("roam", "tug"))
    s.run(.7)
    return s


def mess():
    s = Stage([], 170, seed=5)
    b = s.brain
    s.time = "12:30"
    b.level["clutter"] = 5
    s.run(.5)
    b.binge = 24
    s.run(16, until=lambda: b.state == "sit" and not b.binge)
    s.run(1.8)
    b.sweep()
    s.run(1.2)
    return s


def focus():
    paint, letter, here = writer(None)
    home = (258, BAR - sprites.HOUSE_H * 2)
    s = Stage([window("a", 18, 22, 190, 126, paint, active=True)], 60, home=home)
    b = s.brain
    s.cursor = (150, 100)
    b.calm, b.stay_home = "sleep", True
    last, r = [0], random.Random(2)

    def key(t):
        if t > last[0]:
            last[0] = t + r.uniform(.07, .16)
            letter(164)
    s.run(.6)
    b._to_house()
    s.run(5, each=key, until=lambda: b.state == "home")
    b._home("nap", 99)
    base = s.now

    def later(t):
        key(t)
        s.time = f"10:{min(25, int((s.now - base) * 25 / 4.4)):02d}"
    last[0] = 0
    s.run(4.8, each=later)
    b.calm, b.calling, b.call_every = None, True, 1.3
    s.run(4.2)
    b.poke()
    b.calling = False
    s.run(1.6)
    return s


def web():
    boxes = [[1, 14, 14, 74, 40], [2, 96, 30, 74, 40], [3, 14, 72, 74, 34], [4, 96, 84, 74, 30]]
    film = (186, 24, 100, 58)

    def page(p, x, y, w, h):
        for n, a, c, ww, hh in boxes:
            box(p, x + a, y + c - 1, ww, hh, "#dfe6ee")
            box(p, x + a, y + c - 1, ww, 2, "#5b8def")
            text(p, x + a + 6, y + c + 7, ww - 12, (hh - 8) // 8, n)
        a, c, ww, hh = film
        box(p, x + a, y + c - 1, ww, hh, "#27303d")
        t = s.now if s else 0
        box(p, x + a + 4, y + c + 32, ww - 8, 14, "#4f8a5b")
        box(p, x + a + 4 + (t * 22) % (ww - 20), y + c + 26 - 5 * abs(math.sin(t * 6)), 8, 8, "#ffd23f")
        box(p, x + a + 4, y + c + hh - 7, ww - 8, 2, "#5a6675")
        box(p, x + a + 4, y + c + hh - 7, (ww - 8) * min(1, t / 14), 2, "#e4576b")
    s = None
    s = Stage([window("ff", 10, 8, 320, 146, page, tone="#e08e45", active=True)], 46, "panel")
    b = s.brain
    s.world.web = {"owner": "ff", "view": (1, 13, 318, 132), "scroll": 0, "moved": 0, "video": None,
                   "boxes": [[n, x + 1, y + 12, w, h] for n, x, y, w, h in boxes]}
    s.update_world()
    b.web = True
    s.run(.4)
    for name, x in (("web3", 50), ("web4", 130), ("web2", 128)):
        b.jump(s.world.ledge(name, x), x)
        s.run(3, until=lambda: b.ledge == name and b.state == "sit")
        b.left = 60
        s.run(.5)
    a, c, ww, hh = film
    s.world.web["video"] = [a + 1, c + 12, ww, hh]
    s.run(8, until=lambda: b.state == "movie")
    s.run(3.2)
    return s


def hide():
    s = Stage([window("a", 96, 74, 150, 88)], 40, seed=4)
    b = s.brain
    b.likes["hide"] = True
    s.run(.4, to=(300, 40))
    spots = iter([(1, 80), (0, 60), (-1, 82), (0, 100)])         # always the same film

    def look_out(win):
        n = b.nook
        n["spot"] = next(spots)
        n["out"] = b._reach(n["spot"])["gone"]
        b.x, b.y = b._stand(win, n["spot"], n["out"])
        b._does("peep", 9)
    b._look_out = look_out
    b._go(("hide", "a", (-1, 84)))
    s.run(9, until=lambda: b.state == "hide")
    peeps = lambda: b.nook["does"] == "peep" and b.age > 1.5
    for x, y in ((282, 118), (176, 40), (60, 110)):
        s.run(8, until=peeps)
        s.run(.8, to=(x, y))                    # nearly
        s.run(.7)
        s.run(.6, to=(x + (40 if x > 200 else 0), 24))
    s.run(8, until=peeps)
    s.run(.25, to=(204, 58))
    s.click()
    b.poke()                                    # got it
    s.run(3, until=lambda: b.state == "happy")
    s.run(1.9)
    return s


def looks():
    s = Stage([], 170, view=NEAR)
    b = s.brain
    for name, look in PRESETS:
        sprites.set_look(look)
        s.key = None
        b.enter("happy" if name in ("Ginger", "Pink") else "sit", 60)
        s.run(1.1)
    sprites.set_look({})
    return s


def sleep():
    s = Stage([window("a", 20, 40, 120, 90)], 200, view=(114, 80, 170, 95, 4))
    b = s.brain
    s.time = "23:40"
    b.night = True
    s.run(.6)
    b.curl, b.nap_for, b.cursor_still = False, 60, 99
    b._settle_down()
    s.run(20, until=lambda: b.state == "sleep")
    s.run(1.5)
    s.run(.6, to=(214, 142))
    last = [0]

    def rub(t):
        if t - last[0] > .25:
            last[0] = t
            b.stroke()
    s.run(3, path=lambda t: (212 + 6 * math.sin(t * 5), 142), each=rub)
    s.run(.8, to=(290, 80))
    s.run(2)
    return s


FILMS = dict(windows=windows, hunt=hunt, petting=petting, carry=carry, ball=ball, tricks=tricks, music=music, portals=portals, typing=typing,
             washing=washing, tug=tug, mess=mess, focus=focus, web=web, hide=hide, looks=looks, sleep=sleep)


def shoot(name):
    app = QApplication.instance() or QApplication([])
    app.setApplicationName("PixelPet")
    try:
        stage = FILMS[name]()
        save(stage.film, HERE / f"{name}.gif", stage.view[4])
    except Exception as e:  # noqa: BLE001
        import traceback
        return name + "\n" + traceback.format_exc()


if __name__ == "__main__":
    with ProcessPoolExecutor(4) as pool:
        bad = [e for e in pool.map(shoot, sys.argv[1:] or FILMS) if e]
    sys.exit("\n".join(bad))
