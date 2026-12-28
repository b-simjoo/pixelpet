"""Opt-in naughtiness: roaming anywhere, bothering windows, text and controls.

A mixin for Brain. It only decides; pet.py carries out .command and .want_bite.
"""
import math
import random

from world import Ledge

GATE = 34                # the middle of a portal is this far above the feet of who walks through

MISSIONS = ("roam", "yank", "tug", "shove", "block", "movie", "typist", "beg")
OPTIONS = ("roam", "shrink", "tug", "typing", "eat", "elements", "clutter", "typist", "beg")
AMOUNTS = (0.25, 0.5, 1.0, 2.0, 4.0)   # how much naughtier than normal, for levels 1 to 5
PAUSE = {"shrink": (120, 300), "tug": (50, 130), "push": (50, 130),
         "typist": (60, 180), "beg": (150, 400)}  # seconds, at the normal level
SCROLLS, SCROLL_FOR = 4, 0.7     # so many moves of the wheel over so many seconds are scrolling
UNDER = 26               # the pointer is this far above the feet of a cat that wants to be petted
ENOUGH = 9               # seconds of petting it steals from somebody who wanted to scroll


class Mischief:
    def init_mischief(self):
        self.may = dict.fromkeys(OPTIONS, False)
        self.free = False          # standing on the picture itself, not on a ledge
        self.mission = None
        self.level = {}            # option -> 1..5; 3 when missing
        self.pause = dict.fromkeys(PAUSE, 25.0)  # seconds before the next prank of each kind
        self.shooed = 0.0          # the user chased the cat away from the text
        self.block_rest = 0.0      # seconds before bothering the typist again
        self.eat_rest = 45.0       # seconds before the next word is in danger
        self.caret = None          # (x, y, height) on screen
        self.keys = []             # when text was last typed
        self.want_bite = False     # ask for the word before the caret
        self.chomped = -9.0
        self.stuck = 0.0
        self.scrolls = []          # when the user scrolled lately
        self.begged = None         # under the wheel, or on its way there: since when, or since when it is petted
        self.off_until = -9.0      # it hurries out of the way: neither wheel nor click hold it up
        self.web = True            # allowed to live in web pages
        self.movie_rest = 0.0      # seconds before watching the next film
        self.ed_open = False       # the VS Code extension is connected
        self.ed_keys = []          # when something was typed there
        self.ed_orders = []        # what to tell the extension: enter | leave | eat

    def much(self, key):
        """How much of a prank the user wants: 1 is normal. Pauses run this much faster."""
        return AMOUNTS[max(1, min(5, self.level.get(key, 3))) - 1]

    def _tick_pauses(self, dt):
        for key in self.pause:
            self.pause[key] = max(0, self.pause[key] - dt * self.much(key))
        self.block_rest = max(0, self.block_rest - dt * self.much("typing"))
        self.eat_rest = max(0, self.eat_rest - dt * self.much("eat"))
        self.shooed = max(0, self.shooed - dt)
        self.movie_rest = max(0, self.movie_rest - dt)

    # --- input ---------------------------------------------------------------
    def typed(self, caret):
        self.caret = caret
        self.keys = [k for k in self.keys if self.clock - k < 3] + [self.clock]
        self.pressed()

    def ed_typed(self):
        self.ed_keys = [k for k in self.ed_keys if self.clock - k < 3] + [self.clock]
        self.pressed()

    def scrolled(self, win):
        """What lies in this window was scrolled. It counts if the pointer is there, and somebody holds it."""
        if win and self.cursor_still < 60 and self.w.top_at(*self.w.cursor) == win["id"]:
            self.scrolls = [t for t in self.scrolls if self.clock - t < 3] + [self.clock]

    def ate(self):
        self.emit("heart")

    def nudge(self, wid, dx=0.0, dy=0.0, restore=False):
        """Collect window moves until KWin asks for them."""
        c = self.command
        if not c or c["id"] != wid:
            c = self.command = {"id": wid, "dx": 0.0, "dy": 0.0}
        c["dx"] += dx
        c["dy"] += dy
        if restore:
            c["restore"] = True

    def take_command(self):
        c = self.command
        self.command = None
        if c:  # whole pixels now, the rest next time
            fx, fy = c["dx"] - round(c["dx"]), c["dy"] - round(c["dy"])
            c["dx"], c["dy"] = round(c["dx"]), round(c["dy"])
            if not c.get("restore") and (fx or fy):
                self.command = {"id": c["id"], "dx": fx, "dy": fy}
        return c

    # --- choosing --------------------------------------------------------------
    def busy_typing(self, secs):
        """Something was typed in the last so many seconds."""
        return self.clock - self.press_at < secs

    def _watch_typist(self):
        """Now and then it sits down beside the text and types along."""
        busy = self._typing_now() or len(self.ed_keys) >= 6 and self.clock - self.ed_keys[-1] < 1.5
        if (not busy or not self.may["typist"] or self.pause["typist"] or self.shooed or self.portals or self.w.busy()
                or self.state in ("petted", "happy", "stalk")):
            return False
        seat = self._typist_seat()
        if not seat:
            return False
        self._go(("typist", *seat), quick=True)
        return True

    def _typist_seat(self):
        """At the side of the window that is typed in, level with the text but not on it."""
        win = next((w for w in self.w.windows if w["active"] and w["kind"] == "win"), None)
        if not win:
            return None
        x, y, w, h = win["g"]
        s = self.w.screen_at(x + w / 2, y + h / 2)
        caret = self.caret if self._typing_now() else None
        level = min(y + h - 6, caret[1] + caret[2] + 24) if caret else y + h * 0.75
        text = caret[0] if caret else x + w * 0.4
        right, left = x + w, x
        spots = [right + 32 if right + 64 < s[0] + s[2] else right - 44, left - 32 if left - 64 > s[0] else left + 44]
        spot = spots[0] if abs(spots[0] - text) > 130 else spots[1]
        return win["id"], spot - x, level - y, text - x

    # --- under the wheel ---------------------------------------------------------------
    def _want_wheel(self):
        """The user scrolls: why not pet the cat instead?"""
        s = self.scrolls
        if (not self.may["beg"] or self.pause["beg"] or len(s) < SCROLLS or self.clock - s[-1] > 0.6 or s[-1] - s[0] < SCROLL_FOR
                or self.portals or self.shooed or self.w.busy() or self._prey_distance() < 60 or self.busy_typing(3)
                or self.state not in ("sit", "walk", "look", "loaf", "roam", "groom")):
            return False
        self.pause["beg"] = random.uniform(*PAUSE["beg"])
        self.begged = self.clock
        self.leave_alone()
        self._go(("beg",), quick=True)
        return True

    @property
    def scrolled_over(self):
        """The wheel over the cat was meant for the page: it takes that for petting, however rude."""
        return self.begged is not None or self.clock < self.off_until

    def _sated(self):
        """True when it leaves the place under the wheel, which it has had for long enough."""
        if self.begged is None:
            return False
        if self.state not in ("petted", "happy", "beg", "roam") or self.state == "roam" and self.mission[0] != "beg":
            self.begged = None                     # something else came up
        elif self.state in ("petted", "happy") and (self.left <= 0 or self.clock - self.begged > ENOUGH or self._prey_distance() > 70):
            self._off_the_wheel()
            return True
        return False

    def _off_the_wheel(self):
        self.begged, self.off_until = None, self.clock + 1.5
        self.pause["beg"] = max(self.pause["beg"], PAUSE["beg"][0])
        self._go(self._seat(clear=150)) if self.may["roam"] else self.fall(random.choice((-120, 120)), -160)

    def _typing_now(self):
        return len(self.keys) >= 6 and self.clock - self.keys[-1] < 1.5

    def _bother_typist(self):
        eat = self.may["eat"] and not self.eat_rest
        if self.block_rest and not eat or self.shooed or not (self.may["typing"] or eat) or not self._typing_now() or self.w.busy():
            return False
        if self.state in ("petted", "happy") or not self.caret:
            return False
        self._go(("type",), quick=True)
        return True

    # --- in a web page (web.py) -----------------------------------------------------
    def _movie_time(self):
        if (not self.web or self.movie_rest or self.state not in ("sit", "walk", "look", "loaf") or self.portals
                or self.w.busy() or not self.w.video()):
            return False
        self._go(("movie",))
        return True

    def _cling(self, ledge):
        """The thing it sat on was scrolled away over the top of the page: hold on to the edge for a moment."""
        page = self.w.page()
        if (not self.web or not page or not (ledge or "").startswith("web") or self.w.web["moved"] >= 0
                or self.y + self.w.web["moved"] > page[1] + 4):
            return False
        self.goal = self.after = None
        self.free, self.ledge, self.owner = True, None, None
        self.y = page[1] + 50
        self.enter("cling", random.uniform(1.4, 2.6))
        self.emit("bang")
        return True

    # --- inside VS Code -----------------------------------------------------------
    def _visit_editor(self):
        """Dive into the editor; the extension shows the cat there meanwhile."""
        eat = self.may["eat"] and not self.eat_rest
        busy_typing = len(self.ed_keys) >= 6 and self.clock - self.ed_keys[-1] < 1.5
        if (not self.ed_open or not busy_typing or self.block_rest and not eat or self.shooed or self.portals or self.w.busy()
                or not (self.may["typing"] or eat) or self.state in ("petted", "happy")):
            return False
        self.dive("away")
        return True

    def _away(self, dt):
        if (self.left <= 0 or not self.ed_open or self.clock - self.ed_keys[-1] > 6
                or not (self.may["typing"] or self.may["eat"])):
            return self.come_back()
        if self.may["eat"] and not self.eat_rest and self.age > 3 and self.clock - self.ed_keys[-1] < 1:
            self.eat_rest = random.uniform(180, 420)
            self.ed_orders.append("eat")

    def come_back(self, rest=None):
        """Out of the editor, onto the window it is in."""
        if self.state != "away":
            return
        self.block_rest = random.uniform(90, 240)
        self.shooed = rest or 0
        win = next((w for w in self.w.windows if w["active"] and w["kind"] == "win"), None)
        x, y = self.x, self.y
        if win:
            gx, gy, gw, gh = win["g"]
            x, y = gx + gw * random.uniform(0.3, 0.7), gy + gh * 0.4
        self.x, self.y = x, y
        self.trip = dict(then=None, floor=y, out=(x, y - GATE), walk=True)
        self.enter("emerge")
        self.age, self.scale = -0.5, 0.0       # the portal opens first
        if self.magic:
            self._open(*self.trip["out"])

    def _misbehave(self):
        # a cat that walks anywhere is seldom on the floor before a window that reaches down to it, where the others push
        ready = {k for k, left in self.pause.items() if not left and (self.push and self.may["roam"] if k == "push" else self.may[k])}
        if not ready or self.w.busy():
            return False
        ideas = []
        for win in self.w.windows:
            if win["kind"] != "win":
                continue
            wid, (x, y, w, h) = win["id"], win["g"]
            if "shrink" in ready and win.get("max"):
                f = random.uniform(0.3, 0.7)
                if self.w.top_at(x + w * f, y + 12) == wid:
                    ideas.append(("shrink", wid, f))
            if "tug" in ready and win.get("movable"):
                for side in (-1, 1):
                    if self._tug_room(win, side) > 80 and self.w.top_at(x + 6 if side < 0 else x + w - 6, y + 14) == wid:
                        ideas.append(("tug", wid, side))
            if "push" in ready and win.get("movable"):
                for side in (-1, 1):
                    edge, low = x + 6 if side < 0 else x + w - 6, self._low(win) - 14
                    if self._tug_room(win, -side) > 80 and self._beside(win, side) and self.w.top_at(edge, low) == wid:
                        ideas.append(("push", wid, side))
        if not ideas:
            return False
        self._go(random.choice(ideas), quick=True)
        return True

    def _tug_room(self, win, side):
        """How far this window may be pulled and still be easy to reach."""
        x, y, w, h = win["g"]
        s = self.w.screen_at(x + w / 2, y)
        if side < 0:
            return min(x - s[0] - 45, x + 0.7 * w - s[0])
        return min(s[0] + s[2] - x - w - 45, s[0] + s[2] - x - 0.3 * w)

    def _beside(self, win, side):
        """Is there room for the cat on this side of the window?"""
        x, _, w, _ = win["g"]
        s = self.w.screen_at(x + w / 2, win["g"][1])
        return x - s[0] > 60 if side < 0 else s[0] + s[2] - x - w > 60

    def _low(self, win):
        """Where the feet are that push it: at its lower edge, or on the floor."""
        x, y, w, h = win["g"]
        s = self.w.screen_at(x + w / 2, y)
        return min(y + h, s[1] + s[3])

    def _spot(self):
        s = self.w.screen_at(self.x, self.y)
        return ("spot", random.uniform(s[0] + 40, s[0] + s[2] - 40), random.uniform(s[1] + 70, s[1] + s[3] - 10))

    def _go(self, mission, quick=False):
        self.goal = self.after = None
        self.mission = mission
        aim = self._aim()
        if aim and quick and self.magic and not self.spell and math.dist(aim, (self.x, self.y)) > 350:
            if self.travel([(Ledge("free", "free", aim[1], aim[0], aim[0]), aim[0])], then=mission):
                return
        self.free = True
        self.ledge = self.owner = None
        self.enter("roam", 14)

    def _decide_free(self):
        if self.state == "sleep" and self.cursor_still < 60:
            return self.enter("stretch", 2.6)
        self.wander = False
        if self.cursor_still > 60 and self.state != "stretch" and random.random() < 0.4:
            return self._to_sleep(20)
        if self.may["roam"] and random.random() < 0.75 ** (1 / self.much("roam")):
            return self._go(self._spot())
        self._go(self._seat()) if self.may["roam"] else self.fall()

    def _seat(self, clear=0):
        """A place on some edge nearby to walk to and settle on, at least so far from the pointer."""
        near = []
        for p in self.w.ledges:
            x = max(p.x0 + 10, min(p.x1 - 10, self.x + random.uniform(-150, 150)))
            if p.x1 - p.x0 > 40 and p.y >= self.w.screen_at(x, p.y)[1] + 40 and math.dist((x, p.y - 25), self.w.cursor) >= clear:
                near.append((math.dist((x, p.y), (self.x, self.y)), p.id, x))
        return ("seat", *random.choice(sorted(near)[:3])[1:]) if near else self._spot()

    def lose_ground(self, vx=0.0, vy=0.0):
        """Nothing under the feet any more. A cat that may walk anywhere stays where it is; any other falls."""
        if not self.may["roam"]:
            return self.fall(vx, vy)
        self.goal = self.after = self.wall = self.surf = None
        self.vx = self.vy = 0.0
        s = self.w.screen_at(self.x, self.y)
        self.x, self.y = max(s[0] + 16, min(s[0] + s[2] - 16, self.x)), max(s[1] + 40, min(s[1] + s[3], self.y))
        self.enter("sit", random.uniform(2, 5))
        self.free, self.ledge, self.owner = True, None, None

    # --- doing -------------------------------------------------------------------
    def _aim(self):
        """Where the cat's feet should go for the current mission; None if it is off."""
        aim = self._target()
        if not aim:
            return None
        s = self.w.screen_at(*aim)
        return (max(s[0] + 16, min(s[0] + s[2] - 16, aim[0])), max(s[1] + 40, min(s[1] + s[3], aim[1])))

    def _target(self):
        kind = self.mission[0]
        if kind == "spot":
            return self.mission[1:]
        if kind == "seat":
            p = self.w.ledge(self.mission[1], self.mission[2])
            return p and (self.mission[2], p.y)
        if kind == "prowl":                      # a leap away from the pointer
            cx, cy = self.w.cursor
            side = -1 if self.x < cx else 1
            return cx + side * 130, cy + 60
        if kind == "beg":
            if self.state == "beg":
                return self.x, self.y
            return (self.w.cursor[0], self.w.cursor[1] + UNDER) if self.clock - self.scrolls[-1] < 6 else None
        if kind == "hide":
            win = self.w.window(self.mission[1])
            return self._stand(win, self.mission[2], self._reach(self.mission[2])["clear"]) if win and not win.get("max") else None
        if kind == "typist":
            win = self.w.window(self.mission[1])
            if not win or not win["active"]:
                return None
            return win["g"][0] + self.mission[2], win["g"][1] + self.mission[3]
        if kind == "type":
            if not self.caret or not self.keys or self.clock - self.keys[-1] > 3:
                return None
            x, y, h = self.caret
            return x - 14, y + h / 2 + 22
        if kind == "movie":
            box = self.w.video()
            if not box:
                return None
            x, y, w, h = box
            s = self.w.screen_at(x + w / 2, y + h / 2)
            if x + w + 60 < s[0] + s[2]:
                return x + w + 32, y + h
            return (x - 32 if x - 60 > s[0] else x + w - 40), y + h
        win = self.w.window(self.mission[1])
        if not win:
            return None
        x, y, w, h = win["g"]
        if kind == "shrink":
            return (x + w * self.mission[2], y + 54) if win.get("max") else None
        if not win.get("movable"):
            return None
        if kind == "push":
            return (x - 24 if self.mission[2] < 0 else x + w + 24), self._low(win)
        return (x - 20 if self.mission[2] < 0 else x + w + 20), y + 42

    def _finish(self):
        if self.mission[0] == "beg":
            return self._off_the_wheel()
        if self.mission[0] == "type":
            self.block_rest = random.uniform(90, 240)
        elif self.mission[0] == "movie":
            self.movie_rest = random.uniform(120, 300)
        elif self.mission[0] == "hide":
            self.hide_rest = 60.0
        elif self.mission[0] not in ("spot", "seat", "prowl"):
            key = self.mission[0]
            self.pause[key] = random.uniform(*PAUSE[key])
        if self.may["roam"]:
            self.enter("sit", random.uniform(2, 5))
        else:
            self.fall(0, -80)

    def _mission(self, dt):
        aim = self._aim()
        kind = self.mission[0]
        allowed = {"spot": self.may["roam"], "seat": self.may["roam"], "type": self.may["typing"] or self.may["eat"],
                   "movie": self.web, "prowl": self.hunt, "push": self.push, "hide": self.likes["hide"]}.get(kind, self.may.get(kind))
        if not aim or not allowed or self.w.busy():
            return self._finish()
        if self.state == "roam":
            dx, dy = aim[0] - self.x, aim[1] - self.y
            d = math.hypot(dx, dy)
            if kind == "prowl" and self._prey_distance() < 170:
                return self._stalk_now() if self.cursor_still < 5 else self.enter("look", 3)
            step = {"spot": 60 * self.pace, "seat": 60 * self.pace, "type": 300, "prowl": 150, "beg": 260}.get(kind, 170) * dt
            if self.clock < self.off_until:
                step = 260 * dt
            if abs(dx) > 3:
                self.facing = 1 if dx > 0 else -1
            if d > step:
                self.x += dx / d * step
                self.y += dy / d * step
                if self.left <= 0:
                    self._finish()
                return
            self.x, self.y = aim
            self.stuck = 0.0
            if kind == "spot":
                self.enter("sit", random.uniform(3, 9) / self.much("roam") ** 0.5)
            elif kind == "seat":
                self.land(self.w.ledge(self.mission[1], self.mission[2]))
                self.enter("sit", random.uniform(3, 9) / self.much("roam") ** 0.5)
            elif kind == "type":
                self.enter("block", random.uniform(8, 16) * self.much("typing") ** 0.5)
            elif kind == "movie":
                self.enter("movie", random.uniform(180, 480))
            elif kind == "prowl":
                self._stalk_now() if self.cursor_still < 5 else self.enter("look", 3)
            elif kind == "typist":
                self.facing = 1 if self.mission[4] > self.mission[2] else -1
                self.enter("typist", random.uniform(25, 60) * self.much("typist") ** 0.5)
            elif kind == "beg":
                self.say("mew")
                self.enter("beg", random.uniform(5, 8))
            elif kind == "hide":
                self._begin_hiding()
            elif kind == "shrink":
                self.enter("yank", 1.5)
            elif kind == "push":
                self.facing = -self.mission[2]
                self.enter("shove", random.uniform(1.5, 3.5) * self.much("push") ** 0.5)
            else:
                self.facing = -self.mission[2]       # teeth in the window, walking backwards
                self.enter("tug", random.uniform(2, 5) * self.much("tug") ** 0.5)
        elif self.state == "beg":
            if self.left <= 0 or self._prey_distance() > 60:
                self._finish()
        elif self.state == "movie":
            self.x, self.y = aim
            box = self.w.video()
            self.facing = 1 if box[0] + box[2] / 2 > self.x else -1
            if self.left <= 0:
                self._finish()
        elif self.state == "typist":
            self.x, self.y = aim
            if self.left <= 0 or not self.busy_typing(5):
                self._finish()
        elif self.state == "yank":
            self.x, self.y = aim[0], aim[1] + 3 * abs(math.sin(self.age * 16))
            if self.left <= 0:
                self.nudge(self.mission[1], restore=True)
                self.emit("bang")
                self.pause["shrink"] = random.uniform(*PAUSE["shrink"])
                self.lose_ground(0, -60)
        elif self.state in ("tug", "shove"):
            win = self.w.window(self.mission[1])
            side = self.mission[2] if self.state == "tug" else -self.mission[2]
            self.stuck = self.stuck + dt if math.dist(aim, (self.x, self.y)) < 0.5 else 0.0
            self.x, self.y = aim
            if self.left <= 0 or self._tug_room(win, side) < 5 or self.stuck > 1.2:
                return self._finish()
            pull = 55 + 35 * math.sin(self.age * 9) if self.state == "tug" else 40      # in jerks
            self.nudge(win["id"], side * pull * dt)
        elif self.state == "block":
            dx, dy = aim[0] - self.x, aim[1] - self.y
            k = min(1, dt * 9)
            self.x, self.y = self.x + dx * k, self.y + dy * k
            if self.may["eat"] and not self.demo and not self.eat_rest and self.age > 1.5 and self.clock - self.keys[-1] < 1:
                self.want_bite = True
                self.chomped = self.clock
                self.eat_rest = random.uniform(180, 420)
                if not self.may["typing"]:
                    self.left = 1.5
            if self.left <= 0:
                self._finish()
