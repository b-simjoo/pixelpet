"""The portal: a swirling pixel disc. The bent light around it is drawn by ripple/ripple.qml inside KWin."""
import math

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QImage, QPainter
from PyQt6.QtWidgets import QWidget

from system import adopt

SIZE = 178          # window size and life must match ripple/
LIFE = 1.7          # seconds
KNOCK_SIZE, KNOCK_LIFE = 122, 0.45
CELL = 2            # screen pixels per portal pixel
RINGS = [QColor(c) for c in ("#1b0f3b", "#3b1d7a", "#6a35c9", "#a45cff", "#5ce1e6", "#e9d8ff")]


def openness(age):
    """0 closed .. 1 wide open."""
    t = age / LIFE
    if not 0 < t < 1:
        return 0.0
    ease = lambda v: v * v * (3 - 2 * v)
    return ease(min(1, t / 0.22)) * (1 - ease(max(0, (t - 0.72) / 0.28)))


def disc(age):
    n = SIZE // CELL
    img = QImage(n, n, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(Qt.GlobalColor.transparent)
    size = openness(age)
    rx, ry = 13 * size, 17 * size
    if rx < 0.8:
        return img
    for y in range(int(n / 2 - ry) - 3, int(n / 2 + ry) + 4):
        for x in range(int(n / 2 - rx) - 3, int(n / 2 + rx) + 4):
            dx, dy = (x + 0.5 - n / 2) / rx, (y + 0.5 - n / 2) / ry
            r, a = math.hypot(dx, dy), math.atan2(dy, dx)
            r += 0.07 * math.sin(a * 5 + age * 9) + 0.04 * math.sin(a * 9 - age * 14)  # ragged, wavy rim
            if r < 1:
                band = r * 3.4 + 0.9 * math.sin(a * 2 + r * 6 - age * 11)
                i = 5 if r > 0.9 else 4 if r > 0.78 else max(0, min(3, int(band)))
                img.setPixelColor(x, y, RINGS[i])
    for i in range(10):  # sparks thrown out along a spiral
        life = (age * 1.4 + i * 0.37) % 1
        a, r = i * 2.4 + life * 2.5, 0.9 + life * 0.9
        if size > 0.3:
            img.setPixelColor(int(n / 2 + math.cos(a) * rx * r), int(n / 2 + math.sin(a) * ry * r), RINGS[4 + i % 2])
    return img


class Portal(QWidget):
    def __init__(self, flags):
        super().__init__(None, flags | Qt.WindowType.WindowTransparentForInput)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setWindowTitle("PixelPet portal")
        adopt(self)
        self.setFixedSize(SIZE, SIZE)  # an odd size on purpose: ripple.qml knows portals by it
        self.frame = QImage()
        self.born = None

    def tick(self, portal, now):
        """portal: (x, y, birth) or None."""
        if portal is None:
            if self.born is not None:
                self.born = None
                self.hide()
            return
        x, y, birth = portal
        self.frame = disc(now - birth).scaled(SIZE, SIZE)
        if self.born != birth:  # a fresh window each time: that is what starts the ripple
            self.hide()
            self.born = birth
            self.move(round(x - SIZE / 2), round(y - SIZE / 2))
            self.show()
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
        p.drawImage(0, 0, self.frame)


class Knock(QWidget):
    """An empty window that tells ripple.qml where the cat hit something."""

    def __init__(self, flags):
        super().__init__(None, flags | Qt.WindowType.WindowTransparentForInput)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setFixedSize(KNOCK_SIZE, KNOCK_SIZE)
        adopt(self)
        self.born = None

    def tick(self, knock, now):
        if knock and now - knock[2] < KNOCK_LIFE:
            if knock[2] != self.born:
                self.hide()
                self.born = knock[2]
                self.move(round(knock[0] - KNOCK_SIZE / 2), round(knock[1] - KNOCK_SIZE / 2))
                self.show()
        else:
            self.hide()
