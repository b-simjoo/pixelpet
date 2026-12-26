"""Does the installer do its work? python tests/setup_windows.py dist/PixelPet-2.0-setup.exe: installs for this user, tries what it installed,
installs again while the cat runs, and removes it. Not on a computer where the cat is really used."""
import os
import subprocess
import sys
import time
import winreg
from pathlib import Path

HERE = Path(__file__).resolve().parent
SETUP = Path(sys.argv[1]).resolve()
QUIET = ("/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART")
APP = Path(os.environ["LOCALAPPDATA"], "Programs", "PixelPet")
CAT = APP / "PixelPet.exe"
MENU = Path(os.environ["APPDATA"], "Microsoft/Windows/Start Menu/Programs/PixelPet.lnk")
RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
KEYS = {"firefox": r"Software\Mozilla\NativeMessagingHosts\io.github.pixelpet",
        "chrome": r"Software\Google\Chrome\NativeMessagingHosts\io.github.pixelpet"}


def value(key, name):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as k:
            return winreg.QueryValueEx(k, name)[0]
    except FileNotFoundError:
        return None


def install():
    subprocess.run([SETUP, *QUIET], check=True, timeout=300)


assert not APP.exists(), "installed already"
install()
assert CAT.exists() and MENU.exists() and value(RUN, "PixelPet") is None
entries = [value(key, "") for key in KEYS.values()]
assert [Path(e) for e in entries] == [APP / f"{kind}.json" for kind in KEYS], entries
subprocess.run([sys.executable, HERE / "smoke.py", CAT, *entries], check=True, timeout=200)

cat = subprocess.Popen([CAT])                 # an update while it runs
end = time.monotonic() + 60
while subprocess.run([CAT, "--tell", "status"], timeout=30).returncode:
    assert time.monotonic() < end and cat.poll() is None
    time.sleep(1)
install()
assert cat.wait(5) == 0, "still running during the update"

with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN) as key:     # as "Start after login" does
    winreg.SetValueEx(key, "PixelPet", 0, winreg.REG_SZ, f'"{CAT}"')
subprocess.run([APP / "unins000.exe", *QUIET], check=True, timeout=300)
end = time.monotonic() + 60                   # it goes on in a copy of itself
while APP.exists() and time.monotonic() < end:
    time.sleep(1)
assert not APP.exists(), [str(p) for p in APP.rglob("*")][:20]
assert not MENU.exists() and value(RUN, "PixelPet") is None and not any(value(key, "") for key in KEYS.values())
print("ok")
