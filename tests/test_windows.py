"""The Windows part against a stand-in for system/win32.py. Says nothing about how the real Windows answers:
win32.py and windows_sound.py are not run here (only what they compute)."""
import json
import os
import sys
import tempfile
import time
import types

home = tempfile.mkdtemp()
os.environ.update(PIXELPET_SYSTEM="windows", PIXELPET_PLATFORM="offscreen", QT_QPA_PLATFORM="offscreen",
                  XDG_CONFIG_HOME=home, XDG_RUNTIME_DIR=home)
with open(home + "/pixelpet.json", "w") as f:
    json.dump({"music": False, "roam": False, "tug": True, "shrink": True, "typist": True, "greet": True}, f)

# --- stand-ins ---------------------------------------------------------------------------
S = types.SimpleNamespace(wins=[], front=0, rest=0.0, locked=False, moved=[], restored=[], dressed={}, first=True, refuse=set(), reg={})


def move(hwnd, dx, dy):
    S.moved.append((hwnd, dx, dy))
    return hwnd not in S.refuse


sys.modules["system.win32"] = win32 = types.ModuleType("system.win32")
win32.__dict__.update(windows=lambda: S.wins, foreground=lambda: S.front, move=move, restore=S.restored.append,
                      dress=lambda h, through=False: S.dressed.__setitem__(h, through), resting=lambda: S.rest,
                      locked=lambda: S.locked, only_one=lambda name: S.first, let_others_in_front=lambda: None)


class Key:
    __enter__ = lambda self: self
    __exit__ = lambda self, *_: None


def delete(_, name):
    if name not in S.reg:
        raise FileNotFoundError(name)
    del S.reg[name]


def query(_, name):
    if name not in S.reg:
        raise FileNotFoundError(name)
    return S.reg[name], 1


sys.modules["winreg"] = winreg = types.ModuleType("winreg")
winreg.__dict__.update(HKEY_CURRENT_USER=1, REG_SZ=1, OpenKey=lambda *_: Key(), CreateKey=lambda *_: Key(), QueryValueEx=query,
                       SetValueEx=lambda k, n, _, kind, v: S.reg.__setitem__(n, v), DeleteValue=delete)

import numpy as np  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

import pet as P  # noqa: E402
import system  # noqa: E402
from system import windows as W, windows_sound as sound  # noqa: E402


def win(hwnd, *g, **more):
    return dict(dict(id=hwnd, pid=hwnd, app=f"a{hwnd}.exe", g=list(g), caption=True, zoomed=False, tiled=False), **more)


# --- geometry ----------------------------------------------------------------------------
plain = [((0, 0, 1920, 1080), (0, 0, 1920, 1040), 1.0)]
d = W.convert([win(2, 100, 200, 600, 400), win(1, 0, 0, 1920, 1040, zoomed=True), win(9, 0, 0, 20, 20)], plain, 2)
assert [w["id"] for w in d["w"]] == ["w1", "w2", "dock0"] and d["s"] == [[0, 0, 1920, 1080]]        # bottom to top
one, two, dock = d["w"]
assert two["active"] and two["movable"] and not two["full"] and not two["max"] and one["max"] and not one["movable"]
assert dock["g"][1] + W.DOCK_GAP == 1040 and dock["kind"] == "dock"
# fullscreen, unlike a maximised window above a taskbar that hides itself
bare = [((0, 0, 1920, 1080), (0, 0, 1920, 1080), 1.0)]
film, large = (W.convert([win(1, 0, 0, 1920, 1080, **k)], bare, 1)["w"] for k in (dict(caption=False), dict(zoomed=True)))
assert film[0]["full"] and not film[0]["movable"] and not large[0]["full"] and large[0]["max"] and len(large) == 1
assert not W.convert([win(1, 0, 0, 960, 1040, tiled=True)], plain, 1)["w"][0]["movable"]
# scaling: a laptop at 150 % and beside it a monitor at 100 %
two = [((0, 0, 1280, 800), (0, 0, 1280, 768), 1.5), ((1920, 0, 1920, 1080), (1920, 0, 1920, 1080), 1.0)]
assert W.smaller([150, 300, 900, 600], two) == ([100, 200, 600, 400], 1.5)
assert W.smaller([2000, 100, 500, 400], two) == ([2000, 100, 500, 400], 1.0)
assert W.convert([win(1, 0, 0, 1920, 1200, caption=False)], two, 1)["w"][0]["full"]

# --- the pet -----------------------------------------------------------------------------
app = QApplication([])
screen = app.primaryScreen().geometry().getRect()
S.wins, S.front = [win(5, 200, 300, 400, 250), win(6, 100, 100, 300, 300, zoomed=True)], 5
pet = P.Pet()
assert pet.begin() and pet.world.ready
b = pet.brain


def spin(seconds, until=lambda: False):
    end = time.monotonic() + seconds
    while time.monotonic() < end and not until():
        app.processEvents()
        time.sleep(.004)
    return until()


spin(1); assert pet.isVisible() and pet.world.window("w5")["active"]
# what needs UI Automation is off and says so
assert not b.may["typist"] and b.may["tug"]
pet.open_panel(); assert not pet.panel.boxes["typist"].isEnabled() and pet.panel.boxes["tug"].isEnabled(); pet.panel.close()
# moving windows, in real pixels; one that Windows keeps for itself is asked once
pet.timer.stop()
b.command = {"id": "w5", "dx": 7, "dy": -3}; pet.bridge.poll(); assert S.moved == [(5, 7, -3)]
pet.bridge.carry({**pet.world.window("w5"), "scale": 1.5}, {"dx": 10, "dy": 4}); assert S.moved[-1] == (5, 15, 6)
S.refuse.add(5); b.command = {"id": "w5", "dx": 1, "dy": 0}; pet.bridge.poll(); pet.bridge.poll()
assert not pet.world.window("w5")["movable"] and pet.bridge.fixed == {5}
b.command = {"id": "w6", "dx": 0, "dy": 0, "restore": True}; pet.bridge.poll(); assert S.restored == [6]
S.wins = S.wins[1:]; pet.bridge.poll(); assert not pet.bridge.fixed
# clicks: the picture, and a little beside it that nobody sees; in mid-air none at all
b.x, b.y = screen[2] / 2, 400; b.enter("sit", 9); pet.key = None; pet.present(); spin(.1)
grip, me = W._grips[pet], int(pet.winId())
img = pet.grab().toImage(); assert img.width() == pet.width() and grip.rects and S.dressed[me] is False
spots = [(r.x(), r.y()) for r in grip.rects]
faint = [s for s in spots if pet.frame.pixelColor(*s).alpha() == 0]; assert faint
out = P.QImage(pet.size(), P.QImage.Format.Format_ARGB32_Premultiplied); out.fill(0)
pet.render(out, flags=P.QWidget.RenderFlag.DrawChildren)
assert all(out.pixelColor(*s).alpha() == 1 for s in faint) and out.pixelColor(0, 0).alpha() == 0
solid = next((x, y) for y in range(pet.height()) for x in range(pet.width()) if pet.frame.pixelColor(x, y).alpha() == 255)
assert out.pixelColor(*solid) == pet.frame.pixelColor(*solid)                  # the picture itself stays as it was
W.set_clickable(pet, []); assert S.dressed[me] is True and not grip.rects
W.set_clickable(pet, [(0, 0, 9, 9)]); assert S.dressed[me] is False
assert all(S.dressed[int(g.winId())] for g in pet.portals) and S.dressed[int(pet.twin.winId())]
# away and back, the lock
gone = []; idle = system.Idle(gone.append); idle.start(); idle.check(); S.rest = 500; idle.check(); idle.check(); S.rest = 0; idle.check()
assert gone == [False, True, False]; idle.stop()
S.locked = True; assert b.locked(); S.locked = False
# after login: only this copy
assert not system.autostart_on(); system.set_autostart(True); assert system.autostart_on() and S.reg["PixelPet"].endswith('pet.py"')
S.reg["PixelPet"] = "another"; assert not system.autostart_on(); system.set_autostart(False); system.set_autostart(False); assert not S.reg
# asked from outside, and started a second time
import subprocess  # noqa: E402
from PyQt6.QtNetwork import QLocalSocket  # noqa: E402


def ask(line):
    k = QLocalSocket(); k.connectToServer(W.DOOR); assert k.waitForConnected(1000)
    k.write(line + b"\n"); assert spin(3, k.canReadLine)
    return json.loads(bytes(k.readLine()))


assert json.loads(ask(b'["status"]'))["state"] == b.state
assert ask(b'["explode"]').startswith("error") and ask(b'nonsense').startswith("error")
opened = []; pet.bridge.panel = lambda: opened.append(1)
other = subprocess.Popen([sys.executable, "-B", "-c", """
import json, sys
from PyQt6.QtNetwork import QLocalSocket
k = QLocalSocket(); k.connectToServer(sys.argv[1]); assert k.waitForConnected(3000)
k.write(b'["settings"]\\n'); k.flush(); k.waitForReadyRead(3000); print(bytes(k.readLine()))""", W.DOOR], stdout=subprocess.PIPE)
assert spin(6, lambda: other.poll() is not None) and spin(1, lambda: opened == [1]) and other.returncode == 0
pet.end()
assert W.tell(["status"]) == 1                                              # nobody there any more

# --- sound -------------------------------------------------------------------------------
import ctypes  # noqa: E402
form = lambda channels, bits: sound.Format(1, channels, 48000, 0, channels * bits // 8, bits, 0)
assert ctypes.sizeof(sound.Format) == 18
assert np.allclose(sound.samples(np.array([.5, -.1, .2, .2], "<f4").tobytes(), form(2, 32), 3), [.2, .2])
assert np.allclose(sound.samples(np.array([16384, -16384], "<i2").tobytes(), form(1, 16), 1), [.5, -.5])
try: sound.samples(b"", form(2, 24), 1); assert False
except OSError: pass
assert bytes(sound.ENUMERATOR.raw).hex() == "9503debc2fe57c468e3dc4579291692e"


from beat import RATE  # noqa: E402
import threading  # noqa: E402
listener = sound.Listener()
mine = {n for c in (sound.Listener, sound.beat.Listener) for n in vars(c) if not n.startswith("__")} - {"run"}
assert not mine & set(dir(threading.Thread())), mine & set(dir(threading.Thread()))        # "_name" once broke it
fed = []
listener._hear = lambda data, now: fed.append((len(data), float(np.abs(data).max()) if len(data) else 0))
listener._sink = lambda: "box"
rate, state = 48000, dict(at=0, start=time.monotonic())
block = np.full((480, 2), .25, "<f4").tobytes()


def capture(place, *args):
    if place == 3:
        args[0][1]._obj.value = ctypes.cast(ctypes.c_char_p(block), ctypes.c_void_p).value
        args[1][1]._obj.value = 480
        state["at"] += 480



class Capture:
    def __call__(self, place, *args): capture(place, *args)
    def give(self, place, kind):
        now = time.monotonic() - state["start"]
        return kind(480 if now < 1 and state["at"] < now * rate else 0)


threading.Timer(2.0, lambda: setattr(listener, "stopping", True)).start()
listener._listen(Capture(), form(2, 32), 3, "box")
total = sum(n for n, _ in fed); assert 1.7 * RATE < total < 2.1 * RATE, total / RATE       # silence counts as well
assert max(a for _, a in fed) > .24 and fed[-1][1] == 0
print("ok", flush=True)
os._exit(0)        # windows that are still there when Python takes itself apart may crash Qt; the pet closes its own first
