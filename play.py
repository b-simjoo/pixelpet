"""Games with the user: a ball to throw, fish to eat, tricks for clicks, a welcome.

A mixin for Brain. Nearly all of it answers something the user does; the cat itself only
asks for a game now and then (option "invite").
"""
import math
import random
from dataclasses import dataclass

OPTIONS = ("tricks", "greet", "invite")
INVITE = (1200, 2700)    # seconds between two invitations at the normal level
GAME = ("watch", "fetch", "bat", "bring", "offer", "munch")
BUSY = ("petted", "happy", "flip", "dizzy", "tickled", "ruffled", "rolled", "curled", "call", "tohome")
YARN, FISH = 1, 2        # pictures in toys.py
RADIUS = 11
PULL = 1500.0
ROUNDS = 6               # then the cat needs a nap
FLIP = 0.75
LONG_AWAY = 180          # seconds after idle.py noticed that nobody is there


@dataclass(eq=False)
class Ball:
    kind: int
    tint: int = 0
    x: float = 0.0
    y: float = 0.0           # the middle
    vx: float = 0.0
    vy: float = 0.0
    angle: float = 0.0
    held: bool = False       # by the user
    swept: bool = False      # held by two fingers on the trackpad, not by the pointer
    mouth: bool = False      # by the cat
    lying: bool = False      # put down on the picture itself, not on a ledge
    live: bool = True        # the cat wants it
    on: str = None           # the ledge it rests or rolls on; "bottom" is the edge of the screen
    anchor: tuple = None
    still: float = 0.0

    @property
    def moving(self):
        return not (self.held or self.mouth or self.lying) and (self.on is None or self.vx != 0)


class Play:
    def init_play(self):
        self.likes = dict.fromkeys(OPTIONS, False)
        self.ball = None
        self.unswept = 0.0         # until then scrolling does not take the ball
        self.rounds = 0            # fetched in this game
        self.bats = 0
        self.jog = False           # moving while watching
        self.clicks = []
        self.circling = 0.0        # how far the pointer went around the cat, radians
        self.bearing = None
        self.left_at = None        # when the user went away
        self.returned = False      # the user came back, but may still be at the lock screen
        self.locked = lambda: False
        self.asked = 0.0
        self.welcome = False
        self.invite_rest = random.uniform(*INVITE)
        self.night = False

    # --- user ------------------------------------------------------------------
    def give(self, kind=YARN):
        """Put a ball or a fish on the pointer."""
        self.rounds = 0
        self.ball = Ball(kind, random.randrange(4), *self.w.cursor, held=True)

    def take_ball(self):
        b = self.ball
        b.held, b.mouth, b.lying, b.on, b.live, b.still = True, False, False, None, True, 0.0
        b.swept, self.pushes = False, []

    def throw_ball(self, vx, vy):
        b = self.ball
        if math.hypot(vx, vy) < 120:       # a plain click: a little toss
            vx, vy = random.choice((-1, 1)) * 160, -380
        b.held, b.live, b.swept, self.pushes = False, True, False, []
        self.unswept = self.clock + 0.3
        b.vx, b.vy = max(-1500, min(1500, vx)), max(-1300, min(1300, vy))
        self.leave_alone(60)

    def clicks_of_late(self):
        """Clicks in quick succession before this one: somebody wants it awake."""
        self.clicks = [t for t in self.clicks if self.clock - t < 1.2]
        self.clicks.append(self.clock)
        return len(self.clicks) > 2

    def clicked(self):
        """One more click on the cat: True if it answered with more than a heart."""
        self.clicks = [t for t in self.clicks if self.clock - t < 2.5] + [self.clock]
        if not self.likes["tricks"] or not self.grounded or self.state in GAME:
            return False
        if len(self.clicks) >= 6:          # enough is enough
            self.clicks = []
            self.emit("bang")
            self.facing = -1 if self.w.cursor[0] > self.x else 1
            self.throw(self.facing * 260, -420)
            return True
        if self.state == "flip":
            return True
        if len(self.clicks) >= 2 and self.clock - self.clicks[-2] < 0.5:
            self.goal = self.after = None
            self.enter("flip", FLIP)
            return True
        return False

    def came_back(self):
        """The user is here again."""
        if self.likes["greet"] and self.left_at is not None and self.clock - self.left_at > LONG_AWAY:
            self.returned = True
        self.left_at = None

    # --- the ball ----------------------------------------------------------------
    def _move_ball(self, dt):
        b = self.ball
        if not b:
            return
        if self.w.busy():
            self.ball = None
            return
        if b.held:
            self._watch_fingers()
            if b.swept or not b.held:
                return
            b.angle += (self.w.cursor[0] - b.x) * 2
            b.x, b.y = self.w.cursor
            return
        if b.mouth:
            b.x, b.y = self.x + self.facing * 26, self.y - 20
            return
        b.still = 0.0 if b.moving or b.live else b.still + dt
        if b.still > 45:
            self.ball = None
            return
        if b.lying:
            return
        s = self.w.screen_at(b.x, b.y)
        bottom = s[1] + s[3]
        if b.on and b.on != "bottom":
            p = self.w.ledge(b.on, b.x, 0)
            if not p:
                b.on = None
            else:
                win = self.w.window(p.owner)
                at = win["g"][:2] if win else None
                if at and b.anchor:
                    b.x += at[0] - b.anchor[0]
                b.anchor = at
                b.y = p.y - RADIUS
        if b.on is None:
            b.vy = min(b.vy + PULL * dt, 1500)
            old, b.y = b.y, b.y + b.vy * dt
            if b.vy > 0:
                p = self.w.landing(b.x, old + RADIUS - 1, b.y + RADIUS)
                floor = p.y if p else bottom if b.y + RADIUS >= bottom else None
                if floor is not None:
                    b.y = floor - RADIUS
                    if b.vy > 170:
                        b.vy *= -0.55
                        b.vx *= 0.85
                    else:
                        b.vy, b.on = 0.0, p.id if p else "bottom"
                        win = self.w.window(p.owner) if p else None
                        b.anchor = win["g"][:2] if win else None
        else:
            v = max(0.0, abs(b.vx) - 230 * dt)
            b.vx = math.copysign(v, b.vx) if v else 0.0
        b.x += b.vx * dt
        b.angle += math.degrees(b.vx * dt / RADIUS)
        x0, x1, _ = self.w.bounds()
        if not x0 + RADIUS < b.x < x1 - RADIUS:
            b.x = max(x0 + RADIUS, min(x1 - RADIUS, b.x))
            b.vx *= -0.6

    # --- the cat's side ------------------------------------------------------------
    def _call_out(self):
        """Out of the house or the editor when there is something to play with, or somebody to meet."""
        if self.returned and self.clock - self.asked > 0.7 and not self.w.busy():
            self.asked = self.clock
            if not self.locked():
                self.returned, self.welcome = False, self.likes["greet"]
        if self.welcome or self.ball and self.ball.live:
            if self.state == "home":
                self.fall(random.choice((-130, 130)), -260)
            elif self.state == "away":
                self.come_back()

    def _run(self, x, y, speed, dt, near=6):
        """One step over the picture; True when there."""
        s = self.w.screen_at(x, y)
        x, y = max(s[0] + 20, min(s[0] + s[2] - 20, x)), max(s[1] + 50, min(s[1] + s[3], y))
        dx, dy = x - self.x, y - self.y
        d, step = math.hypot(dx, dy), speed * dt
        if abs(dx) > 4:
            self.facing = 1 if dx > 0 else -1
        if d <= max(step, near):
            return True
        self.x, self.y = self.x + dx / d * step, self.y + dy / d * step
        return False

    def _hearts(self, n):
        """Side by side, one after another."""
        self.particles += [("heart", self.clock + i * 0.18, (i - (n - 1) / 2) * 8) for i in range(n)]

    def _off_ledge(self):
        self.free = True
        self.ledge = self.owner = None

    def _beside_pointer(self):
        cx, cy = self.w.cursor
        s = self.w.screen_at(cx, cy)
        side = -1 if self.x < cx else 1
        if not s[0] + 30 < cx + side * 75 < s[0] + s[2] - 30:
            side = -side
        return cx + side * 75, cy + 30

    def _circled(self, dt):
        """The pointer goes round and round the cat."""
        dx, dy = self.w.cursor[0] - self.x, self.w.cursor[1] - (self.y - 25)
        old, self.bearing = self.bearing, None
        if self.likes["tricks"] and 25 < math.hypot(dx, dy) < 280:
            self.bearing = math.atan2(dy, dx)
            if old is not None:
                turn = (self.bearing - old + math.pi) % (2 * math.pi) - math.pi
                if abs(turn) < 1.6:
                    self.circling += turn
                else:                      # straight across: that is no circle
                    self.circling *= 0.5
        self.circling -= math.copysign(min(abs(self.circling), 1.5 * dt), self.circling)
        if abs(self.circling) > 3.2 * 2 * math.pi:
            self.circling = 0.0
            self.leave_alone(30)
            self.goal = self.after = self.mission = None
            self.enter("dizzy", 3.6)
            self.giddy = False
            return True
        return False

    def _play(self, dt):
        """True while the cat is busy with the user."""
        ball = self.ball
        if self.state == "flip":
            if self.left <= 0:
                self.emit("star")
                self.enter("happy", 1.4)
            return True
        if self.state == "dizzy":
            if int(self.age * 3) != int((self.age - dt) * 3):
                self.emit("star")
            if self.giddy and self.left > 0.6:     # staggers about
                v = 40 * math.sin(self.age * 2.4)
                self.facing = 1 if v > 0 else -1
                self._shift(v * dt)
            if self.left <= 0:
                self.enter("sit", 2)
            return True
        if self.state == "greet":
            if self.left <= 0 or self._run(*self._beside_pointer(), 260, dt, 14):
                self._hearts(3)
                self.leave_alone()
                self.enter("happy", 3)
            return True
        if not ball:
            if self.state in GAME:
                self.enter("sit", 2)
            if self.portals or self.w.busy() or self.state in BUSY:
                return False
            if self.welcome:
                self.welcome = False
                self.goal = self.after = self.mission = None
                self._off_ledge()
                self.enter("greet", 8)
                return True
            if self._circled(dt):
                return True
            return self._invite(dt)
        self.circling = 0.0
        if self.state in BUSY or self.portals:
            return False
        if self.state not in GAME:
            if not ball.live:
                return False
            self.goal = self.after = self.mission = None
            self.enter("watch")
        self.rest = max(self.rest, 30)
        getattr(self, "_" + self.state)(ball, dt)
        return True

    def _invite(self, dt):
        self.invite_rest = max(0.0, self.invite_rest - dt * self.much("invite"))
        typed = max(self.keys[-1:] + self.ed_keys[-1:], default=-99)
        if (self.invite_rest or not self.likes["invite"] or self.cursor_still > 15 or self.clock - typed < 20
                or self.state not in ("sit", "walk", "roam", "look")):
            return False
        self.rounds = 0
        self.ball = Ball(YARN, random.randrange(4), self.x, self.y, mouth=True)
        self.goal = self.after = self.mission = None
        self.invite_rest = random.uniform(*INVITE)
        self._off_ledge()
        self.enter("bring")
        return True

    def _watch(self, ball, dt):
        self.facing = 1 if ball.x > self.x else -1
        self.jog = False
        if ball.held:
            self.age = 0.0
            if math.dist((ball.x, ball.y), (self.x, self.y)) > 260:   # come and play
                self._off_ledge()
                self.jog = True
                self._run(ball.x, ball.y + 40, 240, dt)
        elif self.age > 0.3:
            self.bats = random.choice((0, 0, 1, 2)) if ball.kind != FISH else 0
            self._off_ledge()
            self.enter("fetch", 14)

    def _fetch(self, ball, dt):
        if ball.held:
            return self.enter("watch")
        if self.left <= 0:
            ball.live = False
            return self.enter("sit", 3)
        self._run(ball.x, ball.y + RADIUS, 340, dt)
        if math.dist((ball.x, ball.y + RADIUS), (self.x, self.y)) > 26:
            return
        if self.bats:                       # not yet: hit it once more
            self.bats -= 1
            ball.on = None
            ball.vx, ball.vy = self.facing * random.uniform(250, 500), -random.uniform(300, 520)
            return self.enter("bat", 0.45)
        ball.vx = ball.vy = 0.0
        ball.on, ball.lying = None, ball.kind == FISH
        if ball.kind == FISH:
            ball.x, ball.y = self.x + self.facing * 26, self.y - 9
            return self.enter("munch", 2.4)
        ball.mouth = True
        self.enter("bring")

    def _bat(self, ball, dt):
        if ball.held or self.left <= 0:
            self.enter("watch" if ball.held else "fetch", 14)

    def _munch(self, ball, dt):
        if ball.held:                       # snatched away
            return self.enter("watch")
        if self.left <= 0:
            self.ball = None
            self._hearts(2)
            self.say("meow")
            self.sticky = "paw", "ear", "chest"
            self.enter("happy", 2.5)

    def _bring(self, ball, dt):
        if not ball.mouth:
            return self.enter("watch" if ball.held else "fetch", 14)
        if not self._run(*self._beside_pointer(), 230, dt, 14) and self.age < 9:
            return
        self.facing = 1 if self.w.cursor[0] > self.x else -1
        ball.mouth, ball.lying, ball.live = False, True, False
        ball.x, ball.y = self.x + self.facing * 30, self.y - RADIUS
        self.rounds += 1
        if self.rounds >= ROUNDS:
            self.rounds = 0
            return self.enter("sleep", 12)
        self.emit("heart")
        self.enter("offer", 12)

    def _offer(self, ball, dt):
        if ball.held:
            return self.enter("watch")
        if self.left <= 0:                  # nobody wants to play
            self.ball = None
            self.enter("sit", 3)

    # --- how it looks ----------------------------------------------------------------
    @property
    def lift(self):
        """Pixels above the ground, and degrees turned, in a somersault or when dizzy."""
        if self.state == "flip":
            u = max(0.0, min(1.0, self.age / FLIP))
            return 74 * math.sin(math.pi * u), -360 * self.facing * u
        if self.state == "ready":              # rears up towards the goal
            ledge, x = self.leap
            steep = math.atan2(self.y - ledge.y, abs(x - self.x) + 60)
            return 0.0, -self.facing * max(-20, min(38, math.degrees(steep))) * max(0.0, 1 - max(0.0, self.left) / 0.35)
        if self.state in ("jump", "pounce"):   # along the way it flies
            if self.flop:
                return 0.0, 22 * math.sin(self.age * 15)
            return 0.0, self.facing * max(-40, min(45, math.degrees(math.atan2(self.vy, abs(self.vx) + 250))))
        if self.state == "dizzy":
            return 0.0, 11 * math.sin(self.age * 6) * min(1, self.left)
        if self.state in ("rolled", "perch", "tickled"):
            return self._touch_lift()
        return 0.0, 0.0

    def _play_look(self):
        """pose, eyes, frame, bob for a state of this file."""
        s = self.state
        if s == "flip":
            return "air", "happy", 0, 0
        if s == "dizzy":
            return ("walk", "dizzy", int(self.clock * 7), 0) if self.giddy and self.left > 0.6 else ("sit", "dizzy", 0, 0)
        if s in ("fetch", "bring", "greet") or s == "watch" and self.jog:
            return "walk", "happy" if s == "greet" else "open", int(self.clock * 15), 0
        if s == "watch":
            return "crouch", "wide", int(self.clock * 9), 0
        if s == "bat":
            return "paw", "wide", int(self.age > 0.08 and self.age < 0.3), 0
        if s == "munch":
            return "sit", "happy", 0, int(self.clock * 7) % 2
        return "sit", self._gaze(5000), int(self.clock * 3), 0        # offer: tail going
