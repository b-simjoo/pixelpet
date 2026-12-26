#!/usr/bin/env python3
"""Lets Firefox start host.py for the PixelPet extension, and for no other. "--remove" undoes it."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
NAME = "io.github.pixelpet"
FOLDER = (Path.home() / "Library/Application Support/Mozilla/NativeMessagingHosts" if sys.platform == "darwin"
          else Path.home() / ".mozilla/native-messaging-hosts")
ENTRY = FOLDER / f"{NAME}.json"

if "--remove" in sys.argv:
    ENTRY.unlink(missing_ok=True)
    print("برداشته شد:", ENTRY)
else:
    (HERE / "host.py").chmod(0o755)
    FOLDER.mkdir(parents=True, exist_ok=True)
    ENTRY.write_text(json.dumps({"name": NAME, "description": "PixelPet", "path": str(HERE / "host.py"), "type": "stdio",
                                 "allowed_extensions": ["pixelpet@pixelpet.local"]}, indent=2))
    print("آماده‌ست:", ENTRY)
