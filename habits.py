"""What makes it a cat: washing, kneading its bed, sudden dashes, long naps, slow blinks, rubbing against the
pointer, and watching the user type.

A mixin for Brain. Each habit is an option in OPTIONS with its own amount, see mischief.AMOUNTS.
"""
import math
import random

OPTIONS = ("sleep", "groom", "knead", "zoom", "bunt", "clumsy")
OWN = ("groom", "knead", "zoom", "bunt", "rear")          # states of this file
ZOOM = (600, 1500)       # seconds between two dashes at the normal level
WASH = (60, 170)
BATH = {                 # from top to bottom, as cats do: place -> the ways it can be seen doing that
    "paw": ("paw", "side paw"), "ear": ("ear",), "chest": ("side chest", "chest"),
    "flank": ("back flank", "side flank", "flank"), "leg": ("side leg", "back leg", "lying leg", "leg"),
    "belly": ("lying belly", "belly"), "tail": ("tail",)}
WASHED = tuple(v for views in BATH.values() for v in views)         # two pictures each, see sprites._wash
LICKS = 7                # tongue movements per second, there and back
DASH = 430.0             # pixels per second
PACES = (0.6, 0.8, 1.0, 1.3, 1.7)
ROLL = 4.5               # seconds of petting before the cat shows its belly
BLINK = (0.25, 1.1, 1.35)    # half closed, closed, half open again: until these moments


class Habits:
    def init_habits(self):
        self.ways = dict.fromkeys(OPTIONS, True)
        self.zoom_rest = random.uniform(*ZOOM)
        self.wash_rest = random.uniform(20, 90)
        self.dashes = []
        self.sticky = None         # places to lick at the next chance
        self.bath = []             # (place, until this age, which way it faces)
        self.curl = False          # sleeps rolled up this time
        self.slow = -9.0           # when the last slow blink began
        self.presses = 0           # keys heard
        self.press_at = -9.0

    @property
    def pace(self):
        return PACES[max(1, min(5, self.level.get("pace", 3))) - 1]

    def _tick_habits(self, dt):
        self.zoom_rest = max(0.0, self.zoom_rest - dt * self.much("zoom"))
        self.wash_rest = max(0.0, self.wash_rest - dt * self.much("groom"))
        # a slow blink says: I trust you
        if (self.state in ("sit", "look", "loaf", "typist") and self.clock - self.slow > 9 and self.cursor_still > 1.5
                and math.dist(self.w.cursor, (self.x, self.y - 25)) < 380 and random.random() < dt / 5):
            self.slow = self.clock

    def pressed(self):
        """A key, whichever way we heard of it."""
        self.presses += 1
        self.press_at = self.clock

    # --- asleep -------------------------------------------------------------------
    @property
    def dozing(self):
        """Petted in its sleep: it enjoys that without waking up."""
        return self.napping and self.clock - self.last_stroke < (3.5 if self.purr > ROLL else 1.6)

    def _to_sleep(self, secs):
        if self.state == "sleep":
            return self.enter("sleep", secs)
        self.curl, self.nap_for = random.random() < 0.5, secs
        if self.ways["knead"] and random.random() < 0.35 * self.much("knead") ** 0.7:
            return self.enter("knead", random.uniform(3, 5))
        self.enter("sleep", secs)

    # --- choosing ------------------------------------------------------------------
    def _feels_like(self):
        """Now and then a habit instead of a walk; True when one began."""
        if self.ways["zoom"] and not self.zoom_rest and not self.calm and not self.busy_typing(20):
            self._dash_about()
            return True
        if self.ways["groom"] and self.sticky:                # after a meal, or where a hand has ruffled the fur
            places, self.sticky = self.sticky, None
            self.wash(only=places)
            return True
        if self.ways["groom"] and not self.wash_rest:
            self.wash_rest = random.uniform(*WASH)
            self.wash(random.choice((2, 3, 4, 7)))        # now and then all of it
            return True
        if self.ways["sleep"] and self.cursor_still < 60 and self._prey_distance() > 160 and random.random() < 0.07 * self.much("sleep"):
            self._to_sleep(random.uniform(20, 60) * self.much("sleep") ** 0.5)
            return True
        if random.random() < 0.12:
            self.enter("loaf", random.uniform(10, 25))
            return True
        return False

    def wash(self, places=1, only=None):
        """Lick itself: so many places in the usual order, or just these."""
        if not only:
            first = random.randint(0, max(0, len(BATH) - places)) if random.random() < 0.5 else 0
            only = list(BATH)[first:first + places]
        self.bath, t, side = [], 0.0, self.facing
        camera = lambda view: view.split()[0] if " " in view else "front"
        for place in only:
            # a leg takes its time, once like this and once like that; and it never sits the same way for long
            for _ in range(2 if place == "leg" else 1):
                last = self.bath[-1][0] if self.bath else None
                views = [v for v in BATH[place] if v != last]
                if last and random.random() < 0.8:
                    views = [v for v in views if camera(v) != camera(last)] or views
                side = -side if random.random() < 0.5 else side
                t += random.uniform(2.2, 4.2)
                self.bath.append((random.choices(views, [3 if " " in v else 1 for v in views])[0], t, side))       # seldom towards the user
        self.goal = self.after = None
        self.enter("groom", t)

    def _dash_about(self):
        self.zoom_rest = random.uniform(*ZOOM)
        self.goal = self.after = None
        p = None if self.free else self.w.ledge(self.ledge, self.x)
        s = self.w.screen_at(self.x, self.y)
        x0, x1 = (p.x0 + 12, p.x1 - 12) if p else (s[0] + 40, s[0] + s[2] - 40)
        x0, x1 = max(x0, self.x - 420), min(x1, self.x + 420)
        if x1 - x0 < 60:
            return self.enter("sit", 3)
        far, near = (x1, x0) if x1 - self.x > self.x - x0 else (x0, x1)
        self.dashes = [far, near, far, (x0 + x1) / 2][:random.randint(2, 4)]
        self.emit("bang")
        self.enter("zoom", 8)

    # --- doing ----------------------------------------------------------------------
    def _habit(self, dt):
        """True while one of the states of this file goes on."""
        s = self.state
        if s not in OWN:
            return False
        if s == "zoom":
            p = None if self.free else self.w.ledge(self.ledge, self.x)
            x = self.dashes[0]
            if p:
                x = max(p.x0, min(p.x1, x))
            step = DASH * dt
            self.facing = 1 if x > self.x else -1
            if abs(x - self.x) > step:
                self.x += self.facing * step
            else:
                self.x = x
                self.dashes.pop(0)
            if not self.dashes or self.left <= 0:
                self.enter("look", 2.5)            # as if nothing had happened
        elif s == "bunt":
            self._shift(math.cos(self.age * 5) * 34 * dt)
            self.facing = 1 if math.cos(self.age * 5) > 0 else -1
            if self.left <= 0:
                self.emit("heart")
                if random.random() < 0.5:              # and turns round, tail up: the greatest honour
                    self.enter("rear", 2.6)
                else:
                    self.enter("sit", 3)
        elif s == "groom" and self.left > 0:
            self.facing = self._licked()[2]
        elif self.left <= 0:
            self.enter("sleep", self.nap_for) if s == "knead" else self.enter("sit", 2)
        return True

    # --- how it looks -----------------------------------------------------------------
    def _habit_look(self):
        """pose, eyes, frame"""
        s = self.state
        if s == "zoom":
            return "walk", "wide", int(self.clock * 20)
        if s == "bunt":
            return "walk", "happy", int(self.clock * 5)
        if s == "rear":
            return "rear", "open", int(self.clock * 5)
        if s == "knead":
            return "knead", "happy", 1 + int(self.clock * 2.5) % 2
        place, until, _ = self._licked()
        if until - self.age < 0.45 and self.left > 0.5:       # looks up between two places, as if it had forgotten why
            return ("sit", "open", 0) if " " not in place else ("groom", "closed", 2 * WASHED.index(place))
        rhythm = self.age % 2.1                               # a few licks, then a breath
        return "groom", "closed", 2 * WASHED.index(place) + (int(rhythm * LICKS) % 2 if rhythm < 1.7 else 0)

    def _licked(self):
        return next((b for b in self.bath if self.age < b[1]), self.bath[-1] if self.bath else ("paw", 0.0, self.facing))

    def _type_look(self):
        """Paws on a small keyboard of its own, one press for every key it hears."""
        since = self.clock - self.press_at
        frame = 1 + self.presses % 2 if since < 0.16 else 0
        eyes = "happy" if self.age % 11 > 9.5 else "1,0" if self.facing > 0 else "-1,0"
        return "type", eyes, frame

    def _blink_look(self, eyes):
        t = self.clock - self.slow
        return eyes if t > BLINK[2] else "closed" if BLINK[0] < t < BLINK[1] else "half"
