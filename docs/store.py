#!/usr/bin/env python3
"""Draws what the stores want for the extensions: the icons in firefox/ and vscode/, and docs/store/small.png and large.png. The other pictures in
docs/store/ are photographs of the real pet in real browsers. Run: python3 docs/store.py"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE)]

import scenes  # noqa: E402
from build_mac import tiles  # noqa: E402
from PyQt6.QtCore import Qt  # noqa: E402

scenes.round_corners = lambda *a: None              # the stores want square corners
if sys.argv[1:] == ["icons"]:                       # in a process of its own: it makes its own QGuiApplication
    for size, img in tiles((16, 32, 48, 64, 128, 256)).items():
        where = {64: "docs/store/icon-64.png", 256: "vscode/icon.png"}       # 64: only for the page at Mozilla
        img.save(str(HERE.parent / where.get(size, f"firefox/icon-{size}.png")))
else:
    app = scenes.QApplication([])
    film = scenes.portals().film
    for name, n, view, zoom in (("small", 48, (112, 4, 220, 140), 2), ("large", 48, (50, 5, 280, 112), 5)):
        img = film[n].copy(*view)
        img = img.scaled(img.width() * zoom, img.height() * zoom, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.FastTransformation)
        img.convertToFormat(img.Format.Format_RGB32).save(str(HERE / "store" / f"{name}.png"))
        print(name, img.width(), img.height())
