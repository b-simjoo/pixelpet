#!/usr/bin/env python3
"""Packs the extension: firefox/dist/pixelpet-VERSION.xpi, which Firefox installs for good only once Mozilla has signed it. With the word
"chrome": chrome/dist/pixelpet-VERSION.zip for the Chrome Web Store, and chrome/dist/unpacked to load by hand in chrome://extensions. With "source": the code for Mozilla's reviewers, firefox/dist/pixelpet-VERSION-source.zip."""
import json
import shutil
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
CHROME = sys.argv[1:2] == ["chrome"]
home = HERE.with_name("chrome") if CHROME else HERE
manifest = json.loads((home / "manifest.json").read_text())
if sys.argv[1:2] == ["source"]:
    out = HERE / "dist" / f"pixelpet-{manifest['version']}-source.zip"
    out.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("README.md", (HERE / "SOURCE.md").read_text().replace("VERSION", manifest["version"]))
        for name in ("manifest.json", "background.js", "page.js", *manifest["icons"].values(), "build.py", "host.py", "install.py"):
            z.write(HERE / name, f"firefox/{name}")
        for name in ("browsers.py", "web.py", "PRIVACY.md", "LICENSE"):
            z.write(HERE.parent / name, name)
    print(out)
    sys.exit()
files = {name: HERE / name for name in ("background.js", "page.js", *manifest["icons"].values())}
if CHROME:
    files.update({name: home / name for name in ("welcome.html", "welcome.js")})
    plain = home / "dist/unpacked"
    shutil.rmtree(plain, ignore_errors=True)
    plain.mkdir(parents=True)
    for name, path in {**files, "manifest.json": home / "manifest.json"}.items():
        shutil.copy(path, plain / name)
    del manifest["key"]                     # it only gives the unpacked one its id; the store has keys of its own

out = home / "dist" / f"pixelpet-{manifest['version']}.{'zip' if CHROME else 'xpi'}"
out.parent.mkdir(exist_ok=True)
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    z.writestr("manifest.json", json.dumps(manifest, indent=2))
    for name, path in files.items():
        z.write(path, name)
print(out)
