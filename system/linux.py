"""KDE Plasma 6 on Wayland: KWin scripts, D-Bus, the accessibility bus, PulseAudio."""
import hashlib
import json
import os
import shutil
import sys
import time
from pathlib import Path

from PyQt6.QtCore import QCoreApplication, QMetaType, QObject, QProcess, QProcessEnvironment, QTimer, QUrl, pyqtClassInfo, pyqtSlot
from PyQt6.QtDBus import QDBusArgument, QDBusConnection, QDBusInterface, QDBusMessage, QDBusVariant

from beat import Listener
from idle import Idle
from system.controls import Controls, source
from system.linux_sound import Voice
from xshape import set_clickable

__all__ = ["prepare", "ready", "Bridge", "adopt", "set_clickable", "bring_up", "Access", "Listener", "Idle",
           "screen_locked", "load_ripple", "unload_ripple", "autostart_on", "set_autostart", "tell",
           "permission", "ask_permission", "CAN_ASK", "MISSING", "NOTES", "TRAY_OPENS_PANEL",
           "overhear", "hum", "cry", "TAPS_CLICK", "package", "launch", "reveal"]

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
FROZEN = bool(getattr(sys, "frozen", False))    # the AppImage, see build_linux.py
TRAY_OPENS_PANEL = True


def prepare():
    if FROZEN:                              # programs that we start must find their own libraries, not ours
        before = os.environ.pop("LD_LIBRARY_PATH_ORIG", None)
        os.environ.pop("LD_LIBRARY_PATH", None)
        if before:
            os.environ["LD_LIBRARY_PATH"] = before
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
    """pet.py --tell status | look | portal | focus 1 | mess 12 | toss ball 700 -600 | quit"""
    app = QCoreApplication.instance() or QCoreApplication([])  # noqa: F841
    name, *args = words or ["status"]
    args = [int(w) if w.lstrip("-").isdigit() else w for w in args]
    if name == "focus":
        args = [bool(a) for a in args]
    reply = QDBusInterface(SERVICE, "/pet", SERVICE, QDBusConnection.sessionBus()).call(name, *args)
    if reply.type() == QDBusMessage.MessageType.ErrorMessage:
        print(reply.errorMessage(), file=sys.stderr)
        return 1
    print(*reply.arguments())
    return 0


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

    # D-Bus, for pet.py --tell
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

    @pyqtSlot(name="quit")
    def leave(self):
        self.do_quit()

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

    def use(self, boxes, typing, scroll=False):
        self.stop()
        self.boxes = boxes
        if not (boxes or typing or scroll):
            return
        reply = self._status().call("Get", "org.a11y.Status", "IsEnabled").arguments()
        if reply and reply[0] is False:  # apps expose their controls only while this is on
            self._status().call("Set", "org.a11y.Status", "IsEnabled", QDBusVariant(True))
            self.enabled_it = True
        self.proc = QProcess(self)
        self.proc.setProcessChannelMode(QProcess.ProcessChannelMode.ForwardedErrorChannel)
        self.proc.readyReadStandardOutput.connect(self.read)
        self.proc.start("python3" if FROZEN else sys.executable, [str(HERE / "elements.py")])
        if typing:
            self.send(watch=True)
        if scroll:
            self.send(scroll=True)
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
            elif "scroll" in data:
                win = self.world.window(self.world.top_at(*self.world.cursor))
                if win and win["pid"] == data["scroll"]:
                    self.brain.scrolled(win)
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


def _command():
    if FROZEN:
        return f'"{os.environ.get("APPIMAGE") or sys.executable}"'
    return f'python3 "{HERE / "pet.py"}"'


def autostart_on():
    return AUTOSTART.exists()


def set_autostart(on):
    if on:
        AUTOSTART.parent.mkdir(parents=True, exist_ok=True)
        AUTOSTART.write_text("[Desktop Entry]\nType=Application\nName=PixelPet\n"
                             f'Exec={_command()}\nX-KDE-autostart-after=panel\n')
    else:
        AUTOSTART.unlink(missing_ok=True)


def package():
    again = "\nAfter that, quit the cat and start it again."
    if FROZEN:
        return (f"PixelPet-{{}}-{os.uname().machine}.AppImage", "Quit the cat, then start this file and delete the old one. "
                "If the cat starts after login, switch that off and on again in the new one.", False)
    if HERE != Path("/usr/share/pixelpet"):
        return source(HERE)
    if Path("/var/lib/dpkg/info/pixelpet.list").exists():
        return "pixelpet_{}_all.deb", "Or in a terminal: sudo apt install {file}" + again, True
    if any(Path("/var/lib/pacman/local").glob("pixelpet-*")):
        return "pixelpet-{}-1-any.pkg.tar.zst", "In a terminal: sudo pacman -U {file}" + again, False
    how = "zypper install --allow-unsigned-rpm" if shutil.which("zypper") else "dnf install"
    return "pixelpet-{}-1.noarch.rpm", f"In a terminal: sudo {how} {{file}}" + again, False


def launch(what):
    env = QProcessEnvironment.systemEnvironment()
    env.remove("QT_QPA_PLATFORM")                   # ours, see prepare(): no business of other programs
    opener = QProcess()
    opener.setProcessEnvironment(env)
    opener.setProgram("xdg-open")
    opener.setArguments([str(what)])
    opener.startDetached()


def reveal(path):
    """In the file manager, with the file marked."""
    files = QDBusInterface("org.freedesktop.FileManager1", "/org/freedesktop/FileManager1", "org.freedesktop.FileManager1", QDBusConnection.sessionBus())
    shown = files.call("ShowItems", QDBusArgument([QUrl.fromLocalFile(str(path)).toString(QUrl.ComponentFormattingOption.FullyEncoded)],
                                                  QMetaType.Type.QStringList.value), "")
    if shown.type() == QDBusMessage.MessageType.ErrorMessage:
        launch(path.parent)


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
