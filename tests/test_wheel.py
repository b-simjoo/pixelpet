"""Getting under the wheel while the user scrolls. Run: python3 tests/run.py wheel"""
import math
import random

from brain import Brain
from mischief import ENOUGH, PAUSE
from world import World

G = [100, 100, 1500, 900]
WIN = dict(id="page", pid=7, g=G, cg=G, kind="win", full=False, active=True, movable=False)
DT = 1 / 30


def cat(seed=1, roam=True, magic=True, beg=True, **more):
    random.seed(seed)
    w = World()
    w.update({"w": [{**WIN, **more}], "s": [[0, 0, 1920, 1080]], "c": [900, 600]})
    b = Brain(w, 300, 90)
    b.magic, b.hunt, b.spell = magic, False, 0
    b.may["roam"], b.may["beg"] = roam, beg
    for _ in range(60):
        b.step(DT)
    b.enter("sit", 30)
    b.pause["beg"] = 0
    return b


def run(b, secs, wheel=True, until=None):
    """The user turns the wheel five times a second; over the cat it is petted, elsewhere the page scrolls."""
    seen = []
    for i in range(round(secs / DT)):
        if wheel and i % 6 == 0:
            over = math.hypot(b.w.cursor[0] - b.x, b.w.cursor[1] - (b.y - 25)) < 26
            b.stroke() if over else b.scrolled(b.w.window(b.w.top_at(*b.w.cursor)))
        b.step(DT)
        if not seen or seen[-1] != b.state:
            seen.append(b.state)
        if until and until():
            break
    return seen


for seed in range(12):
    for roam in (True, False):
        for magic in (True, False):
            b = cat(seed, roam, magic)
            seen = run(b, 14, until=lambda: b.state == "petted")
            assert b.state == "petted" and ("cast" in seen) == magic, (seed, roam, magic, seen)
            assert math.dist((b.x, b.y - 26), b.w.cursor) < 30, (b.x, b.y)
            t = b.clock
            run(b, 20, until=lambda: b.state != "petted")
            assert ENOUGH - 1 < b.clock - t < ENOUGH + 1, b.clock - t            # it does not keep the wheel for ever
            run(b, 5, until=lambda: b._prey_distance() > 70)
            assert b._prey_distance() > 70 and b.begged is None and b.state != "petted", (seed, roam, magic, b.state)
            seen = run(b, 100)
            assert "beg" not in seen and b.pause["beg"] < PAUSE["beg"][1]

# not when it is off, for a turn or two of the wheel, elsewhere, in a film, or while nobody is there
for change in (dict(beg=False), dict(full=True)):
    b = cat(**change)
    run(b, 6)
    assert b.begged is None and b.state != "petted", change
b = cat()
b.scrolled(b.w.windows[0]), b.scrolled(b.w.windows[0])
run(b, 3, wheel=False)
assert b.begged is None
b = cat()
b.scrolled(None), b.scrolled({**WIN, "id": "another"})
assert not b.scrolls
b.cursor_still = 100
b.scrolled(b.w.windows[0])
assert not b.scrolls
for state in ("sleep", "petted", "settle"):
    b = cat()
    b.enter(state, 30)
    run(b, 3)
    assert b.begged is None, state

# the user stops scrolling: it waits a moment, then goes
b = cat(magic=False)
run(b, 14, until=lambda: b._prey_distance() < 90)
run(b, 2, wheel=False)
assert b.state == "beg" and b.look()["pose"] in ("walk", "sit")
run(b, 9, wheel=False)
assert b.begged is None and b.state != "beg"

# the pointer goes elsewhere, or a click was meant for the page: out of the way
for way in ("move", "click", "click petted"):
    for roam in (True, False):
        b = cat(3, roam)
        run(b, 14, until=lambda: b.state == ("petted" if "petted" in way else "beg"))
        if way == "move":
            b.w.cursor = (500, 300)
        else:
            b.poke()
        run(b, 1.5, wheel=False)
        assert b.begged is None and b.state not in ("beg", "petted", "happy"), (way, b.state)
        assert b._prey_distance() > 45, (way, roam, b._prey_distance())
        assert b.pause["beg"] > 100

# wild scrolling with a trackpad does not offend a cat that came for it
b = cat()
run(b, 14, until=lambda: b.state == "petted")
for i in range(60):
    b.rub(0, -90 if i % 20 < 10 else 90, i / 60)
    b.step(1 / 60)
assert b.state == "petted"
print("ok")
