"""Working in peace: a timer for spells of focus and breaks, and what the cat does about it.

Focus holds the clock and knows nothing of the cat; Attend is a mixin for Brain.

    None --start--> focus --time is up--> call --user reacts--> rest --time is up--> over
                      ^                                                                |
                      +------------- the cat is put into its house --------------------+

Without a timer "focus" goes on until it is stopped.
"""
import math
import random

DEFAULTS = {
    "timed": True, "work": 25, "rest": 5, "long": 15, "rounds": 4,     # minutes, and every how many rounds the long break
    "mood": "sleep",           # sleep | quiet | usual
    "home": True,              # goes into its house, if it has one
    "quiet": True,             # no sounds
    "call": True, "every": 12, # comes and mews when time is up, this many seconds apart
    "notify": True,            # and a notification of the desktop
    "house_starts": False,     # putting the cat into its house starts the first round, too
    "keep": ["greet", "groom", "knead", "sleep", "tricks", "music", "bunt"],     # what stays allowed
}
MOODS = ("sleep", "quiet", "usual")
LIMITS = {"work": (1, 180), "rest": (1, 60), "long": (1, 120), "rounds": (2, 10), "every": (5, 60)}
PATIENCE = 300           # seconds of calling before the break starts by itself


def clean(saved):
    """Whatever the config file contains, sensible settings."""
    out = {**DEFAULTS, "keep": list(DEFAULTS["keep"])}
    for key, value in (saved if isinstance(saved, dict) else {}).items():
        if key in LIMITS and type(value) in (int, float):
            out[key] = int(max(LIMITS[key][0], min(LIMITS[key][1], value)))
        elif key == "mood" and value in MOODS:
            out[key] = value
        elif key == "keep" and isinstance(value, list):
            out[key] = [k for k in value if isinstance(k, str)]
        elif isinstance(DEFAULTS.get(key), bool) and isinstance(value, bool):
            out[key] = value
    return out


class Focus:
    def __init__(self, changed=lambda old, new: None):
        self.changed = changed
        self.set = clean(None)
        self.phase = None
        self.until = None          # when this phase ends, on the clock given to step()
        self.done = 0              # rounds finished in this session
        self.now = 0.0

    def _enter(self, phase, minutes=None):
        old, self.phase = self.phase, phase
        self.until = self.now + minutes * 60 if minutes else None
        self.changed(old, phase)

    def start(self):
        """The first round, or the next one, also from the middle of a break."""
        if self.phase != "focus":
            self._enter("focus", self.set["work"] if self.set["timed"] else None)

    def stop(self):
        if self.phase:
            self.done = 0
            self._enter(None)

    def noticed(self):
        """The user saw the cat calling, or went away: the break begins."""
        if self.phase == "call":
            long = self.done % self.set["rounds"] == 0
            self._enter("rest", self.set["long" if long else "rest"])

    def step(self, now):
        """now: seconds on a clock that only goes forward."""
        self.now = now
        if self.until is None or now < self.until:
            return
        if self.phase == "focus":
            self.done += 1
            self._enter("call", PATIENCE / 60)
        elif self.phase == "call":
            self.noticed()
        elif self.phase == "rest":
            self._enter("over")

    @property
    def left(self):
        """Seconds to go, or None."""
        return None if self.until is None else max(0.0, self.until - self.now)


class Attend:
    def init_attend(self):
        self.calm = None           # None, or how it behaves meanwhile: "sleep" | "quiet"
        self.stay_home = False
        self.calling = False       # wants the user to take a break
        self.call_every = 12.0
        self.called_at = -99.0
        self.noticed = False       # the user reacted; pet.py takes it from here
        self.housed = False        # the user put the cat into its house; the same

    def _to_house(self):
        """On its way home over the picture."""
        self.goal = self.after = self.mission = None
        self._off_ledge()
        self.enter("tohome", 12)

    def _attend(self, dt):
        """True while the cat is busy with the timer. It comes before anything the cat wants itself."""
        if self.state == "tohome":
            if not self.house:
                self.enter("sit", 2)
            elif self._run(*self._door(), 200, dt) or self.left <= 0:
                self.go_home()
                if self.tired:                       # straight to bed
                    self.tired = []
                    self._home("nap", self._nap_time())
            return True
        if not self.calling:
            if self.state == "call":
                self.enter("sit", 3)
            return False
        if self.w.busy() or self.portals:
            return False
        if self.state == "away":
            self.come_back()
            return False
        if self.state == "home" or self.grounded and self.state != "call":
            self.goal = self.after = self.mission = None
            self._off_ledge()
            self.jog = True
            self.enter("call")
            self.called_at = -99.0
        if self.state != "call":
            return False
        x, y = self._beside_pointer()
        if self.jog or math.dist((x, y), (self.x, self.y)) > 240:      # near the pointer, not glued to it
            self.jog = not self._run(x, y, 240, dt, 14)
        else:
            self.facing = 1 if self.w.cursor[0] > self.x else -1
            if self.clock - self.called_at > self.call_every:
                self.called_at = self.clock
                self.say(random.choice(("mew", "meow", "meow")))
                self.emit("bang" if random.random() < 0.3 else "heart")
        return True

    def _settle(self):
        """What it does next while the user concentrates."""
        if self.stay_home and self.house:
            return self._to_house()
        if self.calm == "sleep":
            return self._to_sleep(random.uniform(120, 400))
        if random.random() < 0.3:
            return self._to_sleep(random.uniform(30, 90))
        self.enter("loaf" if random.random() < 0.6 else "sit", random.uniform(15, 45))
