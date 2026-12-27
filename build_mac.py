#!/usr/bin/env python3
"""Makes dist/PixelPet.app. Run on a Mac: .venv/bin/pip install pyinstaller && .venv/bin/python build_mac.py

The app is signed "ad hoc": macOS knows it by its exact contents, so after every new build the Accessibility
permission has to be given again. A signing certificate would change that.
"""
import os
import plistlib
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
NAME, IDENT = "PixelPet", "io.github.pixelpet"
APP = HERE / "dist" / f"{NAME}.app"
sys.path.insert(0, str(HERE))

from version import VERSION  # noqa: E402


def tiles(sizes):
    """The cat's face on a rounded square: size -> image. build_windows.py uses it, too."""
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    from PyQt6.QtCore import QRectF, Qt
    from PyQt6.QtGui import QColor, QGuiApplication, QImage, QPainter
    qt = QGuiApplication([])  # noqa: F841
    import sprites
    face = sprites.face(36)
    out = {}
    for n in sizes:
        img = out[n] = QImage(n, n, QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(Qt.GlobalColor.transparent)
        p = QPainter(img)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#cfe8f3"))
        p.drawRoundedRect(QRectF(n * .1, n * .1, n * .8, n * .8), n * .18, n * .18)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        p.drawImage(QRectF(n * .2, n * .2, n * .6, n * .6), face)
        p.end()
    return out


def icon(folder):
    images = Path(folder, "icon.iconset")
    images.mkdir()
    drawn = tiles((16, 32, 64, 128, 256, 512, 1024))
    for size in (16, 32, 128, 256, 512):
        for scale in (1, 2):
            drawn[size * scale].save(str(images / f"icon_{size}x{size}{'@2x' if scale == 2 else ''}.png"))
    out = Path(folder, "icon.icns")
    subprocess.run(["iconutil", "-c", "icns", "-o", out, images], check=True)
    return out


def main():
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--windowed", "--name", NAME,
                        "--osx-bundle-identifier", IDENT, "--icon", icon(tmp), "--workpath", tmp, "--specpath", tmp,
                        "--distpath", HERE / "dist", "--paths", HERE, "--paths", HERE / "system", "--paths", HERE / "firefox",
                        "--hidden-import", "mac_hands", "--hidden-import", "pet",
                        *(f"--exclude-module={m}" for m in ("system.linux", "system.windows", "system.win32", "system.windows_sound", "gi", "PyQt6.QtDBus", "idle", "elements", "tkinter")),
                        HERE / "mac_app" / "main.py"], check=True, env={k: v for k, v in os.environ.items() if k != "QT_QPA_PLATFORM"})
    info = APP / "Contents" / "Info.plist"
    data = plistlib.loads(info.read_bytes())
    data.update(LSUIElement=True, CFBundleDisplayName=NAME, CFBundleShortVersionString=VERSION, CFBundleVersion=VERSION,
                NSAudioCaptureUsageDescription="The cat nods along to the music you play. It hears only what the Mac plays, never the microphone, and nothing is stored.")
    info.write_bytes(plistlib.dumps(data))
    # The hardened runtime makes macOS ignore DYLD_... variables, so nobody can slip code into an app that holds the
    # permission. Ad hoc there is no team that could vouch for the libraries inside, hence the exception.
    with tempfile.NamedTemporaryFile(suffix=".plist") as rights:
        rights.write(plistlib.dumps({"com.apple.security.cs.disable-library-validation": True}))
        rights.flush()
        subprocess.run(["codesign", "--force", "--sign", "-", "--identifier", IDENT, "--options", "runtime",
                        "--entitlements", rights.name, APP], check=True)     # what is inside is signed already
    subprocess.run(["codesign", "--verify", "--deep", "--strict", APP], check=True)
    shutil.rmtree(HERE / "dist" / NAME, ignore_errors=True)       # the same without the bundle
    print(APP)


if __name__ == "__main__":
    main()
