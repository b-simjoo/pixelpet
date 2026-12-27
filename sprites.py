"""The pixel-art cat and its house, assembled from small text grids (see fine.py) so the head can bob on its own."""
from functools import lru_cache

from PyQt6.QtCore import QPointF, Qt
from PyQt6.QtGui import QColor, QPainter, QRadialGradient, QTransform

import fine
from habits import WASHED

SIZE = 26  # the cat lives in a SIZE x SIZE logical canvas, feet on the bottom row

COLORS = {
    "K": "#3b2530", "O": "#f29a4a", "S": "#cf6f2c", "C": "#ffe6c4", "P": "#f58f9d",
    "E": "#2a1b26", "W": "#ffffff", "H": "#37c2b8", "h": "#1f7f86",
    "B": "#a8683f", "b": "#7d4a2e", "D": "#7a5060", "T": "#d9485f", "t": "#a93149", "M": "#5fc9c0",
    "G": "#aeb7c4", "L": "#5cf0ff", "R": "#ff4d6d", "N": "#8a6cff", "Z": "#7fb2ff", "Y": "#ffd23f",
}

# what the user can recolour -> the letters it paints, with a lightness factor for shades
PARTS = {
    "coat": [("O", 100)], "stripes": [("S", 100)], "belly": [("C", 100)], "nose": [("P", 100)],
    "eyes": [("E", 100)], "outline": [("K", 100)],
    "phones": [("H", 100), ("h", 62), ("M", 125)], "roof": [("T", 100), ("t", 76)],
}
DEFAULT_LOOK = {part: COLORS[letters[0][0]] for part, letters in PARTS.items()}
_look = {}
SOFT = "OSCPTBHRYNWD"      # these get light and shade
_tones = {}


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
    _tones.clear()
    for cached in (cat, icon, house, _piece, _face):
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
# Faces in fine pixels, two for each letter of HEAD. An eye is 6 wide and drawn twice, the right one mirrored.
EYE = {
    "open": (5, 8, [".EE.", "EWEE", "EWEE", "EE+E", ".EE."]),
    "closed": (4, 10, ["E....E", ".EEEE."]),
    "happy": (4, 9, [".EEEE.", "E....E"]),
    "wide": (4, 7, [".WWWW.", "WWEEWW", "WEWEEW", "WEEEEW", "WWEEWW", ".WWWW."]),
    "half": (5, 9, ["====", "EEEE", ".EE."]),       # a slow blink
    "glow": (4, 7, [".LLLL.", "LLWWLL", "LWWWWL", "LWWWWL", "LLWWLL", ".LLLL."]),
    "dizzy": (4, 8, ["E...E", ".E.E.", "..E..", ".E.E.", "E...E"]),
}
EYE["yawn"] = EYE["lick"] = EYE["closed"]
EYE["meow"] = EYE["open"]
NOSE = (9, 12, ["PPPP", ".PP."])
MOUTH = {
    "": (7, 14, ["...MM...", ".MM..MM."]),
    "yawn": (7, 13, ["..MMMM..", ".MWRRWM.", ".MRRRRM.", ".MRRRRM.", "..MMMM.."]),
    "meow": (8, 14, [".MMMM.", "MRRRRM", ".MMMM."]),
    "lick": (8, 14, [".MMMM.", ".RRRR.", ".RrrR.", ".RrrR.", "..RR.."]),
}
WHISKERS = [(-3, 11), (-2, 11), (-1, 12), (0, 12), (1, 12), (-3, 15), (-2, 14), (-1, 14), (0, 14), (1, 14)]
PHONES = [              # one letter further out than the head on each side
    ".....HHH.....",
    "...HHHHHHH...",
    "...HH...HH...",
    ".............",
    "hH.........Hh",
    "hH.........Hh",
    "hH.........Hh",
]

CAP = [  # for naps at night; its tip hangs down behind
    "....NNNN...",
    "..NNNNNNN..",
    ".NNWNNNWNN.",
    "NNNNNNNNNNN",
    "WWWWWWWWWWW",
]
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
REAR = [                # seen from behind, standing
    "...KKKKKKK...",
    ".KKOOOOOOOKK.",
    ".KOSOOOOOSOK.",
    "KOOOOOOOOOOOK",
    "KOSOOOOOOOSOK",
    "KOOOOOOOOOOOK",
    "KOOOOOOOOOOOK",
    ".KOOOKKKOOOK.",
    ".KOOK...KOOK.",
    ".KCCK...KCCK.",
    "..KK.....KK..",
]
STAR = ["K.K", ".K.", "K.K"]      # under the tail
PAW = [".KK.", "KCCK", "KCCK", ".KK."]
KEYS = [                # a keyboard, in fine pixels
    ".." + "K" * 40 + "..",
    ".K" + "G" * 40 + "K.",
    "KG" + "WWWG" * 10 + "GK",
    "KG" + "wwwG" * 10 + "GK",
    "KGGG" + "WWWG" * 2 + "W" * 19 + "G" + "WWWG" * 2 + "GGGK",
    "KGGG" + "wwwG" * 2 + "w" * 19 + "G" + "wwwG" * 2 + "GGGK",
    ".K" + "G" * 40 + "K.",
    ".." + "K" * 40 + "..",
]
LONG = [
    ".KKKKKKKKKKKKKKKK.",
    "KOOSOOSOOSOOSOOOOK",
    "KOOSOOSOOSOOSOOOOK",
    "KOOCCCCCCCCCCOOOOK",
    ".KKKKKKKKKKKKKKKK.",
]
ARMS = ["KKKKKKK.", "OOOOOCCK", "KKKKKKK."]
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
PUFF_TAIL = ["..K..", ".KOK.", ".KOKK", "KOOOK", "KSOSK", "KOOOK", "KSOSK", "KOOOK", ".KOOK", "..KOO"]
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

ICONS = {               # in fine pixels
    "heart": [".RRR..RRR.", "RWWRRRRRRR", "RWRRRRRRRr", "RRRRRRRRRr", ".RRRRRRRr.", "..RRRRRr..", "...RRRr...", "....Rr...."],
    "note": ["...NNNNN", "...NNNNN", "...N...N", "...N...N", "...N...N", ".NNN.NNN", "NWNNNWNN", "NNNNNNNN", ".NN..NN."],
    "zed": ["ZZZZZZ", "ZZZZZZ", "...ZZ.", "..ZZ..", ".ZZ...", "ZZZZZZ", "ZZZZZZ"],
    "spark": ["..N..", "..N..", "NNWNN", "..N..", "..N.."],
    "star": ["....YY....", "....YY....", "...YWYY...", "YYYWYYYYYY", ".YYYYYYYY.", "..YYYYYY..", "..YYYYYY..", ".YYY..YYY.", ".YY....YY."],
    "bang": ["YYYY", "YWYY", "YWYY", "YYYY", ".YY.", ".YY.", "....", ".YY.", ".YY."],
}


def _keys():
    """Every colour by its key: letters, their shades, and a few of the face's own."""
    if not _tones:
        _tones.update(fine.tones(COLORS, SOFT, COLORS["K"]))
        ink = QColor(COLORS["K"])
        _tones["+"] = fine.mix(COLORS["E"], "#ffffff", .35)
        _tones["="] = _tones["O="]
        _tones["M"] = fine.mix(COLORS["C"], COLORS["K"], .62)
        _tones["Mint"] = COLORS["M"]
        _tones["r"] = fine.mix(COLORS["R"], COLORS["K"], .25)
        _tones["v"] = "#a0" + fine.mix(ink.name(), "#ffffff", .25)[1:]
    return _tones


@lru_cache(maxsize=None)
def _piece(rows):
    rows = [r.replace("M", "\0") for r in fine.double(rows)]
    for y in range(1, len(rows) - 1):            # stripes end in a point
        rows[y] = "".join("O" if c == "S" and rows[y + 1][x] == "O" and x and rows[y][x - 1] == "S" else c for x, c in enumerate(rows[y]))
    drawn = fine.shade(rows, soft=SOFT, deep={c: c + "=" for c in "OSCPTBN"})
    return fine.paint(drawn, {**_keys(), "\0": COLORS["M"]})


def _grid(img, rows, x, y):
    p = QPainter(img)
    p.drawImage(x, y, _piece(tuple(rows)))
    p.end()


def _dot(img, x, y, ch):
    """One letter's worth, without any shading."""
    p = QPainter(img)
    p.fillRect(x, y, 1, 1, QColor(COLORS[ch]))
    p.end()


def _blank(w=SIZE, h=SIZE):
    return fine.blank(w, h)


def _leg(img, x, y, bottom):
    """A straight leg down to a paw."""
    if bottom > y:
        _grid(img, ["KOK"] * (bottom - y - 1) + ["KCK", "KKK"], x, y)


def _tail(img, points):
    """A ringed tail through these points; the last one is its tip."""
    way = [points[0]]
    for x, y in points[1:]:
        while max(abs(x - way[-1][0]), abs(y - way[-1][1])) > 1:        # no gaps
            a, b = way[-1]
            way.append((a + (x > a) - (x < a), b + (y > b) - (y < b)))
        way.append((x, y))
    x0, y0 = min(x for x, _ in way) - 1, min(y for _, y in way) - 1
    rows = [["."] * (max(x for x, _ in way) - x0 + 2) for _ in range(max(y for _, y in way) - y0 + 2)]
    for x, y in way:
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            rows[y - y0 + dy][x - x0 + dx] = "K"
    for i, (x, y) in enumerate(way):
        rows[y - y0][x - x0] = "C" if i == len(way) - 1 else "S" if i % 3 == 2 and i < len(way) - 2 else "O"
    _grid(img, ["".join(r) for r in rows], x0, y0)


@lru_cache(maxsize=None)
def _face(eyes):
    """Eyes, nose, mouth and whiskers, to be laid over a HEAD; one letter of room on the left and right."""
    rows = [["."] * 26 for _ in range(20)]

    def put(x, y, art):
        for j, row in enumerate(art):
            for i, c in enumerate(row):
                if c != ".":
                    rows[y + j][x + i + 2] = c
    for x, y in WHISKERS:
        for side in (x, 21 - x):
            if -2 <= side < 24:
                rows[y][side + 2] = "v"
    dx, dy = (map(int, eyes.split(",")) if "," in eyes else (0, 0))
    name = "open" if "," in eyes else eyes
    x, y, art = EYE[name]
    put(x + 2 * dx, y + dy, art)
    flip = art if name in ("open", "meow") else [r[::-1] for r in art]        # the light comes from one side
    put(22 - x - len(art[0]) + 2 * dx, y + dy, flip)
    put(*NOSE)
    put(*MOUTH.get(name, MOUTH[""]))
    return fine.paint(rows, _keys())


def _head(img, x, y, eyes, phones):
    _grid(img, HEAD, x, y)
    p = QPainter(img)
    p.drawImage(x - 1, y, _face(eyes))
    if eyes == "glow":
        _shine(p, x + 3.5, y + 5)
        _shine(p, x + 7.5, y + 5)
    p.end()
    if phones == "cap":
        _grid(img, CAP, x, y - 3)
        _grid(img, ["NN", "NN", "WW", "WW"], x - 2, y + 1)
    elif phones:
        _grid(img, PHONES, x - 1, y)


def _shine(p, x, y):
    """Light around a glowing eye."""
    light = QRadialGradient(QPointF(x, y), 5)
    light.setColorAt(0, QColor(60, 200, 230, 130))
    light.setColorAt(1, QColor(60, 200, 230, 0))
    p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Screen)
    p.fillRect(round(x) - 5, round(y) - 5, 10, 10, light)


def _turned_head(img, x, y, eyes, phones, degrees):
    head = _blank(13, 13)
    _head(head, 1, 2, eyes, phones)
    p = QPainter(img)
    p.drawImage(x, y, head.transformed(QTransform().rotate(degrees)))
    p.end()


SIDE_HEAD = [           # looks to the right
    "..K...K....",
    ".KOK.KOK...",
    ".KOOKKPOK..",
    "KOSOSOOOOK.",
    "KOSOOOOOOK.",
    "KOOOOOOCCPK",
    "KOOOOOCCCCK",
    ".KOOOOCCCK.",
    "..KKKKKKK..",
]
SIDE_SIT = [            # sits and looks to the right
    ".....KKKKK..",
    "....KOOOOCK.",
    "...KOSOOOCK.",
    "..KOOSOOCCK.",
    ".KOSOOOOCCK.",
    ".KOSOOOOOCK.",
    "KOOOOKKOKOK.",
    "KOSOKOOKKOK.",
    "KOOOKOOOKOK.",
    "KOOOOKKCKCCK",
    ".KKKKKKKKKK.",
]
BACK_SIT = [            # sits with its back to us
    "....KKKKK....",
    "...KOOSOOK...",
    "..KOOSSSOOK..",
    "..KOOOSOOOK..",
    ".KOOOSSSOOOK.",
    ".KOSOOOOOSOK.",
    "KOOOOOOOOOOOK",
    "KOSOOOOOOOSOK",
    "KOOOOOOOOOOOK",
    ".KKKKKKKKKKK.",
]
LEG_UP = [".KK.", "KCCK", "KCCK"] + ["KOOK", "KOSK", "KOOK"] * 4


def _side_head(img, x, y, up, phones, turn=0, left=False):
    """Eyes shut, licking. turn 90: nose down. left: the other way round."""
    head = _blank(12, 12)
    _grid(head, SIDE_HEAD, 0, 1)
    p = QPainter(head)
    rows = [["."] * 24 for _ in range(24)]
    for ex, ey in ((11, 11), (12, 12), (13, 12), (14, 12), (15, 11)):
        rows[ey][ex] = "E"
    for ex, ey in ((17, 17), (18, 17), (19, 16)):
        rows[ey][ex] = "M"
    for ex, ey in ((14, 14), (13, 14), (12, 15), (14, 16), (13, 17)):
        rows[ey][ex] = "v"
    for ey in range(17, 21 if up else 19):
        for ex in range(18, 22):
            rows[ey][ex] = "r" if ex == 20 and ey < 20 else "R"
    p.drawImage(0, 0, fine.paint(rows, _keys()))
    p.end()
    if phones:
        _grid(head, ["...hh", "..hh.", ".hh..", ".....", "HHh..", "HHh..", "HHh.."], 2, 0)
    if turn:
        head = head.transformed(QTransform().rotate(turn))
    if left:
        head = head.mirrored(True, False)
    p = QPainter(img)
    p.drawImage(x, y, head)
    p.end()


def _back_head(img, x, y, phones):
    _grid(img, [row.replace("P", "O").replace("C", "O") for row in HEAD], x, y)
    if phones:
        _grid(img, PHONES, x - 1, y)


def _wash_turned(img, place, up, phones):
    """The same seen from the side, from behind, or lying down."""
    if place.startswith("back"):
        if place == "back leg":  # one leg out to the side and up, head down to it
            _grid(img, BACK_SIT, 6, 16)
            _grid(img, LEG_UP[:13] + ["OOOK", "OOK."], 17, 8 + up)
            _tail(img, [(6, 24), (5, 24), (4, 24), (3, 23), (2, 22 - up)])
            _back_head(img, 7, 9 + up, phones)
            return _grid(img, STAR, 11, 21)
        _tail(img, [(18, 24), (19, 24), (20, 24), (21, 23), (22, 22 - up)])
        _grid(img, BACK_SIT, 6, 16)
        return _back_head(img, 3 - up, 10 + up, phones)        # over the shoulder
    if place.startswith("lying"):  # on its side, leg in the air
        _tail(img, [(4, 24), (3, 24), (2, 23), (1, 22 - up)])
        _grid(img, LONG, 3, 21)
        _grid(img, LEG_UP[:10], 4 + up, 12)
        _grid(img, ["KOOK", "KCCK", ".KK."], 17, 22)
        if place == "lying leg":
            return _side_head(img, 8 + up, 11, up, phones, left=True)
        return _side_head(img, 10, 11 + up, up, phones, 90)
    if place == "side leg":  # straight up behind the ears
        _tail(img, [(6, 24), (5, 24), (4, 24), (3, 23), (2, 22 - up)])
        _grid(img, SIDE_SIT, 9, 15)
        _grid(img, LEG_UP, 5, 9)
        return _side_head(img, 9 + up, 8 + up, up, phones, left=True)
    _tail(img, [(6, 24), (5, 24), (4, 24), (3, 23), (3, 22)])
    if place == "side paw":
        _grid(img, SIDE_SIT, 6, 15)
        _side_head(img, 9, 6 + up, up, phones)
        return _grid(img, [".KK.", "KCCK", "KCCK", "KOOK", "KOK.", "OK.."], 17, 14)
    if place == "side chest":
        _grid(img, SIDE_SIT, 6, 15)
        return _side_head(img, 12, 7 + up, up, phones, 90)
    _grid(img, SIDE_SIT, 6, 15)                               # side flank: head turned right round
    _side_head(img, 8 - up, 7 + up, up, phones, left=True)




def _wash(img, place, up, phones):
    """The cat licks this place; up: 0 or 1, the two halves of a lick."""
    if " " in place:
        return _wash_turned(img, place, up, phones)
    if place == "belly":  # rolled up, nose deep in its own fur
        _grid(img, CURL, 4, 12)
        _tail(img, [(20, 23), (21, 22), (22, 21), (23, 20 - up)])
        return _head(img, 8, 14 + up, "lick", False)
    if place == "leg":  # one hind leg straight up, as only a cat can
        _tail(img, SIT_TAILS[up])
        _grid(img, SIT, 4, 17)
        _grid(img, LEG_UP[:14], 16, 9)
        _grid(img, ["OOOOK", "OOOK.", "KKK.."], 15, 23)
        return _head(img, 6 + up, 11, "lick", phones)
    if place == "tail":  # pulled round to the front
        _grid(img, SIT, 5, 17)
        _tail(img, [(16, 24), (17, 24), (18, 24), (19, 23), (20, 22), (20, 21), (19, 20), (18, 19), (17, 19)])
        return _head(img, 9, 10 + up, "lick", phones)
    if place == "flank":  # looks back over its shoulder
        _tail(img, [(20, 24), (21, 24), (22, 24), (23, 23), (24, 22 + up)])
        _grid(img, SIT, 9, 17)
        return _head(img, 3, 12 + 2 * up, "lick", phones)
    _tail(img, SIT_TAILS[0])
    if place == "chest":  # chin down
        _grid(img, SIT, 7, 17)
        return _head(img, 8, 12 + up, "lick", phones)
    _grid(img, SIT, 5, 17)
    rows = [".KK.", "KCCK", "KCCK", "KOOK", "KOOK", "KOOK"]
    if place == "ear":  # with the wet paw
        _head(img, 7, 10, "closed", phones)
        _grid(img, rows + ["KOOK", "OOOK", "OOK."], 15, 11 + 2 * up)
    else:
        _head(img, 6, 9 + up, "lick", phones)
        _grid(img, rows, 13, 17)


@lru_cache(maxsize=2048)
def cat(pose, frame=0, eyes="open", bob=0, phones=False, facing=1, turn=0):
    """bob: head drop in pixels. turn: degrees. For the poses see below."""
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
            _leg(img, lx, 18, 25)
        _grid(img, ["K" * (11 + reach) + ".", "O" * (9 + reach) + "CCK", "K" * (11 + reach) + "."], 13, 23)
        slope = [["."] * len(BODY[0]) for _ in range(len(BODY) + 5)]
        for j, row in enumerate(BODY):
            for i, c in enumerate(row):
                if c != ".":
                    slope[j + round(i * 5 / 13)][i] = c
        _grid(img, ["".join(r) for r in slope], 3, 14)
        _head(img, 13, 15 - reach, eyes, phones)
    elif pose == "scruff":  # held by the nape, limp, paws tucked in
        _tail(img, [(13, 19), (15, 21), (16, 20 + frame % 2), (17, 19)])
        _grid(img, HANG, 7, 11)
        for x in (9, 13):
            _grid(img, ["KOOK", "KCCK", ".KK."], x, 12)
        _head(img, 8, 3, eyes, phones)
        _grid(img, [".KKK.", "KOOOK", "KOSOK", "KOOOK", "KOSOK", "KOOOK"], 11, 0)  # the pinched skin
    elif pose in ("sleep", "rest"):          # rest: the same with open eyes
        _grid(img, LOAF, 4, 20)
        _tail(img, [(4, 24), (5, 24), (6, 24), (7, 24)])
        _head(img, 12, 14 + frame % 2, "closed" if pose == "sleep" else eyes, phones)
    elif pose == "nuzzle":  # still asleep, but pressing its head into the hand and kneading the air
        _grid(img, LOAF, 4, 20)
        _tail(img, [(4, 24), (3, 24), (2, 23), (1, 22 - frame // 2 % 2), (1, 21 - 2 * (frame // 2 % 2))])
        _head(img, 11 + frame % 2, 13 - frame % 2, eyes, phones)
        for x, up in ((16, frame % 2), (20, 1 - frame % 2)):
            _grid(img, PAW, x, 22 - up)
    elif pose in ("type", "knead"):  # frame: both paws up, the left one down, the right one down
        front = pose == "type"
        _tail(img, SIT_TAILS[frame // 3 % 2])
        _grid(img, SIT, 7, 15 if front else 17)
        _head(img, 8, 7 if front else 10, eyes, phones)
        if front:
            p = QPainter(img)
            p.drawImage(2, 22, fine.paint(KEYS, {**COLORS, "w": "#cfd5de"}))
            p.end()
        for x, down in ((8, frame % 3 == 1), (14, frame % 3 == 2)):
            _grid(img, PAW, x, (20 if down else 17) if front else 22 if down else 19)
    elif pose == "groom":  # two frames for each place in WASHED
        _wash(img, WASHED[frame // 2 % len(WASHED)], frame % 2, phones)
    elif pose == "ball":  # rolled up, nose under the tail
        _grid(img, CURL, 4, 12)
        _head(img, 8, 14 + frame % 2, eyes, False)
        _tail(img, [(6, 23), (7, 24), (8, 24), (9, 24), (10, 24), (11, 24), (12, 24)])
    elif pose == "puff":  # back arched, every hair on end
        _grid(img, PUFF_TAIL, 1 + frame % 2, 6)
        for lx in LEG_X:
            _leg(img, lx, 20, 25)
        _grid(img, BODY, 4, 15)
        _grid(img, ARCH, 4, 12)
        _head(img, 13, 11, eyes, phones)
    elif pose == "leap":  # stretched out in the air, or about to be; frame 1: paws down to land
        _tail(img, [(3, 14), (2, 13), (1, 12), (1, 11), (0, 10)])
        for x, y in ((0, 19), (1, 21)):
            _grid(img, [r[::-1] for r in ARMS], x - 1, y)
        for x, y in ((15, 19), (17, 21)):
            if frame % 2:
                _leg(img, x + 1, y - 1, y + 3)
            else:
                _grid(img, ARMS, x, y)
        _grid(img, LONG, 1, 15)
        _head(img, 13, 9, eyes, phones)
    elif pose == "crouch":  # low to the ground, rump wiggling
        wag = frame % 2
        _tail(img, [(x + wag, y + 3) for x, y in TAILS[frame % 3]])
        for lx in LEG_X:
            _leg(img, lx, 22, 25)
        _grid(img, BODY, 3 + wag, 18)
        _head(img, 13, 14, eyes, phones)
    elif pose == "hang":  # front paws hooked over something at the top centre
        for x in (9, 14):
            _grid(img, [".KK.", "KCCK", "KCCK"] + ["KOOK"] * 6, x, 0)
        _tail(img, [(13, 17), (14, 19), (13 + frame % 3, 21), (12 + frame % 3, 23)])
        _grid(img, HANG, 7, 14)
        _head(img, 8, 6, eyes, phones)
    elif pose == "paw":  # sitting, batting at something in front
        _tail(img, SIT_TAILS[frame % 2])
        _grid(img, SIT, 5, 17)
        _head(img, 6, 9, eyes, phones)
        rows = ["KKKKK..", "KOOOCCK", "KOOOCCK", "KKKKKK."] if frame % 2 else [".KK..", "KCCK.", "KOOK.", "KOOK.", ".KK.."]
        _grid(img, rows, 15, 17 if frame % 2 else 13)
    elif pose == "rear":  # turns its back on you with the tail up, as cats do to friends
        sway = (0, 1, 0, -1)[frame % 4]
        _grid(img, [row.replace("P", "O").replace("S", "O") for row in HEAD[:5]], 8 + sway, 11)      # ears over the back
        _grid(img, REAR, 7, 15)
        _tail(img, [(13, y) for y in range(16, 8, -1)] + [(13 + sway, y) for y in (8, 7, 6)] + [(13 + 2 * sway, y) for y in (5, 4, 3)])
        _grid(img, STAR, 12, 20)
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
            _leg(img, lx + dx, 21, bottom)
        _grid(img, BODY, 4, 16)
        _head(img, 13, 10 + bob, eyes, phones)
    if facing < 0:
        img = img.mirrored(True, False)
    if turn:
        img = img.transformed(QTransform().rotate(turn))
    return img


def bend(img, amount, waist=14):
    """Slide the rows below the waist sideways, amount pixels per row."""
    w, h = img.width() // fine.FINE, img.height() // fine.FINE
    img = fine.plain(img)
    out = _blank(w + 40, h)
    out.setDevicePixelRatio(1)
    p = QPainter(out)
    for y in range(img.height()):
        p.drawImage(40 + round(max(0, y - 2 * waist) * amount), y, img, 0, y, img.width(), 1)
    p.end()
    out.setDevicePixelRatio(fine.FINE)
    return out


def face(size):
    """The cat's face alone, size x size pixels, for icons."""
    return fine.plain(cat("sit")).copy(10, 14, 36, 36).scaled(size, size)


HOUSE_W, HOUSE_H = 36, 30
HOUSE_DOOR = (4, 11, 28, 17)   # x, y, w, h of the opening


@lru_cache(maxsize=None)
def house(front):
    """The cat goes between the back (front=False) and the front layer."""
    w, h = HOUSE_W * 2, HOUSE_H * 2
    rows = [["."] * w for _ in range(h)]
    x0, y0, dw, dh = (2 * n for n in HOUSE_DOOR)
    if front:
        for x in range(x0, x0 + dw):  # cushion, softly bulging, with buttons
            edge = min(x - x0, x0 + dw - 1 - x)
            top = 53 - (edge > 2) - (edge > 7)
            for y in range(top, 58):
                seam = (x - x0 + 2) % 12 == 0
                rows[y][x] = "h" if y in (top, 57) else "H-" if seam or y == 56 else "Mint" if y == top + 1 else "H"
        return fine.paint(rows, _keys())
    for y in range(20, h):  # planks
        for x in range(2, w - 2):
            grain = (x * 5 + y // 8 * 17) % 23 < 7 and y % 8 in (3, 5) and (x // 7 + y) % 3
            rows[y][x] = ("K" if x in (2, w - 3) or y == h - 1 else "b" if y % 8 == 0 or (x + y // 8 * 13) % 29 == 0 else
                          "B+" if y % 8 == 1 else "B-" if grain or y < 26 else "B")
    for y in range(y0 - 2, y0 + dh):  # the opening, with a frame around it
        for x in range(x0 - 2, x0 + dw + 2):
            corner = min(x - x0, x0 + dw - 1 - x, 9) + min(y - y0, 9)
            inside = corner >= 7 and x0 <= x < x0 + dw and y >= y0
            if inside:
                rows[y][x] = "K" if corner == 7 or x in (x0, x0 + dw - 1) or y == y0 else "D=" if y < y0 + 5 else "D"
            elif corner >= 3:
                rows[y][x] = "B+" if y < y0 or x < x0 else "b"
    for y in range(22):  # roof
        half = min(36, 8 + round(y * 1.6))
        for x in range(36 - half, 36 + half):
            row, along = y // 5, (x + y // 5 * 4) % 8
            edge = x in (36 - half, 35 + half) or y in (0, 21)
            rows[y][x] = ("K" if edge else "t" if y % 5 == 4 or along == 0 or (y % 5 == 3 and along in (1, 7)) else
                          "T+" if y % 5 == 0 and row or y == 1 else "T-" if along == 7 or y == 20 else "T")
    img = fine.paint(rows, _keys())
    _grid(img, ["CC.CC", "CCCCC", ".CCC.", "..C.."], 15, 3)
    return img


@lru_cache(maxsize=None)
def icon(name):
    return fine.paint(ICONS[name], _keys())


def sheet(path, scale=6):
    """Preview of every pose, for checking the art."""
    cells = [cat("leap", 0), cat("leap", 1, "wide"), cat("sit", 0, "glow"), cat("walk", 1, "glow")] + [cat("type", f) for f in range(3)] + [cat("knead", f, "happy") for f in range(3)] + [
        cat("groom", f) for f in range(2 * len(WASHED))] + [cat("rear", f) for f in (0, 1, 3)] + [cat("nuzzle", f, "happy") for f in range(2)] + [
        cat("sit", 0, "half"), cat("sit", 0, "meow")] + [cat("walk", f) for f in range(4)] + [
        cat("sit", 0), cat("sit", 1, "happy"), cat("sit", 0, "closed", 0, True),
        cat("sit", 1, "happy", 2, True), cat("sleep"), cat("rest", 0, "1,-1"), cat("rest", 1, "half"), cat("ball", 0, "1,-1"), cat("air", 0, "wide"),
        cat("walk", 1, turn=-90), cat("walk", 1, facing=-1, turn=90),
        cat("crouch", 0, "wide"), cat("crouch", 1, "wide"), cat("hang", 0, "wide"), cat("hang", 1, "happy"),
        cat("scruff", 0), cat("scruff", 1, "closed"), cat("lounge", 0, "1,-1"), cat("lounge", 1, "happy", 1, True),
        cat("stretch", 0, "closed"), cat("stretch", 1, "happy"),
        cat("roll", 0, "happy"), cat("belly", 0, "closed"), cat("belly", 1, "happy"), cat("belly", 2, "happy", 0, True)]
    out = fine.plain(_blank(4 * SIZE * scale, (len(cells) + 7) // 8 * SIZE * scale // 2))
    out.fill(QColor("#9fb4c7"))
    p = QPainter(out)
    for i, c in enumerate(cells):
        p.drawImage(i % 8 * SIZE * scale, i // 8 * SIZE * scale, fine.plain(c).scaled(SIZE * scale, SIZE * scale))
    p.end()
    out.save(path)
