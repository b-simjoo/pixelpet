#!/usr/bin/env python3
"""Makes dist/PixelPet with PixelPet.exe in it. Run on Windows: .venv\\Scripts\\pip install pyinstaller, then .venv\\Scripts\\python build_windows.py

The folder can be put anywhere and needs no Python. "--installer" also makes dist/PixelPet-VERSION-setup.exe from it, with Inno Setup 6
(jrsoftware.org) and build_windows.iss; only that one tells Firefox where its helper is.
"""
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

from build_mac import HERE, NAME, VERSION, tiles

OTHERS = ("system.linux", "system.linux_sound", "system.mac", "system.mac_sound", "system.mac_hands", "PyQt6.QtDBus", "gi", "idle",
          "elements", "tkinter")
HELPER = "PixelPetFirefox"


def icon(folder):
    """An .ico is a list of sizes and places, followed by one PNG for each."""
    from PyQt6.QtCore import QBuffer, QIODevice
    pictures = []
    for size, img in tiles((16, 24, 32, 48, 64, 256)).items():
        buffer = QBuffer()
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        img.save(buffer, "PNG")
        pictures.append((size, bytes(buffer.data())))
    head, at = struct.pack("<3H", 0, 1, len(pictures)), 6 + 16 * len(pictures)
    for size, png in pictures:
        head += struct.pack("<4B2H2I", size % 256, size % 256, 0, 0, 1, 32, len(png), at)
        at += len(png)
    out = Path(folder, "icon.ico")
    out.write_bytes(head + b"".join(png for _, png in pictures))
    return out


def about(folder):
    """What Windows shows under Properties, Details."""
    numbers = (*(int(n) for n in VERSION.split(".")), 0, 0, 0)[:4]
    words = dict(ProductName=NAME, FileDescription=NAME, ProductVersion=VERSION, FileVersion=VERSION, OriginalFilename=NAME + ".exe")
    out = Path(folder, "version.txt")
    out.write_text(f"""VSVersionInfo(ffi=FixedFileInfo(filevers={numbers}, prodvers={numbers}), kids=[
        StringFileInfo([StringTable("040904B0", [{", ".join(f"StringStruct({k!r}, {v!r})" for k, v in words.items())}])]),
        VarFileInfo([VarStruct("Translation", [1033, 1200])])])""", encoding="utf-8")
    return out


def freeze(tmp, name, script, *how):
    subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--name", name, "--version-file", about(tmp),
                    "--workpath", Path(tmp, "work"), "--specpath", tmp, *how, script],
                   check=True, env={k: v for k, v in os.environ.items() if k != "QT_QPA_PLATFORM"})


def helper(tmp, folder):
    """Firefox starts a program with a console, so it is one of its own; the Python inside is the same."""
    freeze(tmp, HELPER, HERE / "firefox" / "host.py", "--console", "--distpath", tmp)
    shutil.copytree(Path(tmp, HELPER), folder, dirs_exist_ok=True)
    (folder / "firefox.json").write_text(json.dumps({
        "name": "io.github.pixelpet", "description": NAME, "path": f"{HELPER}.exe", "type": "stdio",
        "allowed_extensions": ["pixelpet@pixelpet.local"]}, indent=2))


def installer(tmp):
    """Inno Setup is not on the PATH."""
    places = [os.environ.get(v, "") for v in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA")]
    found = [p for p in (Path(place, sub, "ISCC.exe") for place in places if place for sub in ("Inno Setup 6", "Programs/Inno Setup 6")) if p.exists()]
    if not found:
        sys.exit("No Inno Setup 6 here.")
    subprocess.run([found[0], "/Qp", f"/DVersion={VERSION}", f"/DIcon={Path(tmp, 'icon.ico')}", HERE / "build_windows.iss"], check=True)
    print(HERE / "dist" / f"{NAME}-{VERSION}-setup.exe")


def main():
    with tempfile.TemporaryDirectory() as tmp:
        folder = HERE / "dist" / NAME
        freeze(tmp, NAME, HERE / "pet.py", "--windowed", "--icon", icon(tmp), "--distpath", HERE / "dist", "--paths", HERE,
               *(f"--exclude-module={m}" for m in OTHERS))
        helper(tmp, folder)
        (folder / "LICENSE.txt").write_bytes((HERE / "LICENSE").read_bytes())
        print(folder / f"{NAME}.exe")
        if "--installer" in sys.argv:
            installer(tmp)


if __name__ == "__main__":
    main()
