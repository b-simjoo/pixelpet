"""The macOS layer against stand-ins for Apple's frameworks; runs anywhere. python3 test_mac.py

Says nothing about how the real macOS behaves: that is the checklist in CLAUDE.md.
"""
import json
import os
import sys
import tempfile
import time
import types
from pathlib import Path

home = tempfile.mkdtemp()
os.environ.update(PIXELPET_SYSTEM="mac", PIXELPET_PLATFORM="offscreen", HOME=home, XDG_CONFIG_HOME=home,
                  XDG_RUNTIME_DIR=home, TMPDIR=home)


class Block:                       # nothing from Linux may be needed
    def find_spec(self, name, path=None, target=None):
        if name in ("PyQt6.QtDBus", "gi", "system.linux", "idle"):
            raise ImportError("not on a Mac: " + name)


sys.meta_path.insert(0, Block())
state = dict(asked=0, windows=[], button=False, idle=0.0, locked=False)


class Window:
    def __init__(self):
        self.now = dict(level=3, collectionBehavior=0, styleMask=0, ignores=None)

    def __getattr__(self, name):
        if name.startswith("set"):
            key = name[3].lower() + name[4:-1]
            return lambda v: self.now.__setitem__("ignores" if key == "ignoresMouseEvents" else key, v)
        return lambda: self.now[name]


class Sound:
    last = None
    made = []

    def __init__(self, data):
        self.data, self.playing, self.volume = data, False, 0
        Sound.last = self

    def __getattr__(self, name):
        return {"isPlaying": lambda: self.playing, "play": lambda: (setattr(self, "playing", True), Sound.made.append(self)), "stop": lambda: setattr(self, "playing", False),
                "setVolume_": lambda v: setattr(self, "volume", v), "setLoops_": lambda y: None}[name]


natives = {}
view = lambda c_void_p: types.SimpleNamespace(window=lambda: natives.setdefault(c_void_p.value, Window()))
given = []
front = types.SimpleNamespace(processIdentifier=lambda: 20, isTerminated=lambda: False, activateWithOptions_=given.append)
policy = []
finder = []
app = types.SimpleNamespace(setActivationPolicy_=policy.append, activateIgnoringOtherApps_=lambda y: None,
                            isActive=lambda: True, yieldActivationToApplication_=lambda a: None)
for name, content in {
    "objc": dict(objc_object=view, lookUpClass=None, pyobjc_id=None, super=super, typedSelector=lambda kind: lambda f: f),
    "AppKit": dict(NSSound=types.SimpleNamespace(alloc=lambda: types.SimpleNamespace(initWithData_=Sound)),
                   NSApplication=types.SimpleNamespace(sharedApplication=lambda: app),
                   NSWorkspace=types.SimpleNamespace(sharedWorkspace=lambda: types.SimpleNamespace(frontmostApplication=lambda: front))),
    "Foundation": dict(NSObject=type("NSObject", (), {"alloc": classmethod(lambda c: c()), "init": lambda self: self}),
                       NSAppleEventManager=types.SimpleNamespace(sharedAppleEventManager=lambda: types.SimpleNamespace(
                           setEventHandler_andSelector_forEventClass_andEventID_=lambda *a: finder.append(a))), NSActivityUserInitiatedAllowingIdleSystemSleep=1, NSProcessInfo=types.SimpleNamespace(
        processInfo=lambda: types.SimpleNamespace(beginActivityWithOptions_reason_=lambda o, r: "token"))),
    "Quartz": dict(kCGWindowListOptionOnScreenOnly=1, kCGWindowListExcludeDesktopElements=16, kCGNullWindowID=0,
                   CGWindowListCopyWindowInfo=lambda o, w: state.update(asked=state["asked"] + 1) or state["windows"],
                   CGRectMakeWithDictionaryRepresentation=lambda b, _: (True, ((b["X"], b["Y"]), (b["Width"], b["Height"]))),
                   CGEventSourceButtonState=lambda s, b: state["button"] and b == 0,
                   CGEventSourceSecondsSinceLastEventType=lambda s, e: state["idle"],
                   CGSessionCopyCurrentDictionary=lambda: {"CGSSessionScreenIsLocked": 1} if state["locked"] else {}),
}.items():
    sys.modules[name] = types.ModuleType(name)
    sys.modules[name].__dict__.update(content)

import pet  # noqa: E402
import system  # noqa: E402
from PyQt6.QtGui import QCursor  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402
from system import mac  # noqa: E402
from world import World  # noqa: E402


class Library:                     # plays MultitouchSupport: the real one would hear the user's own fingers
    def __getattr__(self, name):
        return lambda *a: 1


mac.Fingers.open = lambda self: vars(self).update(lib=Library(), device=1) or True

FAKE = Path(home, "hands.py")      # plays mac_hands.py: writes down what it is told, and answers
FAKE.write_text("""import json, sys, os
log = open(sys.argv[0] + ".log", "a", buffering=1)
def say(**m): print(json.dumps(m), flush=True)
say(trusted=False)
for line in sys.stdin:
    log.write(line); m = json.loads(line)
    if "ask" in m: say(trusted=True)
    if "can" in m: say(can=[m["can"][0], m["can"][1] != 21])
    if "boxes" in m: say(boxes=[[10, 50, 80, 30]], id=m["boxes"][0])
    if "watch" in m and m["watch"]: say(caret=[300, 400, 16], pid=20)
    if "bite" in m: say(ate="word")
""")
mac.HELPER = FAKE
def told(key): return [json.loads(x)[key] for x in Path(f"{FAKE}.log").read_text().splitlines() if key in json.loads(x)]
mac.control_path = lambda: os.path.join(home, "control.sock")     # a real pet may be running


def window(n, pid, x, y, w, h, layer=0, **more):
    return {"kCGWindowNumber": n, "kCGWindowOwnerPID": pid, "kCGWindowLayer": layer,
            "kCGWindowBounds": {"X": float(x), "Y": float(y), "Width": float(w), "Height": float(h)}, **more}


SCREEN = ((0, 0, 1512, 982), (0, 38, 1512, 874))        # menu bar 38, Dock 70
BAR = window(1, 1, 0, 0, 1512, 38, 24)
data = mac.convert([BAR, window(9, 7, 0, 0, 500, 500), window(2, 20, 100, 200, 600, 400), window(3, 30, 400, 100, 700, 600),
                    window(4, 20, 50, 50, 300, 300), window(5, 40, 0, 0, 600, 600, kCGWindowAlpha=0.0),
                    window(6, 41, 5, 5, 20, 20), window(8, 42, 0, 0, 1512, 982, 20)], [SCREEN], (5, 6), 20, own=7)
assert [w["id"] for w in data["w"]] == ["m4", "m3", "m2", "dock0"], data          # back to front
assert [w["id"] for w in data["w"] if w["active"]] == ["m2"] and not any(w["full"] for w in data["w"])
w = World(); w.update(data)
assert w.top_at(450, 300) == "m2" and w.top_at(1000, 300) == "m3"
dock = [p for p in w.ledges if p.kind == "dock"]
assert [(p.y, p.x0, p.x1) for p in dock] == [(912, 0, 1512)] and not any(p.kind == "floor" for p in w.ledges), w.ledges
strip = mac.convert([window(2, 20, 5, 200, 150, 100), window(3, 50, 5, 200, 150, 100, kCGWindowOwnerName="WindowManager"),
                     window(4, 20, 300, 200, 600, 400)], [SCREEN], (0, 0), 20, 7)
assert [q["id"] for q in strip["w"]] == ["m4", "m3", "dock0"] and [q["active"] for q in strip["w"]] == [True, False, False]
w.update(strip); assert [(p.id, p.y) for p in w.ledges if p.kind == "win"] == [("m4", 200), ("m3", 200)]     # once each
# its pictures are replaced by the apps' own windows for a moment (numbers from a real Mac): nothing changes for the cat
usual = [(120, 16, 651, 118, 127), (3962, 16, 537, 81, 99), (263, 15, 413, 112, 97), (4074, 15, 246, 135, 152)]
swapped = [(6880, 16, 665, 176, 113), (17849, 16, 539, 117, 97), (18479, 16, 413, 164, 97), (18574, 16, 246, 203, 138)]
MAIN = window(9, 20, 300, 100, 900, 700)
def seen(rows, main=MAIN, **more):
    listed = [main] + [window(n, 50 if more else 60 + i, *g, **more) for i, (n, *g) in enumerate(rows)]
    return mac.convert(listed, [((0, 0, 1637, 1024), (0, 30, 1637, 994))], (0, 0), 20, 1)["w"]
pics = lambda wins: sorted((q["id"], *q["g"]) for q in wins if q["id"] not in ("m9", "dock0"))
OWN = dict(kCGWindowOwnerName="WindowManager")
keep = sorted((f"m{n}", *g) for n, *g in usual)
s = mac.Strip()
assert pics(s.steady(seen(usual, **OWN), 0)) == keep
for t in (.1, 1, 2, 4.9): assert pics(s.steady(seen(swapped), t)) == keep, t
assert [q["id"] for q in s.steady(seen(swapped), 5) if q["active"]] == ["m9"]
assert pics(s.steady(seen(usual, **OWN), 5.1)) == keep and pics(s.steady(seen(swapped), 7)) == keep       # and again later
assert pics(s.steady(seen(swapped), 10.2))[0][0] == "m17849" and not s.seen       # not for ever
# a real change of stage is not held up: other pictures, a picture that opens, an empty strip
s.steady(seen(usual, **OWN), 20); other = [(700 + n, *g) for n, *g in usual]
assert pics(s.steady(seen(other, **OWN), 20.1)) == sorted((f"m{n}", *g) for n, *g in other)
assert pics(s.steady(seen([(6880, 60, 500, 400, 300)]), 20.2)) == [("m6880", 60, 500, 400, 300)] and not s.seen
s.steady(seen(usual, **OWN), 30); assert pics(s.steady(seen([]), 30.1)) == [] and not s.seen
# a click on a picture (numbers from a real Mac): the cat on it rides the growing window
from brain import Brain  # noqa: E402
A, B, C = (120, 16, 651, 118, 127), (3962, 15, 537, 82, 99), (263, 16, 413, 110, 97)
def flight(*rows):
    out = []
    for n, app, *g in rows:
        out.append(dict(id=f"m{n}", pid=n, g=g, cg=g, kind="win", full=False, active=app == "Firefox", app=app, max=False, movable=False))
    return out
P = [(n, "WindowManager", *g) for n, *g in (A, B, C)]
FILM = [(0.0, [*P, (4074, "WindowManager", 16, 246, 134, 152), (17293, "Claude", 214, 0, 1423, 881)]),
        (.14, [*P, (17293, "Claude", 216, -1, 1380, 873), (3415, "WindowManager", 41, 237, 162, 179)]),
        (.22, [*P, (17293, "Claude", 268, 91, 673, 553), (3415, "WindowManager", 262, 93, 656, 594)]),
        (.28, [*P, (4074, "WindowManager", 207, 165, 408, 360), (3415, "WindowManager", 254, 29, 981, 800)]),
        (.60, [*P, (4074, "WindowManager", 18, 251, 136, 143), (18574, "Firefox", 205, -1, 1429, 973)])]
def watch(film, seat, roam=True, secs=2.0):
    """Where the cat was, 30 times a second."""
    w, stage = World(), mac.Stage()
    b = Brain(w, 80.0, 200.0); b.magic = b.hunt = False; b.may["roam"] = roam
    left, path, t = list(film), [], 0.0
    while t < secs:
        while left and left[0][0] <= t:
            wins = flight(*left.pop(0)[1])
            heirs = stage.heirs(wins, t)
            w.update({"w": wins, "s": [[0, 0, 1637, 1024]], "c": [5, 1000]})
            for heir in heirs: b.inherit(*heir)
            if not path:
                b.x = 80.0; b.land(w.ledge(seat, 80)); b.enter("sit", 99); b.known = {q["id"] for q in wins}
        b.step(1 / 30); b.look(); t += 1 / 30
        path.append((b.state, round(b.x), round(b.y), b.free))
    return b, path
b, path = watch(FILM, "m4074")
assert {s for s, *_ in path} == {"sit"} and path[-1][3], path               # never fell, now sits at the top of the window
assert 205 < b.x < 1634 and 60 < b.y < 72, (b.x, b.y)
assert max(abs(q[1] - o[1]) + abs(q[2] - o[2]) for o, q in zip(path, path[1:])) < 330, path      # no teleporting
b, path = watch(FILM, "m4074", roam=False); assert path[25][0] == "sit" and any(s == "fall" for s, *_ in path)
low = FILM[:-1] + [(.60, [*P, (18574, "Firefox", 300, 200, 900, 600)])]
b, path = watch(low, "m4074"); assert b.ledge == "m18574" and b.y == 200 and not b.free, (b.ledge, b.y)
b, path = watch(FILM, "m120"); assert (b.ledge, b.y) == ("m120", 651)       # another picture: nothing to do with us
for late in ([FILM[0], *FILM[3:]], [FILM[0], (.14, [*P, (18574, "Firefox", 205, -1, 1429, 973)])]):        # looked too late
    b, path = watch(late, "m4074"); assert {s for s, *_ in path} == {"sit"} and path[-1][3] and b.x > 205, path
b, path = watch([FILM[0], (.1, [*P, (17293, "Claude", 214, 0, 1423, 881)])], "m4074", roam=False); assert any(s == "fall" for s, *_ in path)  # closed
b, path = watch([FILM[0], (.1, [*P, (17293, "Claude", 214, 0, 1423, 881)])], "m4074"); assert {s for s, *_ in path} == {"sit"} and b.free   # stays, if it may walk anywhere
slid = [(n, a, x - 116, *g) for n, a, x, *g in FILM[0][1][:4]]
s = mac.Stage(); s.heirs(flight(*FILM[0][1]), 0); assert s.heirs(flight(*slid), .1) == [] == s.heirs(flight(*FILM[0][1]), 5)
hidden = mac.convert([BAR], [((0, 0, 1512, 982), (0, 38, 1512, 944))], (0, 0), 1, 7)   # Dock hides itself
w.update(hidden); assert [p.kind for p in w.ledges] == ["floor"]
for g, bars, want in (((0, 0, 1512, 982), [], True), ((0, 38, 1512, 944), [], True), ((0, 38, 1512, 944), [BAR], False),
                      ((0, 38, 1512, 874), [BAR], False)):
    got = mac.convert([*bars, window(2, 20, *g)], [SCREEN], (0, 0), 20, 7)
    assert got["w"][0]["full"] is want, (g, want)

# the whole pet on top of it
qt = QApplication([])
system.ready()
state["windows"] = [BAR, window(2, 20, 100, 300, 500, 300)]
p = pet.Pet()
assert p.begin()


def run(secs, until=None):
    end = time.monotonic() + secs
    while time.monotonic() < end and not (until and until()):
        qt.processEvents()
        time.sleep(0.003)


run(1.5)
assert p.world.ready and p.world.window("m2")["active"] and p.isVisible()
assert not p.brain.push and not p.brain.may["tug"] and p.listener.allowed is False and p.listener.state() is None
assert natives[int(p.winId())].now["level"] == mac.LEVEL and natives[int(p.winId())].now["hidesOnDeactivate"] is False
# the list is asked for rarely while nothing changes, often once a window moves; the pointer is always fresh
p.timer.stop()
state["asked"] = 0; run(1.4); calm = state["asked"]
state["windows"] = [BAR, window(2, 20, 140, 330, 500, 300)]; run(.25); assert p.world.window("m2")["g"][:2] == [140, 330]
state["asked"] = 0; run(.7); assert calm <= 11 and state["asked"] >= 9, (calm, state["asked"])
QCursor.setPos(700, 20); run(.08); assert p.world.cursor == (700, 20)
p.timer.start()
# the Accessibility helper: only when a setting needs it, and no question before the user presses the button
b, hands = p.brain, mac.hands()
for key in ("push", "tug", "shrink", "elements", "typing", "eat", "typist"): p.change(key, False)
run(.3); assert hands.proc is None and system.permission() is None
state["windows"] = [BAR, window(2, 20, 140, 330, 500, 300), window(5, 21, 900, 330, 300, 300)]
p.change("tug", True); run(2, until=system.permission); assert system.permission() and not told("ask") and not told("can")
assert not p.world.window("m2")["movable"]
system.ask_permission(); run(.3); assert not told("ask") and "PixelPet.app" in system.permission()      # it would go to the terminal
mac.CAN_ASK = True; system.ask_permission(); run(3, until=lambda: p.world.window("m2")["movable"]); assert told("ask") == [True] and not system.permission()
assert p.world.window("m2")["movable"] and not p.world.window("m5")["movable"]
b.nudge("m2", 7.0); run(.3); assert ["m2", 20, [140, 330, 500, 300], 7, 0] in told("move")
b.nudge("m5", 7.0); run(.3); assert not [m for m in told("move") if m[0] == "m5"]
free = list(QApplication.primaryScreen().availableGeometry().getRect())
state["windows"] = [BAR, window(8, 20, *free)]; run(1.5, until=lambda: (p.world.window("m8") or {}).get("max"))
big = p.world.window("m8")
assert big["full"] or big["max"] and not big["movable"], big
if big["max"]:
    b.nudge("m8", restore=True); run(.3); assert told("restore")[-1] == ["m8", 20, free, free]
state["windows"] = [BAR, window(2, 20, 140, 330, 500, 300)]; run(.4)
scr = [((0, 0, 1637, 1024), (0, 30, 1637, 994))]; hands.able["m8"] = True, 0     # fills the screen below the menu bar
wins = mac.convert([BAR, window(8, 20, 0, 30, 1637, 994)], scr, (0, 0), 20, 1)["w"]; hands.mark(wins, scr, 0)
assert wins[0]["max"] and not wins[0]["movable"] and not wins[0]["full"]
p.world.windows.append(wins[0]); p.bridge.screens = scr; p.bridge.carry({"id": "m8", "restore": True, "dx": 0, "dy": 0}); run(.2)
assert told("restore")[-1] == ["m8", 20, [0, 30, 1637, 994], [0, 30, 1637, 994]]
p.change("elements", True); run(3, until=lambda: p.world.elements); assert p.world.elements == [[10, 50, 80, 30]] and p.world.elem_owner == "m2"
p.change("elements", False); assert not p.world.elements
b.caret = None; p.change("typing", True); run(5, until=lambda: b.caret); assert b.caret == (300, 400, 16) and told("watch")[-1] is True
# scrolling: only while the cat may get under the wheel, and without the helper
old, state["idle"] = state["idle"], 0.0
QCursor.setPos(200, 400); run(.3); b.scrolls = []; run(.3); assert not b.scrolls and not p.access.wheel.isActive()
p.change("beg", True); b.pause["beg"] = 99; run(3, until=lambda: b.scrolls); assert b.scrolls
state["idle"] = 5.0; run(.2); b.scrolls = []; run(.3); assert not b.scrolls
p.change("beg", False); assert not p.access.wheel.isActive(); state["idle"] = old
b.want_bite = True; run(5, until=lambda: p.access.eaten); assert p.access.eaten == "word"
assert json.loads(p.bridge.do_status())["hands"]["trusted"] is True
p.change("typing", False); p.change("tug", False); run(.3); assert hands.proc is None and not p.world.window("m2")["movable"]
# as an app it is its own helper; an autostart entry of another copy does not count
APP = Path(home, "app"); APP.write_text(f"#!/bin/sh\nexec '{sys.executable}' '{FAKE}'\n"); APP.chmod(0o755)
python, sys.executable = sys.executable, str(APP)
p.change("push", True); run(15, until=system.permission); assert hands.proc.arguments() == ["--hands"] and hands.proc.program() == str(APP)
assert "PixelPet.app" not in system.permission()
p.change("push", False); run(.3); system.set_autostart(True); assert system.autostart_on() and mac._command() == [str(APP)]
mac.CAN_ASK = False; sys.executable = python; assert not system.autostart_on(); system.set_autostart(False)
# clicks: only over the cat, and never switched while a button is down
p.timer.stop(); run(.1)
rects = mac._windows[p][0]; x, y, rw, rh = rects[len(rects) // 2]
ignores = lambda: natives[int(p.winId())].now["ignores"]
QCursor.setPos(p.x() + 300, p.y() + 300); run(.1); assert ignores() is True
assert p.bridge.pointer.interval() == 16
told = []; p.brain.inherit = lambda *heir: told.append(heir)                  # a Stage Manager picture becomes a window: the real cat hears of it
p.bridge.listed = time.monotonic() + 9; p.bridge.heirs = [("a", (1, 2, 3, 4), "b")]; p.bridge.poll(); p.bridge.listed = 0.0
del p.brain.inherit; assert told == [("a", (1, 2, 3, 4), "b")] and p.bridge.heirs == [], told
QCursor.setPos(p.x() + 600 if p.x() < 400 else 0, 0); run(.1); assert p.bridge.pointer.interval() == (16 if p.geometry().adjusted(-200, -200, 200, 200).contains(QCursor.pos()) else 50)
QCursor.setPos(p.x() + x + 1, p.y() + y + 1); run(.1); assert ignores() is False, (rects, QCursor.pos())
state["button"] = True; QCursor.setPos(p.x() + 300, p.y() + 300); run(.1); assert ignores() is False
state["button"] = False; run(.1); assert ignores() is True
# fingers on the trackpad are read over the cat only, and not for long after
b = p.brain; b.likes["tricks"] = True; b.portals = []; b.ball = None
Finger, F = mac._Finger, mac._fingers
import ctypes, itertools  # noqa: E401,E402
import math  # noqa: E402
assert ctypes.sizeof(Finger) == 96 and p.raw
clock = itertools.count(100, .01)


def touch(*xy, state=4):
    row = (Finger * 5)()
    for i, (x, y) in enumerate(xy):
        row[i].id, row[i].state, row[i].at.x, row[i].at.y = i + 7, state, x / F.WIDE, y
    F.told(None, row, len(xy), next(clock), 0)


run(1.3); assert not F.running
QCursor.setPos(p.x() + x + 1, p.y() + y + 1); run(.1); assert F.running
touch(); b.enter("sit", 9); [touch((.8 - .3 + i / 100, .5), (.8 + .3 - i / 100, .5)) for i in range(20)]; run(.1); assert b.state == "curled", b.state
touch(); b.enter("sit", 9); b.touched_at = -9
for i in range(20):
    a = -math.radians(3 * i); touch((.8 - .2 * math.cos(a), .5 - .2 * math.sin(a)), (.8 + .2 * math.cos(a), .5 + .2 * math.sin(a)))
run(.1); assert b.state == "rolled" and b.whirl > 40, (b.state, b.whirl)       # clockwise
run(.6); assert b.loose                                                       # no word that they went
b.enter("sit", 9)
for _ in range(2):
    [touch((.7, .5), (.9, .5)) for _ in range(8)]; touch((.7, .5), (.9, .5), state=5); touch()
run(.1); assert b.state == "perch" and b.heard["fingers taps"] == 1
b.enter("sit", 9); [touch((.7, .2 + i / 50), (.9, .2 + i / 50)) for i in range(20)]; touch(); run(.1); assert b.state == "sit"      # a scroll
QCursor.setPos(p.x() + 300, p.y() + 300); run(.3); assert F.running; run(1.2); assert not F.running
# one tap with two fingers is the menu, two are not
from PyQt6.QtCore import QPointF, Qt  # noqa: E402
from PyQt6.QtTest import QTest  # noqa: E402
opened = []; menu, p.menu = p.menu, types.SimpleNamespace(popup=opened.append)
tap = lambda: QTest.mouseClick(p, Qt.MouseButton.RightButton)
b.enter("sit", 9); tap(); run(.1); assert not opened; run(.5); assert len(opened) == 1 and b.state == "sit"
tap(); run(.1); tap(); run(.5); assert len(opened) == 1 and b.state == "perch"
b.enter("sit", 9); run(.1); b.likes["tricks"] = False; tap(); assert len(opened) == 2; b.likes["tricks"] = True; p.menu = menu
# purring swells, fades, and can be switched off
b.free = True; b.enter("sit", 9); p.change("purr", True); p.timer.start(); t = time.monotonic()
while time.monotonic() - t < 1.5:
    b.stroke(); run(.05)
hum = mac._sound[1]; assert hum.playing and .05 < hum.volume <= .181 and hum.data[:4] == b"RIFF", hum.volume
p.settings["volume"] = 0; b.stroke(); run(3, until=lambda: not hum.playing); assert not hum.playing; p.settings["volume"] = 30
b.enter("sit", 9); b.stroke(); run(.5); assert hum.playing; run(4, until=lambda: not hum.playing); assert not hum.playing
p.change("purr", False); b.enter("sit", 9); b.stroke(); run(.3); assert not hum.playing
# it answers a click, not too often, and not at all when told so
b.cry = None; b.clicks = []; b.said_at = -9; n = len(Sound.made); b.enter("sit", 9); b.poke(); run(.2); assert len(Sound.made) == n + 1 and abs(Sound.made[-1].volume - .09) < .001
b.poke(); assert b.cry is None
b.said_at = -9; p.change("meow", False); b.enter("sit", 9); b.say("yawn"); run(.2); assert len(Sound.made) == n + 1 and b.cry is None
p.change("meow", True); p.open_panel(); p.panel.volume.setValue(50); run(.6); assert p.settings["volume"] == 50 and json.loads(pet.CONFIG.read_text())["volume"] == 50
assert abs(max(s.volume for s in Sound.made) - .25) < .001 and p.panel.percent.text() == "50%"; p.panel.close(); policy.clear(); policy.append(1); given.clear()
# talking to it, and only one at a time
import subprocess  # noqa: E402
CLIENT = ("import json,socket,sys; s=socket.socket(socket.AF_UNIX); s.connect(sys.argv[1]); "
          "s.sendall((sys.argv[2]+'\\n').encode()); print(s.makefile().readline())")


def ask(*words):
    c = subprocess.Popen([sys.executable, "-c", CLIENT, mac.control_path(), json.dumps(words)], stdout=subprocess.PIPE, text=True)
    run(5, until=lambda: c.poll() is not None)
    return json.loads(c.stdout.read())


assert json.loads(ask("status"))["state"] == p.brain.state
assert json.loads(ask("look"))["windows"][0]["id"] == "m2"
assert ask("toss", "ball", 300, -200) is None and p.brain.ball
assert ask("set_up").startswith("error") and ask("mess").startswith("error")
shown = []; p.bridge.panel = lambda: shown.append(1)
assert mac.Bridge(p.world, p.brain).start() is False; run(2, until=lambda: shown); assert shown == [1]      # started again: the settings
(again, _, *event), = finder; assert event == [0x61657674, 0x72617070]; again.again_reply_(None, None); assert shown == [1, 1]
p.bridge.panel = p.open_panel
# away and back, lock screen, autostart
state["idle"] = 500; run(1.3); assert p.brain.idle
state["idle"] = 0; run(1.3); assert not p.brain.idle
state["locked"] = True; assert system.screen_locked(); state["locked"] = False; assert not system.screen_locked()
system.set_autostart(True); assert system.autostart_on() and str(mac.AGENT).startswith(home)
system.set_autostart(False); assert not system.autostart_on()
p.open_panel(); run(.1)
for key, box in p.panel.boxes.items():
    assert box.isEnabled() == (key not in mac.MISSING), key
p.panel.open_page("pranks"); p.change("tug", True); run(2.2); assert p.panel.wish_row.isVisible() and p.panel.wish.text(); p.panel.grab().save(os.path.join(home, "panel.png"))
if len(sys.argv) > 1:
    Path(sys.argv[1]).write_bytes(Path(home, "panel.png").read_bytes())
assert policy == [1, 0]                           # in the Dock while the panel is open
p.panel.close(); run(.1); assert policy == [1, 0, 1] and given == [0]      # the keyboard goes back to where it was
assert os.environ["QT_MAC_SET_RAISE_PROCESS"] == "0"
p.end()
stub = Path(home, "stub"); stub.mkdir()        # mac_app/main.py: which half runs, and what it does not pass on
Path(stub, "pet.py").write_text("import os\ndef main(): print('pet', os.environ.get('QT_PLUGIN_PATH'))\n")
Path(stub, "mac_hands.py").write_text("class Hands:\n    def run(self): print('hands')\n")
import shutil  # noqa: E402
Path(stub, "firefox").mkdir(); Path(stub, "firefox/host.py").write_text("def main(): print('host')\n"); shutil.copy(mac.PET.parent / "browsers.py", stub)
def entry(*args):
    return subprocess.run([sys.executable, str(mac.PET.parent / "mac_app/main.py"), *args], capture_output=True, text=True,
                          env={**os.environ, "PYTHONPATH": str(stub), "QT_PLUGIN_PATH": "/evil"}).stdout.strip()
assert (entry(), entry("--hands")) == ("pet None", "hands")
assert entry("chrome-extension://abc/") == entry("x.json", "pixelpet@b-simjoo.github.io") == "host"        # a browser starts it
shutil.rmtree(home)
print("ok")
