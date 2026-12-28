#!/usr/bin/env python3
"""PixelPet: a small cat that lives on top of your windows."""
import base64
import json
import math
import os
import random
import signal
import sys
import time
from pathlib import Path

import browsers

if __name__ == "__main__" and browsers.called(sys.argv):       # the AppImage is its own helper
    sys.exit(browsers.serve())

import system

system.prepare()

from PyQt6.QtCore import (QBuffer, QByteArray, QEvent, QIODevice, QObject, QPoint, QRect, Qt, QTimer)  # noqa: E402
from PyQt6.QtGui import QIcon, QImage, QPainter, QPixmap  # noqa: E402
from PyQt6.QtNetwork import QLocalServer  # noqa: E402
from PyQt6.QtWidgets import QApplication, QMenu, QSystemTrayIcon, QWidget  # noqa: E402

import fine
import sprites  # noqa: E402
from system import adopt, set_clickable  # noqa: E402
from xshape import visible_rects  # noqa: E402
from brain import Brain  # noqa: E402
from mischief import OPTIONS as MISCHIEF  # noqa: E402
from play import FISH, OPTIONS as GAMES, YARN  # noqa: E402
from ball import BallWindow, fingers  # noqa: E402
from web import WebLink  # noqa: E402
from customize import clean  # noqa: E402
from world import World  # noqa: E402
from toys import Mess, picture  # noqa: E402
import portal  # noqa: E402
from voice import VARIANTS, sound  # noqa: E402
from focus import Focus, clean as clean_focus  # noqa: E402
from habits import OPTIONS as HABITS  # noqa: E402
from panel import Panel  # noqa: E402
from show import OWN  # noqa: E402
from update import Updates  # noqa: E402

CONFIG = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "pixelpet.json"
SCALE = 2
PAD_X, PAD_TOP = 20, 40             # room around the cat for hearts, notes and swinging
W, H = sprites.SIZE + 2 * PAD_X, sprites.SIZE + PAD_TOP
TAPS = 350                          # milliseconds between two taps with two fingers
PIVOT = H // 2                      # the cat can swing full circle around this point
DEFAULTS = {"music": True, "hunt": True, "magic": True, "push": False, "web": True, "cap": True,
            **dict.fromkeys(MISCHIEF, False), "typist": True, **dict.fromkeys(GAMES, True), **dict.fromkeys(HABITS, True),
            "purr": True, "meow": True, "volume": 30, "house": None, "look": {}, "levels": {}, "focus": {},
            "updates": True, "told": ""}        # told: the newer version that was announced last
# what a spell of focus can switch off, see focus.py
PAUSED = ("hunt", "push", "web", "music", *MISCHIEF, *GAMES, *HABITS)


class EditorLink(QObject):
    """Local socket for the VS Code extension in vscode/."""

    PATH = system.place("pixelpet")

    def __init__(self, brain, access):
        super().__init__()
        self.brain, self.access = brain, access
        self.server = QLocalServer(self)
        self.server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        self.server.newConnection.connect(self.accept)
        self.links = []
        self.current = None    # the window typed into last; the cat goes there

    def start(self):
        QLocalServer.removeServer(self.PATH)  # left over from a crash; only one pet runs at a time
        if not self.server.listen(self.PATH):
            print("No link to VS Code:", self.server.errorString(), file=sys.stderr)

    def stop(self):
        for link in list(self.links):
            link.abort()
        self.server.close()

    def accept(self):
        while self.server.hasPendingConnections():
            link = self.server.nextPendingConnection()
            self.links.append(link)
            link.readyRead.connect(lambda k=link: self.read(k))
            link.disconnected.connect(lambda k=link: self.drop(k))
            self.brain.ed_open = True

    def drop(self, link):
        if link in self.links:
            self.links.remove(link)
        if link is self.current:
            self.current = None
            self.brain.come_back()
        self.brain.ed_open = bool(self.links)
        link.deleteLater()

    def read(self, link):
        while link.canReadLine():
            try:
                message = json.loads(bytes(link.readLine()))
            except ValueError:
                continue
            if message.get("typing"):
                if self.brain.state != "away":
                    self.current = link
                if link is self.current:
                    self.brain.ed_typed()
            elif message.get("shoo") and link is self.current:
                self.brain.come_back(rest=180)
            elif isinstance(message.get("ate"), str):
                self.access.eaten = message["ate"][:30]

    def flush(self):
        orders, self.brain.ed_orders = self.brain.ed_orders, []
        for order in orders:
            message = {"cmd": order}
            if order == "enter":
                message["frames"] = self.pictures()
            if self.current:
                self.current.write((json.dumps(message) + "\n").encode())

    @staticmethod
    def pictures():
        def uri(img):
            data = QByteArray()
            buffer = QBuffer(data)
            buffer.open(QIODevice.OpenModeFlag.WriteOnly)
            img.save(buffer, "PNG")
            return "data:image/png;base64," + base64.b64encode(bytes(data)).decode()

        def cat(*args):
            return uri(fine.plain(sprites.cat(*args)))
        gate = portal.SIZE // portal.CELL // 2 - 22
        return {
            "sit": [cat("sit", 0), cat("sit", 1), cat("sit", 0, "closed"), cat("sit", 1, "-1,0")],
            "happy": [cat("sit", 0, "happy")],
            "chew": [cat("sit", 0, "happy", 0), cat("sit", 0, "happy", 1)],
            "portal": [uri(portal.disc(portal.LIFE * t).copy(gate, gate, 44, 44).scaled(88, 88))
                       for t in (0.08, 0.14, 0.2, 0.35, 0.5, 0.65, 0.78, 0.86, 0.93)],
        }


class Figure(QWidget):
    """The small window that shows the cat and lets the user touch it."""

    def __init__(self, brain):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.X11BypassWindowManagerHint
                         | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.WindowDoesNotAcceptFocus
                         | Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setWindowTitle("PixelPet")
        adopt(self)
        self.setFixedSize(W * SCALE, H * SCALE)
        self.brain = brain
        self.menu = None
        self.key = None
        self.frame = QImage()
        self.rest = None            # what is on the far side of a portal
        self.press = None
        self.asked = QPoint()       # where the menu is going to open
        self.wait = QTimer(self, singleShot=True, interval=TAPS, timeout=lambda: self.menu.popup(self.asked))
        self.raw = system.overhear(self, lambda kind, value: self.feel(kind, value, "fingers"))

    def present(self):
        """Draw it where it is now, or hide it."""
        b = self.brain
        if (b.state in ("home", "away") or b.scale < 0.06
                or b.state != "drag" and b.w.fullscreen(b.x, b.y - 10)):
            self.hide()
            return
        self.draw()
        self.place()
        if not self.isVisible():
            self.show()

    def place(self):
        b = self.brain
        if b.state in ("hang", "drag"):
            x, y = b.body.pivot[0] - W * SCALE / 2, b.body.pivot[1] - PIVOT * SCALE + 4  # paws on the pointer
        else:
            x, y = b.x - W * SCALE // 2, b.y - H * SCALE
        self.move(round(x), round(y - b.lift[0]))

    def draw(self):
        b = self.brain
        look = b.look()
        bits = b_icons(b)
        lean = curl = 0
        if b.state in ("hang", "drag"):
            lean = round(-math.degrees(b.body.angle) / 4) * 4
            curl = round(math.tan(max(-0.8, min(0.8, b.body.bend))) * 8) / 8
        size = round(b.scale * 16) / 16
        spin = round(b.lift[1] / 5) * 5
        cut = b.cut and (round(b.cut[0] / SCALE), b.cut[1])
        corner = round(b.x - W * SCALE // 2), round(b.y - H * SCALE - b.lift[0])        # as in place()
        veil = b.veil and QRect(round(b.veil[0]) - corner[0], round(b.veil[1]) - corner[1], round(b.veil[2]), round(b.veil[3])) & self.rect()
        key = (tuple(look.values()), bits, lean, curl, size, spin, b.state == "pounce", id(b.carry), cut, veil and veil.getRect())
        if key == self.key:
            return
        self.key = key
        img = fine.blank(W, H)
        p = QPainter(img)
        if b.state in ("hang", "drag"):
            p.save()
            p.translate(W / 2, PIVOT)
            p.rotate(lean)
            p.drawImage(-sprites.SIZE // 2 - 20, -1, sprites.bend(sprites.cat(**look), curl))
            p.restore()
        elif size < 1:
            p.save()
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            p.translate(W / 2, PAD_TOP + sprites.SIZE / 2)
            p.scale(size, size)
            p.rotate((1 - size) * 270)
            p.drawImage(-sprites.SIZE // 2, -sprites.SIZE // 2, sprites.cat(**look))
            p.restore()
        elif spin:              # over the head in the air, on the feet when dizzy
            low = {"flip": 0, "jump": 0, "pounce": 0, "rolled": 6}.get(b.state, sprites.SIZE / 2)
            p.save()
            p.translate(W / 2, PAD_TOP + sprites.SIZE / 2 + low)
            p.rotate(spin)
            p.drawImage(-sprites.SIZE // 2, round(-sprites.SIZE / 2 - low), sprites.cat(**look))
            p.restore()
        else:
            p.drawImage(PAD_X, PAD_TOP, sprites.cat(**look))
        if b.carry:
            toy = picture(b.carry.kind, b.carry.tint)
            p.drawImage(W // 2 + b.facing * 13 - toy.width() // 4, PAD_TOP + 16 - toy.height() // 6, toy)
        for name, dx, rise in bits:
            p.drawImage(PAD_X + 9 + dx, PAD_TOP - 2 - rise, sprites.icon(name))
        p.end()
        self.frame = fine.plain(img)
        self.rest = None
        if cut:                 # one part on this side of the portal, the other looks out of the next one
            at = (W // 2 + cut[0]) * SCALE
            left, right = (0, at), (at, W * SCALE)
            self.rest = _without(self.frame, *(right if cut[1] > 0 else left))
            self.frame = _without(self.frame, *(left if cut[1] > 0 else right))
        if veil:                # behind a window
            self.frame = _without(self.frame, veil.left(), veil.right() + 1, veil.top(), veil.height())
        # clicks away from the cat go to whatever is below; a small margin makes it easy to catch
        area = visible_rects(self.frame, margin=0 if veil else 8)
        if b.state == "hang":  # the pointer itself sits between the paws: catch its clicks
            area.append((self.width() // 2 - 24, PIVOT * SCALE - 28, 48, 48))
        # in mid-air it must not swallow a click; a hanging cat takes it to let go
        set_clickable(self, [] if b.state in ("pounce", "perch") else area)
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
        p.drawImage(0, 0, self.frame)

    # --- mouse ---------------------------------------------------------------
    def mousePressEvent(self, e):
        if self.brain.state == "hang":
            self.brain.let_go()
        elif self.brain.state == "perch":          # the click of the taps that brought it there
            pass
        elif e.button() == Qt.MouseButton.RightButton:
            self.asked = e.globalPosition().toPoint()
            if not system.TAPS_CLICK or not self.brain.likes["tricks"]:
                self.menu.popup(self.asked)
            elif self.wait.isActive():
                self.feel("taps", 0, "clicks")
            else:                                  # maybe the first of two taps
                self.wait.start()
        elif e.button() == Qt.MouseButton.LeftButton:
            self.press = e.globalPosition().toPoint()

    def mouseMoveEvent(self, e):
        if self.press is None:
            return
        pos = e.globalPosition().toPoint()
        if self.brain.state != "drag":
            if (pos - self.press).manhattanLength() < 6:
                return
            self.brain.grab((pos.x(), pos.y()))
        self.brain.held = (pos.x(), pos.y())

    def mouseReleaseEvent(self, e):
        if e.button() != Qt.MouseButton.LeftButton or self.press is None:
            return
        self.press = None
        if self.brain.state == "drag":
            self.brain.drop()
        else:
            self.brain.poke()

    def wheelEvent(self, e):
        moved = fingers(e)
        if moved:
            self.brain.rub(*moved, e.timestamp() / 1000)
        else:
            self.brain.stroke()
        e.accept()

    def event(self, e):
        if e.type() != QEvent.Type.NativeGesture:
            return super().event(e)
        kind = {Qt.NativeGestureType.RotateNativeGesture: "twist", Qt.NativeGestureType.ZoomNativeGesture: "pinch",
                Qt.NativeGestureType.SmartZoomNativeGesture: "taps", Qt.NativeGestureType.EndNativeGesture: "end"}.get(e.gestureType())
        if kind and not self.raw:
            self.feel(kind, e.value(), "qt")
        return True

    def feel(self, kind, value, way):
        """A gesture, whichever way we came to know of it."""
        b = self.brain
        if kind == "again":                        # maybe the second of two taps: the menu can wait
            if self.wait.isActive():
                self.wait.start()
            return
        b.heard[f"{way} {kind}"] += 1
        if kind == "twist":
            b.twist(value, time.monotonic())
        elif kind == "pinch":
            b.pinch(value, time.monotonic())
        elif kind == "taps":
            self.wait.stop()                       # no menu then
            b.hop_on()
        else:
            b.release()


def _without(img, x0, x1, top=0, high=None):
    """A copy with these columns empty, or this part of them."""
    img = img.copy()
    p = QPainter(img)
    p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear)
    p.fillRect(x0, top, x1 - x0, img.height() if high is None else high, Qt.GlobalColor.transparent)
    p.end()
    return img


class Twin(QWidget):
    """The part of the cat that has come out of the other portal already."""

    def __init__(self, pet):
        super().__init__(None, pet.windowFlags() | Qt.WindowType.WindowTransparentForInput)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setWindowTitle("PixelPet")
        adopt(self)
        self.setFixedSize(pet.size())
        self.pet = pet

    def tick(self):
        spot = self.pet.brain.twin
        if not spot or not self.pet.isVisible() or not self.pet.rest:
            return self.hide()
        self.move(round(spot[0] - self.width() / 2), round(spot[1] - self.height()))
        if not self.isVisible():
            self.show()
            self.raise_()
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
        p.drawImage(0, 0, self.pet.rest or QImage())


class Pet(Figure):
    """The cat with its settings, menu, house, toys and timer."""

    def __init__(self):
        world = World()
        super().__init__(Brain(world))
        self.world = world
        self.settings = dict(DEFAULTS)
        try:
            saved = json.loads(CONFIG.read_text())
            self.settings.update({k: v for k, v in saved.items() if k in DEFAULTS})
        except (OSError, ValueError, AttributeError):
            pass
        self.settings["focus"] = clean_focus(self.settings["focus"])
        self.applied = {}
        self.focus = Focus(self.new_phase)
        self.focus.set = self.settings["focus"]
        self.bridge = system.Bridge(self.world, self.brain)
        self.access = system.Access(self.world, self.brain)
        self.editor_link = EditorLink(self.brain, self.access)
        self.web_link = WebLink(self.world, self.brain)
        self.listener = None
        self.checked_house = False
        self.watching = (False, False, False)
        self.purrs = self.meows = False
        self.volume = 0.0           # of the purring just now
        self.last = time.monotonic()
        self.timer = QTimer(self, interval=33, timeout=self.tick)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.house = House(self)
        self.toys = Mess(self)
        self.ball = BallWindow(self)
        self.idle = system.Idle(self.brain.away_now)
        self.twin = Twin(self)
        self.portals = [portal.Portal(self.windowFlags()) for _ in range(2)]
        self.bridge.fast = lambda: self.house.carrying or bool(self.brain.ball and self.brain.ball.held)
        self.bridge.focus = self.focus
        self.bridge.panel = self.open_panel
        self.bridge.settings_now, self.bridge.move_settings = self.settings_now, self.move_settings
        self.brain.stagehand = self.stagehand
        self.bridge.music = lambda: self.listener and self.listener.report()
        self.brain.locked = system.screen_locked
        self.updates = Updates(system.package()[0], self)
        self.updates.timer.timeout.connect(self.tell_news)
        self.updates.changed.connect(self.tell_news)
        self.build_menu()

    # --- settings ------------------------------------------------------------
    def build_menu(self):
        self.menu = QMenu()
        self.info = self.menu.addAction("")
        self.info.setEnabled(False)
        self.menu.addSeparator()
        self.begin_focus = self.menu.addAction("", self.focus.start)
        self.begin_rest = self.menu.addAction("Take the break now", self.focus.noticed)
        self.end_focus = self.menu.addAction("Stop focusing", self.focus.stop)
        self.menu.addSeparator()
        self.menu.addAction("Come here", self.call_pet)
        self.menu.addAction("Play ball", lambda: self.brain.give(YARN))
        self.menu.addAction("Give it a fish", lambda: self.brain.give(FISH))
        self.spell = self.menu.addAction("Open a portal", lambda: self.brain.travel())
        self.menu.addAction("Make a mess", lambda: self.bridge.do_mess(round(250 * self.brain.much("clutter"))))
        self.sweep = self.menu.addAction("", self.brain.sweep)
        self.eaten = self.menu.addAction("", self.give_back)
        self.menu.addSeparator()
        self.take = self.menu.addAction("", self.house.pick_up)
        self.away = self.menu.addAction("Put the house away", self.house.put_away)
        self.menu.addSeparator()
        self.newer = self.menu.addAction("", self.open_news)
        self.menu.addAction("Settings…", self.open_panel)
        self.menu.addAction("Quit", QApplication.quit)
        self.menu.aboutToShow.connect(self.describe)
        self.panel = None
        self.tray = QSystemTrayIcon(self)
        self.dress(self.settings["look"])
        self.tray.setToolTip("PixelPet")
        self.tray.setContextMenu(self.menu)
        self.tray.activated.connect(
            lambda why: system.TRAY_OPENS_PANEL and why == QSystemTrayIcon.ActivationReason.Trigger and self.open_panel())
        self.tray.messageClicked.connect(lambda: self.news_shown and self.open_news())
        self.news_shown = False     # is the last message about a new version?
        self.tray.show()

    def dress(self, look):
        """Give the cat and its house these colours."""
        sprites.set_look(clean(look))
        self.key = self.house.key = None  # redraw
        icon = QIcon(QPixmap.fromImage(sprites.face(72)))
        self.tray.setIcon(icon)
        QApplication.setWindowIcon(icon)         # on a Mac also the Dock's, while the panel is open

    def open_panel(self):
        if not self.panel:
            self.panel = Panel(self)
        self.panel.show()
        system.bring_up(self.panel)

    # --- the settings as a window for the cat, and as its stage, see show.py -------------------
    def settings_now(self):
        w = self.panel
        if not w or not w.isVisible() or w.isMinimized():
            return None
        frame, inside, on = w.frameGeometry(), w.geometry(), self.brain.demo is not None
        # only in a show it may be bothered: the user is busy there
        out = dict(id=OWN, pid=self.bridge.pid, app="pixelpet", g=list(frame.getRect()), cg=list(inside.getRect()), kind="win", full=False,
                   active=w.isActiveWindow() or on, max=on and w.isMaximized(), movable=on and not w.isMaximized())
        if self.brain.demo == "elements":
            out["boxes"] = w.boxes_now()
        return out

    def move_settings(self, order):
        w = self.panel
        if not w:
            return
        if order.get("restore"):
            w.showNormal()
        else:
            w.move(w.x() + order["dx"], w.y() + order["dy"])

    def stagehand(self, what):
        """What a show needs and only we can do."""
        if what in ("ripple", "still"):
            if not self.settings["magic"]:
                system.load_ripple() if what == "ripple" else system.unload_ripple()
        elif self.panel and what == "large":
            self.was_large = self.panel.isMaximized()
            self.panel.showMaximized()
        elif self.panel and what == "small" and self.panel.isMaximized() and not self.was_large:
            self.panel.showNormal()

    def show_me(self, key):
        """The button beside a setting: the cat does it now, or stops doing it."""
        if key == "notify":
            self.news_shown = False
            self.tray.showMessage("Time for a break", "Well done. Get up, stretch, look out of the window.", self.tray.icon(), 8000)
        elif self.brain.demo == key:
            self.brain.show_over()
        else:
            self.brain.show(key)

    def open_news(self):
        self.open_panel()
        self.panel.open_page("general")

    def tell_news(self):
        """Once for each new version, and never into somebody's work or film."""
        new = self.updates.ready
        if not new or new == self.settings["told"]:
            return
        if self.panel and self.panel.isVisible() and self.panel.on_page("general"):
            self.save("told", new)
        elif self.updates.on and self.focus.phase != "focus" and not self.brain.idle and not self.world.busy():
            self.save("told", new)
            self.news_shown = True
            self.tray.showMessage(f"PixelPet {new} is out", "Click here, or open the settings, to download it.", self.tray.icon(), 8000)

    def new_look(self, look):
        self.dress(look)
        self.save("look", look)

    def set_level(self, key, level):
        self.brain.level[key] = level
        self.save("levels", dict(self.brain.level))

    def give_back(self):
        QApplication.clipboard().setText(self.access.eaten)

    def describe(self):
        word = self.access.eaten
        self.eaten.setVisible(word is not None)
        self.eaten.setText(f"Copy the word it ate: “{word}”")
        beat = self.brain.beat
        self.info.setText(self.focus_text() or (f"♪ {beat[0]:.0f} BPM" if beat else "PixelPet"))
        phase = self.focus.phase
        self.begin_focus.setVisible(phase != "focus")
        self.begin_focus.setText("Focus again" if phase else "Start focusing")
        self.begin_rest.setVisible(phase == "call")
        self.end_focus.setVisible(phase is not None)
        toys = len(self.brain.toys)
        self.sweep.setVisible(toys > 0)
        self.sweep.setText(f"Tidy up ({toys})")
        self.spell.setVisible(self.settings["magic"])
        self.take.setText("Move the house" if self.brain.house else "Place a house")
        self.away.setVisible(self.brain.house is not None)
        self.newer.setVisible(self.updates.ready is not None)
        self.newer.setText(f"PixelPet {self.updates.ready} is out…")

    def focus_text(self):
        """The timer in words, or None."""
        phase, left = self.focus.phase, self.focus.left
        minutes = f"{math.ceil(left / 60)} min left" if left is not None else "no timer"
        return {None: None, "focus": f"Focusing · {minutes}", "call": "Time for a break", "rest": f"Break · {minutes}",
                "over": "Break is over"}[phase]

    def change(self, key, on):
        self.save(key, on)
        self.apply(key)

    def save(self, key, value):
        self.settings[key] = value
        CONFIG.parent.mkdir(parents=True, exist_ok=True)
        CONFIG.write_text(json.dumps(self.settings, indent=2))

    def wants(self, key):
        """The setting as it counts now: some things stop while the user concentrates."""
        on = self.settings[key]
        if key in system.MISSING:
            return False
        if self.focus.phase == "focus":
            if key in PAUSED and key not in self.focus.set["keep"]:
                return False
            if key in ("purr", "meow") and self.focus.set["quiet"]:
                return False
        return on

    def reset(self):
        """Everything as on the first day, except the looks and the house."""
        for key, value in DEFAULTS.items():
            if key not in ("look", "house", "told"):
                self.settings[key] = value
        self.settings["focus"] = self.focus.set = clean_focus(None)
        self.settings["levels"] = {}
        self.save("volume", DEFAULTS["volume"])
        self.apply_all()

    def apply_all(self):
        """Whatever counts differently than a moment ago."""
        for key in DEFAULTS:
            if key != "house" and (key not in self.applied or self.applied[key] != self.wants(key)):
                self.apply(key)

    # --- focus ---------------------------------------------------------------
    def new_phase(self, old, new):
        b, how = self.brain, self.focus.set
        self.apply_all()
        if (old is None) != (new is None):
            self.use_idle()
        b.calm = how["mood"] if new == "focus" and how["mood"] != "usual" else None
        b.stay_home = how["home"]
        b.calling = new == "call" and how["call"]
        b.call_every = how["every"]
        b.noticed = b.housed = False
        if new == "focus":
            b.home_rest = 0
            if b.calm and b.state == "home":
                b._home("lounge", 8)
            elif b.calm and b.grounded and b.state not in ("petted", "happy"):
                b.enter("sit", 1.5)
        elif new:
            b.home_rest = 1e9                    # stays out: going in means that the next round begins
            if b.state == "home" and not b.calling:
                b.left = min(b.left, 2)
        else:
            b.home_rest = 60
        text = {"call": ("Time for a break", "Well done. Get up, stretch, look out of the window."),
                "over": ("Break is over", "Put the cat into its house to start the next round." if b.house
                         else "Start the next round from the cat's menu.")}.get(new)
        if text and how["notify"]:
            self.news_shown = False
            self.tray.showMessage(*text, self.tray.icon(), 8000)
        if new == "over" and b.grounded and not self.world.busy():
            b.say("trill")

    def tick_focus(self, now):
        b, f = self.brain, self.focus
        if b.housed:
            b.housed = b.noticed = False
            if f.phase in ("call", "rest", "over") or f.phase is None and f.set["house_starts"]:
                f.start()
        if f.phase == "call" and (b.noticed or b.idle or not f.set["call"]):
            f.noticed()
        f.step(now)
        tip = self.focus_text() or "PixelPet"
        if tip != self.tray.toolTip():
            self.tray.setToolTip(tip)

    def set_focus(self, key, value):
        self.focus.set[key] = value
        self.save("focus", self.focus.set)
        if self.focus.phase == "focus" and key in ("keep", "quiet"):
            self.apply_all()


    def apply(self, key):
        self.brain.show_over()           # gives back what it borrowed, before that is set anew
        on = self.applied[key] = self.wants(key)
        if key == "levels":
            on = on if isinstance(on, dict) else {}
            self.brain.level.clear()
            self.brain.level.update({k: v for k, v in on.items() if isinstance(v, int) and 1 <= v <= 5})
        elif key == "house":
            if on:
                self.brain.house = tuple(on)
        elif key in ("push", "hunt", "magic", "web"):
            setattr(self.brain, key, on)
            if key == "magic":
                self.use_ripple()
        elif key in GAMES:
            self.brain.likes[key] = on
            if key == "greet":
                self.use_idle()
        elif key in HABITS:
            self.brain.ways[key] = on
        elif key in MISCHIEF:
            self.brain.may[key] = on
            if key in ("elements", "typing", "eat", "typist", "beg"):
                may = self.brain.may
                need = may["elements"], may["typing"] or may["eat"] or may["typist"], may["beg"]
                if need != self.watching:
                    self.watching = need
                    self.access.use(*need)
            if key == "clutter":
                self.use_idle()
        elif key == "purr":
            self.purrs = on
        elif key == "meow":
            self.meows = on
        elif key == "updates":
            self.updates.use(on)
        elif key == "music":
            if self.listener:
                self.listener.stop()
                self.listener = None
            if on:
                self.listener = system.Listener()
                self.listener.start()

    def use_idle(self):
        """Both the mess and the welcome need to know when nobody is there."""
        self.idle.stop()
        if self.settings["clutter"] or self.settings["greet"] or self.focus.phase:
            self.idle.start()

    def use_ripple(self):
        """Bends the picture around portals."""
        if self.settings["magic"]:
            system.load_ripple()
        else:
            system.unload_ripple()

    def call_pet(self):
        x, y = self.world.cursor
        b = self.brain
        b.x, b.y = x, max(y - 20, 40)
        b.fall()

    # --- life ----------------------------------------------------------------
    def begin(self):
        if not self.bridge.start():
            print("PixelPet is already running.", file=sys.stderr)
            return False
        self.apply("house")
        self.apply_all()
        self.editor_link.start()
        self.web_link.start()
        self.timer.start()
        return True

    def end(self):
        self.timer.stop()
        self.updates.stop()
        self.idle.stop()
        self.editor_link.stop()
        self.web_link.stop()
        self.access.stop()
        system.unload_ripple()
        if self.listener:
            self.listener.stop()
        self.bridge.unload()

    def gain(self):
        """The slider as the ear takes it."""
        v = self.settings["volume"]
        return (max(0, min(100, v)) / 100) ** 2 if isinstance(v, (int, float)) else 0.09

    def cry(self, what):
        if self.gain():
            system.cry(sound(what, random.randrange(VARIANTS[what])), self.gain())

    def purr(self, dt, loud):
        """Swells and fades instead of starting and stopping."""
        if loud or self.volume:
            self.volume += (min(1, 2 * self.gain()) * loud - self.volume) * min(1, dt * (3 if loud else 5))
            if self.volume < 0.002 and not (loud and self.gain()):
                self.volume = 0.0
            system.hum(sound("purr"), self.volume)

    def tick(self):
        now = time.monotonic()
        dt, self.last = min(now - self.last, 0.1), now
        if now - self.bridge.seen > 8:  # KWin or the screens restarted, or we were suspended
            self.bridge.load()
            self.use_ripple()
            self.use_idle()
        if not self.world.ready:
            return
        if not self.checked_house:  # the screens may have changed since last time
            self.checked_house = True
            if self.brain.house:
                x, y = self.brain.house
                self.house.follow((x + self.house.width() / 2, y + sprites.HOUSE_H * SCALE / 2))
        b = self.brain
        b.night = self.settings["cap"] and not 6 <= time.localtime().tm_hour < 23 or b.demo == "cap"
        b.beat = b.pretended_beat() or (self.listener.state() if self.listener else None)
        b.noise = self.listener.tracker.noises if self.listener else 0
        self.tick_focus(now)
        b.step(dt)
        hanging = b.state in ("pounce", "hang", "drag")
        rolling = any(t.moving for t in b.toys)
        self.timer.setInterval(16 if hanging or rolling or self.house.carrying or b.portals
                               or b.state in ("flip", "fetch", "bring", "rolled", "perch", "tickled", "zoom", "jump", "fall", "cast") or b.ball and (b.ball.held or b.ball.moving) else 33)
        for slot, gate in enumerate(self.portals):
            mine = next((p[:3] for p in b.portals if p[3] == slot), None)
            gate.tick(mine, b.clock)
        if self.toys.tick():   # the cat and its house stay on top of the mess
            self.house.raise_()
            self.raise_()
        if any(b.clock - p[2] < 0.4 for p in b.portals):  # KWin puts the ripple on top a moment later
            for gate in self.portals:
                gate.raise_()
            self.raise_()
            if self.twin.isVisible():
                self.twin.raise_()
        self.editor_link.flush()
        self.web_link.flush()
        if b.want_bite:
            b.want_bite = False
            self.access.send(bite=True)
        spot = b.house
        self.house.tick(bool(spot) and not self.house.carrying and self.world.fullscreen(spot[0] + 36, spot[1] + 30))
        self.present()
        self.twin.tick()
        self.purr(dt, b.humming if self.purrs or b.demo == "purr" else 0.0)
        if b.cry:
            if self.meows or b.demo == "meow":
                self.cry(b.cry)
            b.cry = None
        self.ball.tick()
        if self.panel and (b.excuse or self.panel.showing != b.demo):
            self.panel.now_showing(b.demo, b.excuse)
            b.excuse = None


class House(QWidget):
    """The cat's house. Follows the pointer while it is being placed, then stays put."""

    PAD = 10  # room above the roof for hearts and Zs

    def __init__(self, pet):
        super().__init__(None, pet.windowFlags())
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setWindowTitle("PixelPet house")
        adopt(self)
        self.setFixedSize(sprites.HOUSE_W * SCALE, (sprites.HOUSE_H + self.PAD) * SCALE)
        self.pet = pet
        self.carrying = False
        self.press = None       # (pointer, house corner) of a left press
        self.on_cat = False
        self.key = None
        self.frame = QImage()

    @property
    def spot(self):
        return self.pet.brain.house

    def pick_up(self):
        self.before = self.spot
        self.pet.brain.ball = None      # one thing on the pointer at a time
        self.carrying = True
        self.follow(self.pet.world.cursor)

    def follow(self, pos):
        w, h = sprites.HOUSE_W * SCALE, sprites.HOUSE_H * SCALE
        s = self.pet.world.screen_at(*pos)
        self.pet.brain.house = (max(s[0], min(s[0] + s[2] - w, round(pos[0] - w / 2))),
                                max(s[1], min(s[1] + s[3] - h, round(pos[1] - h / 2))))

    def put_down(self):
        self.carrying = False
        self.pet.save("house", list(self.spot))

    def put_away(self):
        self.carrying = False
        self.pet.brain.house = None
        self.pet.save("house", None)

    def tick(self, hidden):
        if self.carrying:
            self.follow(self.pet.world.cursor)
        if not self.spot or hidden:
            self.hide()
            return
        self.draw()
        self.move(self.spot[0], self.spot[1] - self.PAD * SCALE)
        if not self.isVisible():
            self.show()
            self.pet.raise_()

    def draw(self):
        b = self.pet.brain
        look = b.look() if b.state == "home" else None
        bits = b_icons(b) if look else ()
        key = (look and tuple(look.values()), bits)
        if key == self.key:
            return
        self.key = key
        img = fine.blank(sprites.HOUSE_W, sprites.HOUSE_H + self.PAD)
        p = QPainter(img)
        p.translate(0, self.PAD)
        p.drawImage(0, 0, sprites.house(False))
        if look:
            x, y, w, h = sprites.HOUSE_DOOR
            p.save()
            p.setClipRect(x + 1, y + 1, w - 2, h - 1)
            p.drawImage(5, 2, sprites.cat(**look))
            p.restore()
        p.drawImage(0, 0, sprites.house(True))
        for name, dx, rise in bits:
            p.drawImage(16 + dx, 8 - rise * 2, sprites.icon(name))
        p.end()
        self.frame = fine.plain(img)
        set_clickable(self, visible_rects(self.frame))
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
        p.drawImage(0, 0, self.frame)

    def cat_at(self, pos):
        x, y = pos.x() / SCALE, pos.y() / SCALE - self.PAD
        dx, dy, dw, dh = sprites.HOUSE_DOOR
        return self.pet.brain.state == "home" and dx <= x < dx + dw and dy <= y < dy + dh

    def mousePressEvent(self, e):
        pos = e.globalPosition().toPoint()
        if self.carrying:
            if e.button() == Qt.MouseButton.LeftButton:
                self.put_down()
            elif self.before:
                self.pet.brain.house = self.before
                self.carrying = False
            else:
                self.put_away()
        elif e.button() == Qt.MouseButton.RightButton:
            self.pet.menu.popup(pos)
        elif e.button() == Qt.MouseButton.LeftButton:
            self.on_cat = self.cat_at(e.position())
            if self.on_cat:
                self.pet.mousePressEvent(e)
            else:
                self.press = (pos, QPoint(*self.spot))

    def mouseMoveEvent(self, e):
        if self.on_cat:
            self.pet.mouseMoveEvent(e)
        elif self.press:
            c = self.press[1] + e.globalPosition().toPoint() - self.press[0]
            self.follow((c.x() + self.width() / 2, c.y() + sprites.HOUSE_H * SCALE / 2))

    def mouseReleaseEvent(self, e):
        if self.on_cat:
            self.on_cat = False
            self.pet.mouseReleaseEvent(e)
        elif self.press:
            self.press = None
            self.put_down()

    def wheelEvent(self, e):
        if self.cat_at(e.position()) and fingers(e) != (0, 0):
            self.pet.brain.stroke()
        e.accept()


def b_icons(brain):
    """(icon, sideways offset, 0..9 pixels risen) for the hearts, notes and Zs in the air."""
    return tuple((n, int(dx), int(9 * (brain.clock - t) / 1.4)) for n, t, dx in brain.particles if t <= brain.clock)


def main():
    if sys.argv[1:2] == ["--tell"]:
        return system.tell(sys.argv[2:])
    app = QApplication(sys.argv)
    app.setApplicationName("PixelPet")
    app.setQuitOnLastWindowClosed(False)
    system.ready()
    pet = Pet()
    if not pet.begin():
        return 1
    if pet.settings["web"]:
        try:
            browsers.register()
        except OSError as e:
            print("The browsers cannot find us:", e, file=sys.stderr)
    for name in ("SIGINT", "SIGTERM", "SIGHUP"):      # Windows has no SIGHUP
        if hasattr(signal, name):
            signal.signal(getattr(signal, name), lambda *_: app.quit())
    code = app.exec()
    pet.end()
    return code


if __name__ == "__main__":
    sys.exit(main())
