"""The "Show" buttons in the settings: the cat comes to that window and does the thing at once, also when it is switched off.

A mixin for Brain. Each show is a generator that goes on by one step of the brain at every `yield`; in between the cat does what it always does.
What a show needs is lent to it and taken back at the end. Windows are bothered only if they are the settings themselves (OWN), and no text is touched.
"""
import math
import random

from world import Ledge

OWN = "settings"         # the id of the settings window, see Controls.feed
LONGEST = 80             # seconds
BEATS = 110              # a minute, of the music that is only pretended
FULL, HELD = "Not while something fills the screen.", "Let go of the cat first."
SHY = "There is not enough room beside this window. Make it smaller or move it."


class NotNow(Exception):
    """Why it cannot be shown, in words for the user."""


class Show:
    def init_show(self):
        self.demo = None           # what is being shown: a key of the settings, or "pace", "call", "home"
        self.script = None
        self.demo_from = 0.0
        self.returns = []          # what puts everything back
        self.excuse = None         # why it did not work; the panel takes it from here
        self.stagehand = lambda what: None      # for what only pet.py can do: "large" and "small" for the settings, "ripple", "still"

    def show(self, key):
        self.show_over()
        self.excuse = None
        act = getattr(self, "_show_" + key)
        if self.w.busy():
            self.excuse = FULL
        elif self.state == "drag":
            self.excuse = HELD
        else:
            self.demo, self.script, self.demo_from = key, act(), self.clock
            self.leave_alone(40)

    def show_over(self):
        """Back to life as it was, at whatever moment."""
        if not self.demo:
            return
        self.demo = None
        self.script.close()
        for back in reversed(self.returns):
            back()
        self.returns = []
        if self.state == "tostage":
            self.enter("sit", 2)
        elif self.state in ("sit", "sleep"):
            self.left = min(self.left, 3)

    def _perform(self, dt):
        """True while the show itself moves the cat."""
        self.step_time = dt
        if self.state == "drag" or self.w.busy() or self.clock - self.demo_from > LONGEST:
            self.show_over()
            return False
        try:
            next(self.script)
        except StopIteration:
            self.show_over()
        except NotNow as e:
            self.excuse = str(e)
            self.show_over()
        return self.state == "tostage"

    # --- tools ---------------------------------------------------------------------
    def _lend(self, *keys):
        """Allowed for the time of the show."""
        for key in keys:
            for box in (self.may, self.likes, self.ways):
                if key in box:
                    self.returns.append(lambda b=box, k=key, was=box[key]: b.__setitem__(k, was))
                    box[key] = True
                    break
            else:
                self.returns.append(lambda k=key, was=getattr(self, key): setattr(self, k, was))
                setattr(self, key, True)

    def _wait(self, secs):
        end = self.clock + secs
        while self.clock < end:
            yield

    def _while(self, *states, secs=60):
        end = self.clock + secs
        while self.state in states and self.clock < end:
            yield

    def _edge(self):
        """On the upper edge of the settings, not far from the pointer; beside the pointer if there is no room."""
        cx = self.w.cursor[0]
        tops = [p for p in self.w.ledges if p.id == OWN and p.x1 - p.x0 > 120 and p.y >= self.w.screen_at(p.x0 + 9, p.y)[1] + 60]
        if not tops:
            return self._near()
        p = min(tops, key=lambda p: max(p.x0 - cx, cx - p.x1, 0))
        return max(p.x0 + 50, min(p.x1 - 50, cx - 120)), p.y

    def _near(self, far=140):
        cx, cy = self.w.cursor
        s = self.w.screen_at(cx, cy)
        side = 1 if cx - far < s[0] + 40 else -1
        return cx + side * far, max(s[1] + 70, min(s[1] + s[3] - 10, cy + 40))

    def _come(self, where):
        """Out of wherever it is and to its place, in about a second."""
        if self.state == "away":
            self.come_back()
        elif self.state == "home":
            self.x, self.y = self._door()
        self.goal = self.after = self.mission = self.wall = self.surf = self.begged = self.ball = None
        self.portals, self.tired, self.binge, self.flop = [], [], 0, False
        s = self.w.screen_at(self.x, self.y)
        self.x, self.y = max(s[0] + 20, min(s[0] + s[2] - 20, self.x)), max(s[1] + 50, min(s[1] + s[3], self.y))
        self.enter("tostage")
        self._off_ledge()
        self.jog = True
        speed = max(340.0, math.dist(where(), (self.x, self.y)) / 0.9)
        while self.state == "tostage" and self.age < 2.5 and not self._run(*where(), speed, self.step_time, 4):
            yield
        if self.state != "tostage":
            return
        self.x, y = where()
        p = next((p for p in self.w.ledges if p.id == OWN and p.x0 <= self.x <= p.x1 and abs(p.y - y) < 3), None)
        self.y = y
        if p:
            self.free = False
            self.land(p)
        self.enter("sit", 60)

    def _own(self):
        win = self.w.window(OWN)
        if not win:
            raise NotNow("The settings window has to be open for that.")
        return win

    def _strolls(self, dx, dy):
        """A place that far from here, on the screen."""
        s = self.w.screen_at(self.x, self.y)
        if not s[0] + 40 < self.x + dx < s[0] + s[2] - 40:
            dx = -dx
        return self.x + dx, max(s[1] + 70, min(s[1] + s[3] - 10, self.y + dy))

    # --- daily life ------------------------------------------------------------------
    def _show_roam(self):
        self._lend("roam")
        yield from self._come(self._edge)
        for dx, dy in ((190, 150), (-150, 90)):               # right across the window
            self._go(("spot", *self._strolls(dx, dy)))
            yield from self._while("roam", secs=9)
            yield from self._wait(0.8)

    def _show_pace(self):
        yield from self._come(self._edge)
        for way in (1, -1):
            self.walk_to(self._strolls(way * 170, 0)[0])
            yield from self._while("walk", secs=8)

    def _show_sleep(self):
        yield from self._come(self._edge)
        self.curl, self.nap_for = True, 60
        self._settle_down(watch=1.5)
        yield from self._while("settle")
        yield from self._while("sleep", secs=6)

    def _show_elements(self):
        self._lend("elements")
        yield from self._come(self._edge)
        for _ in range(3):
            yield from self._wait(0.6)                        # they are told with the next list of windows
            spots = [p for p in self.w.ledges if p.owner == OWN and p.kind == "elem" and p.id != self.ledge and p.x1 - p.x0 > 40]
            near = sorted(((abs((p.x0 + p.x1) / 2 - self.x) + abs(p.y - self.y), n) for n, p in enumerate(spots)))[:6]
            near = [spots[n] for d, n in near if d > 40 and abs(spots[n].y - self.y) < 440]
            if not near:
                raise NotNow("There is no button in reach. Move this window down a little.")
            p = random.choice(near)
            self.jump(p, max(p.x0 + 10, min(p.x1 - 10, self.x + random.uniform(-90, 90))))
            yield from self._while("ready", "jump", "fall", secs=6)
            self.enter("sit", 60)
        yield from self._wait(1)

    def _show_groom(self):
        yield from self._come(self._edge)
        self.wash(2)
        yield from self._while("groom")

    def _show_knead(self):
        yield from self._come(self._edge)
        self.curl, self.nap_for = True, 8
        self.enter("knead", 5)
        yield from self._while("knead", secs=4.9)
        self._settle_down(watch=1)
        yield from self._while("settle")
        yield from self._while("sleep", secs=3)

    def _show_zoom(self):
        yield from self._come(self._edge)
        self._dash_about()
        yield from self._while("zoom", "look")

    def _show_bunt(self):
        yield from self._come(lambda: (self.w.cursor[0], self.w.cursor[1] + 26))
        self.enter("bunt", 3)
        yield from self._while("bunt", "rear")

    def _show_clumsy(self):
        yield from self._come(lambda: (self._edge()[0], self._edge()[1] + 170))
        s = self.w.screen_at(self.x, self.y)
        ledge = self.w.ledge(OWN, self.x) or Ledge("nowhere", "free", max(s[1] + 60, self.y - 150), self.x, self.x)
        self.leap = ledge, self.x + self.facing * 60
        self.enter("ready", 1.0)
        yield from self._while("ready", secs=0.95)
        if self.state != "ready":
            return
        self.vx, self.vy, self.jump_to, self.leap_from = self.facing * 90, -540, None, None
        self.flop, self.ledge = True, None
        self.enter("jump", 9)
        self.emit("bang")
        yield from self._while("jump", secs=5)
        yield from self._while("groom", "look", secs=5)

    def _show_cap(self):
        """Pet.tick makes it night meanwhile."""
        yield from self._come(self._edge)
        self.curl = False
        self.enter("sleep", 60)
        yield from self._while("sleep", secs=7)

    # --- games -------------------------------------------------------------------------
    def _show_hunt(self):
        self._lend("hunt")
        yield from self._come(self._near)
        rest = self.prowl_rest
        self._stalk_now()
        self.prowl_rest = rest
        yield from self._while("stalk", "pounce")
        yield from self._while("hang", secs=5)
        if self.state == "hang":
            self.let_go()
        yield from self._while("fall", secs=3)

    def _show_tricks(self):
        yield from self._come(self._edge)
        self.enter("flip", 0.75)
        yield from self._while("flip", "happy")
        self.giddy = False
        self.enter("dizzy", 3.6)
        yield from self._while("dizzy")

    def _show_invite(self):
        yield from self._come(lambda: self._near(380))
        self._ask_for_a_game()
        yield from self._while("bring", "offer")

    def _show_hide(self):
        self._own()
        self._lend("hide")
        yield from self._come(self._edge)
        spots = self._nooks(self._own())
        if not spots:
            raise NotNow(SHY)
        rest = self.hide_rest
        self._go(("hide", OWN, min(spots, key=lambda s: math.dist(self._stand(self._own(), s, 0), (self.x, self.y)))))
        yield from self._while("roam", secs=14)
        if self.state == "hide":
            self.nook["peeps"], self.hide_rest = 3, rest
        yield from self._while("hide")
        yield from self._while("happy", "fall", secs=3)

    def _show_greet(self):
        yield from self._come(lambda: self._near(420))
        self.enter("greet", 8)
        yield from self._while("greet", "happy")

    # --- typing --------------------------------------------------------------------------
    def _show_typist(self):
        self._own()
        self._lend("typist")
        yield from self._come(self._edge)
        pause, seat = self.pause["typist"], self._typist_seat()
        if not seat or seat[0] != OWN:
            raise NotNow("Click into this window first.")
        self._go(("typist", *seat))
        self.returns.append(lambda: self.pause.update(typist=pause))
        end = None
        while self.state in ("roam", "typist") and (end is None or self.clock < end):
            if end is None and self.state == "typist":
                end = self.clock + 5
            if random.random() < self.step_time * 7:              # as if somebody typed
                self.pressed()
            yield
        if self.state == "typist":
            self._finish()

    def _in_the_way(self, chew=False):
        """In front of a text that is only pretended: right here in the settings."""
        self._lend("typing")
        yield from self._come(self._edge)
        self.returns.append(lambda was=(self.caret, self.keys, self.block_rest): (
            setattr(self, "caret", was[0]), setattr(self, "keys", was[1]), setattr(self, "block_rest", was[2])))
        cx, cy = self.w.cursor
        self.caret = self._near(200)[0], cy - 9, 18
        self.keys = [self.clock]
        self._go(("type",))
        end = None
        while self.state in ("roam", "block") and (end is None or self.clock < end):
            self.keys = [self.clock]
            if end is None and self.state == "block":
                end = self.clock + 5
            if chew and self.state == "block" and 1 < self.age < 1.1:
                self.chomped = self.clock
            yield
        if self.state == "block":
            if chew:
                self.emit("heart")
            self._finish()

    def _show_typing(self):
        yield from self._in_the_way()

    def _show_eat(self):
        yield from self._in_the_way(chew=True)                 # it only chews: _mission() bites nothing while a show goes on

    # --- mischief --------------------------------------------------------------------------
    def _move_own(self, key, state, side_of):
        self._own()
        self._lend(key)
        yield from self._come(self._edge)
        yield from self._wait(0.3)
        win = self._own()
        sides = [s for s in (-1, 1) if self._tug_room(win, side_of(s)) > 60 and self._beside(win, s)]
        if not sides:
            raise NotNow(SHY)
        pause = self.pause[key]
        self.returns.append(lambda: self.pause.__setitem__(key, pause))
        self._go((key, OWN, max(sides, key=lambda s: self._tug_room(win, side_of(s)))))
        yield from self._while("roam", secs=14)
        yield from self._while(state, secs=3.5)
        if self.state == state:
            self._finish()

    def _show_push(self):
        yield from self._move_own("push", "shove", lambda side: -side)

    def _show_tug(self):
        yield from self._move_own("tug", "tug", lambda side: side)

    def _show_shrink(self):
        """The settings fill the screen, until the cat has had enough of that."""
        self._own()
        self._lend("shrink")
        yield from self._come(self._near)
        pause = self.pause["shrink"]
        self.returns += [lambda: self.pause.update(shrink=pause), lambda: self.stagehand("small")]
        self.stagehand("large")
        end = self.clock + 3
        while not self._own().get("max"):
            if self.clock > end:
                raise NotNow("This window does not let itself be maximised.")
            yield
        yield from self._wait(0.5)
        self._go(("shrink", OWN, 0.5))
        yield from self._while("roam", "yank", secs=16)

    def _show_beg(self):
        self._lend("beg")
        yield from self._come(lambda: self._near(260))
        rest = self.pause["beg"]
        self.scrolls, self.begged = [self.clock], self.clock
        self._go(("beg",))
        while self.state == "roam" and self.mission[0] == "beg":
            self.scrolls = [self.clock]
            yield
        yield from self._while("beg", "petted", "happy", secs=14)
        self.scrolls, self.pause["beg"] = [], rest

    def _show_clutter(self):
        yield from self._come(self._edge)
        mine = not self.toys                                   # what was there before stays
        room = self.capacity() - len(self.toys)
        if room < 1:
            raise NotNow("The screen is full of toys already. Sweep them up from the cat's menu.")
        self.binge = min(9, room)
        self.returns.append(lambda: (setattr(self, "binge", 0), mine and self.sweep()))
        yield
        yield from self._while("haul", "sit", secs=12)
        while self.state == "haul" or self.binge or any(t.moving for t in self.toys):
            yield
        yield from self._wait(3)

    # --- magic and music ---------------------------------------------------------------------
    def _show_magic(self):
        self._lend("magic")
        self.stagehand("ripple")
        self.returns.append(lambda: self.stagehand("still"))
        yield from self._come(self._edge)
        yield from self._wait(0.6)
        places = [(p, x) for p, x in self._far_places() if p.owner != OWN] or self._far_places()
        if not places or not self.travel(places):
            raise NotNow("There is no place far enough for a portal.")
        yield from self._while("cast", "emerge")
        yield from self._wait(2)

    def _show_web(self):
        self._lend("web")
        yield from self._come(self._near)
        end = self.clock + 3
        while not (spots := [p for p in self.w.ledges if p.id.startswith("web") and p.x1 - p.x0 > 40]):
            if self.clock > end:
                raise NotNow("No web page is in view. Open one beside this window; Firefox or Chrome need the extension.")
            yield
        p = min(spots, key=lambda p: abs(p.y - self.y) + abs((p.x0 + p.x1) / 2 - self.x))
        yield from self._come(lambda: ((p.x0 + p.x1) / 2, p.y))
        self.free = False
        if self.w.ledge(p.id, self.x):
            self.land(p)
        self.walk_to(self.x + (p.x1 - p.x0) / 2 - 20)
        yield from self._while("walk", secs=6)

    def _show_music(self):
        """Pet.tick takes pretended_beat() for the real one meanwhile."""
        yield from self._come(self._edge)
        self.enter("sit", 60)
        yield from self._while("sit", secs=8)

    def pretended_beat(self):
        """(bpm, phase, period), as beat.py says it, or None."""
        if self.demo != "music" or self.state == "tostage":
            return None
        return BEATS, self.clock * BEATS / 60 % 1, 60 / BEATS

    # --- sound, focus --------------------------------------------------------------------------
    def _show_purr(self):
        yield from self._come(self._near)
        end = self.clock + 6.5                                  # as if a hand stroked it, up to the belly
        while self.clock < end and self.state in ("sit", "petted"):
            if self.clock - self.last_stroke > 0.2:
                self.stroke()
            yield
        yield from self._while("petted", secs=4)

    def _show_meow(self):
        yield from self._come(self._near)
        for what in ("mew", "meow", "trill"):
            self.said_at = -9.0
            self.say(what)
            yield from self._wait(1.3)

    def _show_call(self):
        yield from self._come(lambda: self._near(380))
        was = self.calling, self.call_every
        self.calling, self.call_every = True, 2.0
        self.returns.append(lambda: (setattr(self, "calling", was[0]), setattr(self, "call_every", was[1])))
        yield from self._wait(6)

    def _show_home(self):
        if not self.house:
            raise NotNow("Place a house first, on the page “General”.")
        yield from self._come(self._edge)
        self._to_house()
        yield from self._while("tohome")
        yield from self._while("home", secs=3)
