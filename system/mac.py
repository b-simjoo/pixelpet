"""macOS, through PyObjC. What needs the Accessibility permission is in mac_hands.py, a process of its own.
Still missing: see CLAUDE.md.

Written on Linux and tested there only against stand-ins (test_mac.py).
"""
import ctypes
import json
import math
import os
import plistlib
import platform
import socket
import subprocess
import sys
import tempfile
import time
import weakref
from collections import deque
from contextlib import suppress
from ctypes import c_void_p
from pathlib import Path

import AppKit
import Foundation
import objc
import Quartz
from PyQt6.QtCore import QEvent, QObject, QProcess, Qt, QTimer
from PyQt6.QtGui import QCursor, QGuiApplication
from PyQt6.QtNetwork import QLocalServer

from system.controls import Controls, source
from system.mac_sound import Listener
from trackpad import Trackpad
from world import DOCK_GAP

__all__ = ["prepare", "ready", "Bridge", "adopt", "set_clickable", "bring_up", "Access", "Listener", "Idle",
           "screen_locked", "load_ripple", "unload_ripple", "autostart_on", "set_autostart", "tell",
           "permission", "ask_permission", "CAN_ASK", "MISSING", "NOTES", "TRAY_OPENS_PANEL",
           "overhear", "hum", "cry", "TAPS_CLICK", "package", "launch", "reveal"]

LABEL = "io.github.pixelpet"
AGENT = Path.home() / "Library" / "LaunchAgents" / f"{LABEL}.plist"
HELPER = Path(__file__).resolve().parent / "mac_hands.py"
PET = Path(__file__).resolve().parent.parent / "pet.py"
CAN_ASK = bool(getattr(sys, "frozen", False))    # we are PixelPet.app, see mac_app/
AWAY = 120                # seconds, as in idle.py
ANY_INPUT = 0xFFFFFFFF    # kCGAnyInputEventType
WHEEL = 22                # kCGEventScrollWheel
LEVEL = 25                # NSStatusWindowLevel: above ordinary windows and the Dock
STRIP = "WindowManager"   # Stage Manager
MENU_BAR = 24             # its layer in the window list
# on every Space, unmoved by Mission Control, not in the window cycle, also beside fullscreen apps
BEHAVIOUR = 1 << 0 | 1 << 4 | 1 << 6 | 1 << 8
NONACTIVATING = 1 << 7    # NSWindowStyleMaskNonactivatingPanel

MISSING = frozenset()
NOTES = {"music": "macOS asks once whether PixelPet may hear what the Mac plays" if CAN_ASK else "Works only in PixelPet.app"}
TRAY_OPENS_PANEL = False  # a click there opens the menu
TAPS_CLICK = True
_awake = None


def prepare():
    # else every raise_() of ours makes the pet the active app, and the user's typing goes nowhere
    os.environ["QT_MAC_SET_RAISE_PROCESS"] = "0"
    # else Qt starts us as an ordinary app: a Dock icon for a moment, and the focus is ours until a click elsewhere
    os.environ["QT_MAC_DISABLE_FOREGROUND_APPLICATION_TRANSFORM"] = "1"
    if os.environ.get("PIXELPET_PLATFORM"):
        os.environ["QT_QPA_PLATFORM"] = os.environ["PIXELPET_PLATFORM"]


def ready():
    """No Dock icon, and no App Nap: it would slow the timers of an app that is never in front."""
    global _awake
    AppKit.NSApplication.sharedApplication().setActivationPolicy_(1)     # accessory
    info = Foundation.NSProcessInfo.processInfo()
    _awake = info.beginActivityWithOptions_reason_(Foundation.NSActivityUserInitiatedAllowingIdleSystemSleep, "animation")


# --- our own windows -------------------------------------------------------------------
_windows = weakref.WeakKeyDictionary()     # widget -> [clickable rects, does it take clicks now]


def adopt(widget):
    widget.setAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow)
    _windows.setdefault(widget, [[], None])


def set_clickable(widget, rects):
    """macOS has no input shapes: watch_pointer() switches the whole window as the pointer comes and goes."""
    _windows.setdefault(widget, [[], None])[0] = list(rects)


def _native(widget):
    return objc.objc_object(c_void_p=c_void_p(int(widget.winId()))).window()


def _dress(win):
    if win.level() != LEVEL:
        win.setLevel_(LEVEL)
    if win.collectionBehavior() != BEHAVIOUR:
        win.setCollectionBehavior_(BEHAVIOUR)
        win.setHasShadow_(False)
        win.setHidesOnDeactivate_(False)
        win.setAnimationBehavior_(2)      # none: a window that goes would fade, and show the cat twice
        win.setStyleMask_(win.styleMask() | NONACTIVATING)


def takes(rects, x, y):
    return any(rx <= x < rx + rw and ry <= y < ry + rh for rx, ry, rw, rh in rects)


_ears = weakref.WeakKeyDictionary()        # widget -> the Trackpad that listens for it


class _Vector(ctypes.Structure):
    _fields_ = [(k, ctypes.c_float) for k in ("x", "y", "vx", "vy")]


class _Finger(ctypes.Structure):
    _fields_ = [("frame", ctypes.c_int32), ("time", ctypes.c_double), ("id", ctypes.c_int32), ("state", ctypes.c_int32),
                ("finger", ctypes.c_int32), ("hand", ctypes.c_int32), ("at", _Vector), ("size", ctypes.c_float),
                ("_1", ctypes.c_int32), ("angle", ctypes.c_float), ("major", ctypes.c_float), ("minor", ctypes.c_float),
                ("mm", _Vector), ("_2", ctypes.c_int32), ("_3", ctypes.c_int32), ("density", ctypes.c_float)]


_Told = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.POINTER(_Finger), ctypes.c_int, ctypes.c_double, ctypes.c_int)


class Fingers:
    """Where the fingers are on the built-in trackpad. macOS gives pinches and double taps to nobody while the pointer is over
    a window of an app that is not in front, so we find them ourselves. MultitouchSupport is private: it may be gone or
    different one day, and then the pet does without. Only read while the pointer is over the cat; nothing is kept."""
    WIDE = 1.6                                 # of a trackpad, compared to its height

    def __init__(self):
        self.lib = self.device = None
        self.running = False
        self.frames = deque(maxlen=400)
        self.told = _Told(self.tell)           # must live as long as we do

    def open(self):
        try:
            lib = ctypes.CDLL("/System/Library/PrivateFrameworks/MultitouchSupport.framework/MultitouchSupport")
            lib.MTDeviceCreateDefault.restype = ctypes.c_void_p
            lib.MTRegisterContactFrameCallback.argtypes = lib.MTUnregisterContactFrameCallback.argtypes = [ctypes.c_void_p, _Told]
            lib.MTDeviceStart.argtypes, lib.MTDeviceStop.argtypes = [ctypes.c_void_p, ctypes.c_int], [ctypes.c_void_p]
            self.device = lib.MTDeviceCreateDefault()
            self.lib = lib if self.device else None
        except (OSError, AttributeError):
            self.lib = None
        return self.lib is not None

    def tell(self, _, fingers, n, t, __):      # on a thread of the framework
        self.frames.append((t, [(f.id, f.at.x * self.WIDE, f.at.y) for f in fingers[:n] if f.state in (3, 4)] if n else []))
        return 0

    def run(self, on):
        if on == self.running or not self.lib:
            return
        self.running = on
        if on:
            self.frames.clear()
            self.lib.MTRegisterContactFrameCallback(self.device, self.told)
            self.lib.MTDeviceStart(self.device, 0)
        else:
            self.lib.MTUnregisterContactFrameCallback(self.device, self.told)
            self.lib.MTDeviceStop(self.device)


_fingers = None
_ear = dict(pad=None, until=0.0, heard=0.0)


def overhear(widget, heard):
    """True if we take care of the gestures over this widget ourselves."""
    global _fingers
    if _fingers is None:
        _fingers = Fingers()
        _fingers.open()
    if _fingers.lib:
        _ears[widget] = Trackpad(heard)
    return _fingers.lib is not None


def _listen(widget):
    """widget: the one under the pointer, if it wants to know."""
    if _fingers is None:
        return
    now, pad = time.monotonic(), _ear["pad"]
    if widget is not None:
        if _ears[widget] is not pad or not _fingers.running:
            pad = _ear["pad"] = _ears[widget]
            pad.forget()
            pad.fresh = True                   # nothing is reported while no finger is there
            _ear["heard"] = 0.0
        _ear["until"] = now + 1
        _fingers.run(True)
    elif pad is not None and pad.busy:         # the cat may roll away from under the pointer
        _ear["until"] = now + 1
    elif now > _ear["until"]:
        _fingers.run(False)
        _ear["pad"] = None
        return
    while _fingers.frames:
        t, fingers = _fingers.frames.popleft()
        if not _ear["heard"] and len(fingers) > 1:
            pad.fresh = False                  # in the middle of something that is not for us
        _ear["heard"] = now
        if widget is None and pad.began is None:
            continue
        pad.frame(t, fingers)
    if pad.began is not None and now - _ear["heard"] > 0.4:
        pad.frame(math.inf, [])


_sound = [None, None]                          # the WAV, its NSSound


def hum(wav, volume):
    if volume <= 0:
        if _sound[1] is not None and _sound[1].isPlaying():
            _sound[1].stop()
        return
    if _sound[0] is not wav:
        _sound[:] = wav, AppKit.NSSound.alloc().initWithData_(wav)
        _sound[1].setLoops_(True)
    _sound[1].setVolume_(volume)
    if not _sound[1].isPlaying():
        _sound[1].play()


_cries = {}                                    # WAV -> its NSSound


def cry(wav, volume):
    if wav not in _cries:
        _cries[wav] = AppKit.NSSound.alloc().initWithData_(wav)
    s = _cries[wav]
    if s.isPlaying():
        s.stop()
    s.setVolume_(volume)
    s.play()


def watch_pointer():
    """Returns the milliseconds until the next look: often only while the pointer is near one of our windows."""
    if Quartz.CGEventSourceButtonState(0, 0) or Quartz.CGEventSourceButtonState(0, 1):
        return 16                                # in the middle of a click or a drag
    pos = QCursor.pos()
    near, over = False, None
    for widget, entry in list(_windows.items()):
        if not widget.isVisible():
            entry[1] = None
            continue
        on = takes(entry[0], pos.x() - widget.x(), pos.y() - widget.y())
        if on and widget in _ears:
            over = widget
        near |= bool(entry[0]) and widget.geometry().adjusted(-200, -200, 200, 200).contains(pos)
        if on != entry[1]:
            win = _native(widget)
            if win is not None:
                if entry[1] is None:
                    _dress(win)
                win.setIgnoresMouseEvents_(not on)
                entry[1] = on
    _listen(over)
    return 16 if near else 50


class _HandBack(QObject):
    """Without this the pet stays the active app, with no window to type into, after its panel closes."""

    def __init__(self, widget):
        super().__init__(widget)
        self.app = None
        widget.installEventFilter(self)

    def eventFilter(self, _, e):
        if e.type() == QEvent.Type.Hide and not e.spontaneous():
            app, self.app = self.app, None
            us = AppKit.NSApplication.sharedApplication()
            if app is not None and us.isActive() and not app.isTerminated():
                us.yieldActivationToApplication_(app)
                app.activateWithOptions_(0)
            us.setActivationPolicy_(1)
        return False


_hand_back = weakref.WeakKeyDictionary()     # widget -> its _HandBack


def bring_up(widget):
    """While it is open we are an ordinary app, in the Dock and in Cmd-Tab: otherwise a window that got behind
    another one is hard to find again, and Stage Manager and Mission Control leave it out."""
    if widget not in _hand_back:
        _hand_back[widget] = _HandBack(widget)
    front = AppKit.NSWorkspace.sharedWorkspace().frontmostApplication()
    if front is not None and front.processIdentifier() != os.getpid():
        _hand_back[widget].app = front
    us = AppKit.NSApplication.sharedApplication()
    us.setActivationPolicy_(0)
    us.activateIgnoringOtherApps_(True)
    widget.raise_()
    widget.activateWindow()


# --- the windows of others ----------------------------------------------------------------
def convert(listed, screens, pointer, front, own):
    """What bridge.js sends on KDE, made from CGWindowListCopyWindowInfo (front to back).

    screens: (geometry, available geometry) pairs. front: pid of the active app. Titles are never read.
    """
    boxes, bars, strip = [], [], []
    for w in listed:                             # every look into w is slow: PyObjC converts what it returns
        layer = w["kCGWindowLayer"]
        if layer not in (0, MENU_BAR):
            continue
        _, ((x, y), (wide, high)) = Quartz.CGRectMakeWithDictionaryRepresentation(w["kCGWindowBounds"], None)
        g = [round(x), round(y), round(wide), round(high)]
        if layer == MENU_BAR:
            bars.append(g)
        elif g[2] >= 80 and g[3] >= 40 and w.get("kCGWindowAlpha", 1) > 0.05:
            pid, app = w["kCGWindowOwnerPID"], w.get("kCGWindowOwnerName") or ""
            if pid != own:
                boxes.append((w["kCGWindowNumber"], pid, g, app))
                if app == STRIP:
                    strip.append(g)
    # Stage Manager lists every picture in its strip twice, as the app's and as its own. The user likes the cat
    # to sit there, but once is enough
    boxes = [b for b in boxes if b[3] == STRIP or b[2] not in strip]
    active = next((n for n, pid, *_ in boxes if pid == front), None)
    wins = []
    for n, pid, g, app in reversed(boxes):
        full = any(fills(g, s, bars) for s, _ in screens)
        wins.append(dict(id=f"m{n}", pid=pid, g=g, cg=g, kind="win", full=full, active=n == active, app=app,
                         max=False, movable=False))
    for i, (s, free) in enumerate(screens):
        gap = s[1] + s[3] - free[1] - free[3]
        if gap > 4:                              # the Dock is at the bottom; world.py takes DOCK_GAP off again
            g = [s[0] - DOCK_GAP, free[1] + free[3] - DOCK_GAP, s[2] + 2 * DOCK_GAP, gap + 2 * DOCK_GAP]
            wins.append(dict(id=f"dock{i}", pid=0, g=g, cg=g, kind="dock", full=False, active=False, app="",
                             max=False, movable=False))
    return {"w": wins, "s": [list(s) for s, _ in screens], "c": list(pointer)}


class Strip:
    """Now and then Stage Manager's pictures vanish from the list for about two seconds, and the apps' own windows
    stand there instead: other numbers, and up to half as large again. Until they return each keeps its old
    number and place, or the cat on it would fall and take the rest for new windows."""
    LONGEST = 5.0

    def __init__(self):
        self.seen = {}             # id -> (when, the picture)

    def steady(self, wins, now):
        there = {w["id"] for w in wins}
        self.seen.update((w["id"], (now, w)) for w in wins if w["app"] == STRIP)
        for wid, (when, old) in list(self.seen.items()):
            if wid in there:
                continue
            i = next((i for i, w in enumerate(wins) if self.stands_for(w, old)), None)
            if i is None or now - when > self.LONGEST:
                del self.seen[wid]
            else:
                wins[i] = old
        return wins

    @staticmethod
    def stands_for(w, old):
        (x, y, wide, high), (ox, oy, owide, ohigh) = w["g"], old["g"]
        shared = min(y + high, oy + ohigh) - max(y, oy)
        return (w["app"] != STRIP and w["kind"] == "win" and not w["active"] and abs(x - ox) <= 6
                and wide <= 1.8 * owide and high <= 1.8 * ohigh and shared > 0.6 * max(high, ohigh))


class Stage:
    """A click on one of Stage Manager's pictures: it leaves the strip, flies as a new window of the strip's app for
    about half a second, and then the app's own window stands there. Tells who goes on as whom."""

    def __init__(self):
        self.pictures = {}         # id -> box, of those at rest in the strip
        self.born = None           # id -> when first seen
        self.flying = None         # (id, box, when it left)

    def heirs(self, wins, now):
        """[(old id, its last box, new id)]"""
        first = self.born is None
        old, here = self.born or {}, {w["id"]: w for w in wins}
        self.born = {i: old.get(i, now if not first else now - 9) for i in here}
        out = []
        active = next((w for w in wins if w["active"] and w["app"] != STRIP), None)
        if self.flying:
            fid, box, when = self.flying
            if fid in here:
                self.flying = None if now - when > 3 else (fid, here[fid]["g"], when)
            elif active:
                out.append((fid, box, active["id"]))
                self.flying = None
            elif now - when > 3:
                self.flying = None
        elif not first:
            left = [(i, g) for i, g in self.pictures.items() if i not in here or abs(here[i]["g"][0] - g[0]) > 40]
            fresh = [w for w in wins if now - self.born[w["id"]] < 0.5 and w["id"] not in self.pictures]
            flown = max((w for w in fresh if w["app"] == STRIP), key=lambda w: w["g"][2] * w["g"][3], default=None)
            if left and flown:
                x, y = (flown["g"][k] + flown["g"][k + 2] / 2 for k in (0, 1))
                i, g = min(left, key=lambda p: abs(p[1][0] + p[1][2] / 2 - x) + abs(p[1][1] + p[1][3] / 2 - y))
                out.append((i, g, flown["id"]))
                self.flying = flown["id"], flown["g"], now
            elif len(left) == 1 and active in fresh:       # we looked too late to see it fly
                out.append((*left[0], active["id"]))
        self.pictures = {w["id"]: w["g"] for w in wins if w["app"] == STRIP and w["g"][2] <= 320 and abs(w["g"][0]) < 30}
        return out


def fills(g, screen, bars):
    """Fullscreen: the whole screen, or all of it below the camera notch while there is no menu bar."""
    if g == list(screen):
        return True
    x, y, w, h = screen
    bar = any(b[0] < x + w and b[0] + b[2] > x and abs(b[1] - y) < 2 for b in bars)
    return not bar and g[0] == x and g[2] == w and g[1] + g[3] == y + h and g[1] - y < 45


class Hands(QObject):
    """The pet's end of mac_hands.py. Runs only while a setting needs it, and never asks for the permission by itself."""

    def __init__(self):
        super().__init__()
        self.needs = dict(moving=False, boxes=False, typing=False)
        self.proc = None
        self.trusted = None        # None: not known yet
        self.able = {}             # window id -> (may be moved?, when we heard or asked)
        self.heard = lambda message: None

    def need(self, **what):
        """Which of moving, boxes, typing are wanted now."""
        if what.items() <= self.needs.items():
            return
        self.needs.update(what)
        if not any(self.needs.values()):
            return self.stop()
        if not self.proc:
            self.proc = QProcess(self)
            self.proc.setProcessChannelMode(QProcess.ProcessChannelMode.ForwardedErrorChannel)
            self.proc.readyReadStandardOutput.connect(self.read)
            self.proc.start(sys.executable, ["--hands"] if CAN_ASK else [str(HELPER)])
        self.send(watch=self.needs["typing"])

    def stop(self):
        self.needs = dict.fromkeys(self.needs, False)
        proc, self.proc = self.proc, None
        self.trusted = None
        self.able.clear()
        if proc:
            proc.closeWriteChannel()
            if not proc.waitForFinished(500):
                proc.kill()
                proc.waitForFinished(500)

    def send(self, **request):
        if self.proc:
            self.proc.write((json.dumps(request) + "\n").encode())

    def read(self):
        while self.proc and self.proc.canReadLine():
            m = json.loads(bytes(self.proc.readLine()))
            if "trusted" in m:
                self.trusted = m["trusted"]
                self.able.clear()
            elif "can" in m:
                self.able[m["can"][0]] = m["can"][1], time.monotonic()
            else:
                self.heard(m)

    def mark(self, wins, screens, now):
        """Fill in which windows can be moved, and which fill the screen."""
        if not (self.trusted and self.needs["moving"]):
            return
        here = {w["id"] for w in wins}
        self.able = {i: a for i, a in self.able.items() if i in here}
        for w in wins:
            if w["kind"] != "win" or w["app"] == STRIP or w["full"]:
                continue
            can, when = self.able.get(w["id"], (None, -9))
            if can is None and now - when > 2:               # new, or not found: it may have been on its way
                self.able[w["id"]] = None, now
                self.send(can=[w["id"], w["pid"], w["g"]])
            w["max"] = bool(can) and any(all(abs(a - b) <= 3 for a, b in zip(w["g"], free)) for _, free in screens)
            w["movable"] = bool(can) and not w["max"]


_hands = None


def hands():
    global _hands
    if not _hands:
        _hands = Hands()
    return _hands


def permission():
    if hands().trusted is False:
        return ("Windows, buttons and typing need the Accessibility permission" if CAN_ASK
                else "Windows, buttons and typing work only in PixelPet.app")


def ask_permission():
    """Started any other way, the permission would go to the terminal or Python we run in, and all else it runs."""
    if CAN_ASK:
        hands().send(ask=True)


class _Again(Foundation.NSObject):
    """The Finder starts no second PixelPet.app: it tells the one that runs."""

    def initWithCall_(self, call):
        self = objc.super(_Again, self).init()
        self.call = call
        return self

    @objc.typedSelector(b"v@:@@")
    def again_reply_(self, event, reply):
        self.call()


class Bridge(QObject, Controls):
    """Asks for the window list many times a second, and listens to pet.py --tell."""

    def __init__(self, world, brain):
        super().__init__()
        self.set_up(world, brain)
        self.strip, self.stage, self.heirs = Strip(), Stage(), []
        self.hands = hands()
        self.screens = []
        self.known, self.listed, self.changed = None, 0.0, 0.0     # the last answer of windows(), when, when new
        self.timer = QTimer(self, interval=50, timeout=self.poll)
        self.pointer = QTimer(self, interval=16, timeout=self.follow)
        for timer in (self.timer, self.pointer):
            timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.server = QLocalServer(self)
        self.server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        self.server.newConnection.connect(self.accept)

    def start(self):
        path = control_path()
        link = _connect(path)
        if link:                                 # started again: show the settings
            with link, suppress(OSError):
                link.settimeout(1)
                link.sendall(b'["settings"]\n')
                link.recv(100)
            return False
        QLocalServer.removeServer(path)          # left over from a crash
        if not self.server.listen(path):
            print("No control socket:", self.server.errorString(), file=sys.stderr)
        self.again = _Again.alloc().initWithCall_(lambda: self.panel())
        QTimer.singleShot(500, self.answer_finder)       # AppKit puts its own there when the app begins to run
        self.load()
        return True

    def answer_finder(self):
        Foundation.NSAppleEventManager.sharedAppleEventManager().setEventHandler_andSelector_forEventClass_andEventID_(
            self.again, b"again:reply:", int.from_bytes(b"aevt"), int.from_bytes(b"rapp"))

    def load(self):
        self.timer.start()
        self.pointer.start()
        self.poll()

    def unload(self):
        self.timer.stop()
        self.pointer.stop()
        hum(None, 0)
        if _fingers:
            _fingers.run(False)
        self.server.close()
        self.hands.stop()

    def follow(self):
        wait = watch_pointer()
        if wait != self.pointer.interval():
            self.pointer.setInterval(wait)

    def windows(self):
        """The list is the expensive part: ask often only while something moves."""
        now = time.monotonic()
        if self.known is None or now - self.listed > (0.045 if now - self.changed < 1 else 0.14):
            self.listed = now
            options = Quartz.kCGWindowListOptionOnScreenOnly | Quartz.kCGWindowListExcludeDesktopElements
            listed = Quartz.CGWindowListCopyWindowInfo(options, Quartz.kCGNullWindowID) or []
            front = AppKit.NSWorkspace.sharedWorkspace().frontmostApplication()
            screens = self.screens = [(s.geometry().getRect(), s.availableGeometry().getRect()) for s in QGuiApplication.screens()]
            data = convert(listed, screens, (0, 0), front.processIdentifier() if front else -1, self.pid)
            self.heirs = self.stage.heirs(data["w"], now)
            data["w"] = self.strip.steady(data["w"], now)
            self.hands.mark(data["w"], screens, now)
            if data != self.known:
                self.known, self.changed = data, now
        return self.known

    def poll(self):
        may = self.brain.may
        self.hands.need(moving=bool(self.brain.push or may["tug"] or may["shrink"]))
        pos = QCursor.pos()
        reply = self.feed({**self.windows(), "c": [pos.x(), pos.y()]})
        heirs, self.heirs = self.heirs, []
        for heir in heirs:
            self.brain.inherit(*heir)
        if self.timer.interval() != reply["tick"]:
            self.timer.setInterval(reply["tick"])
        if "id" in reply:
            self.carry(reply)

    def carry(self, reply):
        """Move or shrink a window for the cat."""
        win = self.world.window(reply["id"])
        if not win:
            return
        what = [win["id"], win["pid"], win["g"]]
        if reply.get("restore"):
            x, y = win["g"][0] + win["g"][2] / 2, win["g"][1] + win["g"][3] / 2
            free = next((f for s, f in self.screens if s[0] <= x < s[0] + s[2] and s[1] <= y < s[1] + s[3]), None)
            if win["max"] and free:
                self.hands.send(restore=[*what, list(free)])
        elif win["movable"] and (reply["dx"] or reply["dy"]):
            self.hands.send(move=[*what, reply["dx"], reply["dy"]])

    def do_status(self):
        able = [a for a, _ in self.hands.able.values()]
        return json.dumps({**json.loads(super().do_status()), "hands": {
            "running": self.hands.proc is not None, "trusted": self.hands.trusted,
            "movable": able.count(True), "fixed": able.count(False), "unknown": able.count(None)}})


def control_path():
    """In the temporary folder that belongs to this user alone."""
    try:
        folder = os.confstr("CS_DARWIN_USER_TEMP_DIR")
    except ValueError:
        folder = None
    return os.path.join(folder or tempfile.gettempdir(), "pixelpet-control.sock")


def _connect(path):
    s = socket.socket(socket.AF_UNIX)
    s.settimeout(3)
    try:
        s.connect(path)
        return s
    except OSError:
        s.close()


def tell(words):
    """pet.py --tell status | look | portal | focus 1 | mess 12 | toss ball 700 -600"""
    link = _connect(control_path())
    if not link:
        print("PixelPet is not running.", file=sys.stderr)
        return 1
    args = [int(w) if w.lstrip("-").isdigit() else w for w in words or ["status"]]
    with link:
        link.sendall((json.dumps(args) + "\n").encode())
        print(json.loads(link.makefile().readline()))
    return 0


# --- the rest ----------------------------------------------------------------------------
class Idle(QObject):
    def __init__(self, changed):
        super().__init__()
        self.changed, self.gone = changed, False
        self.timer = QTimer(self, interval=1000, timeout=self.check)

    def start(self):
        self.stop()
        self.timer.start()

    def stop(self):
        self.timer.stop()
        self.gone = False
        self.changed(False)

    def check(self):
        gone = Quartz.CGEventSourceSecondsSinceLastEventType(0, ANY_INPUT) > AWAY
        if gone != self.gone:
            self.gone = gone
            self.changed(gone)


class Access(QObject):
    """Controls of the active window, the text caret and biting words. VS Code has its extension."""

    def __init__(self, world, brain):
        super().__init__()
        self.world, self.brain = world, brain
        self.eaten = None        # the last word the cat ate; kept in memory only
        self.asked = -9.0
        self.hands = hands()
        self.hands.heard = self.hear
        self.timer = QTimer(self, interval=1500, timeout=self.ask)
        self.wheel = QTimer(self, interval=100, timeout=self.feel_wheel)

    def use(self, boxes, typing, scroll=False):
        self.wheel.start() if scroll else self.wheel.stop()
        self.hands.need(boxes=boxes, typing=typing)
        if boxes:
            self.timer.start()
        else:
            self.timer.stop()
            self.world.elements, self.world.elem_owner = [], ""

    def stop(self):
        self.use(False, False)

    def send(self, **request):
        self.hands.send(**request)

    def active(self):
        return next((w for w in self.world.windows if w["active"] and w["kind"] == "win"), None)

    def feel_wheel(self):
        """macOS tells how long ago something was scrolled, but not where. It needs no permission."""
        if Quartz.CGEventSourceSecondsSinceLastEventType(0, WHEEL) < 0.1:
            self.brain.scrolled(self.world.window(self.world.top_at(*self.world.cursor)))

    def ask(self):
        win = self.active()
        if win and win["app"] != STRIP and self.hands.trusted and time.monotonic() - self.asked > 5:
            self.asked = time.monotonic()        # until it answers
            self.send(boxes=[win["id"], win["pid"], win["g"]])

    def hear(self, m):
        if "boxes" in m:
            self.asked = -9.0
            if self.timer.isActive():
                self.world.elements, self.world.elem_owner = m["boxes"], m["id"]
        elif "caret" in m:
            win = self.active()
            if win and win["pid"] == m["pid"]:
                self.brain.typed(tuple(m["caret"]))
        elif m.get("ate"):
            self.eaten = m["ate"]
            self.brain.ate()


def screen_locked():
    session = Quartz.CGSessionCopyCurrentDictionary()
    return bool(session and session.get("CGSSessionScreenIsLocked"))


def load_ripple():
    """Stage 4. Portals work without it."""


def unload_ripple():
    pass


def package():
    if not CAN_ASK:
        return source(PET.parent)
    return (f"PixelPet-{{}}-macos-{platform.machine()}.zip", "Quit the cat, open the file and move PixelPet.app into Applications in place of the old one. "
            "macOS may want the permissions again: see “On a Mac” in the README.", False)


def launch(what):
    subprocess.Popen(["/usr/bin/open", str(what)])


def reveal(path):
    subprocess.Popen(["/usr/bin/open", "-R", str(path)])


def _command():
    return [sys.executable] if CAN_ASK else [sys.executable, str(PET)]


def autostart_on():
    """Only if it starts this copy: the app and a pet run from source share the entry."""
    try:
        return plistlib.loads(AGENT.read_bytes())["ProgramArguments"] == _command()
    except (OSError, ValueError, KeyError, plistlib.InvalidFileException):
        return False


def set_autostart(on):
    """Takes effect at the next login."""
    if on:
        AGENT.parent.mkdir(parents=True, exist_ok=True)
        AGENT.write_bytes(plistlib.dumps({"Label": LABEL, "ProgramArguments": _command(),
                                          "RunAtLoad": True, "LimitLoadToSessionType": "Aqua"}))
    else:
        AGENT.unlink(missing_ok=True)
