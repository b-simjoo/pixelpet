#!/usr/bin/env python3
"""Makes dist/PixelPet with PixelPet.exe in it. Run on Windows: .venv\\Scripts\\pip install pyinstaller, then .venv\\Scripts\\python build_windows.py

The folder can be put anywhere and needs no Python. Firefox still wants the Python version: it starts firefox/host.py.
"""
import os
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

from build_mac import HERE, NAME, VERSION, tiles

OTHERS = ("system.linux", "system.linux_sound", "system.mac", "system.mac_sound", "system.mac_hands", "PyQt6.QtDBus", "gi", "idle",
          "elements", "tkinter")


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


def main():
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--windowed", "--name", NAME, "--icon", icon(tmp),
                        "--version-file", about(tmp), "--workpath", tmp, "--specpath", tmp, "--distpath", HERE / "dist", "--paths", HERE,
                        *(f"--exclude-module={m}" for m in OTHERS), HERE / "pet.py"],
                       check=True, env={k: v for k, v in os.environ.items() if k != "QT_QPA_PLATFORM"})
    print(HERE / "dist" / NAME / f"{NAME}.exe")


if __name__ == "__main__":
    main()
