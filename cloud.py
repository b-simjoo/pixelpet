"""The cloud of dust around a fight, with heads and stars flying out of it."""
import math
import random

from PyQt6.QtCore import QPointF, Qt
from PyQt6.QtGui import QColor, QImage, QPainter
from PyQt6.QtWidgets import QWidget

import sprites
from system import adopt, set_clickable
from xshape import visible_rects

SCALE, W, H = 2, 84, 66
EDGE, SHADE, DUST, LIGHT = (QColor(c) for c in ("#5d5058", "#c9bcae", "#e9dfd2", "#fffaf2"))


def cloud(t, kinds):
    """One frame, t seconds into the fight."""
    img = sprites._blank(W, H)
    p = QPainter(img)
    cx, cy = W / 2, H / 2 + 4
    grow = min(1.0, 0.4 + t * 3)
    beat = int(t * 7)                               # who sticks out changes a few times a second
    rnd = random.Random(beat * 7919)
    for i in range(3):
        a = rnd.uniform(math.pi, 2 * math.pi) if i else rnd.uniform(0, 2 * math.pi)
        r = grow * rnd.uniform(24, 28)
        x, y = cx + math.cos(a) * r * 1.15, cy + math.sin(a) * r * 0.85
        what = sprites.head(kinds[(beat + i) % len(kinds)], rnd.choice(("wide", "closed"))) if i < 2 else sprites.icon("star")
        p.save()
        p.translate(round(x), round(y))
        p.rotate(rnd.choice((-90, 0, 0, 90)))
        p.drawImage(-what.width() // 2, -what.height() // 2, what)
        p.restore()
    puffs = []
    for i in range(9):
        a = i * 2 * math.pi / 8 + math.sin(t * 5 + i) * 0.35
        d = 0 if i == 8 else grow * (13 + 3 * math.sin(t * 11 + i * 2.1))
        r = grow * (14 if i == 8 else 8 + 2.2 * math.sin(t * 9 + i * 1.7))
        puffs.append((cx + math.cos(a) * d * 1.1, cy + math.sin(a) * d * 0.8, r))
    p.setPen(Qt.PenStyle.NoPen)
    for colour, extra, dx, dy in ((EDGE, 1.3, 0, 0), (SHADE, 0, 0, 0), (DUST, -1.4, -0.5, -1), (LIGHT, -4.5, -1.5, -2.5)):
        p.setBrush(colour)
        for x, y, r in puffs:
            if r + extra > 0:
                p.drawEllipse(QPointF(x + dx, y + dy), r + extra, r + extra)
    p.setPen(EDGE)
    for i in range(3):                              # swirls
        a = t * 8 + i * 2.1
        p.drawArc(round(cx + math.cos(a) * 9 - 4), round(cy + math.sin(a) * 6 - 3), 8, 6, int(-a * 57) * 16, 200 * 16)
    p.end()
    return img


class Cloud(QWidget):
    def __init__(self, pet, feud):
        super().__init__(None, pet.windowFlags())
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setWindowTitle("PixelPet fight")
        adopt(self)
        self.setFixedSize(W * SCALE, H * SCALE)
        self.feud = feud
        self.frame = QImage()
        self.step = None

    def tick(self):
        f = self.feud
        if f.phase != "brawl":
            self.step = None
            self.hide()
            return
        self.move(round(f.spot[0] - self.width() / 2), round(f.spot[1] - self.height() + 10))
        if self.step != int(f.age * 15):
            self.step = int(f.age * 15)
            self.frame = cloud(self.step / 15, [a.kind for a in f.cast]).scaled(self.size())
            set_clickable(self, visible_rects(self.frame))
            self.update()
        if not self.isVisible():
            self.show()
            self.raise_()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
        p.drawImage(0, 0, self.frame)

    def mousePressEvent(self, _):
        self.feud.break_up()
