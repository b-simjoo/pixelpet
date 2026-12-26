"""Pixel-art animals. The cat and the dog share one skeleton; the mouse has its own. Assembled from small text grids so the head can bob on its own."""
from functools import lru_cache

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QImage, QPainter, QTransform

SIZE = 26  # the cat lives in a SIZE x SIZE logical canvas, feet on the bottom row

COLORS = {
    "K": "#3b2530", "O": "#f29a4a", "S": "#cf6f2c", "C": "#ffe6c4", "P": "#f58f9d",
    "E": "#2a1b26", "W": "#ffffff", "H": "#37c2b8", "h": "#1f7f86",
    "B": "#a8683f", "b": "#7d4a2e", "D": "#7a5060", "T": "#d9485f", "t": "#a93149", "M": "#5fc9c0",
    "R": "#ff4d6d", "N": "#8a6cff", "Z": "#7fb2ff", "Y": "#ffd23f",
}

# what the user can recolour -> the letters it paints, with a lightness factor for shades
PARTS = {
    "coat": [("O", 100)], "stripes": [("S", 100)], "belly": [("C", 100)], "nose": [("P", 100)],
    "eyes": [("E", 100)], "outline": [("K", 100)],
    "phones": [("H", 100), ("h", 62), ("M", 125)], "roof": [("T", 100), ("t", 76)],
}
DEFAULT_LOOK = {part: COLORS[letters[0][0]] for part, letters in PARTS.items()}
_look = {}


def current_look():
    return dict(_look)


def set_look(look):
    """look: {part: "#rrggbb", "striped": bool}; missing parts get the orange tabby's colours."""
    _look.clear()
    _look.update(look)
    for part, letters in PARTS.items():
        base = QColor(look.get(part, DEFAULT_LOOK[part]))
        for letter, light in letters:
            COLORS[letter] = (base.lighter(light) if light >= 100 else base.darker(10000 // light)).name()
    if not look.get("striped", True):
        COLORS["S"] = COLORS["O"]
    for cached in (animal, icon, house):
        cached.cache_clear()


HEAD = [
    ".K.......K.",
    "KOK.....KOK",
    "KPOKKKKKOPK",
    "KOOOSOSOOOK",
    "KOOOOOOOOOK",
    "KOOOOOOOOOK",
    "KOOCCPCCOOK",
    ".KOOCCCOOK.",
    "..KKKKKKK..",
]
EYES = {  # (x, y, colour) relative to the head
    "open": [(3, 4, "E"), (3, 5, "E"), (7, 4, "E"), (7, 5, "E")],
    "closed": [(2, 5, "E"), (3, 5, "E"), (7, 5, "E"), (8, 5, "E")],
    "happy": [(2, 5, "E"), (3, 4, "E"), (4, 5, "E"), (6, 5, "E"), (7, 4, "E"), (8, 5, "E")],
    "wide": [(2, 4, "W"), (3, 4, "E"), (2, 5, "W"), (3, 5, "E"),
             (7, 4, "E"), (8, 4, "W"), (7, 5, "E"), (8, 5, "W")],
}
EYES["yawn"] = EYES["closed"] + [(x, y, "K") for x in (4, 6) for y in (6, 7)] + [(5, 6, "K"), (5, 7, "R"), (5, 8, "K")]
EYES["dizzy"] = [(x + dx, 4 + dy, "E") for x in (3, 7) for dx, dy in ((-1, -1), (1, -1), (0, 0), (-1, 1), (1, 1))]
# pupils that follow something: "dx,dy" with dx, dy in -1..1
EYES.update({f"{dx},{dy}": [(x + dx, y + dy, c) for x, y, c in EYES["open"]]
             for dx in (-1, 0, 1) for dy in (-1, 0, 1)})
PHONES = [(3, 1, "H"), (4, 0, "H"), (5, 0, "H"), (6, 0, "H"), (7, 1, "H"), (4, 1, "h"),
          (5, 1, "h"), (6, 1, "h")] + [
    (x, y, c) for y in (4, 5, 6) for x, c in ((-1, "h"), (0, "H"), (10, "H"), (11, "h"))]

CAP = [  # for naps at night; its tip hangs down behind
    "....NNNN...",
    "..NNNNNNN..",
    ".NNWNNNWNN.",
    "NNNNNNNNNNN",
    "WWWWWWWWWWW",
]
# a bulldog: frown, jowls, two teeth sticking up, a chest like a barrel
DOG_HEAD = [
    "..KK.....KK..",
    ".KSSKKKKKSSK.",
    "KSSSOOOOOSSSK",
    "KSOKKOOOKKOSK",
    "KOOOOOCOOOOOK",
    "KOOOOCCCOOOOK",
    "KOCCCPPPCCCOK",
    "KCCCCCPCCCCCK",
    "KCCWKKKKKWCCK",
    ".KCCCCCCCCCK.",
    "..KKKKKKKKK..",
]
DOG_BODY = [
    ".KKKKKKKKKKKK.",
    "KOOSSSSOOOOOOK",
    "KOOSSSSOOOOOOK",
    "KOOOSSOOOOOOOK",
    "KOOOOOOOCCCCOK",
    "KKOOOOOCCCCCCK",
    ".KKKKKKCCCCCK.",
    "......KKKKKK..",
]
DOG_SIT = [
    "..KKKKKKKKKK..",
    ".KOOOOOOOOOOK.",
    "KOOOCCCCCCOOOK",
    "KOOCCCCCCCCOOK",
    "KOOCCCCCCCCOOK",
    "KOSOCCCCCCOSOK",
    "KOSOOKKKKOOSOK",
    "KOCCOK..KOCCOK",
    ".KKKK....KKKK.",
]
MOUSE = [
    ".......KK.KK..",
    "......KPPKPPK.",
    "..KKKKKPPKPPK.",
    ".KOOOOOOOOOOK.",
    "KOOOOOOOOOOOOK",
    "KOOOOOOOOOOOOP",
    "KOOOOOOOOOOOOK",
    ".KCCCCCCCCCCK.",
    "..KKKKKKKKKK..",
]
MOUSE_SIT = [
    "..KK...KK..",
    ".KPPK.KPPK.",
    ".KPPKKKPPK.",
    "..KOOOOOK..",
    "..KOOOOOK..",
    "..KOOPOOK..",
    ".KKOOOOOKK.",
    ".KOCCCCCOK.",
    ".KOPCCCPOK.",
    ".KOCCCCCOK.",
    "..KPPKPPK..",
]
MOUSE_NAP = [
    "...KKKKKKK...",
    ".KKOOOOOPPKK.",
    "KOOOOOOOPPOOK",
    "KOOOOOOOOOOOK",
    "KOOOOOOOOKKOP",
    ".KKKKKKKKKKK.",
]
# colours that differ from the (recolourable) cat
COATS = {
    "cat": {},
    "dog": {"K": "#2e211d", "O": "#b27d50", "S": "#7c4f31", "C": "#f3e3cb", "P": "#1f1515", "E": "#1f1515"},
    "mouse": {"K": "#3d2f36", "O": "#a88672", "C": "#ead9c8", "P": "#f7a3b0", "E": "#1d1216"},
}
_kind = "cat"  # whose picture is being drawn

BODY = [
    ".KKKKKKKKKKKK.",
    "KOOSOOSOOSOOOK",
    "KOOSOOSOOSOOOK",
    "KOOOOOOOOOOOOK",
    "KOCCCCCCCCCOOK",
    ".KKKKKKKKKKKK.",
]
SIT = [
    "...KKKKKK...",
    "..KOOOOOOK..",
    ".KOSOCCOOOK.",
    ".KOOCCCCOOK.",
    "KOSOCCCCOSOK",
    "KOOOCCCCOOOK",
    "KOSOOKKOOSOK",
    "KOOCOKKOCOOK",
    ".KKKKKKKKKK.",
]
HANG = [
    "..KOOCCOOK..",
    ".KOOCCCCOOK.",
    ".KSOCCCCOSK.",
    ".KOOCCCCOOK.",
    ".KSOOCCOOSK.",
    ".KOOKKKKOOK.",
    ".KOOK..KOOK.",
    ".KCCK..KCCK.",
    "..KK....KK..",
]
# paws of a dancer on its hind legs, for the side they are drawn on; the other one is mirrored
PAW_UP = [".KK...", "KCCK..", "KCCK..", "KOOK..", "KSOK..", "KOOK..", ".KOOK.", ".KSOOK", "..KOOO", "...KKO"]
PAW_DOWN = ["...KKK", "..KOOK", ".KOOK.", "KOOK..", "KCCK..", ".KK..."]
LOAF = [
    "...KKKKKKKKKK...",
    "..KOOSOOSOOSOK..",
    ".KOOOSOOSOOSOOK.",
    "KOOOOOOOOOOOOOOK",
    "KOCCOOOOOOOOCCOK",
    ".KKKKKKKKKKKKKK.",
]
BELLY = [
    "...KKKKKKKKK...",
    ".KKCCCCCCCCCKK.",
    "KOCCCCCCCCCCCOK",
    "KOOCCCCCCCCCOOK",
    "KOOOOOOOOOOOOOK",
    ".KKKKKKKKKKKKK.",
]
CURL = [
    "......KKKKKK......",
    "....KKOSOOSOKK....",
    "...KOOSOOSOOSOK...",
    "..KOOSOOSOOSOOOK..",
    ".KOOOOOSOOSOOOOOK.",
    ".KOSOOOOOOOOOOSOK.",
    "KOOOSOOOOOOOOSOOOK",
    "KOOOOOOOOOOOOOOOOK",
    "KOOOOOOOOOOOOOOOOK",
    ".KOOOOOOOOOOOOOOK.",
    ".KOOOOOOOOOOOOOOK.",
    "..KOOCCCCCCCCOOK..",
    "...KKOCCCCCCOKK...",
    ".....KKKKKKKK.....",
]
ARCH = [
    "...K..K..K....",
    ".K.KKKOKKOKK..",
    ".KKOOKOOKOOKK.",
    "KOOSOOSOOSOOOK",
]
PUFF_TAIL = ["..K..", "KKOKK", ".KOK.", "KOOOK", "KSOSK", "KOOOK", "KSOSK", "KOOOK", ".KOOK", "..KOO"]
TAILS = [
    [(3, 17), (2, 16), (1, 15), (1, 14), (1, 13), (2, 12)],
    [(3, 17), (2, 16), (1, 15), (0, 14), (0, 13), (0, 12)],
    [(3, 17), (2, 17), (1, 16), (0, 15), (0, 14), (1, 13)],
]
SIT_TAILS = [
    [(7, 24), (6, 24), (5, 24), (4, 23), (3, 22)],
    [(7, 24), (6, 24), (5, 24), (4, 24), (3, 24)],
]
LEG_X = [5, 8, 12, 15]
LEG_FRAMES = [  # dx, lift for each leg
    [(0, 0), (0, 0), (0, 0), (0, 0)],
    [(1, 0), (-1, 1), (1, 1), (-1, 0)],
    [(0, 0), (0, 0), (0, 0), (0, 0)],
    [(-1, 1), (1, 0), (-1, 0), (1, 1)],
]

ICONS = {
    "heart": ["RR.RR", "RRRRR", ".RRR.", "..R.."],
    "note": ["..NN", "..N.", "..N.", "NNN.", "NN.."],
    "zed": ["ZZZ", "..Z", ".Z.", "ZZZ"],
    "spark": [".N.", "NMN", ".N."],
    "star": ["..Y..", "YYYYY", ".YYY.", ".Y.Y."],
    "bang": ["YY", "YY", "YY", "..", "YY"],
}


def _grid(img, rows, x, y):
    if _kind == "dog":
        for base, own, dx, dy in ((HEAD, DOG_HEAD, -1, 0), (BODY, DOG_BODY, 0, -1), (SIT, DOG_SIT, -1, 0)):
            if rows is base:
                rows, x, y = own, x + dx, y + dy
    for j, row in enumerate(rows):
        for i, ch in enumerate(row):
            if ch == "S" and _kind == "dog" and rows not in (DOG_HEAD, DOG_BODY, DOG_SIT):  # no stripes
                ch = "O"
            if ch != ".":
                _dot(img, x + i, y + j, ch)


def _dot(img, x, y, ch):
    if 0 <= x < img.width() and 0 <= y < img.height():
        img.setPixelColor(x, y, QColor(COATS[_kind].get(ch) or COLORS[ch]))


def _blank(w=SIZE, h=SIZE):
    img = QImage(w, h, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(Qt.GlobalColor.transparent)
    return img


def _tail(img, points):
    if _kind == "dog":  # a stub
        points = points[:3]
    for x, y in points:
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            _dot(img, x + dx, y + dy, "K")
    for x, y in points:
        _dot(img, x, y, "O")
    _dot(img, *points[-1], "C")


def _head(img, x, y, eyes, phones):
    _grid(img, HEAD, x, y)
    for ex, ey, c in EYES[eyes]:
        _dot(img, x + ex, y + ey, c)
    if phones == "cap":
        _grid(img, CAP, x, y - 3)
        _grid(img, ["NN", "NN", "WW", "WW"], x - 2, y + 1)
    elif phones:
        for px, py, c in PHONES:
            _dot(img, x + px, y + py, c)


def _turned_head(img, x, y, eyes, phones, degrees):
    head = _blank(13, 13)
    _head(head, 1, 2, eyes, phones)
    p = QPainter(img)
    p.drawImage(x, y, head.transformed(QTransform().rotate(degrees)))
    p.end()


def _mouse(img, pose, frame, eyes, bob, phones):
    def grid(rows, x, y):
        _grid(img, [r.replace("P", "H") if phones and j < 3 else r for j, r in enumerate(rows)], x, y)

    def eye(x, y):
        if eyes in ("closed", "happy"):
            _dot(img, x, y, "K")
            _dot(img, x - 1, y, "K")
        else:
            _dot(img, x, y, "E")
            _dot(img, x, y - 1, "W" if eyes == "wide" else "E")

    if pose == "scruff":                    # held up by the tail
        for y in range(0, 13):
            _dot(img, 13 + (y // 3 % 2 if y > 2 else 0), y, "P")
        body = _blank(11, 11)
        _grid(body, MOUSE_SIT, 0, 0)
        for x in (3, 7):
            _dot(body, x, 4, "E")
        p = QPainter(img)
        p.drawImage(8 + frame % 2, 12, body.mirrored(True, True))
        p.end()
    elif pose in ("sleep", "roll"):
        grid(MOUSE_NAP, 6, 20)
        for x, y in ((6, 25), (5, 25), (4, 24), (4, 23)):
            _dot(img, x, y, "P")
    elif pose in ("walk", "air", "crouch", "stretch"):
        for i, y in enumerate((22, 23, 23, 22, 21, 21)):
            _dot(img, 5 - i, y - (i > 2 and frame % 2), "P")
        for i, x in enumerate((8, 10, 14, 16)):
            lift = pose == "walk" and (i + frame) % 2
            if pose == "air":
                x += -2 if i < 2 else 2
            if not lift:
                _dot(img, x, 25, "P")
            _dot(img, x, 24, "P")
        grid(MOUSE, 5, 15 + (pose == "crouch"))
        eye(16, 20 + (pose == "crouch"))
    else:                                   # everything else happens sitting up
        for i, (x, y) in enumerate(((8, 25), (7, 25), (6, 24), (5, 24), (4, 23), (4, 22))):
            _dot(img, x, y - (i > 3 and frame % 2), "P")
        grid(MOUSE_SIT, 8, 15 + min(bob, 1))
        eye(11, 19 + min(bob, 1))
        eye(15 + (eyes in ("closed", "happy")), 19 + min(bob, 1))


@lru_cache(maxsize=2048)
def animal(kind, pose, frame=0, eyes="open", bob=0, phones=False, facing=1, turn=0):
    """Any of the animals; the arguments are those of cat()."""
    global _kind
    _kind = kind
    try:
        if kind != "mouse":
            return _draw(pose, frame, eyes, bob, phones, facing, turn)
        img = _blank()
        _mouse(img, pose, frame, eyes, bob, phones is True)
        if facing < 0:
            img = img.mirrored(True, False)
        return img.transformed(QTransform().rotate(turn)) if turn else img
    finally:
        _kind = "cat"


def cat(*args, **kwargs):
    return animal("cat", *args, **kwargs)


def head(kind, eyes="open"):
    x, y, w, h = {"mouse": (8, 15, 11, 7), "dog": (7, 9, 13, 11)}.get(kind, (8, 9, 12, 10))
    return animal(kind, "sit", 0, eyes).copy(x, y, w, h)


def _draw(pose, frame, eyes, bob, phones, facing, turn):
    """pose: walk | sit | sleep | air. bob: head drop in pixels. turn: degrees."""
    if facing < 0 and "," in eyes:  # mirrored below
        dx, dy = eyes.split(",")
        eyes = f"{-int(dx)},{dy}"
    img = _blank()
    if pose == "lounge":
        _grid(img, LOAF, 4, 20)
        _tail(img, [(4, 24), (3, 24), (2, 23 - frame % 2), (1, 22 - 2 * (frame % 2))])
        _head(img, 12, 12 + bob, eyes, phones)
    elif pose == "roll":  # on its side, halfway to showing the belly
        _tail(img, [(4, 24), (3, 24), (2, 23), (1, 22)])
        _grid(img, BELLY, 3, 20)
        for x in (5, 8, 12):
            _grid(img, ["KOOK", "KCCK", ".KK."], x, 22)
        _turned_head(img, 13, 13, eyes, phones, 90)
    elif pose == "belly":  # flat on its back, paws in the air
        _tail(img, [(4, 24), (3, 24), (2, 24), (1, 23 - frame % 2)])
        kick = [(0, 0), (1, 1), (0, 1), (1, 0)][frame % 4]
        hind, fore = [".KK..", "KCCK.", "KOOK.", ".KOOK", "..KOO"], ["..KK.", ".KCCK", "KOOK.", "KOOK."]
        for x, y, rows, k in ((7, 16, hind, kick[1]), (2, 16, hind, kick[0]),
                              (13, 15, fore, kick[0]), (10, 17, fore, kick[1])):
            _grid(img, rows, x, y + k)
        _grid(img, BELLY, 3, 20)
        _turned_head(img, 13, 15, eyes, phones, 180)
    elif pose == "stretch":  # chest down, rump up, front paws reaching out
        reach = frame % 2
        _tail(img, [(4, 15), (3, 13), (3, 11), (4, 9), (5, 8)])
        for lx in (4, 7):
            for y in range(18, 26):
                for i, c in enumerate("KOOK" if _kind == "dog" else "KOK"):
                    _dot(img, lx + i, y, "K" if y == 25 else c)
        for x in range(13, 24 + reach):
            for y, c in ((23, "K"), (24, "O"), (25, "K")):
                _dot(img, x, y, c)
        _dot(img, 23 + reach, 24, "C")
        _dot(img, 24 + reach, 24, "K")
        for i in range(len(BODY[0])):
            for j, row in enumerate(BODY):
                if row[i] != ".":
                    _dot(img, 3 + i, 14 + j + round(i * 5 / 13), row[i])
        _head(img, 13, 15 - reach, eyes, phones)
    elif pose == "scruff":  # held by the nape, limp, paws tucked in
        _tail(img, [(13, 19), (15, 21), (16, 20 + frame % 2), (17, 19)])
        _grid(img, HANG, 7, 11)
        for x in (9, 13):
            _grid(img, ["KOOK", "KCCK", ".KK."], x, 12)
        _head(img, 8, 3, eyes, phones)
        _grid(img, [".KKK.", "KOOOK", "KOSOK", "KOOOK", "KOSOK", "KOOOK"], 11, 0)  # the pinched skin
    elif pose == "sleep":
        _grid(img, LOAF, 4, 20)
        _tail(img, [(4, 24), (5, 24), (6, 24), (7, 24)])
        _head(img, 12, 14 + frame % 2, "closed", phones)
    elif pose == "ball":  # rolled up, nose under the tail
        _grid(img, CURL, 4, 12)
        _head(img, 8, 14 + frame % 2, eyes, False)
        _tail(img, [(6, 23), (7, 24), (8, 24), (9, 24), (10, 24), (11, 24), (12, 24)])
    elif pose == "puff":  # back arched, every hair on end
        _grid(img, PUFF_TAIL, 1 + frame % 2, 6)
        for lx in LEG_X:
            for y in range(20, 26):
                for i, c in enumerate("KOK"):
                    _dot(img, lx + i, y, "K" if y == 25 else c)
        _grid(img, BODY, 4, 15)
        _grid(img, ARCH, 4, 12)
        _head(img, 13, 11, eyes, phones)
    elif pose == "crouch":  # low to the ground, rump wiggling
        wag = frame % 2
        _tail(img, [(x + wag, y + 3) for x, y in TAILS[frame % 3]])
        for lx in LEG_X:
            for i, c in enumerate("KOOK" if _kind == "dog" else "KOK"):
                _dot(img, lx + i, 24, c)
                _dot(img, lx + i, 25, "K")
        _grid(img, BODY, 3 + wag, 18)
        _head(img, 13, 14, eyes, phones)
    elif pose == "hang":  # front paws hooked over something at the top centre
        for x in (9, 14):
            for y in range(0, 9):
                for i, c in enumerate("KCCK" if y in (1, 2) else ".KK." if y == 0 else "KOOK"):
                    if c != ".":
                        _dot(img, x + i, y, c)
        _tail(img, [(13, 17), (14, 19), (13 + frame % 3, 21), (12 + frame % 3, 23)])
        _grid(img, HANG, 7, 14)
        _head(img, 8, 6, eyes, phones)
    elif pose == "cheer":  # up on the hind legs; frame: right paw up, left, both, none
        sway = (1, -1, 0, 0)[frame % 4]
        _tail(img, SIT_TAILS[frame % 2])
        for side, up in ((0, frame % 4 in (1, 2)), (1, frame % 4 in (0, 2))):
            rows, x, y = (PAW_UP, 2, 9) if up else (PAW_DOWN, 4, 17)
            _grid(img, [r[::-1] for r in rows] if side else rows, 20 - x if side else x, y + bob)
        _grid(img, HANG, 7, 17)
        _head(img, 8 + sway, 8 + bob, eyes, phones)
    elif pose == "paw":  # sitting, batting at something in front
        _tail(img, SIT_TAILS[frame % 2])
        _grid(img, SIT, 5, 17)
        _head(img, 6, 9, eyes, phones)
        rows = ["KKKKK..", "KOOOCCK", "KOOOCCK", "KKKKKK."] if frame % 2 else [".KK..", "KCCK.", "KOOK.", "KOOK.", ".KK.."]
        _grid(img, rows, 15, 17 if frame % 2 else 13)
    elif pose == "sit":
        _tail(img, SIT_TAILS[frame % 2])
        _grid(img, SIT, 7, 17)
        _head(img, 8 + (1 if bob else 0), 9 + bob, eyes, phones)
    else:
        _tail(img, TAILS[frame % 3])
        legs = LEG_FRAMES[frame % 4]
        for lx, (dx, lift) in zip(LEG_X, legs):
            if pose == "air":
                dx, lift = (-2 if lx < 10 else 2), 0
            bottom = 25 - lift
            for y in range(21, bottom + 1):
                for i, c in enumerate("KOOK" if _kind == "dog" else "KOK"):
                    _dot(img, lx + dx + i, y, "K" if y == bottom else c)
        _grid(img, BODY, 4, 16)
        _head(img, 13, 10 + bob, eyes, phones)
    if facing < 0:
        img = img.mirrored(True, False)
    if turn:
        img = img.transformed(QTransform().rotate(turn))
    return img


def bend(img, amount, waist=14):
    """Slide the rows below the waist sideways, amount pixels per row."""
    out = _blank(img.width() + 40, img.height())
    p = QPainter(out)
    for y in range(img.height()):
        p.drawImage(20 + round(max(0, y - waist) * amount), y, img, 0, y, img.width(), 1)
    p.end()
    return out


HOUSE_W, HOUSE_H = 36, 30
HOUSE_DOOR = (4, 11, 28, 17)   # x, y, w, h of the opening


@lru_cache(maxsize=None)
def house(front):
    """The cat goes between the back (front=False) and the front layer."""
    img = _blank(HOUSE_W, HOUSE_H)
    x0, y0, w, h = HOUSE_DOOR
    if front:
        for x in range(x0, x0 + w):  # cushion, softly bulging
            top = 26 if 6 < x < 29 else 25
            for y in range(top, 29):
                _dot(img, x, y, "h" if y == top or y == 28 else "H" if x % 5 else "M")
        return img
    for y in range(10, HOUSE_H):
        for x in range(1, HOUSE_W - 1):
            edge = x in (1, HOUSE_W - 2) or y == HOUSE_H - 1
            _dot(img, x, y, "K" if edge else "b" if y % 4 == 1 else "B")
    for y in range(y0, y0 + h):
        for x in range(x0, x0 + w):
            corner = min(x - x0, x0 + w - 1 - x) + (y - y0)
            if corner >= 3:
                _dot(img, x, y, "K" if corner == 3 or x in (x0, x0 + w - 1) or y == y0 else "D")
    for y in range(0, 11):  # roof
        half = min(18, 4 + round(y * 1.6))
        for x in range(18 - half, 18 + half):
            edge = x in (18 - half, 17 + half) or y in (0, 10)
            _dot(img, x, y, "K" if edge else "t" if y % 3 == 0 or (x + y // 3 * 2) % 5 == 0 else "T")
    _grid(img, ["CC.CC", "CCCCC", ".CCC.", "..C.."], 15, 3)
    return img


@lru_cache(maxsize=None)
def icon(name):
    rows = ICONS[name]
    img = _blank(max(map(len, rows)), len(rows))
    _grid(img, rows, 0, 0)
    return img


def sheet(path, scale=6):
    """Preview of every pose, for checking the art."""
    cells = [cat("walk", f) for f in range(4)] + [
        cat("sit", 0), cat("sit", 1, "happy"), cat("sit", 0, "closed", 0, True),
        cat("sit", 1, "happy", 2, True), cat("sleep"), cat("air", 0, "wide"),
        cat("walk", 1, turn=-90), cat("walk", 1, facing=-1, turn=90),
        cat("crouch", 0, "wide"), cat("crouch", 1, "wide"), cat("hang", 0, "wide"), cat("hang", 1, "happy"),
        cat("scruff", 0), cat("scruff", 1, "closed"), cat("lounge", 0, "1,-1"), cat("lounge", 1, "happy", 1, True),
        cat("stretch", 0, "closed"), cat("stretch", 1, "happy"),
        cat("roll", 0, "happy"), cat("belly", 0, "closed"), cat("belly", 1, "happy"), cat("belly", 2, "happy", 0, True)]
    out = _blank(6 * SIZE * scale, 5 * SIZE * scale)
    out.fill(QColor("#9fb4c7"))
    p = QPainter(out)
    for i, c in enumerate(cells):
        p.drawImage(i % 6 * SIZE * scale, i // 6 * SIZE * scale, c.scaled(SIZE * scale, SIZE * scale))
    p.end()
    out.save(path)
