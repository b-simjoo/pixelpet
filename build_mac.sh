#!/bin/bash
# Makes PixelPet.app on a Mac, with all it needs in .venv next to this file.
#   ./build_mac.sh             leaves it in dist/
#   ./build_mac.sh --install   also puts it into Applications and starts it
set -euo pipefail
cd "$(dirname "$0")"

stop() { echo "$*" >&2; exit 1; }
good() { "$1" -c 'import sys; sys.exit(sys.version_info < (3, 13))' 2>/dev/null; }

install=no
case "${1-}" in
    "") ;;
    --install) install=yes ;;
    *) stop "Usage: ./build_mac.sh [--install]" ;;
esac

[ "$(uname)" = Darwin ] || stop "PixelPet.app can only be built on a Mac."
xcode-select -p >/dev/null 2>&1 || stop "Apple's command line tools are missing. Install them with: xcode-select --install"

if [ -e .venv ] && ! good .venv/bin/python; then
    stop "The folder .venv belongs to an older or missing Python. Delete it, then try again."
fi
if [ ! -e .venv ]; then
    python=
    for p in python3.13 python3.14 python3 /opt/homebrew/bin/python3 /usr/local/bin/python3; do
        if good "$p"; then python=$p; break; fi
    done
    [ -n "$python" ] || stop "Python 3.13 or newer is missing. Get it from https://www.python.org/downloads/ or with: brew install python@3.13"
    "$python" -m venv .venv
fi

echo "Getting what the build needs..."
.venv/bin/python -m pip install --quiet --disable-pip-version-check -r requirements.txt pyinstaller
echo "Building, this takes a few minutes..."
.venv/bin/python build_mac.py
app=dist/PixelPet.app

if [ $install = no ]; then
    echo "Done: $PWD/$app"
    exit
fi

# an old one that still runs would go on, and the new one only open its settings
if "$app/Contents/MacOS/PixelPet" --tell status >/dev/null 2>&1; then
    [ -t 0 ] || stop "PixelPet is running. Quit it, then try again."
    echo "PixelPet is running. Quit it: right-click the cat, then Quit. Waiting..."
    while "$app/Contents/MacOS/PixelPet" --tell status >/dev/null 2>&1; do sleep 1; done
fi
target=/Applications
[ -w $target ] || target=$HOME/Applications      # not an administrator
mkdir -p "$target"
rm -rf "$target/PixelPet.app.new"
ditto "$app" "$target/PixelPet.app.new"
rm -rf "$target/PixelPet.app"
mv "$target/PixelPet.app.new" "$target/PixelPet.app"
open "$target/PixelPet.app"
echo "Done: $target/PixelPet.app"
