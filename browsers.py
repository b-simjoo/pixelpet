"""Tells the browsers on this computer how to start firefox/host.py for our extension, and for no other. Without Qt.

The pet does it when it starts, for browsers that have been used here and do not know it yet. By hand: python3 firefox/install.py
"""
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
NAME = "io.github.pixelpet"
FIREFOX_IDS = ("pixelpet@b-simjoo.github.io", "pixelpet@pixelpet.local")     # in Mozilla's store; the owner's private one before it
CHROME_IDS = ("kemoejgcbcjolnecpbeegkbmnidkgglj",)       # from "key" in chrome/manifest.json; the Chrome Web Store may give another
FROZEN = bool(getattr(sys, "frozen", False))
WINDOWS = sys.platform == "win32"
KEYS = {"firefox": rf"Software\Mozilla\NativeMessagingHosts\{NAME}",         # Edge and Brave look at Chrome's, too
        "chrome": rf"Software\Google\Chrome\NativeMessagingHosts\{NAME}"}
EVERYWHERE = ("/usr/lib/mozilla", "/usr/lib64/mozilla")                     # there a package put it for Firefox


def entry(kind, program):
    who = {"allowed_extensions": [*FIREFOX_IDS]} if kind == "firefox" else {"allowed_origins": [f"chrome-extension://{i}/" for i in CHROME_IDS]}
    return {"name": NAME, "description": "PixelPet", "path": str(program), "type": "stdio", **who}


def places():
    """(kind, folder for our file) of every browser that has been used here. Never makes a folder that a browser would take for its own."""
    home = Path.home()
    if sys.platform == "darwin":
        base = home / "Library/Application Support"
        if (base / "Firefox").is_dir():
            yield "firefox", base / "Mozilla/NativeMessagingHosts"
        chromes = ("Google/Chrome", "Chromium", "Microsoft Edge", "BraveSoftware/Brave-Browser", "Vivaldi")
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME") or home / ".config")
        if (home / ".mozilla").is_dir() and not any(Path(p, "native-messaging-hosts", f"{NAME}.json").exists() for p in EVERYWHERE):
            yield "firefox", home / ".mozilla/native-messaging-hosts"
        chromes = ("google-chrome", "chromium", "microsoft-edge", "BraveSoftware/Brave-Browser", "vivaldi")
    for name in chromes:
        if (base / name).is_dir():
            yield "chrome", base / name / "NativeMessagingHosts"


def program():
    """What the browser starts. As an app the pet is its own helper, see called()."""
    if FROZEN:
        return Path(os.environ.get("APPIMAGE") or sys.executable)
    return HERE / "firefox" / "host.py"


def knows(path, kind):
    """Does this file lead to a helper that is still there, for the extensions of today?"""
    try:
        there = json.loads(Path(path).read_text(encoding="utf-8"))
        new = entry(kind, "")
        return (Path(path).parent / there["path"]).exists() and all(set(new[k]) <= set(there[k]) for k in new if k.startswith("allowed"))
    except (OSError, ValueError, KeyError, TypeError):
        return False


def register(again=False):
    """Returns what was written."""
    if WINDOWS:
        return _register_windows(again)
    done = []
    for kind, folder in places():
        path = folder / f"{NAME}.json"
        if again or not knows(path, kind):
            folder.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(entry(kind, program()), indent=2), encoding="utf-8")
            done.append(path)
    return done


def _register_windows(again):
    """Windows finds the files through the registry."""
    import winreg
    done = []
    for kind, key in KEYS.items():
        try:
            path = Path(winreg.QueryValue(winreg.HKEY_CURRENT_USER, key))
        except OSError:
            path = None
        if path and knows(path, kind) and not again:
            continue
        if FROZEN:                                    # build_windows.py put them there
            path = Path(sys.executable).with_name(f"{kind}.json")
        else:                                         # browsers start only programs and batch files
            folder = HERE / "firefox" / "windows"
            folder.mkdir(exist_ok=True)
            start = folder / "host.bat"
            start.write_text(f'@"{sys.executable}" -u "{HERE / "firefox" / "host.py"}" %*\n', encoding="oem")
            path = folder / f"{kind}.json"
            path.write_text(json.dumps(entry(kind, start), indent=2), encoding="utf-8")
        winreg.SetValue(winreg.HKEY_CURRENT_USER, key, winreg.REG_SZ, str(path))
        done.append(path)
    return done


def remove():
    done = []
    if WINDOWS:
        import winreg
        for key in KEYS.values():
            try:
                winreg.DeleteKey(winreg.HKEY_CURRENT_USER, key)
                done.append(key)
            except FileNotFoundError:
                pass
        return done
    for _, folder in places():
        path = folder / f"{NAME}.json"
        if path.exists():
            path.unlink()
            done.append(path)
    return done


def called(argv):
    """Did a browser start us? Chrome names the extension first, Firefox last."""
    return argv[1:2] != [] and (argv[1].startswith("chrome-extension://") or argv[-1] in FIREFOX_IDS)


def serve():
    sys.path.insert(0, str(HERE / "firefox"))
    import host
    return host.main()
