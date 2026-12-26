"""While the user is away the cat brings toys from outside the screen and litters the place.

A mixin for Brain; toys.py draws the result.
"""
import math
import random
from dataclasses import dataclass

KINDS = 15             # pictures in toys.py
ROOM = 66              # pixels between toys when the screen is full
FRICTION = 650.0
OUTSIDE = 70           # this far past the edge the cat is out of sight


@dataclass(eq=False)
class Toy:
    kind: int
    tint: int
    x: float = 0.0
    y: float = 0.0
    angle: float = 0.0
    vx: float = 0.0
    vy: float = 0.0
    leaving: bool = False
    goal: tuple = (0.0, 0.0)  # where a thrown toy will stop

    @property
    def moving(self):
        return self.leaving or bool(self.vx or self.vy)


class Clutter:
    def init_clutter(self):
        self.idle = False      # the user is away
        self.binge = 0         # toys asked for from the menu
        self.toys = []
        self.carry = None      # the toy in the cat's mouth
        self.leg = "out"       # out | gone | in
        self.throws = 0        # toys still to be thrown in on this trip
        self.aim_at = (0, 0)
        self.bag = []          # kinds not brought yet, so that they vary

    # --- user ----------------------------------------------------------------------
    def away_now(self, idle):
        was, self.idle = self.idle, idle
        if idle and not was:
            self.left_at = self.clock
        elif was and not idle:
            self.came_back()
        if was and not idle and self.state == "haul" and not self.binge:   # caught red-handed
            x0, x1, _ = self.w.bounds()
            self.x = max(x0 + 24, min(x1 - 24, self.x))
            self.enter("look", 3)
            self.emit("bang")
            self.shaken = 2.5

    def sweep(self):
        """Everything flies off the screen."""
        self.binge = 0
        if self.state == "haul":
            self.carry = None
            self.away_now(False)
            if self.state == "haul":
                self.x, self.y = self.aim_at if self.leg == "in" else self._inside(self.x, self.y)
                self.enter("look", 2)
        for toy in self.toys:
            s = self.w.screen_at(toy.x, toy.y)
            self.flick(toy, (s[0] + s[2] / 2, s[1] + s[3] / 2))

    def flick(self, toy, away_from):
        dx, dy = toy.x - away_from[0], toy.y - away_from[1]
        d = math.hypot(dx, dy)
        if d < 1:
            dx, dy, d = random.choice((-1, 1)), -0.3, 1
        speed = random.uniform(1300, 2000)
        toy.vx, toy.vy, toy.leaving = dx / d * speed, dy / d * speed, True

    # --- the cat's side ----------------------------------------------------------------
    def capacity(self):
        """Toys that make the screens full, at the chosen level."""
        area = sum(s[2] * s[3] for s in self.w.screens)
        return round(area / ROOM ** 2 * self.much("clutter") ** 0.75)

    def _full(self):
        return len(self.toys) >= self.capacity()

    def _wants_mess(self):
        return (self.binge > 0 or self.idle and self.may["clutter"]) and not self._full() and not self.w.busy()

    def _litter(self):
        if not self._wants_mess() or self.state in ("petted", "happy") or self.portals:
            return False
        self.goal = self.after = self.mission = None
        self.free = True
        self.ledge = self.owner = None
        self._leave()
        return True

    def _leave(self):
        x0, x1, _ = self.w.bounds()
        left = self.x - x0 < x1 - self.x
        if random.random() < 0.25:
            left = not left
        x = x0 - OUTSIDE if left else x1 + OUTSIDE
        s = self.w.screen_at(x0 + 1 if left else x1 - 1)
        y = max(s[1] + 60, min(s[1] + s[3], self.y + random.uniform(-250, 250)))
        self.leg, self.aim_at = "out", (x, y)
        self.enter("haul")

    def _inside(self, x, y):
        s = self.w.screen_at(x, y)
        return max(s[0] + 30, min(s[0] + s[2] - 30, x)), max(s[1] + 60, min(s[1] + s[3] - 12, y))

    def _bare_spot(self):
        """Somewhere on a screen, far from the toys already there."""
        taken = [(t.x, t.y) for t in self.toys if not t.moving] + [t.goal for t in self.toys if t.moving and not t.leaving]
        spots = []
        for _ in range(14):
            s = random.choices(self.w.screens, [q[2] * q[3] for q in self.w.screens])[0]
            spots.append((random.uniform(s[0] + 26, s[0] + s[2] - 26), random.uniform(s[1] + 46, s[1] + s[3] - 22)))
        return max(spots, key=lambda p: min((math.dist(p, q) for q in taken), default=0))

    def _new_toy(self):
        if not self.bag:
            self.bag = random.sample(range(KINDS), KINDS)
        self.binge = max(0, self.binge - 1)
        return Toy(self.bag.pop(), random.randrange(4), angle=random.uniform(0, 360))

    def _toss(self):
        """Throw a toy in from outside so that it comes to rest on a bare spot."""
        toy = self._new_toy()
        toy.x, toy.y = self.x, self.y - 14
        toy.goal = gx, gy = self._bare_spot()
        d = max(1.0, math.dist(toy.goal, (toy.x, toy.y)))
        v = math.sqrt(2 * FRICTION * d)
        toy.vx, toy.vy = (gx - toy.x) / d * v, (gy - toy.y) / d * v
        self.toys.append(toy)

    def put_down(self):
        toy, self.carry = self.carry, None
        toy.x, toy.y = self._inside(self.x + self.facing * 20, self.y - 8)
        self.toys.append(toy)

    def _haul(self, dt):
        if self.leg == "gone":                       # rummaging outside
            if self.left > 0:
                return
            if self.throws and self._wants_mess():   # a stream of toys, a few every moment
                self.throws -= 1
                self.left = random.uniform(0.02, 0.07)
                return self._toss()
            self.throws = 0
            if not self._wants_mess():
                self.leg, self.aim_at = "in", self._inside(self.x, self.y)
                return
            self.carry = self._new_toy()
            self.leg, self.aim_at = "in", self._bare_spot()
            return
        dx, dy = self.aim_at[0] - self.x, self.aim_at[1] - self.y
        d = math.hypot(dx, dy)
        step = (330 if self.leg == "out" else 240) * dt
        if abs(dx) > 3:
            self.facing = 1 if dx > 0 else -1
        if d > step:
            self.x += dx / d * step
            self.y += dy / d * step
            return
        self.x, self.y = self.aim_at
        if self.leg == "out":
            self.leg, self.left, self.throws = "gone", random.uniform(0.3, 0.9), int(random.randint(18, 40) * self.much("clutter") ** 0.5)
            return
        if self.carry:
            self.put_down()
        if self._wants_mess():
            return self._leave()
        self.emit("heart")                           # proud of the work
        self.enter("sit", 4)

    def _roll_toys(self, dt):
        for toy in self.toys:
            if not toy.moving:
                continue
            v = math.hypot(toy.vx, toy.vy)
            slower = v if toy.leaving else max(0.0, v - FRICTION * dt)
            toy.x += toy.vx * dt * (v + slower) / (2 * v)
            toy.y += toy.vy * dt * (v + slower) / (2 * v)
            toy.angle += (1 if toy.vx > 0 else -1) * v * dt * 1.2
            toy.vx, toy.vy = toy.vx * slower / v, toy.vy * slower / v
        if any(t.leaving for t in self.toys):
            x0, x1, bottom = self.w.bounds()
            top = min(s[1] for s in self.w.screens)
            self.toys = [t for t in self.toys if not t.leaving
                         or x0 - 40 < t.x < x1 + 40 and top - 40 < t.y < bottom + 40]
