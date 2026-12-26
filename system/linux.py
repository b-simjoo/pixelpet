"""KDE Plasma 6 on Wayland: KWin scripts, D-Bus, the accessibility bus, PulseAudio."""
import hashlib
import json
import os
import shutil
import sys
import time
from pathlib import Path

from PyQt6.QtCore import QObject, QProcess, QTimer, pyqtClassInfo, pyqtSlot
from PyQt6.QtDBus import QDBusConnection, QDBusInterface, QDBusVariant

from beat import Listener
from idle import Idle
from system.controls import Controls
from system.linux_sound import Voice
from xshape import set_clickable

__all__ = ["prepare", "ready", "Bridge", "adopt", "set_clickable", "bring_up", "Access", "Listener", "Idle",
           "screen_locked", "load_ripple", "unload_ripple", "autostart_on", "set_autostart", "tell",
           "permission", "ask_permission", "CAN_ASK", "MISSING", "NOTES", "TRAY_OPENS_PANEL",
           "overhear", "hum", "cry", "TAPS_CLICK"]

HERE = Path(__file__).resolve().parent.parent
SERVICE = "io.github.pixelpet"
WATCHER = "pixelpet-bridge"
SCRIPT = "pixelpet-ripple"
RIPPLE = HERE / "ripple" / "ripple.qml"
DATA = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
AUTOSTART = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "autostart" / "pixelpet.desktop"
MISSING, NOTES = frozenset(), {}
TAPS_CLICK = False
CAN_ASK = False
TRAY_OPENS_PANEL = True


def prepare():
    os.environ.setdefault("PIXELPET_PLATFORM", "xcb")
    # Wayland does not let a window place itself; XWayland does
    os.environ["QT_QPA_PLATFORM"] = os.environ["PIXELPET_PLATFORM"]


def ready():
    _remove_old_effect(DATA)


def adopt(widget):
    pass


def overhear(widget, heard):
    return False


_voice = Voice()
hum, cry = _voice.hum, _voice.cry
Listener.own = staticmethod(_voice.loud)


def bring_up(widget):
    widget.raise_()
    widget.activateWindow()


def tell(words):
    print("Use: gdbus call --session -d io.github.pixelpet -o /pet -m io.github.pixelpet.status", file=sys.stderr)
    return 1


@pyqtClassInfo("D-Bus Interface", SERVICE)
class Bridge(QObject, Controls):
    """Receives window geometry from bridge.js running inside KWin."""

    def __init__(self, world, brain):
        super().__init__()
        self.set_up(world, brain)
        self.bus = QDBusConnection.sessionBus()

    def start(self):
        if not self.bus.registerService(SERVICE):       # started again, e.g. from the menu: show the settings
            QDBusInterface(SERVICE, "/pet", SERVICE, self.bus).call("settings")
            return False
        self.bus.registerObject("/pet", self, QDBusConnection.RegisterOption.ExportAllSlots)
        self.load()
        return True

    def load(self):
        self.seen = time.monotonic()
        kwin = QDBusInterface("org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting", self.bus)
        kwin.call("unloadScript", WATCHER)
        reply = kwin.call("loadScript", str(HERE / "bridge.js"), WATCHER).arguments()
        if reply and isinstance(reply[0], int) and reply[0] >= 0:
            QDBusInterface("org.kde.KWin", f"/Scripting/Script{reply[0]}", "org.kde.kwin.Script",
                           self.bus).call("run")
        else:
            print("KWin did not load the bridge script:", reply, file=sys.stderr)

    def unload(self):
        QDBusInterface("org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting",
                       self.bus).call("unloadScript", WATCHER)

    # D-Bus: gdbus call --session -d io.github.pixelpet -o /pet -m io.github.pixelpet.status
    @pyqtSlot(str, result=str)
    def report(self, text):
        return json.dumps(self.feed(json.loads(text)))

    @pyqtSlot(result=bool)
    def portal(self):
        return self.do_portal()

    @pyqtSlot(int)
    def mess(self, toys):
        self.do_mess(toys)

    @pyqtSlot()
    def settings(self):
        QTimer.singleShot(0, self.panel)       # after the answer

    @pyqtSlot(bool, name="focus")
    def set_focus(self, on):
        self.do_focus(on)

    @pyqtSlot(str, int, int)
    def toss(self, what, vx, vy):
        self.do_toss(what, vx, vy)

    @pyqtSlot(result=str)
    def look(self):
        return self.do_look()

    @pyqtSlot(result=str)
    def status(self):
        return self.do_status()


class Access(QObject):
    """Controls of the active window and the text caret, via the accessibility bus. Opt-in."""

    def __init__(self, world, brain):
        super().__init__()
        self.world, self.brain = world, brain
        self.proc = None
        self.asked = None
        self.enabled_it = False
        self.boxes = False
        self.eaten = None        # the last word the cat ate; kept in memory only
        self.timer = QTimer(self, interval=1500, timeout=self.ask)

    def _status(self):
        return QDBusInterface("org.a11y.Bus", "/org/a11y/bus", "org.freedesktop.DBus.Properties",
                              QDBusConnection.sessionBus())

    def use(self, boxes, typing):
        self.stop()
        self.boxes = boxes
        if not (boxes or typing):
            return
        reply = self._status().call("Get", "org.a11y.Status", "IsEnabled").arguments()
        if reply and reply[0] is False:  # apps expose their controls only while this is on
            self._status().call("Set", "org.a11y.Status", "IsEnabled", QDBusVariant(True))
            self.enabled_it = True
        self.proc = QProcess(self)
        self.proc.setProcessChannelMode(QProcess.ProcessChannelMode.ForwardedErrorChannel)
        self.proc.readyReadStandardOutput.connect(self.read)
        self.proc.start(sys.executable, [str(HERE / "elements.py")])
        if typing:
            self.send(watch=True)
        if boxes:
            self.timer.start()

    def stop(self):
        self.timer.stop()
        if self.proc:
            self.proc.closeWriteChannel()
            if not self.proc.waitForFinished(500):
                self.proc.kill()
                self.proc.waitForFinished(500)
            self.proc = None
        self.asked = None
        self.world.elements, self.world.elem_owner = [], ""
        if self.enabled_it:
            self._status().call("Set", "org.a11y.Status", "IsEnabled", QDBusVariant(False))
            self.enabled_it = False

    def send(self, **request):
        if self.proc:
            self.proc.write((json.dumps(request) + "\n").encode())

    def active(self):
        return next((w for w in self.world.windows if w["active"] and w["kind"] == "win"), None)

    def ask(self):
        win = self.active()
        if win and not self.asked:
            self.asked = win["id"]
            self.send(boxes=win["pid"])

    def read(self):
        while self.proc and self.proc.canReadLine():
            data = json.loads(bytes(self.proc.readLine()))
            if "boxes" in data:
                self.world.elements, self.world.elem_owner = data["boxes"], self.asked or ""
                self.asked = None
            elif "caret" in data:
                win = self.active()
                if win and win["pid"] == data["pid"]:
                    x, y, h = data["caret"]
                    self.brain.typed((win["cg"][0] + x, win["cg"][1] + y, h))
            elif data.get("ate"):
                self.eaten = data["ate"]
                self.brain.ate()


def permission():
    return None


def ask_permission():
    pass


def screen_locked():
    reply = QDBusInterface("org.freedesktop.ScreenSaver", "/ScreenSaver", "org.freedesktop.ScreenSaver",
                           QDBusConnection.sessionBus()).call("GetActive").arguments()
    return bool(reply) and reply[0] is True


def autostart_on():
    return AUTOSTART.exists()


def set_autostart(on):
    if on:
        AUTOSTART.parent.mkdir(parents=True, exist_ok=True)
        AUTOSTART.write_text("[Desktop Entry]\nType=Application\nName=PixelPet\n"
                             f'Exec=python3 "{HERE / "pet.py"}"\nX-KDE-autostart-after=panel\n')
    else:
        AUTOSTART.unlink(missing_ok=True)


def _scripting(name, *args):
    kwin = QDBusInterface("org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting", QDBusConnection.sessionBus())
    return kwin.call(name, *args).arguments()


def _fresh_copy():
    """KWin keeps every QML file it has read until logout, so each version gets a path of its own."""
    files = sorted(p for p in RIPPLE.parent.iterdir() if p.suffix in (".qml", ".png"))
    mark = hashlib.sha256(b"".join(p.read_bytes() for p in files)).hexdigest()[:12]
    folder = Path(os.environ.get("XDG_RUNTIME_DIR", "/tmp")) / f"pixelpet-ripple-{mark}"
    folder.mkdir(mode=0o700, exist_ok=True)
    for p in files:
        shutil.copy(p, folder)
    return folder / RIPPLE.name


def load_ripple():
    """Start ripple.qml inside KWin. Without it portals still work, only the picture does not bend."""
    unload_ripple()
    reply = _scripting("loadDeclarativeScript", str(_fresh_copy()), SCRIPT)
    if reply and isinstance(reply[0], int) and reply[0] >= 0:
        QDBusInterface("org.kde.KWin", f"/Scripting/Script{reply[0]}", "org.kde.kwin.Script",
                       QDBusConnection.sessionBus()).call("run")
    else:
        print("KWin did not load the ripple:", reply, file=sys.stderr)


def unload_ripple():
    _scripting("unloadScript", SCRIPT)


def _remove_old_effect(data_home):
    """Earlier versions installed a KWin effect that froze the windows under a portal."""
    folder = Path(data_home) / "kwin" / "effects" / "pixelpet_portal"
    if folder.exists():
        QDBusInterface("org.kde.KWin", "/Effects", "org.kde.kwin.Effects",
                       QDBusConnection.sessionBus()).call("unloadEffect", "pixelpet_portal")
        shutil.rmtree(folder, ignore_errors=True)
