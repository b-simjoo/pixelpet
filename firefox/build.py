#!/usr/bin/env python3
"""Packs the extension into firefox/dist/pixelpet-VERSION.xpi. Firefox installs it for good only once Mozilla has signed it."""
import json
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
FILES = ("manifest.json", "background.js", "page.js", "icon.png")

version = json.loads((HERE / "manifest.json").read_text())["version"]
out = HERE / "dist" / f"pixelpet-{version}.xpi"
out.parent.mkdir(exist_ok=True)
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    for name in FILES:
        z.write(HERE / name, name)
print(out)
