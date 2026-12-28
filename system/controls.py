"""What a running pet can be asked to do from outside. Shared by the bridges of all systems."""
import json
import os
import time

from PyQt6.QtCore import QCoreApplication, QTimer
from PyQt6.QtNetwork import QSslSocket

from play import FISH, YARN
from show import OWN
from version import VERSION

COMMANDS = ("status", "portal", "mess", "toss", "look", "focus", "settings", "quit")


def source(here):
    """package() for a pet that runs from its source."""
    return ("PixelPet-{}-source.tar.gz", "Or bring your copy up to date with “git pull”, then quit the cat and start it again." if (here / ".git").exists()
            else "Quit the cat, unpack the file and start pet.py in there.", False)


class Controls:
    def set_up(self, world, brain):
        self.world, self.brain = world, brain
        self.seen = time.monotonic()    # when the system last told us about its windows
        self.pid = os.getpid()
        self.focus = None               # the timer, see focus.py
        self.panel = lambda: None       # opens the settings
        self.music = lambda: None
        self.fast = lambda: False       # someone else needs the pointer to be smooth
        self.settings_now = lambda: None        # the settings window as one of the windows, or None while it is closed
        self.move_settings = lambda order: None

    def feed(self, data):
        """New window geometry; the answer may move a window and says how soon to report again."""
        self.seen = time.monotonic()
        data["w"] = self.with_settings(data["w"])
        self.world.update(data)
        reply = self.brain.take_command() or {}
        if reply.get("id") == OWN:          # we can do that ourselves, on every system
            self.move_settings(reply)
            reply = {}
        reply["tick"] = 16 if self.fast() or self.brain.state in ("stalk", "pounce", "hang", "tug", "push", "shove") else 50
        return reply

    def with_settings(self, wins):
        """Our own windows are the cat and its things and do not count, except the settings: these are a window like any other."""
        own, others = self.settings_now(), [w for w in wins if w["pid"] != self.pid]
        if not own:
            return others
        x, y, w, h = own["g"]
        off = lambda v: max(abs(v["g"][0] + v["g"][2] / 2 - x - w / 2), abs(v["g"][1] + v["g"][3] / 2 - y - h / 2), abs(v["g"][2] - w), abs(v["g"][3] - h))
        same = min((v for v in wins if v["pid"] == self.pid), key=off, default=None)
        if same and off(same) < 70:         # what the system says counts: frames, and which one is above
            at = sum(v["pid"] != self.pid for v in wins[:wins.index(same)])
            own.update(g=same["g"], cg=same["cg"])
        elif own["active"]:
            at = max((i + 1 for i, v in enumerate(others) if v["kind"] == "win"), default=0)
        else:
            return others
        return [*others[:at], own, *others[at:]]

    # where there is no D-Bus: self.server is a QLocalServer, one JSON list per line in, one answer per line out
    def accept(self):
        while self.server.hasPendingConnections():
            link = self.server.nextPendingConnection()
            link.readyRead.connect(lambda k=link: self.answer(k))
            link.disconnected.connect(lambda k=link: (self.answer(k), k.deleteLater()))
            self.answer(link)               # it may have asked, or even gone, before we listened

    def answer(self, link):
        while link.canReadLine():
            try:
                name, *args = json.loads(bytes(link.readLine()))
                if name not in COMMANDS:
                    raise ValueError("known: " + ", ".join(COMMANDS))
                reply = getattr(self, "do_" + name)(*args)
            except (ValueError, TypeError) as e:
                reply = f"error: {e}"
            if link.state() == link.LocalSocketState.ConnectedState:
                link.write((json.dumps(reply) + "\n").encode())

    def do_settings(self):
        """Open the settings."""
        self.panel()

    def do_quit(self):
        """End, as the menu does. The installer for Windows asks for it."""
        QTimer.singleShot(200, QCoreApplication.quit)      # after the answer

    def do_portal(self):
        """Open a portal now, as the menu does."""
        return self.brain.travel()

    def do_mess(self, toys):
        """Bring this many toys now; 0 cleans up."""
        if toys > 0:
            self.brain.binge = min(toys, 2000)
        else:
            self.brain.sweep()

    def do_focus(self, on):
        """Start a round of focus now, or stop; the menu does the same."""
        self.focus.start() if on else self.focus.stop()

    def do_toss(self, what, vx, vy):
        """Throw a "ball" or a "fish" from the pointer."""
        self.brain.give(FISH if what == "fish" else YARN)
        self.brain.throw_ball(vx, vy)

    def do_look(self):
        """The world as the pet sees it: geometry only."""
        w = self.world
        return json.dumps({"screens": w.screens, "cursor": w.cursor, "windows": w.windows,
                           "ledges": [[p.id, p.kind, p.y, p.x0, p.x1] for p in w.ledges]})

    def do_status(self):
        b = self.brain
        return json.dumps({"state": b.state, "x": round(b.x), "y": round(b.y), "ledge": b.ledge,
                           "ledges": len(self.world.ledges), "elements": len(self.world.elements),
                           "portals": [[round(p[0]), round(p[1]), round(b.clock - p[2], 2)] for p in b.portals],
                           "focus": self.focus and self.focus.phase and [self.focus.phase, self.focus.left and round(self.focus.left)],
                           "version": VERSION, "https": QSslSocket.supportsSsl(), "idle": b.idle, "toys": len(b.toys),
                           "web": self.world.web and {"boxes": len(self.world.web["boxes"]), "video": bool(self.world.web["video"])},
                           "touch": {"speed": round(b.speed), "fur": round(b.fur), "flips": len(b.flips), "grip": b.grip, "heard": dict(b.heard)},
                           "ball": b.ball and [round(b.ball.x), round(b.ball.y),
                                               "held" if b.ball.held else "mouth" if b.ball.mouth else "free"],
                           "bpm": b.beat and round(b.beat[0], 1), "beats": b.beats, "music": self.music()})
