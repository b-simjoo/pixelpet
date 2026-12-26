#!/usr/bin/env python3
"""Lets Firefox start host.py for the PixelPet extension, and for no other. "--remove" undoes it."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
NAME = "io.github.pixelpet"
WINDOWS = sys.platform == "win32"
FOLDER = (HERE / "windows" if WINDOWS                # Windows finds it through the registry
          else Path.home() / "Library/Application Support/Mozilla/NativeMessagingHosts" if sys.platform == "darwin"
          else Path.home() / ".mozilla/native-messaging-hosts")
ENTRY = FOLDER / f"{NAME}.json"
KEY = rf"Software\Mozilla\NativeMessagingHosts\{NAME}"
if WINDOWS:
    import winreg

if "--remove" in sys.argv:
    ENTRY.unlink(missing_ok=True)
    if WINDOWS:
        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, KEY)
        except FileNotFoundError:
            pass
    print("Removed:", ENTRY)
else:
    FOLDER.mkdir(parents=True, exist_ok=True)
    host = HERE / "host.py"
    host.chmod(0o755)
    if WINDOWS:                                      # Firefox there starts only programs and batch files
        host = FOLDER / "host.bat"
        host.write_text(f'@"{sys.executable}" -u "{HERE / "host.py"}" %*\n', encoding="oem")
        winreg.SetValue(winreg.HKEY_CURRENT_USER, KEY, winreg.REG_SZ, str(ENTRY))
    ENTRY.write_text(json.dumps({"name": NAME, "description": "PixelPet", "path": str(host), "type": "stdio",
                                 "allowed_extensions": ["pixelpet@pixelpet.local"]}, indent=2))
    print("Ready:", ENTRY)
