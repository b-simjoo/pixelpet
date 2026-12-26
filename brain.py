"""What the cat does. Pure logic on top of World, stepped with a time delta."""
import math
import random

from clutter import Clutter
from dance import LIVELY, Dance
from mischief import MISSIONS, Mischief
from play import GAME, Play
from swing import Swing
from touch import SAYS, TOUCHED, Touch
from world import Ledge

GRAVITY = 1500.0
WALK, RUN, CLIMB = 45.0, 120.0, 55.0
SIGHT = 170        # a moving pointer this close wakes the hunter
PORTAL_LIFE = 1.7  # seconds; must match portal.py
ROLL = 4.5         # seconds of petting before the cat shows its belly
HOUSE = (72, 60)   # size on screen
REACH = 48         # from the paws down to the feet when hanging


class Brain(Mischief, Clutter, Play, Touch, Dance):
    def __init__(self, world, x=300.0, y=200.0, kind="cat"):
        self.w = world
        self.kind = kind                   # cat | dog | mouse; only the cat has magic and does pranks
        self.pace = {"mouse": 1.6, "dog": 1.2}.get(kind, 1.0)
        self.act = "run"                   # in a quarrel: glare | idle | run
        self.x, self.y = x, y              # feet
        self.vx = self.vy = 0.0
        self.state = "fall"
        self.left = 0.0                    # seconds left in this state
        self.age = 0.0
        self.facing = 1
        self.ledge = self.owner = None
        self.anchor = None                 # last position of the window carrying us
        self.goal = self.after = None
        self.wall = None
        self.jump_to = None
        self.beat = None                   # (bpm, phase, period, mood); mood: see mood.py
        self.beats, self.last_phase = 0, 0.0
        self.particles = []                # (icon, birth, dx)
        self.clock = 0.0
        self.cursor_still = 0.0
        self.last_cursor = (0, 0)
        self.known = None
        self.surf = None                   # [seat 0..1, box, seconds it stood still, seconds it was gone], see inherit()
        self.magic = True                  # user allowed portals
        self.portals = []                  # (x, y, birth, slot), at most two at a time
        self.trip = None                   # where the current portal journey leads
        self.spell = 5.0                   # seconds before the next portal
        self.whim = random.uniform(60, 150)  # seconds before travelling for no reason
        self.scale = 1.0                   # the cat shrinks into a portal
        self.shaken = 0.0
        self.push = False                  # user allowed nudging windows
        self.command = None                # for KWin, see nudge()
        self.init_mischief()
        self.init_clutter()
        self.init_play()
        self.init_touch()
        self.init_dance()
        self.hunt = True                   # user allowed chasing the pointer
        self.rest = 60.0                   # seconds before the next hunt
        self.tease = 0.0                   # how long the pointer has been playing nearby
        self.held = (0, 0)
        self.last_heart = 0.0
        self.last_stroke = -9.0
        self.purr = 0.0                    # seconds of petting, fading when it stops
        self.house = None                  # top-left corner on screen
        self.mood = "lounge"               # in the house: lounge | nap | stretch | happy
        self.home_rest = 0.0
        self.wander = False                # just woke up: go for a walk
        self.body = None                   # Swing while hanging
        self.pull = (0.0, 0.0)             # smoothed pointer velocity
        self.shakes = []

    # --- helpers -----------------------------------------------------------
    def enter(self, state, secs=0.0):
        if self.state == "away" != state:
            self.ed_orders.append("leave")
        if self.carry and state != "haul":
            self.put_down()
        if self.ball and self.ball.mouth and state != "bring":   # picked up in the middle of a game
            self.ball.mouth = self.ball.live = False
        if state in SAYS and state != self.state:
            self.say(SAYS[state])
        elif self.state == "petted" and self.purr > 2 and state in ("sit", "walk", "roam") and random.random() < 0.5:
            self.say("mew")                  # more, please
        self.state, self.left, self.age = state, secs, 0.0
        self.scale = 1.0
        if state not in ("sit", "happy", "petted"):
            self.surf = None
        if not self.grounded or state == "climb":
            self.free = False

    def emit(self, icon):
        self.particles.append((icon, self.clock, random.uniform(-6, 6)))

    @property
    def grounded(self):
        return self.state not in ("fall", "jump", "drag", "climb", "pounce", "hang", "home",
                              "cast", "emerge", "away", "hidden", "perch")

    def land(self, ledge):
        self.ledge, self.owner = ledge.id, ledge.owner
        self.y, self.vx, self.vy = ledge.y, 0.0, 0.0
        win = self.w.window(ledge.owner)
        self.anchor = win["g"][:2] if win else None
        self.enter("sit", random.uniform(1, 3))

    def fall(self, vx=0.0, vy=0.0):
        self.vx, self.vy = vx, vy
        self.ledge = self.wall = self.jump_to = self.goal = self.after = None
        self.enter("fall")

    def walk_to(self, x, after=None):
        self.goal, self.after = x, after
        self.facing = 1 if x > self.x else -1
        self.enter("walk", 25)

    def jump(self, ledge, x):
        rise = max(self.y - ledge.y, 0) + 36
        up = math.sqrt(2 * GRAVITY * rise)
        drop = max(ledge.y - (self.y - rise), 1)
        t = up / GRAVITY + math.sqrt(2 * drop / GRAVITY)
        self.vx, self.vy = (x - self.x) / t, -up
        self.facing = 1 if self.vx >= 0 else -1
        self.jump_to, self.ledge = ledge.id, None
        self.enter("jump", t + 0.3)

    # --- user --------------------------------------------------------------
    def leave_alone(self, secs=90):
        """No hunting right after the user played with the cat."""
        self.rest = max(self.rest, secs)
        self.tease = 0.0

    def poke(self):
        self.leave_alone()
        if self.clicked():
            return
        self.emit("heart")
        self.say("mew" if random.random() < 0.7 else "trill")
        if self.state == "home":
            self._home("happy", 1.6)
        elif self.grounded and self.state not in GAME:
            self.enter("happy", 1.6)

    def stroke(self):
        """One notch of the wheel over the cat."""
        self.leave_alone()
        if self.state == "home":
            if self.mood != "happy":
                self._home("happy", 1.5)
        elif self.grounded:
            if self.state != "petted":
                self.enter("petted")
        else:
            return
        belly = self.purr > ROLL
        self.left = 3.5 if belly else 1.5      # keeps asking for more belly rubs
        self.last_stroke = self.clock
        if self.clock - self.last_heart > (0.35 if belly else 0.6):
            self.last_heart = self.clock
            self.emit("heart")

    def grab(self, pos):
        """Picked up by the scruff of the neck, like a mother cat does."""
        if self.state == "block":              # chased away from the text
            self.shooed = 180
        self.fall()
        self.leave_alone()
        self.held = pos
        self.body = Swing(pos, grip=9.0)
        self.enter("drag")

    def drop(self):
        if self.house and (abs(self.held[0] - self._door()[0]) < 50
                           and -75 < self.held[1] - self._door()[1] < 25):
            return self.go_home()
        self._release()

    def let_go(self):
        """Stop hanging from the pointer: a click, a good shake, or tired paws."""
        self.leave_alone(random.uniform(150, 360))
        self._release()

    def _release(self):
        s = self.w.screen_at(self.x, self.y)
        self.y = min(self.y, s[1] + s[3] - 1)
        self.throw(*self.body.velocity)  # flies off the way it was swinging

    def throw(self, vx, vy):
        self.fall(max(-900, min(900, vx)), max(-900, min(900, vy)))

    # --- the house -----------------------------------------------------------
    def _door(self):
        """Where the cat's feet are when it is inside."""
        return self.house[0] + HOUSE[0] / 2, self.house[1] + HOUSE[1] - 4

    def go_home(self):
        self.fall()
        self.x, self.y = self._door()
        self.vx = self.vy = 0.0
        self.enter("home")
        self._home("lounge", random.uniform(25, 60))

    def _home(self, mood, secs):
        self.mood, self.left = mood, secs

    def _step_home(self):
        if not self.house:
            return self.fall()
        self.x, self.y = self._door()
        ids = {w["id"] for w in self.w.windows if w["kind"] != "dock"}
        if self.known is not None and ids - self.known and self.mood == "lounge":
            self.emit("bang")
        self.known = ids
        if self._wants_mess():                # nobody is looking
            return self.fall(random.choice((-130, 130)), -260)
        if self.mood == "lounge" and self.cursor_still > 45:
            self.left = min(self.left, 0)     # nothing to watch
        if self.left > 0:
            return
        if self.mood == "lounge":
            self._home("nap", random.uniform(45, 120))
        elif self.mood == "nap":
            self._home("stretch", 2.6)
        elif self.mood == "happy":
            self._home("lounge", random.uniform(15, 40))
        else:  # stretched and awake: off to wander about
            self.home_rest = random.uniform(120, 300)
            self.wander = True
            self.facing = random.choice((-1, 1))
            if self.may["roam"]:                  # stroll out
                return self._go(self._spot())
            self.fall(self.facing * 130, -260)

    @property
    def petted(self):
        return self.state == "petted" or self.state == "home" and self.mood == "happy"

    @property
    def napping(self):
        return self.state == "sleep" or self.state == "home" and self.mood == "nap"

    # --- main step ---------------------------------------------------------
    def step(self, dt):
        self.clock += dt
        self.age += dt
        self.left -= dt
        self.particles = [p for p in self.particles if self.clock - p[1] < 1.4]
        moved = math.dist(self.w.cursor, self.last_cursor) > 2
        self.cursor_still = 0 if moved else self.cursor_still + dt
        vx, vy = ((c - o) / max(dt, 0.001) for c, o in zip(self.w.cursor, self.last_cursor))
        old_pull, k = self.pull, min(1, dt * 14)
        self.pull = (old_pull[0] + (vx - old_pull[0]) * k, old_pull[1] + (vy - old_pull[1]) * k)
        self.last_cursor = self.w.cursor
        self.rest = max(0, self.rest - dt * self.much("hunt"))
        self.shaken = max(0, self.shaken - dt)
        self._roll_toys(dt)
        self._move_ball(dt)
        self._count_beats()
        self.home_rest = max(0, self.home_rest - dt)
        self.purr = min(self.purr + dt, ROLL + 1.5) if self.petted else max(0, self.purr - 2 * dt)
        if self.napping and int(self.clock / 1.5) != int((self.clock - dt) / 1.5):
            self.emit("zed")
        if self.state == "drag":
            self.body.step(self.held, dt)
            self.x, self.y = self.body.p[1]
            return
        self.portals = [p for p in self.portals if self.clock - p[2] < PORTAL_LIFE]
        self.spell, self.whim = max(0, self.spell - dt), max(0, self.whim - dt * self.much("magic"))
        self._tick_pauses(dt)
        if self.state == "feud":              # feud.py moves it
            return
        if self.state in ("flee", "hidden", "return"):
            return self._hide_and_seek(dt)
        self._call_out()
        if self.state == "home":
            return self._step_home()
        if self.state in ("cast", "emerge"):
            return self._travel(dt)
        if self.state == "away":
            return self._away(dt)
        if self.state in ("fall", "jump"):
            return self._air(dt)
        if self.state == "climb":
            return self._climb(dt)
        if self.state == "pounce":
            return self._pounce(dt)
        if self.state == "hang":
            return self._hang(dt)
        if self.state == "perch":
            return self._perch(dt)
        if self.surf:
            return self._surf(dt)
        if not self._ride():
            return
        if self.state == "haul":
            return self._haul(dt)
        if self._touched(dt):
            return
        if self._play(dt):                    # the user comes before any prank
            return
        if self.state == "cling":
            return self.fall() if self.left <= 0 else None
        if self.state in MISSIONS:
            return self._mission(dt)
        if self._litter():
            return
        if self._visit_editor() or self._bother_typist() or self._movie_time():
            return
        self._notice_windows()
        if self.state in ("jump", "fall", "cast"):
            return
        if self.state == "stalk":
            return self._stalk(dt)
        if self._prey_near(dt):
            self.goal = self.after = None
            return self.enter("stalk", random.uniform(0.6, 1.1))
        if self.beat and self.state in ("sit", "sleep", "idle"):
            self.start_dance()
        elif not self.beat and self.state == "dance":
            self.enter("sit", 2)
        if self.state == "dance":
            self._dance_step(dt)
        if self.state in ("walk", "push"):
            self._walk(dt)
        elif self.left <= 0:
            self._decide()

    # --- magic ----------------------------------------------------------------
    def _far_places(self, owners=None):
        """(ledge, x) worth a portal: new windows, or anything a good way off."""
        out = []
        for p in self.w.ledges:
            if owners is not None and p.owner not in owners or p.kind == "elem":
                continue
            for _ in range(4):
                x = random.uniform(min(p.x0 + 20, (p.x0 + p.x1) / 2), max(p.x1 - 20, (p.x0 + p.x1) / 2))
                if math.hypot(x - self.x, p.y - self.y) > (200 if owners else 350):
                    out.append((p, x))
                    break
        return out

    def _open(self, x, y):
        slot = 1 - self.portals[-1][3] if self.portals else 0
        self.portals = self.portals[-1:] + [(x, y, self.clock, slot)]

    def travel(self, places=None, then=None):
        """Open a portal here and come out of another one somewhere else."""
        if not self.grounded or self.portals:
            return False
        places = places or self._far_places()
        if not places:
            return False
        ledge, x = random.choice(places)
        out = ledge.y - (26 if then else 78)
        top = self.w.screen_at(x, ledge.y)[1]
        return self.dive(then, (x, max(top + 34, out)), ledge.y)

    def dive(self, then, out=None, floor=0):
        """Leap into a portal; without out the cat stays away until told otherwise."""
        s = self.w.screen_at(self.x, self.y)
        if not s[0] + 60 < self.x + self.facing * 46 < s[0] + s[2] - 60:
            self.facing = 1 if self.x < s[0] + s[2] / 2 else -1      # not out of the picture
        self.goal = self.after = None
        self.trip = dict(then=then, start=(self.x, self.y), gate=(self.x + self.facing * 46, self.y - 34),
                         out=out, floor=floor, opened=False)
        self.spell, self.whim = 15.0, random.uniform(90, 240)
        self.enter("cast")
        if self.magic:
            self._open(*self.trip["gate"])
        return True

    def _travel(self, dt):
        trip = self.trip
        if self.state == "cast":
            if self.age < 0.5:                      # chanting
                if int(self.age * 9) != int((self.age - dt) * 9):
                    self.emit("spark")
                return
            u = min(1.0, (self.age - 0.5) / 0.4)    # leap in, shrinking
            (x0, y0), (gx, gy) = trip["start"], trip["gate"]
            self.scale = 1 - u * u
            self.x = x0 + (gx - x0) * u
            self.y = y0 + (gy + 26 - y0) * u - 26 * math.sin(math.pi * u)
            if self.age > 0.8 and trip["out"] and not trip["opened"]:
                trip["opened"] = True
                self._open(*trip["out"])
            if self.age > 1.0 and trip["then"] == "away":
                self.enter("away", random.uniform(14, 26))
                self.ed_orders.append("enter")
                return
            if self.age > 1.25:
                self.enter("emerge")
                self.scale = 0.0
                self.x, self.y = trip["out"][0], trip["out"][1] + 26
            return
        self.scale = max(0.0, min(1.0, self.age / 0.35))
        if self.scale >= 1:
            if trip["then"]:                        # came to do something here
                self.y = trip["floor"]
                self.mission, self.free = trip["then"], True
                self.ledge = self.owner = None
                return self.enter("roam", 14)
            self.y = min(self.y, trip["floor"] - 2)
            if any(p.x0 <= self.x <= p.x1 and abs(p.y - trip["floor"]) < 5 for p in self.w.ledges):
                self.fall(0, -60)                   # a little hop onto it
            else:
                self.lose_ground(0, -60)

    # --- the mouse gets away ---------------------------------------------------
    def run_and_hide(self):
        """Out over the nearest edge of the desktop, and back after a few minutes."""
        x0, x1, _ = self.w.bounds()
        self.goal = self.after = self.mission = None
        self.free = True
        self.ledge = self.owner = None
        self.refuge = (x0 - 60 if self.x - x0 < x1 - self.x else x1 + 60), self.y
        self.enter("flee")

    def _hide_and_seek(self, dt):
        if self.state == "hidden":
            if self.left <= 0:
                x0, x1, _ = self.w.bounds()
                s = self.w.screen_at(max(x0 + 1, min(x1 - 1, self.x)))
                self.y = max(s[1] + 60, min(s[1] + s[3] - 6, self.y))
                self.refuge = (s[0] + 90 if self.x < s[0] + s[2] / 2 else s[0] + s[2] - 90), self.y
                self.free = True
                self.enter("return")
            return
        step = (420 if self.state == "flee" else 90) * dt
        dx = self.refuge[0] - self.x
        self.facing = 1 if dx > 0 else -1
        if abs(dx) > step:
            self.x += self.facing * step
        elif self.state == "flee":
            self.x = self.refuge[0]
            self.enter("hidden", random.uniform(120, 300))
        else:
            self.lose_ground()

    # --- hunting the pointer --------------------------------------------------
    def _prey_distance(self):
        return math.hypot(self.w.cursor[0] - self.x, self.w.cursor[1] - (self.y - 25))

    def _prey_near(self, dt):
        """Only a pointer that keeps playing around the cat, without coming to it, is prey."""
        d = self._prey_distance()
        if d < 45:                                     # reaching for the cat
            self.tease = 0.0
        elif abs(self.circling) > 5:                   # drawing circles is another game
            self.tease = 0.0
        elif d < SIGHT and math.hypot(*self.pull) > 100:
            self.tease += dt
        else:
            self.tease = max(0.0, self.tease - dt / 2)
        return (self.hunt and not self.rest and self.tease > 1.5 / self.much("hunt") ** 0.5
                and self.state not in ("sleep", "happy", "petted", "stretch", "push"))

    def _stalk(self, dt):
        cx, cy = self.w.cursor
        d = self._prey_distance()
        if not self.hunt or self.age > 4 or d > SIGHT * 1.7:
            self.leave_alone(60)
            return self.enter("look", 1.5)
        if abs(cx - self.x) > 6:
            self.facing = 1 if cx > self.x else -1
        if d > SIGHT:  # creep closer
            p = None if self.free else self.w.ledge(self.ledge, self.x)
            x = self.x + self.facing * WALK * self.pace * 0.6 * dt
            self.x = max(p.x0, min(p.x1, x)) if p else x
        elif d < 40:  # someone wants to pet or pick it up
            self.leave_alone(60)
            return self.enter("sit", 3)
        elif self.left <= 0:
            t = 0.2 + d / 700
            dx, dy = cx - self.x, cy + REACH - self.y
            self.vx, self.vy = dx / t, dy / t - GRAVITY * t / 2
            self.ledge = self.owner = None
            self.enter("pounce", t)

    def _pounce(self, dt):
        cx, cy = self.w.cursor
        if self.left > 0.06:  # steer a little; a quick pointer still gets away
            want = (cx - self.x) / self.left
            self.vx += max(-1500 * dt, min(1500 * dt, want - self.vx))
            want = (cy + REACH - self.y) / self.left - GRAVITY * self.left / 2
            self.vy += max(-1500 * dt, min(1500 * dt, want - self.vy))
        self.vy += GRAVITY * dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        if self.hunt and math.hypot(cx - self.x, cy + REACH - self.y) < 24:
            self.body, self.shakes = Swing(self.w.cursor, (self.vx, self.vy)), []
            self.emit("heart")
            return self.enter("hang", random.uniform(10, 16))
        if self.left < -0.05:
            self.leave_alone(random.uniform(60, 150))
            self.fall(self.vx * 0.5, self.vy)

    def _hang(self, dt):
        self.body.step(self.w.cursor, dt)
        self.x, self.y = self.body.p[1]
        if self._shaken_off() or self.left <= 0 or self.cursor_still > 5 or not self.hunt:
            self.let_go()

    def _shaken_off(self):
        """Quick changes of direction."""
        for axis in (0, 1):
            v = self.pull[axis]
            if abs(v) > 500:
                way = (axis, v > 0)
                mine = [s for s in self.shakes if s[1][0] == axis]
                if not mine or mine[-1][1] != way:
                    self.shakes.append((self.clock, way))
        self.shakes = [s for s in self.shakes if self.clock - s[0] < 1.2]
        return len(self.shakes) >= 5

    def _count_beats(self):
        if not self.beat:
            return
        phase = self.beat[1]
        if phase < self.last_phase - 0.5:
            self.beats += 1
            if self.state == "dance" and self.beats % (2 if self.lively > LIVELY else 4) == 0:
                self.emit("note")
            if self.state == "dance":
                self._dance_beat()
        self.last_phase = phase

    def _air(self, dt):
        self.vy = min(self.vy + GRAVITY * dt, 1400)
        old = self.y
        self.x += self.vx * dt
        self.y += self.vy * dt
        x0, x1, bottom = self.w.bounds()
        if not x0 + 16 < self.x < x1 - 16:
            self.x = max(x0 + 16, min(x1 - 16, self.x))
            self.vx *= -0.4
        if self.state == "jump" and self.jump_to == "home" and self.left <= 0.3:
            return self.go_home() if self.house else self.fall(self.vx, self.vy)
        if self.vy > 0:
            target = self.jump_to if self.state == "jump" and self.left > 0 else None
            for_us = self.w.landing(self.x, old, self.y)
            if target and for_us and for_us.id != target:
                aim = self.w.ledge(target, self.x)
                for_us = aim if aim and old <= aim.y <= self.y else None
            if for_us:
                hard = self.vy > 900
                self.land(for_us)
                if hard:
                    self.shaken = 0.8
                return
        if self.y > self.w.screen_at(self.x, self.y)[1] + self.w.screen_at(self.x, self.y)[3]:
            self._rescue()
        elif self.y > bottom + 50:
            self._rescue()

    def _rescue(self):
        """Below the floor (a panel covers it): put the cat on the lowest ledge here."""
        here = [p for p in self.w.ledges if p.x0 <= self.x <= p.x1]
        if here:
            self.land(max(here, key=lambda p: p.y))
        elif self.w.ledges:
            p = max(self.w.ledges, key=lambda p: (p.y, p.x1 - p.x0))
            self.x = (p.x0 + p.x1) / 2
            self.land(p)
        else:
            s = self.w.screen_at(self.x)
            self.y, self.vy = s[1] + s[3], 0

    def _ride(self):
        """Follow the window under our feet; fall when it disappears."""
        if self.free:
            return True
        win = self.w.window(self.owner) if self.owner else None
        if win and self.anchor:
            dx, dy = win["g"][0] - self.anchor[0], win["g"][1] - self.anchor[1]
            if dx or dy:
                self.x += dx
                self.y += dy
                if self.goal is not None:
                    self.goal += dx
                self.anchor = win["g"][:2]
                if self.state != "push":
                    self.shaken = 0.5
        p = self.w.ledge(self.ledge, self.x)
        if not p:
            # e.g. a panel appeared over the floor, or a button list was refreshed
            p = next((q for q in self.w.ledges if q.x0 <= self.x <= q.x1 and abs(q.y - self.y) < 5), None)
            if not p:
                if self._cling(self.ledge):
                    pass
                elif self.state in ("sit", "sleep", "look", "walk", "push", "climb", "dance", "happy", "petted", "stretch"):
                    self.lose_ground()
                else:                              # in the middle of a hunt or a game
                    self.fall()
                return False
            self.ledge, self.owner = p.id, p.owner
            win = self.w.window(p.owner)
            self.anchor = win["g"][:2] if win else None
        self.x, self.y = max(p.x0, min(p.x1, self.x)), p.y
        return True

    def inherit(self, old, box, new):
        """The window under our feet goes on as another one, e.g. a picture that grows into its window: ride along."""
        if self.owner != old or self.free or self.state not in ("sit", "sleep", "look", "walk", "dance", "happy", "petted"):
            return
        self.ledge = self.owner = new
        if not self.surf:
            self.goal = self.after = None
            self.enter("sit", 2)
            self.emit("bang")
            self.surf = [max(0.1, min(0.9, (self.x - box[0]) / max(1, box[2]))), None, 0.0, 0.0]

    def _surf(self, dt):
        """On top of a window that flies and grows, until it stands still."""
        self.known = {w["id"] for w in self.w.windows if w["kind"] != "dock"}
        seat, box, still, gone = self.surf
        win = self.w.window(self.owner)
        if not win:                               # between two of its forms
            self.surf[3] = gone + dt
            return self.lose_ground() if gone > 0.7 else None
        g = list(win["g"])
        still = still + dt if g == box else 0.0
        self.surf = [seat, g, still, 0.0]
        s = self.w.screen_at(g[0] + g[2] / 2, g[1])
        x = max(s[0] + 34, min(s[0] + s[2] - 34, g[0] + seat * g[2]))
        y = max(s[1] + 66, g[1])                  # a window that fills the screen has no room above it
        k = min(1, dt * 16)
        self.x += (x - self.x) * k
        self.y += (y - self.y) * k
        if still < 0.4:
            self.shaken = 0.3
            return
        self.surf = None
        p = self.w.ledge(self.owner, x)
        if p:
            self.x = x
            self.land(p)
        else:
            self.lose_ground()

    def _notice_windows(self):
        ids = {w["id"] for w in self.w.windows if w["kind"] != "dock"}
        new = ids - self.known if self.known is not None else set()
        self.known = ids
        if not new:
            return
        self.emit("bang")
        windows = {w["id"] for w in self.w.windows if w["id"] in new and w["kind"] == "win"}
        if self.magic and not self.spell and windows and random.random() < 0.8:
            places = self._far_places(windows)
            if places and self.travel(places):
                return
        targets = [t for t in self._jump_targets() if t[0].owner in new]
        if targets and random.random() < 0.7:
            self.jump(*random.choice(targets))
        else:
            g = self.w.window(next(iter(new)))["g"]
            self.facing = 1 if g[0] + g[2] / 2 > self.x else -1
            self.enter("look", 1.5)

    def _climb(self, dt):
        wall = next((k for k in self.w.walls if k.id == self.wall.id and k.side == self.wall.side), None)
        if not wall or self.y > wall.bottom + 30:
            return self.lose_ground()
        self.y += wall.top - self.wall.top
        self.x = wall.x
        self.wall = wall
        self.y -= CLIMB * dt
        if self.y <= wall.top + 4:
            x = wall.x + wall.side * 14
            p = self.w.ledge(wall.id, x)
            if not p:
                return self.lose_ground(-wall.side * 60)
            self.x = x
            self.land(p)

    def _walk(self, dt):
        p = self.w.ledge(self.ledge, self.x)
        if self.state == "push":
            wall = next((k for k in self.w.walls if k.id == self.wall.id and k.side == self.wall.side), None)
            if not wall or self.left <= 0 or not self.push:
                return self.enter("sit", 2)
            self.nudge(wall.id, self.facing * 40 * dt)
            self.x = max(p.x0, min(p.x1, wall.x - wall.side * 24))
            return
        speed = (RUN if self.after == "cursor" else WALK) * self.pace
        self.facing = 1 if self.goal > self.x else -1
        step = speed * dt
        if self.after == "cursor":
            self.goal = self.w.cursor[0]
        done = abs(self.goal - self.x) <= step + (22 if self.after == "cursor" else 0)
        if not done:
            self.x += self.facing * step
        off = not p.x0 <= self.x <= p.x1
        if off and self.after == "drop":
            return self.fall(self.facing * 70, -120)
        if off:
            self.x = max(p.x0, min(p.x1, self.x))
            done = True
        if self.left <= 0:
            return self.enter("sit", 2)
        if not done:
            return
        after, self.goal, self.after = self.after, None, None
        if isinstance(after, tuple):
            wall = next((k for k in self.w.walls if k.id == after[1].id and k.side == after[1].side), None)
            if wall and abs(wall.x - self.x) < 40:
                self.wall, self.facing = wall, wall.side
                if after[0] == "push":
                    return self.enter("push", random.uniform(0.8, 1.6))
                self.x, self.y = wall.x, self.y - 6
                self.ledge = self.owner = None
                return self.enter("climb")
        self.enter("look" if after == "cursor" else "sit", random.uniform(1.5, 4))

    # --- choosing what to do next -------------------------------------------
    def _jump_targets(self):
        out = []
        for p in self.w.ledges:
            if p.id == self.ledge:
                continue
            x = max(p.x0 + 10, min(p.x1 - 10, self.x + random.uniform(-160, 160)))
            if -500 < self.y - p.y < 330 and abs(x - self.x) < 420 and abs(self.y - p.y) > 8:
                top = min(self.y, p.y) - 80
                if top > self.w.screen_at(x, p.y)[1] - 40:
                    out.append((p, x))
        return out

    def _decide(self):
        if self.state not in ("sleep", "stretch") and self._misbehave():
            return
        if self.free:
            return self._decide_free()
        p = self.w.ledge(self.ledge, self.x)
        if self.state == "sleep" and self.cursor_still < 60:
            return self.enter("stretch", 2.6)
        if self.state == "stretch":
            self.wander = True
        if self.wander:
            self.wander = False
            far = p.x0 + 8 if self.x - p.x0 > p.x1 - self.x else p.x1 - 8
            return self.walk_to(max(self.x - 500, min(self.x + 500, far)))
        options = [(3, "sit"), (4, "stroll")]
        if self.cursor_still > 60:
            options.append((8, "sleep"))
        walls = [k for k in self.w.walls if k.id != self.owner and p.x0 <= k.x - k.side * 4 <= p.x1
                 and k.top < self.y - 50 and k.bottom >= self.y - 40]
        if walls:
            options.append((3, "climb"))
        shovable = [k for k in walls if (self.w.window(k.id) or {}).get("movable")]
        if self.push and shovable:
            options.append((2 * self.much("push"), "push"))
        jumps = self._jump_targets()
        if jumps:
            options.append((4, "jump"))
        if self.may["roam"]:
            options.append((8 * self.much("roam"), "roam"))
        if self.magic and not self.whim and self._far_places():
            options.append((6, "portal"))
        if p.kind != "floor" and not self.may["roam"]:
            options.append((1, "drop"))
        if self.house and not self.home_rest:
            hx, hy = self._door()
            if -500 < self.y - hy < 330 and abs(hx - self.x) < 420:
                options.append((6 if self.cursor_still > 30 else 1, "home"))
        cx, cy = self.w.cursor
        if p.x0 <= cx <= p.x1 and abs(cx - self.x) < 500 and -30 < self.y - cy < 160:
            options.append((4, "cursor"))
        pick = random.choices([o[1] for o in options], [o[0] for o in options])[0]
        if self.state == "sleep" and self.cursor_still > 60:
            pick = "sleep"
        if pick == "sit":
            self.enter("sit", random.uniform(3, 8))
        elif pick == "stroll":
            a, b = max(p.x0 + 6, self.x - 350), min(p.x1 - 6, self.x + 350)
            self.walk_to(random.uniform(min(a, b), max(a, b)))
        elif pick == "sleep":
            self.enter("sleep", 20)
        elif pick in ("climb", "push"):
            k = random.choice(walls if pick == "climb" else shovable)
            self.walk_to(k.x - k.side * 4, (pick, k))
        elif pick == "jump":
            elems = [j for j in jumps if j[0].kind == "elem"]
            self.jump(*random.choice(elems if elems and random.random() < 0.5 else jumps))
        elif pick == "roam":
            self._go(self._spot())
        elif pick == "portal":
            self.travel() or self.enter("sit", 3)
        elif pick == "home":
            hx, hy = self._door()
            self.jump(Ledge("home", "home", hy, hx, hx), hx)
        elif pick == "drop":
            self.walk_to(p.x0 - 12 if self.x - p.x0 < p.x1 - self.x else p.x1 + 12, "drop")
        elif pick == "cursor":
            self.walk_to(cx, "cursor")

    # --- how it looks --------------------------------------------------------
    def _gaze(self, reach):
        """Pupils towards the pointer, or towards the active window while the pointer rests."""
        tx, ty = self.w.cursor
        if self.cursor_still > 4 and self.state == "home":
            win = next((w["g"] for w in self.w.windows if w["active"]), None)
            if win:
                tx, ty = win[0] + win[2] / 2, win[1] + win[3] / 2
        dx, dy = tx - self.x, ty - (self.y - 25)
        d = math.hypot(dx, dy)
        if d < 30 or d > reach:
            return "open"
        side = lambda v: 0 if abs(v) < 0.38 * d else 1 if v > 0 else -1
        return f"{side(dx)},{side(dy)}"

    def look(self):
        """Arguments for sprites.cat()."""
        s, frame, eyes, bob, turn = self.state, int(self.clock * 1.5), "open", 0, 0
        blink, facing = self.clock % 4.1 < 0.12, self.facing
        pose = "sit"
        if s in ("fall", "jump"):
            pose, eyes = "air", "open" if s == "jump" else "wide"
        elif s == "cast":
            pose, eyes = ("sit", "closed") if self.age < 0.5 else ("air", "wide")
        elif s == "emerge":
            pose, eyes = "air", "happy"
        elif s == "drag":
            calm = abs(self.body.angle) < 0.6
            pose, eyes = "scruff", "open" if calm else "wide"
        elif s == "roam":
            pose, frame = "walk", int(self.clock * (7 if self.mission[0] in ("spot", "seat") else 14))
        elif s == "feud":
            pose, eyes = {"glare": ("crouch", "wide"), "idle": ("sit", "open")}.get(self.act, ("walk", "wide"))
            frame = int(self.clock * {"glare": 9, "idle": 1.5}.get(self.act, 16))
        elif s in GAME or s in ("flip", "dizzy", "greet"):
            pose, eyes, frame, bob = self._play_look()
        elif s in TOUCHED or s == "perch":
            pose, eyes, frame = self._touch_look()
        elif s in ("flee", "return"):
            pose, eyes = "walk", "wide" if s == "flee" else "open"
            frame = int(self.clock * (18 if s == "flee" else 9))
        elif s == "haul":
            pose, frame = "walk", int(self.clock * 14)
        elif s == "tug":
            pose, eyes, frame = "walk", "closed", -int(self.clock * 10) % 12
        elif s == "yank":
            pose, eyes, frame = "hang", "wide", int(self.clock * 12)
        elif s == "cling":
            pose, eyes, frame = "hang", "wide", int(self.clock * 5)
        elif s == "movie":
            pose, eyes, frame = "lounge", f"{self.facing},-1", int(self.clock * 0.7)
        elif s == "paw":
            pose, eyes, frame = "paw", "open", int(0.25 < (self.age + 0.1) % 0.7 < 0.5)
        elif s == "block":
            chewing = self.clock - self.chomped < 1.6
            eyes = "happy" if chewing or self.age % 5 > 3.5 else "open"
            bob = int(self.clock * 7) % 2 if chewing else 0
        elif s in ("walk", "push"):
            pose = "walk"
            frame = int(self.clock * (14 if self.after == "cursor" else 7))
        elif s == "stalk":
            pose, eyes, frame = "crouch", "wide", int(self.clock * 9)
        elif s == "pounce":
            pose, eyes = "air", "wide"
        elif s == "hang":
            pose, frame = "hang", int(self.clock * 4)
            eyes = "wide" if self.shakes or abs(self.body.angle) > 0.7 else "happy" if self.age % 4 < 2 else "open"
        elif s == "climb":
            pose, frame, turn = "walk", int(self.clock * 8), -90 * self.wall.side
        elif self.napping:
            pose, frame = "sleep", int(self.clock * 0.8)
        elif s == "stretch" or s == "home" and self.mood == "stretch":
            pose, eyes = "stretch", "closed" if self.left > 0.8 else "happy"
            frame = int(self.left > 0.5 and self.left < 2.0)
            if 0.3 < self.clock - self.yawned < 1.8:
                eyes = "yawn"
        elif s == "home":
            pose, eyes = "lounge", "happy" if self.mood == "happy" else self._gaze(5000)
            frame = int(self.clock * 0.7)
        elif s == "petted":
            pose, eyes = "lounge" if self.age > 2.5 else "sit", "closed" if self.clock < self.bliss else "happy"
        elif s == "happy":
            eyes = "happy"
        else:
            eyes = self._gaze(500)
        petted = self.petted
        if petted and self.purr > ROLL:
            turning = self.purr < ROLL + 0.3 or self.left < 0.3
            pose = "roll" if turning else "belly"
            # paws paddle while the belly is being rubbed
            rubbed = self.clock - self.last_stroke < 0.5
            frame = int(self.clock * (7 if rubbed else 1.2))
            eyes = "happy" if rubbed else "closed"
        if self.shaken and self.grounded:
            eyes = "wide"
        elif blink and eyes not in ("wide", "happy", "dizzy"):
            eyes = "closed"
        phones = self.beat is not None and s not in ("climb", "hang", "drag") and pose != "stretch"
        if self.night and self.napping and not phones:
            phones = "cap"
        if petted:
            bob = int(self.clock * 6) % 2   # purring
        elif self.beat and (self.grounded or s == "home") and not self.napping and pose != "stretch":
            phase = self.beat[1]
            bob = 0 if s == "flip" else 2 if phase < 0.22 or phase > 0.92 else 1 if phase < 0.42 or phase > 0.82 else 0
            if s == "dance":
                pose, eyes, frame, bob, facing = self._dance_look(bob)
        return dict(pose=pose, frame=frame % 12, eyes=eyes, bob=bob, phones=phones,
                    facing=facing, turn=turn)
