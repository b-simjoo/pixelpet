"""Pictures of the toys, and the see-through window that shows them lying about."""
from functools import lru_cache

from PyQt6.QtCore import QRect, Qt
from PyQt6.QtGui import QColor, QImage, QPainter
from PyQt6.QtWidgets import QWidget

from system import adopt, set_clickable

SCALE = 2
# a and b are the main colour and its shade, different from toy to toy
TINTS = [("#e8505b", "#b23345"), ("#3aa6dd", "#2677a8"), ("#58b368", "#3b8449"), ("#b06ae0", "#7f45ab")]
COLORS = {"K": "#33232c", "W": "#ffffff", "w": "#d9dbe3", "Y": "#ffd23f", "y": "#dd9f2b", "N": "#c08a55",
          "n": "#93643a", "G": "#8f97a6", "g": "#666e7e", "P": "#f58f9d", "O": "#f08a3c"}

PICTURES = [
    # striped ball
    ["...KKKKK...", "..KaaWaaK..", ".KaaWWWaaK.", "KaaaWWWaaaK", "KaaWWWWWaaK", "KWWWYYYWWWK", "KbaWWWWWaaK",
     "KbaaWWWaabK", ".KbaWWWabK.", "..KbbWbbK..", "...KKKKK..."],
    # yarn
    ["...KKKKKK....", "..KaabaabK...", ".KabaabaabK..", "KaabaabaabaK.", "KbaabbbaabaK.", "KabbaaabbabK.",
     "KaabbbbbaabK.", "KbaaaaaaabaK.", ".KabbbbbabK..", "..KaaaaabK..a", "...KKKKKK.aa.", ".........a..."],
    # fish
    ["....KKKKK....K", "..KKaaaaaKK.KK", ".KaaaabaaaaKaK", "KaKaaabaabaaaK", "KaaaaabaabaaaK", "KWaaaabaaaaKaK",
     ".KWWWWWWaKK.KK", "..KKKKKKK....K"],
    # sock
    ["..KKKKKKK", "..KWWWWWK", "..KaaaaaK", "..KWWWWWK", "..KaaaaaK", "..KaaaaaK", ".KWaaaaaK", "KWWaaaabK",
     "KWWaaabbK", "KWaaabbK.", ".KKKKKK.."],
    # toy mouse
    ["......KK......", ".....KPPK.....", "..KKKGPPKK....", ".KGGGGKKGGK...", "KGKGGGGGGGGK..", "PGGGGGGGGGGKPP",
     "KKKKKKKKKKKK..P"],
    # fish bone
    ["........K..K..K...", ".KKKK..KWKKWKKWK.KK", "KWWWWK.KWKKWKKWKKWK", "KWKWWWWWWWWWWWWWWWK", "KWWWWK.KWKKWKKWKKWK",
     ".KKKK..KWKKWKKWK.KK", "........K..K..K..."],
    # cardboard box
    ["..KKKKKKKKKKKK..", ".KNNNNNNNNNNNNK.", "KNNNNNNNNNNNNNNK", "KKKKKKKKKKKKKKKK", "KNNNNNYYYYNNNNnK",
     "KNNNNNYYYYNNNNnK", "KNNNNNNyyNNNNNnK", "KNNNNNNNNNNNNNnK", "KNNKKKNNNNNNNNnK", "KNNNNNNNNNNNNnnK",
     "KnnnnnnnnnnnnnnK", "KKKKKKKKKKKKKKKK"],
    # rubber duck
    ["...KKKK.....", "..KYYYYK....", "..KYKYYK....", "OOOYYYYK..K.", ".OOYYYYKKKYK", "..KYYYYYYYYK", ".KYYYYyyyYYK",
     ".KYYYYYyyYYK", ".KyYYYYYYyK.", "..KKKKKKKK.."],
    # pencil
    [".KKKKKKKKKKKKK..", "KPPwKaaaaaaaNNK.", "KPPwKWWWWWWWNNKK", "KPPwKbbbbbbbNNK.", ".KKKKKKKKKKKKK.."],
    # mug
    [".KKKKKKKK...", "KnnnnnnnnK..", "KaaaaaaaaKK.", "KaaaWaaaaKaK", "KaaWWWaabK.K", "KaaaWaaabKaK", "KaaaaaaabKK.",
     "KaaaaaabbK..", ".KKKKKKKK..."],
    # feather on a stick
    ["..........KK..", "........KKaaK.", "......KKaabaK.", ".....KaabaaK..", "....KabaaaK...", "....KbaaaK....",
     "....KKKKK.....", "...nn.........", "..nn..........", ".nn...........", "nn............"],
    # slipper
    ["....KKKKKKK.....", "..KKaaaaaaaKKKK.", ".KaaaaaWaaakkkkK", "KaaaaaWWWaakkkkK", "KbaaaaaWaaaaaaaK", "KbbbbbbbbbbbbbbK",
     ".KKKKKKKKKKKKKK."],
    # crumpled paper
    ["...KKKK...", ".KKWWwWKK.", "KWWwWWwWWK", "KWwWWwWWwK", "KwWWwWWWWK", "KWWwWWwWwK", ".KwWWwWwK.", "..KKKKKK.."],
    # bell
    ["....KKK....", "...KYYYK...", "..KYYWYYK..", ".KYYWYYYyK.", ".KYYYYYYyK.", ".KKKKKKKKK.", ".KYYYKYYyK.",
     "..KYYKyyK..", "...KKKKK..."],
    # banana skin
    ["......KK......", ".....KnnK.....", ".....KYYK.....", "..KKKYYYYKKK..", ".KYYYYYyYYYYK.", "KYYyKYYyKKYYyK", "KyyK.KYYK.KyyK",
     ".KK..KyyK..KK.", "......KK......"],
]


@lru_cache(maxsize=None)
def picture(kind, tint):
    rows = PICTURES[kind]
    img = QImage(max(map(len, rows)), len(rows), QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(Qt.GlobalColor.transparent)
    colors = {**COLORS, "k": "#6b3a44", **dict(zip("ab", TINTS[tint % len(TINTS)]))}
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch != ".":
                img.setPixelColor(x, y, QColor(colors[ch]))
    return img


@lru_cache(maxsize=1500)
def lying(kind, tint, turn):
    """The toy at screen size, turned by turn * 15 degrees."""
    img = picture(kind, tint)
    n = int((img.width() ** 2 + img.height() ** 2) ** 0.5) * SCALE + 4
    out = QImage(n, n, QImage.Format.Format_ARGB32_Premultiplied)
    out.fill(Qt.GlobalColor.transparent)
    p = QPainter(out)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, turn % 6 != 0)
    p.translate(n / 2, n / 2)
    p.rotate(turn * 15)
    p.scale(SCALE, SCALE)
    p.drawImage(-img.width() // 2, -img.height() // 2, img)
    p.end()
    return out


class Mess(QWidget):
    """One window over all screens. Only the toys themselves take clicks."""

    def __init__(self, pet):
        super().__init__(None, pet.windowFlags())
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setWindowTitle("PixelPet toys")
        adopt(self)
        self.pet = pet
        self.shown = {}        # toy -> (image, rectangle)
        self.solid = None

    def tick(self):
        """True if the window has just appeared, on top of the cat."""
        world, toys = self.pet.world, self.pet.brain.toys
        if not toys or world.busy():
            if not toys:
                self.shown, self.solid = {}, None
            self.hide()
            return False
        x0, x1, bottom = world.bounds()
        top = min(s[1] for s in world.screens)
        area = QRect(x0, top, x1 - x0, bottom - top)
        if self.geometry() != area:
            self.setGeometry(area)
            self.shown = {}
        if self.isVisible() and len(self.shown) == len(toys) and self.solid is not None \
                and len(self.solid) == len(toys) and not any(t.moving for t in toys):
            return False       # nothing stirs
        old, self.shown = self.shown, {}
        for toy in toys:
            img = lying(toy.kind, toy.tint, round(toy.angle / 15) % 24)
            box = QRect(round(toy.x - x0 - img.width() / 2), round(toy.y - top - img.height() / 2), img.width(), img.height())
            self.shown[toy] = img, box
            before = old.pop(toy, None)
            if not before or before[1] != box or before[0] is not img:
                self.update(box)
                if before:
                    self.update(before[1])
        for _, box in old.values():
            self.update(box)
        solid = [(b.x() + b.width() // 5, b.y() + b.height() // 5, b.width() * 3 // 5, b.height() * 3 // 5)
                 for t, (_, b) in self.shown.items() if not t.moving]
        if solid != self.solid:
            self.solid = solid
            set_clickable(self, solid)
        if self.isVisible():
            return False
        self.show()
        set_clickable(self, solid)
        return True

    def paintEvent(self, e):
        p = QPainter(self)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear)
        p.setClipRegion(e.region())
        p.fillRect(e.rect(), Qt.GlobalColor.transparent)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
        for img, box in self.shown.values():
            if e.region().intersects(box):
                p.drawImage(box.topLeft(), img)

    def mousePressEvent(self, e):
        """A click sends one toy flying."""
        if e.button() == Qt.MouseButton.RightButton:
            return self.pet.menu.popup(e.globalPosition().toPoint())
        spot = e.position().toPoint()
        for toy, (_, box) in reversed(self.shown.items()):
            if box.contains(spot) and not toy.moving:
                pos = e.globalPosition()
                return self.pet.brain.flick(toy, (pos.x(), pos.y()))
