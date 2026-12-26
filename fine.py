"""Twice as many pixels from a text grid: rounder edges, a thin outline, light from above and a little fur.

Everything is drawn in small text grids, but shown at two screen pixels per letter. So each letter has room for four pixels,
and this fills them. Images made here say so (device pixel ratio 2) and are placed in the units of the grids."""

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QImage

FINE = 2


def blank(w, h):
    img = QImage(w * FINE, h * FINE, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(Qt.GlobalColor.transparent)
    img.setDevicePixelRatio(FINE)
    return img


def plain(img):
    """The same pixels without the note about their size."""
    img = img.copy()
    img.setDevicePixelRatio(1)
    return img


def mix(a, b, part):
    a, b = QColor(a), QColor(b)
    return QColor(*(round(x + (y - x) * part) for x, y in zip(a.getRgb()[:3], b.getRgb()[:3]))).name()


def double(rows):
    """Four letters for each one, corners rounded off (the Scale2x rule)."""
    wide = max(map(len, rows))
    rows = [r.ljust(wide, ".") for r in rows]

    def at(x, y, own):
        if 0 <= y < len(rows) and 0 <= x < wide:
            return rows[y][x]
        return "." if own == "K" else own         # an open side stays straight
    out = []
    for y in range(len(rows)):
        up, down = [], []
        for x in range(wide):
            e = rows[y][x]
            b, d, f, h = at(x, y - 1, e), at(x - 1, y, e), at(x + 1, y, e), at(x, y + 1, e)
            if b != h and d != f:
                up += [d if d == b else e, f if b == f else e]
                down += [d if d == h else e, f if h == f else e]
            else:
                up += [e, e]
                down += [e, e]
        out += ["".join(up), "".join(down)]
    return out


def shade(rows, line="K", soft="", deep=None):
    """Only the outer half of the outline stays dark. `soft` letters get light from above: capital A becomes
    A+ under an edge, A- above one. deep: letter -> what the inner half of the outline turns into beside it."""
    h, w = len(rows), len(rows[0])
    at = lambda x, y: rows[y][x] if 0 <= x < w and 0 <= y < h else "."
    ring = [(dx, dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1) if dx or dy]
    out = [list(r) for r in rows]
    for y in range(h):
        for x in range(w):
            c = rows[y][x]
            if c == line:
                spot = sum(at(x + dx, y + dy) == line for dx in range(-2, 3) for dy in range(-2, 3)) <= 4       # an eye
                if deep and not spot and not any(at(x + dx, y + dy) == "." for dx, dy in ring):
                    beside = [at(x + dx, y + dy) for dx, dy in ((0, 1), (0, -1), (-1, 0), (1, 0))]
                    out[y][x] = next((deep[n] for n in beside if n in deep), c)
            elif c in soft:
                if line in (at(x, y - 1), at(x, y - 2)):
                    out[y][x] = c + "+"
                elif line in (at(x, y + 1), at(x, y + 2), at(x + 1, y)):
                    out[y][x] = c + "-"
                elif (x * 7 + y * 13) % 31 == 0 or (x * 7 + (y - 1) * 13) % 31 == 0:      # a hair here and there
                    out[y][x] = c + "-"
    return out


def paint(rows, colours):
    """rows of keys of colours -> image"""
    img = blank(1, 1).scaled(len(rows[0]), len(rows))
    img.fill(Qt.GlobalColor.transparent)
    img.setDevicePixelRatio(FINE)
    for y, row in enumerate(rows):
        for x, c in enumerate(row):
            if c != ".":
                img.setPixelColor(x, y, QColor(colours[c]))
    return img


def tones(colours, soft, dark):
    """The lighter and darker neighbours of the soft colours."""
    out = dict(colours)
    for c in soft:
        out[c + "+"] = mix(colours[c], "#ffffff", .2)
        out[c + "-"] = mix(colours[c], dark, .14)
        out[c + "="] = mix(colours[c], dark, .5)
    return out
