#!/usr/bin/env python3
"""Draws docs/social.png, the picture that GitHub and chats show with a link to the project ("Social preview" in the settings of the repository).
Run: python3 docs/social.py"""
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE)]

import banner  # noqa: E402
import fine  # noqa: E402
import portal  # noqa: E402
import sprites  # noqa: E402
from banner import CELL, FONT, GAP, R, WORD, Letter  # noqa: E402
from PyQt6.QtCore import Qt  # noqa: E402
from PyQt6.QtGui import QColor, QGuiApplication, QImage, QPainter  # noqa: E402

W, H, ZOOM = 320, 160, 4                    # 1280 x 640; what matters stays 40 pixels away from the edges, which some places cut off
X, Y, WIDE, HIGH = 22, 66, 276, 82          # the window
SKY, HILL, SHADE, FRAME, TITLE, INK = "#cfe8f3", "#bfe0ea", "#a9cbd9", "#5f6f85", "#7f9cc0", "#4a5566"
ORANGE, TEAL = "#f29a4a", "#37c2b8"
LINE = "A small cat that lives on your windows"
SMALL = {   # five wide at most, seven high and two below the line
    "A": ".###./#...#/#...#/#####/#...#/#...#/#...#", "a": "..../..../.##./...#/.###/#..#/.###", "c": "..../..../.###/#.../#.../#.../.###",
    "d": "...#/...#/.###/#..#/#..#/#..#/.###", "e": "..../..../.##./#..#/####/#.../.###", "h": "#.../#.../###./#..#/#..#/#..#/#..#",
    "i": "#/./#/#/#/#/#", "l": "#/#/#/#/#/#/#", "m": "...../...../####./#.#.#/#.#.#/#.#.#/#.#.#", "n": "..../..../###./#..#/#..#/#..#/#..#",
    "o": "..../..../.##./#..#/#..#/#..#/.##.", "r": ".../.../#.#/##./#../#../#..", "s": "..../..../.###/#.../.##./...#/###.",
    "t": ".#./.#./###/.#./.#./.#./..#", "u": "..../..../#..#/#..#/#..#/#..#/.###", "v": "...../...../#...#/#...#/#...#/.#.#./..#..",
    "w": "...../...../#...#/#.#.#/#.#.#/#.#.#/.#.#.", "y": "..../..../#..#/#..#/#..#/#..#/.###/...#/.##.", " ": "..",
}


def main():
    app = QGuiApplication([])  # noqa: F841
    img = QImage(W, H, QImage.Format.Format_RGB32)
    img.fill(QColor(SKY))
    p = QPainter(img)

    def box(x, y, w, h, colour):
        p.fillRect(x, y, w, h, QColor(colour))

    for y in range(40, H):
        x = round(math.sqrt((y - 39) * 330))
        box(130 - x, y, 2 * x, 1, HILL)

    gate = portal.disc(.3)
    gate = gate.scaled(gate.width() * 2, gate.height() * 2)
    p.drawImage(62 - gate.width() // 2, 35 - gate.height() // 2, gate)

    box(X + 4, Y + 4, WIDE, HIGH, SHADE)
    box(X, Y, WIDE, HIGH, FRAME)
    box(X + 1, Y + 1, WIDE - 2, 11, TITLE)
    box(X + 1, Y + 1, WIDE - 2, 1, fine.mix(TITLE, "#ffffff", .4))
    for n, colour in enumerate(("#f2c14e", "#6cc08b", "#e4576b")):
        box(X + WIDE - 27 + n * 8, Y + 4, 5, 5, colour)
    box(X + 1, Y + 12, WIDE - 2, HIGH - 13, "#ffffff")

    x, top = (W - sum(len(FONT[c][0]) for c in WORD) * CELL - (len(WORD) - 1) * GAP) // 2, Y + 18
    for n, ch in enumerate(WORD):
        letter = Letter(ch, x, ORANGE if n < 5 else TEAL)
        p.drawImage(x - 2, top - 2, letter.image)
        if ch == "i":                       # its dot is the ball
            p.drawImage(round(letter.mid) - R, top + 2 * CELL - 2 - 2 * R, banner.ball(.4))
        x += letter.wide + GAP

    glyphs = [SMALL[c].split("/") for c in LINE]
    x, top = (W - sum(len(g[0]) + 1 for g in glyphs) + 1) // 2, Y + 67
    for g in glyphs:
        for j, row in enumerate(g):
            for i, c in enumerate(row):
                if c == "#":
                    box(x + i, top + j, 1, 1, INK)
        x += len(g[0]) + 1

    cat = fine.plain(sprites.cat("sit", eyes="open", facing=-1))
    p.drawImage(222 - cat.width() // 2, Y - cat.height() + 1, cat)
    p.end()
    img = img.scaled(W * ZOOM, H * ZOOM, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.FastTransformation)
    path = HERE / "social.png"
    img.save(str(path))
    print(f"{path.name}: {img.width()} x {img.height()}, {path.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
