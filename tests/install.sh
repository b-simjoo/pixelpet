#!/bin/sh
# Installs the right package from dist/ on a bare system and starts it on an invisible screen. For throw-away containers:
# docker run --rm -v "$PWD:/src:ro" -w /src debian:13 sh tests/install.sh
set -ex
export PYTHONDONTWRITEBYTECODE=1 DEBIAN_FRONTEND=noninteractive
lib=lib
if command -v apt-get; then          # only what the package itself asks for: is that enough?
    apt-get update -q
    apt-get install -qy --no-install-recommends ./dist/*.deb xvfb xauth dbus-daemon
elif command -v dnf; then
    dnf install -qy --setopt=install_weak_deps=False ./dist/*.rpm xorg-x11-server-Xvfb xauth dbus-daemon
    lib=lib64
elif command -v zypper; then
    zypper -nq --no-gpg-checks install --no-recommends --allow-unsigned-rpm ./dist/*.rpm xvfb-run dbus-1-daemon
    lib=lib64
elif command -v pacman; then
    pacman -Syu --noconfirm --noprogressbar xorg-server-xvfb xorg-xauth
    pacman -U --noconfirm --noprogressbar dist/*.pkg.tar.zst
fi
timeout 180 xvfb-run -a dbus-run-session -- python3 tests/smoke.py /usr/bin/pixelpet "/usr/$lib/mozilla/native-messaging-hosts/io.github.pixelpet.json"
