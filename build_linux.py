#!/usr/bin/env python3
"""Makes the packages for Linux in dist/: .deb, .rpm and one for Arch. "--appimage RUNTIME" makes the AppImage instead.

The packages hold the program as it is and use the Python, PyQt6 and numpy of the distribution. The .deb needs dpkg-deb, the .rpm
rpmbuild, the one for Arch zstd; what is not there is left out, and said. The AppImage brings its own Python: it needs PyInstaller, mksquashfs and
the runtime from github.com/AppImage/type2-runtime, and should be made on an old system, because it runs only on that one and newer ones.
"""
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import textwrap
import time
from pathlib import Path

import browsers
from build_mac import HERE, NAME, VERSION, tiles

DIST = HERE / "dist"
URL = "https://github.com/b-simjoo/pixelpet"
WHO = "Behnam Simjoo <b-simjoo@users.noreply.github.com>"
WHAT = "A small pixel-art cat that lives on your windows"
MORE = ("It walks on title bars, hunts the pointer, plays with a ball and nods to your music. "
        "It is complete on KDE Plasma 6 with Wayland; elsewhere it does not know the windows.")
SIZES = (32, 48, 64, 128, 256)
DESKTOP = f"""[Desktop Entry]
Type=Application
Name={NAME}
GenericName=Desktop pet
Comment={WHAT}
Exec=pixelpet
Icon=pixelpet
Terminal=false
Categories=Utility;Amusement;
Keywords=cat;pet;
StartupNotify=false
"""


def stage(root, lib="lib"):
    """The files as they will lie on the disk."""
    share = root / "usr/share"
    home = share / "pixelpet"
    files = [p for p in HERE.glob("*.py") if not p.name.startswith("build_")]
    files += [p for p in HERE.glob("system/*.py") if not p.name.startswith(("mac", "win"))]
    files += [HERE / "bridge.js", HERE / "firefox/host.py", *HERE.glob("ripple/*.qml"), *HERE.glob("ripple/*.png")]
    for p in files:
        put(home / p.relative_to(HERE), p.read_bytes(), 0o755 if p.name in ("pet.py", "host.py") else 0o644)
    put(root / "usr/bin/pixelpet", b'#!/bin/sh\nexec /usr/bin/python3 /usr/share/pixelpet/pet.py "$@"\n', 0o755)
    put(share / "applications/pixelpet.desktop", DESKTOP.encode())
    for size, img in pictures().items():
        put(share / f"icons/hicolor/{size}x{size}/apps/pixelpet.png", img)
    put(share / "doc/pixelpet/copyright", (HERE / "LICENSE").read_bytes())
    put(root / f"usr/{lib}/mozilla/native-messaging-hosts/{browsers.NAME}.json", json.dumps(
        browsers.entry("firefox", "/usr/share/pixelpet/firefox/host.py"), indent=2).encode())       # for Chrome the pet does it itself
    for p in (root, *root.rglob("*")):
        if p.is_dir():
            p.chmod(0o755)                  # whatever the umask says
    return root


def put(path, data, mode=0o644):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    path.chmod(mode)


_drawn = {}


def pictures():
    if not _drawn:
        from PyQt6.QtCore import QBuffer, QIODevice
        for size, img in tiles(SIZES).items():
            buffer = QBuffer()
            buffer.open(QIODevice.OpenModeFlag.WriteOnly)
            img.save(buffer, "PNG")
            _drawn[size] = bytes(buffer.data())
    return _drawn


def weigh(root):
    return sum(p.stat().st_size for p in root.rglob("*") if p.is_file())


def deb(tmp):
    root = stage(tmp / "deb")
    put(root / "DEBIAN/control", f"""Package: pixelpet
Version: {VERSION}
Architecture: all
Maintainer: {WHO}
Installed-Size: {weigh(root) // 1024 + 1}
Depends: python3 (>= 3.12), python3-pyqt6, python3-numpy, libx11-6, libxext6
Recommends: pulseaudio-utils, python3-gi, gir1.2-atspi-2.0
Section: games
Priority: optional
Homepage: {URL}
Description: {WHAT}
{textwrap.fill(MORE, 78, initial_indent=" ", subsequent_indent=" ")}
""".encode())
    out = DIST / f"pixelpet_{VERSION}_all.deb"
    subprocess.run(["dpkg-deb", "--root-owner-group", "-Zxz", "--build", root, out], check=True, stdout=subprocess.DEVNULL)
    return out


def rpm(tmp):
    root = stage(tmp / "rpm", "lib64")          # where Firefox looks on Fedora and openSUSE
    listed = "\n".join(sorted(f'"/{p.relative_to(root)}"' for p in root.rglob("*") if p.is_file()))
    spec = tmp / "pixelpet.spec"
    spec.write_text(f"""Name: pixelpet
Version: {VERSION}
Release: 1
Summary: {WHAT}
License: MIT
URL: {URL}
BuildArch: noarch
AutoReqProv: no
Requires: python3 >= 3.12
Requires: python3dist(pyqt6)
Requires: python3dist(numpy)
Recommends: pulseaudio-utils
Recommends: python3-gobject
Recommends: at-spi2-core
Recommends: typelib(Atspi)
Recommends: qt6-network-tls

%description
{textwrap.fill(MORE, 78)}

%install
cp -a {root}/. %{{buildroot}}/

%files
%defattr(-,root,root)
%dir /usr/share/pixelpet
{listed}
""")
    # its own checks would compile and rewrite files, by the rules of the system it is built on
    subprocess.run(["rpmbuild", "-bb", "--quiet", "--define", f"_topdir {tmp}/rpmbuild", "--define", f"_rpmdir {tmp}/rpms",
                    "--define", "__os_install_post %{nil}", "--define", "_build_id_links none", spec], check=True)
    made, = (tmp / "rpms").rglob("*.rpm")
    return Path(shutil.copy(made, DIST / f"pixelpet-{VERSION}-1.noarch.rpm"))


def arch(tmp):
    root = stage(tmp / "arch")
    put(root / ".PKGINFO", f"""pkgname = pixelpet
pkgbase = pixelpet
pkgver = {VERSION}-1
pkgdesc = {WHAT}
url = {URL}
builddate = {int(time.time())}
packager = {WHO}
size = {weigh(root)}
arch = any
license = MIT
depend = python
depend = python-pyqt6
depend = python-numpy
depend = libx11
depend = libxext
optdepend = libpulse: nod to music and make sounds
optdepend = python-gobject: see buttons and typing
optdepend = at-spi2-core: see buttons and typing
""".encode())
    out = DIST / f"pixelpet-{VERSION}-1-any.pkg.tar.zst"

    def owned(info):
        info.uid = info.gid = 0
        info.uname = info.gname = "root"
        info.mode = 0o755 if info.isdir() else info.mode
        return info

    with tarfile.open(tmp / "arch.tar", "w", format=tarfile.GNU_FORMAT) as t:
        for name in (".PKGINFO", "usr"):        # pacman wants its own file first
            t.add(root / name, name, filter=owned)
    subprocess.run(["zstd", "-q", "-f", "-19", tmp / "arch.tar", "-o", out], check=True)
    return out


def appimage(tmp, runtime):
    data = [("bridge.js", "."), ("elements.py", "."), ("words.py", "."), ("ripple/*.qml", "ripple"), ("ripple/*.png", "ripple")]
    others = ("system.windows", "system.win32", "system.windows_sound", "system.mac", "system.mac_sound", "system.mac_hands", "gi", "tkinter")
    subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--name", "pixelpet", "--workpath", tmp / "work",
                    "--specpath", tmp, "--distpath", tmp, "--paths", HERE, "--paths", HERE / "firefox", *(f"--add-data={HERE / a}:{b}" for a, b in data),
                    *(f"--exclude-module={m}" for m in others), HERE / "pet.py"], check=True)
    root = tmp / "pixelpet"
    put(root / "pixelpet.desktop", DESKTOP.encode())
    put(root / "pixelpet.png", pictures()[256])
    put(root / "usr/share/icons/hicolor/256x256/apps/pixelpet.png", pictures()[256])
    put(root / "LICENSE", (HERE / "LICENSE").read_bytes())
    (root / ".DirIcon").symlink_to("pixelpet.png")
    (root / "AppRun").symlink_to("pixelpet")
    subprocess.run(["mksquashfs", root, tmp / "files", "-root-owned", "-noappend", "-quiet", "-no-progress", "-comp", "zstd"], check=True)
    out = DIST / f"{NAME}-{VERSION}-{os.uname().machine}.AppImage"
    put(out, Path(runtime).read_bytes() + (tmp / "files").read_bytes(), 0o755)
    return out


def main():
    DIST.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as name:
        tmp = Path(name)
        if sys.argv[1:2] == ["--appimage"]:
            print(appimage(tmp, sys.argv[2]))
            return
        for tool, make in (("dpkg-deb", deb), ("rpmbuild", rpm), ("zstd", arch)):
            if shutil.which(tool):
                print(make(tmp))
            else:
                print(f"Left out, no {tool} here: {make.__name__}", file=sys.stderr)


if __name__ == "__main__":
    main()
