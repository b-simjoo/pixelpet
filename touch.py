"""Two fingers on a trackpad, over the cat or over its ball: petting with the fur or against it, tickling, rolling,
curling up, a yawn, a hop onto the pointer.

A mixin for Brain. Distances are in pixels the way the fingers go, times in seconds, turns in degrees clockwise.
"""
import math
import random
from collections import Counter

from play import GAME, RADIUS

TOUCHED = ("tickled", "ruffled", "rolled", "curled")
SAME = 0.35              # a longer pause ends a movement
CALM, RUSH = 700, 2200   # pixels per second: slower than this is bliss, faster is rude
WRONG = -320             # pixels against the fur, as far as they were not made good again
SWING = 10               # pixels back before it counts as a change of direction
TICKLE = 5               # changes of direction within TICKLE_TIME
TICKLE_TIME = 1.1
# what the cat says when it starts something
SAYS = {"perch": "trill", "greet": "meow", "offer": "trill", "ruffled": "hiss", "tickled": "giggle", "drag": "mew"}
QUIET = 1.5              # seconds between two sounds
FLICK = 0.1              # seconds at the end of a push that say where the ball flies
THROW = 350              # pixels per second: less does not take the ball off the pointer
START = {"twist": 10, "pinch": 0.12}
ROUND = 26               # radius of the rolled up cat
HOP = 0.35


class Touch:
    def init_touch(self):
        self.felt_at = self.touched_at = self.pushed_at = -9.0
        self.speed = self.fur = self.rushed = 0.0
        self.trail, self.peak, self.way = 0.0, 0.0, 1
        self.flips = []
        self.bliss = -9.0          # until then the eyes are closed
        self.sums, self.grip = dict.fromkeys(START, 0.0), None
        self.whirl, self.loose = 0.0, False
        self.giddy = False         # staggering, not sitting, while dizzy
        self.yawned = -9.0
        self.start, self.lean = (0.0, 0.0), 0.0
        self.pushes, self.lowest = [], math.inf    # (time, dx, dy) of the fingers on the ball
        self.cry, self.said, self.said_at = None, None, -9.0      # a sound for pet.py to play
        self.heard = Counter()     # gestures by the way they came, for --tell status

    def _at_hand(self):
        return (self.likes["tricks"] and self.grounded and not self.portals
                and self.state not in GAME + ("ruffled", "flip", "call", "tohome"))

    def _drop_plans(self):
        self.leave_alone()
        self.goal = self.after = self.mission = None

    # --- petting -------------------------------------------------------------------
    def rub(self, dx, dy, t):
        """Two fingers went over the cat."""
        if not (dx or dy) or self.state in ("ruffled", "rolled"):
            return
        if self.napping or self.scrolled_over or not self._at_hand():
            return self.stroke()
        gap = t - self.felt_at
        self.felt_at = t
        if not 0 < gap < SAME:
            self.fur *= 0.5
            self.speed = self.rushed = self.trail = self.peak = 0.0
            self.flips = []
            gap = 1 / 60
        far = math.hypot(dx, dy)
        self.speed += (far / max(gap, 0.008) - self.speed) * min(1, gap * 10)
        self.rushed = self.rushed + far if self.speed > RUSH else 0.0
        self.trail += dx
        if (self.trail - self.peak) * self.way > 0:
            self.peak = self.trail
        elif abs(self.trail - self.peak) > SWING:
            self.way, self.peak, self.rushed = -self.way, self.trail, 0.0
            self.flips.append(t)
        self.flips = [f for f in self.flips if t - f < TICKLE_TIME]
        if self.state == "curled":                 # goes on sleeping, and likes it
            self.left = max(self.left, 8)
            self.last_stroke = self.clock
            return self._heart(1.2)
        if self.state == "tickled":
            if self.flips and t - self.flips[-1] < 0.4:
                self.left = 0.9
                self._heart(0.7)
            return
        if len(self.flips) >= TICKLE:
            self.fur = 0.0
            self._drop_plans()
            return self.enter("tickled", 1.2)
        # from the head to the tail, or down
        self.fur = min(150, self.fur + (-dx * self.facing if abs(dx) > abs(dy) else dy))
        if self.fur < WRONG or self.rushed > 500:
            self.fur = self.purr = 0.0
            self._drop_plans()
            self.facing = 1 if self.w.cursor[0] > self.x else -1
            self.emit("bang")
            return self.enter("ruffled", 1.6)
        if self.speed < CALM:
            self.bliss = self.clock + 0.7
        self.stroke()

    def say(self, what):
        """A sound, unless there was one just now or something fills the screen."""
        if self.clock - self.said_at > QUIET and not self.w.busy():
            self.cry, self.said, self.said_at = what, what, self.clock

    @property
    def humming(self):
        """How loud the purring is, 0..1."""
        if self.clock - self.last_stroke > 0.9 or not (self.petted or self.dozing or self.state == "curled"):
            return 0.0
        return min(1.0, 0.45 + self.purr / 6)

    def _heart(self, every):
        if self.clock - self.last_heart > every:
            self.last_heart = self.clock
            self.emit("heart")

    # --- turning and pinching ------------------------------------------------------
    def _mine(self, what, amount, t):
        """Turning fingers also pinch a little: whichever gets going first has the whole gesture."""
        if not 0 <= t - self.touched_at < SAME:
            self.sums, self.grip = dict.fromkeys(START, 0.0), None
        self.touched_at = t
        self.sums[what] += amount
        if self.grip is None and abs(self.sums[what]) > START[what]:
            self.grip = what
        return self.grip == what and self._at_hand()

    def twist(self, degrees, t):
        if not self._mine("twist", degrees, t):
            return
        if self.state != "rolled":
            self._drop_plans()
            self.enter("rolled")
            self.whirl = 0.0
        self.left, self.loose = 0.5, False
        self._turn(degrees)

    def pinch(self, amount, t):
        if not self._mine("pinch", amount, t):
            return
        if self.sums["pinch"] < -0.18:
            self.sums["pinch"] = 0.0
            if self.state != "curled":
                self._drop_plans()
                self.enter("curled", random.uniform(25, 50))
        elif self.sums["pinch"] > 0.2:
            self.sums["pinch"] = 0.0
            if self.state != "stretch":
                self._drop_plans()
                self._yawn()

    def release(self):
        """The fingers are gone."""
        self.loose = True

    def _yawn(self):
        self.yawned = self.clock
        self.say("yawn")
        self.enter("stretch", 2.6)

    def _turn(self, degrees):
        self.whirl += degrees
        self._shift(math.radians(degrees) * ROUND)

    def _shift(self, dx):
        """Sideways, but not off what the cat stands on."""
        p = None if self.free else self.w.ledge(self.ledge, self.x)
        if p:
            self.x = max(p.x0, min(p.x1, self.x + dx))
        elif self.free:
            s = self.w.screen_at(self.x, self.y)
            self.x = max(s[0] + 20, min(s[0] + s[2] - 20, self.x + dx))

    # --- onto the pointer ------------------------------------------------------------
    def hop_on(self):
        if not self._at_hand():
            return
        self._drop_plans()
        self.start, self.lean, self.shakes = (self.x, self.y), 0.0, []
        self.ledge = self.owner = None
        self.facing = 1 if self.w.cursor[0] > self.x else -1
        self.emit("heart")
        self.enter("perch", 12)

    def _perch(self, dt):
        cx, cy = self.w.cursor
        y = max(self.w.screen_at(cx, cy)[1] + 54, cy - 3)
        if self.age < HOP:
            u = self.age / HOP
            self.x = self.start[0] + (cx - self.start[0]) * u
            self.y = self.start[1] + (y - self.start[1]) * u - 60 * math.sin(math.pi * u)
            return
        k = min(1, dt * 20)
        self.x += (cx - self.x) * k
        self.y += (y - self.y) * k
        v = self.pull[0]
        if abs(v) > 80:
            self.facing = 1 if v > 0 else -1
        self.lean += (max(-18, min(18, -v * 0.03)) - self.lean) * min(1, dt * 8)
        if self._shaken_off() or self.left <= 0 or self.w.busy():
            self.leave_alone()
            self.throw(v * 0.3, -200)

    # --- the ball ----------------------------------------------------------------------
    def push_ball(self, dx, dy, t):
        """Two fingers over the ball: it goes where they go, until let_ball()."""
        b = self.ball
        if not b or b.mouth or self.state == "munch" or not (dx or dy):
            return
        if not b.held and self.clock < self.unswept:       # the finger that threw it still slides over the mouse
            self.unswept = self.clock + 0.3
            return
        if not b.held:
            self.lowest = b.y if b.on else math.inf    # not down through what it lay on
            self.take_ball()
            b.swept = True
            self.pushes = []
        self.pushes = [p for p in self.pushes if t - p[0] < FLICK] + [(t, dx, dy)]
        self.pushed_at = self.clock
        if b.swept:
            x0, x1, _ = self.w.bounds()
            s = self.w.screen_at(b.x, b.y)
            b.x = max(x0 + RADIUS, min(x1 - RADIUS, b.x + dx))
            b.y = max(s[1] + RADIUS, min(s[1] + s[3] - RADIUS, self.lowest, b.y + dy))
            b.angle += math.degrees(dx / RADIUS)

    def _flick(self, t):
        """How fast, and which way, the fingers went at the end, in pixels per second."""
        last = [p for p in self.pushes if t - p[0] < FLICK]
        if not last:
            return 0.0, 0.0
        span = max(0.04, t - last[0][0] + 1 / 120)
        vx, vy = (sum(p[i] for p in last) / span for i in (1, 2))
        k = min(1.2, 1500 / max(1, abs(vx)), 1300 / max(1, abs(vy)))       # slower if need be, never another way
        return vx * k, vy * k

    def let_ball(self, t):
        """The fingers are off: it flies the way they were going."""
        b, (vx, vy) = self.ball, self._flick(t)
        self.pushes = []
        if not b or not b.held:
            return
        fast = math.hypot(vx, vy)
        if not b.swept and fast < THROW:               # it hangs on the pointer: that was no throw
            return
        b.held = b.swept = False
        b.live, b.on = True, None
        b.vx, b.vy = (vx, vy) if fast > 60 else (0.0, 0.0)
        self.leave_alone(60)

    def _watch_fingers(self):
        """No word that they were lifted, e.g. because the pointer is not over the ball any more."""
        if self.pushes:
            quiet, t = self.clock - self.pushed_at, self.pushes[-1][0]
            if quiet > 1 or quiet > 0.15 and math.hypot(*self._flick(t)) > THROW:
                self.let_ball(t if quiet <= 1 else math.inf)

    # --- every step ----------------------------------------------------------------------
    def _touched(self, dt):
        """True while the cat is busy with the fingers."""
        s = self.state
        if s not in TOUCHED:
            return False
        if s == "rolled":
            if self.loose or self.left <= 0:       # rolls on until it is on its feet again
                far = abs(self.whirl)
                goal = 0.0 if far < 40 else math.copysign(math.ceil(far / 360) * 360, self.whirl)
                rest = goal - self.whirl
                self._turn(math.copysign(min(abs(rest), 560 * dt), rest))
                if abs(goal - self.whirl) < 0.01:
                    self.whirl = 0.0
                    if goal:
                        self.enter("dizzy", 3.6)
                        self.giddy = True
                    else:
                        self.enter("sit", 1.5)
        elif s == "curled":
            if self.age > 1 and int(self.clock / 1.5) != int((self.clock - dt) / 1.5):
                self.emit("zed")
            if self.left <= 0:
                self._yawn()
        elif self.left <= 0:
            self.enter("happy", 1.4) if s == "tickled" else self.enter("sit", 2)
        return True

    # --- how it looks ----------------------------------------------------------------------
    def _touch_lift(self):
        """As Play.lift."""
        return 0.0, {"rolled": self.whirl, "perch": self.lean, "tickled": 6 * math.sin(self.clock * 20)}[self.state]

    def _touch_look(self):
        """pose, eyes, frame for a state of this file."""
        s = self.state
        if s == "tickled":
            return "roll" if self.age < 0.12 else "belly", "happy", int(self.clock * 14)
        if s == "ruffled":
            return "puff", "wide", int(self.clock * 12)
        if s == "rolled":
            return "ball", "wide", 0
        if s == "curled":
            return "ball", "closed", int(self.clock * 0.8)
        if self.age < HOP:                          # perch
            return "air", "happy", 0
        return "sit", "happy" if self.age % 5 < 3 else "open", int(self.clock * 1.5)
