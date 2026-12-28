"""Hide-and-seek: the cat slips behind a window and peeps out at its edges.

A mixin for Brain. The pet's own window is above all others, so whatever of the cat is inside `veil` is not drawn: it looks as if it were behind.
"""
import math
import random

HIDE = (300, 700)        # seconds between two games at the normal level
PEEPS = (3, 5)           # so often it looks out, and once more for every time the user finds it, up to
MOST = 9
GOOD_HIDING = 4          # found so often, it was a good game: it washes and takes a nap
SCARE = 120              # a pointer that comes this close to its head makes it duck,
START = 0.4              # after so many seconds of fright, in which a quick hand can click it
SIDES = {"gone": -36, "peep": -2, "clear": 32}       # how far out its middle is, left and right of the window
ABOVE = {"gone": -46, "peep": -15, "clear": 0}       # and its feet, above it


class Hide:
    def init_hide(self):
        self.hide_rest = random.uniform(*HIDE)
        self.nook = None           # the game: window, spot, how far out, what it does there, how often it was seen
        self.veil = None           # (x, y, width, height) that hides the cat

    # --- where ------------------------------------------------------------------
    def _nooks(self, win):
        """Places at the edges of this window, (side, where along it): side -1 left, 1 right, 0 above."""
        x, y, w, h = win["g"]
        if win["kind"] != "win" or win["full"] or win.get("max") or w < 160 or h < 130:
            return []
        s, out = self.w.screen_at(x + w / 2, y), []
        above = self.w.windows[self.w.windows.index(win) + 1:]
        seen = lambda px, py: not any(v["g"][0] <= px < v["g"][0] + v["g"][2] and v["g"][1] <= py < v["g"][1] + v["g"][3] for v in above)
        low = min(y + h, s[1] + s[3])
        for side in (-1, 1):
            edge = x if side < 0 else x + w
            if s[0] + 50 < edge < s[0] + s[2] - 50 and low - y > 75:
                foot = random.uniform(max(y, s[1]) + 72, low)
                if all(seen(edge + dx, foot - dy) for dx in (-20, 0, 20) for dy in (4, 28, 52)):
                    out.append((side, foot - y))
        if y > s[1] + 45:
            along = random.uniform(max(x, s[0]) + 40, min(x + w, s[0] + s[2]) - 40)
            if all(seen(along + dx, y + dy) for dx in (-24, 0, 24) for dy in (-26, 2)):
                out.append((0, along - x))
        return out

    def _stand(self, win, spot, out):
        """The feet of a cat that is so far out at this spot."""
        (side, along), (x, y, w, _) = spot, win["g"]
        if side == 0:
            return x + along, y - out
        return (x - out if side < 0 else x + w + out), y + along

    def _hide_and_seek(self):
        """Now and then, when somebody is there to look for it. True when it goes to hide."""
        if (not self.likes["hide"] or self.hide_rest or self.beat or self.portals or self.cursor_still > 20 or self.busy_typing(10)
                or self.w.busy()):
            return False
        found = [(win["id"], spot) for win in self.w.windows for spot in self._nooks(win)]
        found = [f for f in found if len(self._nooks(self.w.window(f[0]))) > 1]
        if not found:
            return False
        near = sorted(found, key=lambda f: math.dist(self._stand(self.w.window(f[0]), f[1], 0), (self.x, self.y)))
        self._go(("hide", *random.choice(near[:3])))
        return True

    # --- the game -----------------------------------------------------------------
    def _begin_hiding(self):
        _, wid, spot = self.mission
        self.hide_rest = random.uniform(*HIDE)
        self.nook = dict(win=wid, spot=spot, out=self._reach(spot)["clear"], does="in", peeps=random.randint(*PEEPS), seen=0, caught=False)
        self.enter("hide")
        self.veil = tuple(self.w.window(wid)["g"])

    @staticmethod
    def _reach(spot):
        return SIDES if spot[0] else ABOVE

    def _does(self, what, secs=0.0):
        self.nook["does"], self.left, self.age = what, secs, 0.0

    def _hide(self, dt):
        n = self.nook
        win = self.w.window(n["win"])
        if not win or win["full"] or win.get("max") or not self.likes["hide"] or self.w.busy():       # nothing to hide behind any more
            self.emit("bang")
            self.shaken = 0.9
            return self.lose_ground()
        self.veil = tuple(win["g"])
        reach, does = self._reach(n["spot"]), n["does"]
        side = n["spot"][0]
        aim, speed = {"in": (reach["gone"], 75), "dark": (reach["gone"], 400), "duck": (reach["gone"], 420), "back": (reach["gone"], 70),
                      "out": (reach["clear"], 85)}.get(does, (reach["peep"], 90))
        if does == "peep" and self.age < 0.9:                # first only the ears, or an eye
            aim = reach["gone"] + 0.45 * (reach["peep"] - reach["gone"])
        step = speed * dt
        n["out"] += max(-step, min(step, aim - n["out"]))
        there = abs(aim - n["out"]) < 0.01
        self.x, self.y = self._stand(win, n["spot"], n["out"])
        if side:
            self.facing = -side if does in ("in", "back") else side
        elif does == "peep":
            self.facing = 1 if self.w.cursor[0] > self.x else -1
        if does == "peep":
            if self.age > 0.3 and self.cursor_still < 0.3 and self._head_distance() < SCARE:
                n["seen"] += 1
                n["peeps"] = min(n["peeps"] + 1, MOST - n["seen"])
                self.leave_alone(30)
                self._does("start", START)
            elif self.left <= 0:
                self._does("back")
        elif does == "start" and self.left <= 0:
            self._does("duck")
        elif does in ("in", "duck", "back") and there:
            self._does("dark", random.uniform(1.0, 2.6))
        elif does == "dark" and self.left <= 0:
            self._look_out(win)
        elif does == "out" and there:
            self._come_out(win)

    def _head_distance(self):
        side = self.nook["spot"][0]
        return math.dist(self.w.cursor, (self.x + side * 12, self.y - 38))

    def _look_out(self, win):
        """Somewhere else, if there is a place, and not right under the pointer."""
        n, spots = self.nook, self._nooks(win)
        if not spots:                                       # another window covers it all: wait a little, then give up
            n["peeps"] -= 1
            if n["peeps"] < 0:
                return self._come_out(win)
            return self._does("dark", 2)
        far = [s for s in spots if math.dist(self.w.cursor, self._stand(win, s, 0)) > SCARE + 60] or spots
        n["spot"] = random.choice([s for s in far if s[0] != n["spot"][0]] or far)
        n["out"] = self._reach(n["spot"])["gone"]
        self.x, self.y = self._stand(win, n["spot"], n["out"])
        n["peeps"] -= 1
        self._does("peep", random.uniform(2.5, 5)) if n["peeps"] >= 0 else self._does("out")

    def _come_out(self, win):
        n = self.nook
        top = n["spot"][0] == 0 and self.w.ledge(n["win"], self.x)
        if top:
            self.free = False                                # on the edge now, and goes where the window goes
            self.land(top)
        else:
            self.lose_ground()
        if not self.grounded or not n["seen"] and not n["caught"]:
            return
        self._hearts(min(3, n["seen"] + n["caught"]))        # that was fun
        self.say("trill")
        if n["seen"] >= GOOD_HIDING:
            self.wind_down("paw", "chest")
        self.enter("happy", 2)

    def found(self):
        """A click on what looks out."""
        self.nook["caught"] = True
        self.emit("heart")
        self.say("mew")
        if self.nook["does"] != "out":
            self._does("out")

    # --- how it looks ----------------------------------------------------------------
    def _hide_look(self):
        """pose, eyes, frame"""
        does, side = self.nook["does"], self.nook["spot"][0]
        if does == "peep":
            return "sit", self._blink_look(self._gaze(5000)), int(self.clock * 1.5)
        if side and does in ("in", "back", "out"):
            return "walk", "happy" if self.nook["caught"] else "open", int(self.clock * 9)
        return "sit", "wide" if does in ("start", "duck") else "open", 0

    def _hide_tilt(self):
        """Leans round the corner, in degrees."""
        side = self.nook["spot"][0]
        if not side or self.nook["does"] not in ("peep", "start", "duck"):
            return 0.0
        far = (self.nook["out"] - SIDES["gone"]) / (SIDES["peep"] - SIDES["gone"])
        return side * 20 * max(0.0, min(1.0, far))
