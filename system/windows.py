"""Windows 10 and 11. The bare API calls are in win32.py, sound is in windows_sound.py. Still missing: see CLAUDE.md.

Windows counts in real pixels, Qt in larger ones where the user has set a scale; the brain only knows Qt's.
"""
import json
import os
import subprocess
import sys
import time
import weakref
import winreg
from pathlib import Path

from PyQt6.QtCore import QEvent, QObject, QRect, Qt, QTimer
from PyQt6.QtGui import QColor, QCursor, QGuiApplication, QPainter
from PyQt6.QtNetwork import QLocalServer, QLocalSocket
from PyQt6.QtWidgets import QWidget

from system import place, win32
from system.controls import Controls, source
from system.windows_sound import Listener, Voice
from world import DOCK_GAP

__all__ = ["prepare", "ready", "Bridge", "adopt", "set_clickable", "bring_up", "Access", "Listener", "Idle",
           "screen_locked", "load_ripple", "unload_ripple", "autostart_on", "set_autostart", "tell",
           "permission", "ask_permission", "CAN_ASK", "MISSING", "NOTES", "TRAY_OPENS_PANEL",
           "overhear", "hum", "cry", "TAPS_CLICK", "package", "launch", "reveal"]

PET = Path(__file__).resolve().parent.parent / "pet.py"
RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
NAME = "PixelPet"
AWAY = 120                # seconds, as in idle.py
MISSING = frozenset(("elements", "typing", "eat", "typist"))      # need UI Automation; VS Code has its extension
NOTES = {**dict.fromkeys(MISSING, "Not on Windows yet"),
         "beg": "Comes under the pointer while you scroll, to be petted instead. On Windows only on web pages, with the extension for Firefox or Chrome."}
CAN_ASK = False
TRAY_OPENS_PANEL = True
TAPS_CLICK = False


def prepare():
    if os.environ.get("PIXELPET_PLATFORM"):
        os.environ["QT_QPA_PLATFORM"] = os.environ["PIXELPET_PLATFORM"]


def ready():
    pass


# --- our own windows -------------------------------------------------------------------
class _Grip(QWidget):
    """Windows gives a see-through window the clicks on everything that is not wholly transparent. This paints what
    nobody can see, one 255th of black, below the picture wherever it should also be caught."""

    def __init__(self, widget):
        super().__init__(widget)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.rects = []
        self.through = None
        self.setGeometry(widget.rect())
        widget.installEventFilter(self)
        self.show()

    def eventFilter(self, widget, e):
        if e.type() == QEvent.Type.Resize:
            self.setGeometry(widget.rect())
        return False

    def paintEvent(self, e):
        p = QPainter(self)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationOver)
        for r in self.rects:
            if r.intersects(e.rect()):
                p.fillRect(r, QColor(0, 0, 0, 1))


_grips = weakref.WeakKeyDictionary()       # widget -> its _Grip


def adopt(widget):
    win32.dress(int(widget.winId()), bool(widget.windowFlags() & Qt.WindowType.WindowTransparentForInput))


def set_clickable(widget, rects):
    grip = _grips.get(widget)
    if grip is None:
        grip = _grips[widget] = _Grip(widget)
    new = [QRect(*r) for r in rects]
    if new != grip.rects:
        grip.rects = new
        grip.update()
    if grip.through != (not rects):
        grip.through = not rects
        win32.dress(int(widget.winId()), grip.through)


def overhear(widget, heard):
    return False


def bring_up(widget):
    widget.setWindowState(widget.windowState() & ~Qt.WindowState.WindowMinimized)
    widget.raise_()
    widget.activateWindow()


_voice = Voice()
hum, cry = _voice.hum, _voice.cry
Listener.own = staticmethod(_voice.loud)


# --- the windows of others ----------------------------------------------------------------
def smaller(g, screens):
    """Real pixels to Qt's, and the scale. Qt keeps the corner of each screen where it is and shrinks what is on it."""
    x, y = g[0] + g[2] / 2, g[1] + g[3] / 2
    away = lambda s: (max(s[0][0] - x, 0, x - s[0][0] - s[0][2] * s[2]) + max(s[0][1] - y, 0, y - s[0][1] - s[0][3] * s[2]))
    (sx, sy, *_), _, k = min(screens, key=away)
    return [round(sx + (g[0] - sx) / k), round(sy + (g[1] - sy) / k), round(g[2] / k), round(g[3] / k)], k


def convert(listed, screens, front, fixed=()):
    """What bridge.js sends on KDE, made from win32.windows(). screens: (geometry, available geometry, scale)."""
    wins = []
    for w in reversed(listed):
        g, k = smaller(w["g"], screens)
        if g[2] < 80 or g[3] < 40:
            continue
        # a maximised window can also be as large as the screen, if the taskbar hides itself
        full = not (w["zoomed"] and w["caption"]) and any(
            g[0] <= s[0] + 1 and g[1] <= s[1] + 1 and g[0] + g[2] >= s[0] + s[2] - 1 and g[1] + g[3] >= s[1] + s[3] - 1
            for s, *_ in screens)
        wins.append(dict(id=f"w{w['id']}", pid=w["pid"], g=g, cg=g, kind="win", full=full, active=w["id"] == front, app=w["app"],
                         max=w["zoomed"] and not full, scale=k,
                         movable=w["caption"] and not (w["zoomed"] or w["tiled"] or full or w["id"] in fixed)))
    for i, (s, free, _) in enumerate(screens):
        gap = s[1] + s[3] - free[1] - free[3]
        if gap > 4:                              # the taskbar is at the bottom; world.py takes DOCK_GAP off again
            g = [s[0] - DOCK_GAP, free[1] + free[3] - DOCK_GAP, s[2] + 2 * DOCK_GAP, gap + 2 * DOCK_GAP]
            wins.append(dict(id=f"dock{i}", pid=0, g=g, cg=g, kind="dock", full=False, active=False, app="",
                             max=False, movable=False))
    return {"w": wins, "s": [list(s) for s, *_ in screens]}


class Bridge(QObject, Controls):
    """Asks for the windows many times a second, and listens to pet.py --tell."""

    def __init__(self, world, brain):
        super().__init__()
        self.set_up(world, brain)
        self.fixed = set()                       # windows that Windows does not let us move
        self.timer = QTimer(self, interval=50, timeout=self.poll)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.server = QLocalServer(self)
        self.server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        self.server.newConnection.connect(self.accept)

    def start(self):
        if not win32.only_one(NAME):             # started again, e.g. from the menu: show the settings
            win32.let_others_in_front()
            for _ in range(3):                   # on a real Windows 10 it once went unheard
                try:
                    _ask(["settings"])
                    break
                except ConnectionError as e:
                    print(e, file=sys.stderr)
            return False
        QLocalServer.removeServer(DOOR)
        if not self.server.listen(DOOR):
            print("No way in for --tell:", self.server.errorString(), file=sys.stderr)
        self.load()
        return True

    def load(self):
        self.timer.start()
        self.poll()

    def unload(self):
        self.timer.stop()
        hum(None, 0)
        self.server.close()

    def poll(self):
        screens = [(s.geometry().getRect(), s.availableGeometry().getRect(), s.devicePixelRatio()) for s in QGuiApplication.screens()]
        if not screens:                          # for a moment, while a monitor comes or goes
            return
        listed = win32.windows()
        self.fixed &= {w["id"] for w in listed}
        pos = QCursor.pos()
        reply = self.feed({**convert(listed, screens, win32.foreground(), self.fixed), "c": [pos.x(), pos.y()]})
        if self.timer.interval() != reply["tick"]:
            self.timer.setInterval(reply["tick"])
        win = "id" in reply and self.world.window(reply["id"])
        if win:
            self.carry(win, reply)

    def carry(self, win, reply):
        """Move or shrink a window for the cat."""
        hwnd = int(win["id"][1:])
        if reply.get("restore"):
            if win["max"]:
                win32.restore(hwnd)
        elif win["movable"] and (reply["dx"] or reply["dy"]):
            if not win32.move(hwnd, round(reply["dx"] * win["scale"]), round(reply["dy"] * win["scale"])):
                self.fixed.add(hwnd)

    def do_settings(self):
        QTimer.singleShot(0, self.panel)         # after the answer


DOOR = place("pixelpet-control")


def _ask(words):
    """Sends one command to the pet that runs and gives its answer, or raises a ConnectionError."""
    link = QLocalSocket()
    link.connectToServer(DOOR)
    if not link.waitForConnected(3000):
        raise ConnectionError("PixelPet is not running.")
    link.write((json.dumps(words) + "\n").encode())
    link.flush()
    end = time.monotonic() + 3
    while link.bytesToWrite() and time.monotonic() < end and link.waitForBytesWritten(500):
        pass
    while not link.canReadLine() and time.monotonic() < end and link.state() == link.LocalSocketState.ConnectedState:
        if not link.waitForReadyRead(200):       # that can also come back at once
            time.sleep(.01)
    if not link.canReadLine():
        raise ConnectionError("PixelPet does not answer.")
    return json.loads(bytes(link.readLine()))


def tell(words):
    """pet.py --tell status | look | portal | focus 1 | mess 12 | toss ball 700 -600"""
    try:
        print(_ask([int(w) if w.lstrip("-").isdigit() else w for w in words or ["status"]]))
    except ConnectionError as e:
        print(e, file=sys.stderr)
        return 1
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
        gone = win32.resting() > AWAY
        if gone != self.gone:
            self.gone = gone
            self.changed(gone)


class Access(QObject):
    """Controls, caret and eating words need UI Automation: not yet. A word eaten in VS Code is remembered here, too."""

    def __init__(self, world, brain):
        super().__init__()
        self.eaten = None

    def use(self, boxes, typing, scroll=False):
        pass

    def stop(self):
        pass

    def send(self, **request):
        pass


def permission():
    return None


def ask_permission():
    pass


def screen_locked():
    return win32.locked()


def load_ripple():
    """Later. Portals work without it."""


def unload_ripple():
    pass


def package():
    if not getattr(sys, "frozen", False):
        return source(PET.parent)
    if Path(sys.executable).with_name("unins000.exe").exists():         # the installer put us here
        return "PixelPet-{}-setup.exe", "The installer closes the cat and starts the new one.", True
    return "PixelPet-{}-windows-x64.zip", "Quit the cat, unpack the file and put its folder in the place of the old one.", False


def launch(what):
    os.startfile(str(what))


def reveal(path):
    subprocess.Popen(f'explorer /select,"{path}"')


def _command():
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}"'
    quiet = Path(sys.executable).with_name("pythonw.exe")        # without a console window
    return f'"{quiet if quiet.exists() else sys.executable}" "{PET}"'


def autostart_on():
    """Only if it starts this copy."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN) as key:
            return winreg.QueryValueEx(key, NAME)[0] == _command()
    except OSError:
        return False


def set_autostart(on):
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN) as key:
        if on:
            winreg.SetValueEx(key, NAME, 0, winreg.REG_SZ, _command())
        else:
            try:
                winreg.DeleteValue(key, NAME)
            except FileNotFoundError:
                pass
