"""Who is after whom. The dog quarrels with the cat; the cat hunts the mouse and always loses it in
the end; and now and then the mouse runs to the dog, who then takes care of the cat.

No Qt in here; cloud.py draws the dust of a fight.
"""
import math
import random

CALM = ("sit", "walk", "look", "sleep", "happy", "stretch", "dance", "roam")
TEMPTING = 260         # pixels: this close, a mouse in the user's hand is too much for the cat
PAUSE = (60, 150)      # seconds between quarrels at the normal level


def calm(a):
    return (a.state in CALM and not a.carry and not a.portals
            and (a.state != "roam" or a.mission and a.mission[0] in ("spot", "seat")))


class Feud:
    def __init__(self, world, much):
        self.w = world
        self.much = much           # () -> how quarrelsome they are, 1 is normal
        self.on = True
        self.rest = 25.0
        self.phase = None          # tempt | glare | chase | brawl
        self.cast = []             # the one who runs, then its chaser
        self.helper = None         # the dog, when the mouse means to run to it
        self.age = 0.0
        self.clock = 0.0
        self.spot = (0.0, 0.0)     # middle of the brawl

    # --- starting and stopping -------------------------------------------------------
    def start(self, animals):
        """animals: brains on the screen. False if there is nobody to quarrel with now."""
        free = {a.kind: a for a in animals if calm(a)}
        cat, dog, mouse = (free.get(k) for k in ("cat", "dog", "mouse"))
        if self.phase or not cat or not (dog or mouse) or self.w.busy():
            return False
        self.helper = None
        if mouse and (not dog or random.random() < 0.55):
            cast = [mouse, cat]
            if dog and random.random() < 0.38:
                self.helper = dog
        else:
            cast = [cat, dog] if random.random() < 0.75 else [dog, cat]
        self._enlist(cast)
        self.length = random.uniform(1.5, 3.0) if self.helper else random.uniform(3.0, 5.5)
        return True

    def _enlist(self, cast):
        self.cast = cast
        for a in cast:
            a.goal = a.after = a.mission = None
            a.free = True
            a.ledge = a.owner = None
            a.enter("feud")
            a.act = "glare"
            if a.kind == "mouse":
                a.act = "idle"                   # has not noticed yet
            else:
                a.emit("bang")
        self._to("glare")

    def _to(self, phase):
        self.phase, self.age = phase, 0.0

    def stop(self):
        """Somebody was picked up, petted or sent away: the others just look on."""
        for a in self.cast:
            if a.state == "feud":
                a.enter("look", 2)
        self._done()

    def _done(self):
        self.phase, self.cast, self.helper = None, [], None
        self.rest = random.uniform(*PAUSE)

    def break_up(self):
        """The user pokes the cloud: everybody flies out."""
        if self.phase == "brawl":
            self._scatter(None)

    # --- each frame --------------------------------------------------------------------
    def step(self, dt, animals):
        self.clock += dt
        if not self.phase:
            if self.on and self._offered(animals):
                return
            self.rest = max(0.0, self.rest - dt * self.much())
            if self.on and not self.rest and not self.start(animals):
                self.rest = 5.0
            return
        self.age += dt
        if self.phase == "tempt":
            return self._tempt(dt, animals)
        if self.w.busy() or any(a.state != "feud" or a not in animals for a in self.cast):
            return self.stop()
        if self.helper and self.helper not in animals:
            self.helper = None
        if self.phase == "glare":
            first, second = self.cast
            second.facing = 1 if first.x > second.x else -1
            hunt = first.kind == "mouse"
            if not hunt:
                first.facing = -second.facing
            elif math.dist((first.x, first.y), (second.x, second.y)) > 90:
                self._run(second, (first.x, first.y), 55, dt)      # creeping up
            if self.age > (1.8 if hunt else 0.9):
                if hunt:
                    first.emit("bang")
                self._to("chase")
                self.aim = self._refuge()
                for a in self.cast:
                    a.act = "run"
        elif self.phase == "chase":
            self._chase(dt)
        else:
            self._brawl(dt)

    def _offered(self, animals):
        """The user holds the mouse near the cat."""
        zoo = {a.kind: a for a in animals}
        cat, mouse = zoo.get("cat"), zoo.get("mouse")
        if not cat or not mouse or mouse.state != "drag" or math.dist((cat.x, cat.y), (mouse.x, mouse.y)) > TEMPTING:
            return False
        if cat.state == "home":                  # out of the house for this
            cat.fall(0, -200)
        if not calm(cat):
            return False
        self._enlist([cat])
        self.cast = [mouse, cat]
        self._to("tempt")
        return True

    def _tempt(self, dt, animals):
        """The cat lies in wait below the dangling mouse, and is off after it once it is let go."""
        mouse, cat = self.cast
        if cat not in animals or mouse not in animals or cat.state != "feud":
            if cat.state == "feud":
                cat.enter("look", 2)
            return self._done()
        gap = math.dist((cat.x, cat.y), (mouse.x, mouse.y))
        if mouse.state == "drag":
            self.age = 0.0
            if gap > TEMPTING * 1.4:             # taken away again
                cat.enter("look", 3)
                return self._done()
            cat.facing = 1 if mouse.x > cat.x else -1
            if gap > 75:
                self._run(cat, (mouse.x, mouse.y), 80, dt)
        elif calm(mouse) or self.age > 0.7 and mouse.state == "fall":
            dogs = [a for a in animals if a.kind == "dog" and calm(a)]
            self._enlist([mouse, cat])
            self.helper = dogs[0] if dogs and random.random() < 0.38 else None
            self.length = random.uniform(1.5, 3.0) if self.helper else random.uniform(2.5, 4.5)
            self.age = 1.5                       # no more creeping up
        elif self.age > 3:
            cat.enter("look", 2)
            self._done()

    def _refuge(self):
        """Where the first one runs: far off, and not through its chaser."""
        a, b = self.cast[:2]
        s = self.w.screen_at(a.x, a.y)
        away = math.atan2(a.y - b.y, a.x - b.x)

        def worth(p):
            d = math.dist(p, (a.x, a.y))
            turn = math.cos(math.atan2(p[1] - a.y, p[0] - a.x) - away)
            return min(d, 700) * (1.3 + turn)
        return max(((random.uniform(s[0] + 40, s[0] + s[2] - 40), random.uniform(s[1] + 70, s[1] + s[3] - 6))
                    for _ in range(10)), key=worth)

    @staticmethod
    def _run(a, aim, speed, dt):
        dx, dy = aim[0] - a.x, aim[1] - a.y
        d = math.hypot(dx, dy)
        if abs(dx) > 4:
            a.facing = 1 if dx > 0 else -1
        k = min(1.0, speed * dt / max(d, 0.001))
        a.x += dx * k
        a.y += dy * k
        return d

    def _chase(self, dt):
        first, second = self.cast
        plea = self.helper and self.age > self.length
        if plea and not calm(self.helper):               # the dog is busy: no help from there
            self.helper = plea = None
            self.length = self.age + 1.5
        if plea:
            self.aim = self.helper.x, self.helper.y
        left = self._run(first, self.aim, 270, dt)
        if plea and left < 40:
            return self._plead(first, second)
        if left < 12:
            self.aim = self._refuge()
        # the chaser hangs back a little at first and always gets there in the end
        hurry = 0 if self.age < self.length or plea else (self.age - self.length) * 90
        gap = math.dist((first.x, first.y), (second.x, second.y))
        if gap > (60 if plea else 34):
            self._run(second, (first.x, first.y), 285 + hurry + min(gap, 600) * 0.12, dt)
        if self.age > self.length and gap < 60 and not self.helper:
            s = self.w.screen_at(first.x, first.y)
            self.spot = (max(s[0] + 70, min(s[0] + s[2] - 70, (first.x + second.x) / 2)),
                         max(s[1] + 90, min(s[1] + s[3] - 10, (first.y + second.y) / 2)))
            self.length = random.uniform(2.2, 4.0)
            self.drift = random.choice((-1, 1)) * random.uniform(10, 45)
            self._to("brawl")

    def _plead(self, mouse, cat):
        """The mouse has reached the dog: now it is the dog's quarrel, and the mouse slips away."""
        dog, self.helper = self.helper, None
        mouse.emit("heart")
        mouse.run_and_hide()
        self._enlist([cat, dog])
        self.length = random.uniform(1.5, 3.0)

    def _brawl(self, dt):
        s = self.w.screen_at(*self.spot)
        x = self.spot[0] + self.drift * dt
        if not s[0] + 70 < x < s[0] + s[2] - 70:
            self.drift = -self.drift
        self.spot = (max(s[0] + 70, min(s[0] + s[2] - 70, x)), self.spot[1])
        for a in self.cast:
            a.x, a.y = self.spot
            a.scale = 0.0                        # inside the cloud
        if self.age > self.length:
            strength = [4 if a.kind == "dog" else 1 for a in self.cast]
            self._scatter(random.choices(self.cast, strength)[0])

    def _scatter(self, winner):
        if any(a.kind == "mouse" for a in self.cast):    # it slips out of the cloud every time
            for a in self.cast:
                if a.kind == "mouse":
                    a.run_and_hide()
                else:
                    a.enter("look", 3)
                    a.shaken = 2.0
                    a.emit("bang")
            return self._done()
        side = random.choice((-1, 1))
        for a in self.cast:
            if a is winner:
                a.emit("heart")
                a.enter("happy", 3)
                continue
            hard = 1.0 if a.kind == "dog" else 1.35     # the dog is not thrown easily
            a.throw(side * random.uniform(300, 650) * hard, -random.uniform(380, 620) * hard)
            a.shaken = 3.0
            a.emit("star")
            side = -side
        self._done()
