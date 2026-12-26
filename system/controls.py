"""What a running pet can be asked to do from outside. Shared by the bridges of all systems."""
import json
import os
import time

from play import FISH, YARN

COMMANDS = ("status", "portal", "mess", "quarrel", "toss", "look")


class Controls:
    def set_up(self, world, brain):
        self.world, self.brain = world, brain
        self.seen = time.monotonic()    # when the system last told us about its windows
        self.pid = os.getpid()
        self.others = lambda: []
        self.feud = lambda: None
        self.fight = lambda: False
        self.panel = lambda: None       # opens the settings
        self.music = lambda: None
        self.fast = lambda: False       # someone else needs the pointer to be smooth

    def feed(self, data):
        """New window geometry; the answer may move a window and says how soon to report again."""
        self.seen = time.monotonic()
        data["w"] = [w for w in data["w"] if w["pid"] != self.pid]
        self.world.update(data)
        reply = self.brain.take_command() or {}
        reply["tick"] = 16 if self.fast() or self.brain.state in ("stalk", "pounce", "hang", "tug", "push") else 50
        return reply

    def do_portal(self):
        """Open a portal now, as the menu does."""
        return self.brain.travel()

    def do_mess(self, toys):
        """Bring this many toys now; 0 cleans up."""
        if toys > 0:
            self.brain.binge = min(toys, 2000)
        else:
            self.brain.sweep()

    def do_quarrel(self):
        """Make the animals fight now."""
        return self.fight()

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
                           "others": {a.kind: [a.state, round(a.x), round(a.y)] for a in self.others()},
                           "feud": self.feud(), "idle": b.idle, "toys": len(b.toys),
                           "web": self.world.web and {"boxes": len(self.world.web["boxes"]), "video": bool(self.world.web["video"])},
                           "touch": {"speed": round(b.speed), "fur": round(b.fur), "flips": len(b.flips), "grip": b.grip, "heard": dict(b.heard)},
                           "ball": b.ball and [round(b.ball.x), round(b.ball.y),
                                               "held" if b.ball.held else "mouth" if b.ball.mouth else "free"],
                           "bpm": b.beat and round(b.beat[0], 1), "beats": b.beats, "move": b.move, "mood": b.beat and b.beat[3] and [round(v, 2) for v in b.beat[3]], "music": self.music()})
