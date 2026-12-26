"""The "cat's looks" page: ready-made cats, a colour per part, and a live preview."""
import random

from PyQt6.QtCore import QSize, Qt, QTimer
from PyQt6.QtGui import QColor, QIcon, QImage, QPainter, QPixmap
from PyQt6.QtWidgets import (QCheckBox, QColorDialog, QGridLayout, QGroupBox, QHBoxLayout, QPushButton,
                             QToolButton, QVBoxLayout, QWidget)

import sprites

PARTS = [("coat", "بدن"), ("stripes", "راه‌راه‌ها"), ("belly", "شکم و پنجه‌ها"), ("nose", "بینی و گوش"),
         ("eyes", "چشم‌ها"), ("outline", "خط دور"), ("phones", "هدفون و تشک"), ("roof", "سقف خونه")]

PRESETS = [
    ("نارنجی", {}),
    ("سیاه", dict(coat="#45404f", stripes="#363140", belly="#5b5568", nose="#d98a9b", eyes="#ffe14d",
                  outline="#17131d", phones="#9b7bff", roof="#6d5bd0")),
    ("کت‌وشلواری", dict(coat="#45404f", stripes="#363140", belly="#fbf7f2", nose="#f58f9d", eyes="#9be564",
                        outline="#17131d", phones="#ff5f6d", roof="#3f6fd1")),
    ("خاکستری", dict(coat="#a3adba", stripes="#76818f", belly="#eef2f6", nose="#f0a0ad", eyes="#2b3a4a",
                     outline="#39414d", phones="#ffb347", roof="#4f86c6")),
    ("سفید", dict(coat="#fbf7f0", stripes="#ece3d6", belly="#ffffff", nose="#ffacb8", eyes="#2f7fd0",
                  outline="#6d5f66", phones="#ff8fb1", roof="#ff8fb1")),
    ("شکلاتی", dict(coat="#9c6b4a", stripes="#734a31", belly="#ecd2b3", nose="#e58f8f", eyes="#22140f",
                    outline="#35211a", phones="#7ccf7a", roof="#4c9a5b")),
    ("کرم", dict(coat="#f1dcb8", stripes="#dcbb8a", belly="#fff8ea", nose="#f2a0a0", eyes="#4a3326",
                 outline="#6b5140", phones="#6fb7e9", roof="#e08e45")),
    ("صورتی", dict(coat="#ffb3cf", stripes="#ff8bb4", belly="#fff0f6", nose="#ff5f92", eyes="#5a2244",
                   outline="#7a3358", phones="#8ce0d2", roof="#b57bee")),
]


def clean(look):
    """Keep only valid settings, whatever the config file contains."""
    look = look if isinstance(look, dict) else {}
    out = {k: QColor(v).name() for k, v in look.items()
           if k in sprites.PARTS and isinstance(v, str) and QColor(v).isValid()}
    out["striped"] = look.get("striped", True) is not False
    return out


def portrait(look, scale=2):
    """A cat with the given looks, leaving the current ones untouched."""
    current = sprites.current_look()
    sprites.set_look(look)
    img = sprites.cat("sit").copy(3, 6, 20, 20).scaled(20 * scale, 20 * scale)
    sprites.set_look(current)
    return QPixmap.fromImage(img)


class Preview(QWidget):
    SCALE = 4

    def __init__(self):
        super().__init__()
        self.t = 0
        self.setFixedSize(104 * self.SCALE, 34 * self.SCALE)
        self.timer = QTimer(self, interval=140, timeout=self.advance)

    def showEvent(self, _):
        self.timer.start()

    def hideEvent(self, _):
        self.timer.stop()

    def advance(self):
        self.t += 1
        self.update()

    def paintEvent(self, _):
        img = QImage(104, 34, QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(QColor("#8fa3b5"))
        p = QPainter(img)
        t = self.t
        p.fillRect(0, 31, 104, 3, QColor("#74879a"))
        p.drawImage(1, 5, sprites.cat("walk", t % 12))
        p.drawImage(33, 5, sprites.cat("sit", t // 4 % 2, "happy" if t // 16 % 2 else "open", (0, 0, 1, 2)[t % 4], True))
        p.drawImage(65, 1, sprites.house(False))
        p.setClipRect(70, 13, 26, 16)
        p.drawImage(70, 3, sprites.cat("lounge", t // 6 % 2, "closed" if t % 20 == 0 else "-1,0"))
        p.setClipping(False)
        p.drawImage(65, 1, sprites.house(True))
        p.end()
        QPainter(self).drawImage(0, 0, img.scaled(self.size()))


class Customize(QWidget):
    def __init__(self, look, changed):
        """changed(look) is called after every change."""
        super().__init__()
        self.changed = changed
        self.look = clean(look)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.preview = Preview()

        ready = QGroupBox("گربه‌های آماده")
        grid = QGridLayout(ready)
        for i, (name, colours) in enumerate(PRESETS):
            b = QToolButton(text=name, icon=QIcon(portrait(colours)), iconSize=QSize(40, 40))
            b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            b.setMinimumWidth(92)
            b.clicked.connect(lambda _, c=colours: self.apply({**c, "striped": True}))
            grid.addWidget(b, i // 4, i % 4)

        own = QGroupBox("رنگ‌های خودت")
        grid = QGridLayout(own)
        self.swatches = {}
        for i, (part, name) in enumerate(PARTS):
            b = QPushButton(name)
            b.setIconSize(QSize(20, 20))
            b.clicked.connect(lambda _, k=part, n=name: self.pick(k, n))
            self.swatches[part] = b
            grid.addWidget(b, i // 4, i % 4)
        self.striped = QCheckBox("راه‌راه باشه")
        self.striped.toggled.connect(lambda on: self.apply({**self.look, "striped": on}))
        grid.addWidget(self.striped, 2, 0, 1, 2)

        lucky = QPushButton("شانسی")
        lucky.clicked.connect(self.shuffle)
        buttons = QHBoxLayout()
        buttons.addWidget(lucky)
        buttons.addStretch(1)

        box = QVBoxLayout(self)
        box.addWidget(self.preview, 0, Qt.AlignmentFlag.AlignCenter)
        for w in (ready, own):
            box.addWidget(w)
        box.addLayout(buttons)
        self.refresh()

    def apply(self, look):
        look = clean(look)
        if look != self.look:
            self.look = look
            self.changed(look)
        self.refresh()

    def refresh(self):
        for part, b in self.swatches.items():
            pix = QPixmap(20, 20)
            pix.fill(QColor(self.look.get(part, sprites.DEFAULT_LOOK[part])))
            b.setIcon(QIcon(pix))
        self.striped.setChecked(self.look["striped"])
        self.swatches["stripes"].setEnabled(self.look["striped"])
        self.preview.update()

    def pick(self, part, name):
        before = dict(self.look)
        dialog = QColorDialog(QColor(self.look.get(part, sprites.DEFAULT_LOOK[part])), self)
        dialog.setWindowTitle(name)
        dialog.currentColorChanged.connect(lambda c: self.apply({**self.look, part: c.name()}))
        if not dialog.exec():
            self.apply(before)

    def shuffle(self):
        hue = lambda h, s, v: QColor.fromHsvF(h % 1, s, v).name()
        h = random.random()
        s, v = random.uniform(0.1, 0.6), random.uniform(0.55, 1)
        other = h + random.uniform(0.3, 0.7)
        self.apply(dict(coat=hue(h, s, v), stripes=hue(h - 0.02, min(1, s + 0.15), v * 0.75),
                        belly=hue(h + 0.03, s * 0.3, 1), nose=hue(0.96, 0.4, 1), eyes=hue(h, 0.6, 0.18),
                        outline=hue(h - 0.03, 0.5, 0.28), phones=hue(other, 0.65, 0.85),
                        roof=hue(other + 0.15, 0.6, 0.85), striped=random.random() < 0.7))
