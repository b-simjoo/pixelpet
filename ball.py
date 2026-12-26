"""The window of the ball (or fish) the user throws for the cat."""
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPainter
from PyQt6.QtWidgets import QWidget

from system import adopt, set_clickable
from toys import lying

SIZE = 260     # much larger than the ball, so that a quick pointer is still over it when it lets go


def fingers(e):
    """How far two fingers on a trackpad went, or None for the notch of a wheel. What rolls on after them is (0, 0)."""
    phase = e.phase()
    if phase == Qt.ScrollPhase.NoScrollPhase:
        return None
    if phase in (Qt.ScrollPhase.ScrollMomentum, Qt.ScrollPhase.ScrollBegin):      # what rolls on also starts with a ScrollBegin
        return 0, 0
    way = 1 if e.inverted() else -1       # "natural" scrolling goes with the fingers
    return e.pixelDelta().x() * way, e.pixelDelta().y() * way


class BallWindow(QWidget):
    def __init__(self, pet):
        super().__init__(None, pet.windowFlags())
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setWindowTitle("PixelPet ball")
        adopt(self)
        self.setFixedSize(SIZE, SIZE)
        self.brain = pet.brain
        self.key = None
        self.image = None
        self.area = None

    def tick(self):
        ball = self.brain.ball
        if not ball or not ball.held and self.brain.w.fullscreen(ball.x, ball.y):
            self.hide()
            return
        key = (ball.kind, ball.tint, 0 if ball.mouth else round(ball.angle / 15) % 24)
        if key != self.key:
            self.key = key
            self.image = lying(*key)
            self.update()
        area = "all" if ball.held else "none" if ball.mouth else "ball"
        if area != self.area:
            self.area = area
            r = 22
            set_clickable(self, {"all": [(0, 0, SIZE, SIZE)], "none": [],
                                 "ball": [(SIZE // 2 - r, SIZE // 2 - r, 2 * r, 2 * r)]}[area])
            self.raise_()
        self.move(round(ball.x) - SIZE // 2, round(ball.y) - SIZE // 2)
        if not self.isVisible():
            self.show()
            self.raise_()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
        p.fillRect(self.rect(), Qt.GlobalColor.transparent)
        if self.image:
            p.drawImage((SIZE - self.image.width()) // 2, (SIZE - self.image.height()) // 2, self.image)

    def mousePressEvent(self, e):
        if not self.brain.ball:
            return
        if e.button() == Qt.MouseButton.RightButton:
            self.brain.ball = None
        elif e.button() == Qt.MouseButton.LeftButton:
            self.brain.take_ball()

    def wheelEvent(self, e):
        moved = fingers(e)
        if moved:
            self.brain.push_ball(*moved, e.timestamp() / 1000)
            if e.phase() in (Qt.ScrollPhase.ScrollEnd, Qt.ScrollPhase.ScrollMomentum):
                self.brain.let_ball(e.timestamp() / 1000)
        e.accept()

    def mouseReleaseEvent(self, e):
        ball = self.brain.ball
        if ball and ball.held and e.button() == Qt.MouseButton.LeftButton:
            self.brain.throw_ball(*(v * 1.1 for v in self.brain.pull))
