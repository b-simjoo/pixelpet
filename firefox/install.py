#!/usr/bin/env python3
"""Lets the browsers on this computer start host.py for the PixelPet extension. The pet does the same when it starts. "--remove" undoes it."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import browsers  # noqa: E402

if "--remove" in sys.argv:
    print("Removed:", *browsers.remove() or ["nothing"], sep="\n  ")
else:
    print("Ready:", *browsers.register(again=True) or ["no browser found"], sep="\n  ")
