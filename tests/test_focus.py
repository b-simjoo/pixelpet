"""The focus timer and what the cat does about it. Run: python3 tests/run.py focus"""
import math
import random

import focus
from brain import Brain
from focus import Focus
from world import World

# settings: whatever the file says
assert focus.clean({"work": 9999, "rest": "x", "long": True, "mood": "wild", "keep": [1, "hunt"], "call": 0, "timed": False, "junk": 1}) == {
    **focus.DEFAULTS, "work": 180, "keep": ["hunt"], "timed": False}
assert focus.clean(None) == focus.DEFAULTS and focus.clean(None)["keep"] is not focus.DEFAULTS["keep"]
# the clock
log = []; f = Focus(lambda old, new: log.append(new)); f.set.update(work=25, rest=5, long=15, rounds=2)
now = 1000.0; f.step(now); f.start(); assert f.left == 1500 and f.phase == "focus"
f.start(); f.step(now + 1499); assert f.phase == "focus"
f.step(now + 1501); assert f.phase == "call" and f.done == 1
f.noticed(); assert f.phase == "rest" and f.left == 300
f.step(now + 1802); assert f.phase == "over" and f.left is None; f.step(now + 99999); assert f.phase == "over"
f.start(); f.step(f.now + 1500); f.step(f.now + focus.PATIENCE); assert f.phase == "rest" and f.left == 900      # nobody reacted; the long one
f.start(); assert f.phase == "focus"; f.stop(); assert f.phase is None and f.done == 0
f.set["timed"] = False; f.start(); f.step(f.now + 1e6); assert f.phase == "focus" and f.left is None; f.stop()
assert log == ["focus", "call", "rest", "over", "focus", "call", "rest", "focus", None, "focus", None], log


def scene(house, seed=1):
    random.seed(seed)
    w = World(); w.update({"w": [], "s": [[0, 0, 1920, 1080]], "c": [900, 500]})
    b = Brain(w, 1500.0, 1070.0); b.house = (200, 900) if house else None; b.may["roam"] = True; b.hunt = False
    seen = []
    def run(secs, until=None):
        for i in range(int(secs * 30)):
            w.cursor = (900 + 40 * math.sin(b.clock), 500)       # somebody works
            b.step(1 / 30); b.look()
            if seen[-1:] != [b.state]: seen.append(b.state)
            assert 0 <= b.x <= 1920 and 0 < b.y <= 1081
            if until and until(): return True
        return False
    run(3); return w, b, run, seen


for seed in range(6):
    # sleeps through it, at home if there is one, and stays there
    w, b, run, seen = scene(True, seed); b.calm, b.stay_home = "sleep", True; b.enter("sit", 1)
    assert run(60, until=lambda: b.state == "home"), seen
    naps = 0; seen.clear()
    for _ in range(600): run(1); naps += b.napping
    assert seen in ([], ["home"]) and naps > 420, (seen, naps)
    # time is up: out, to the pointer, and mews now and then until somebody reacts
    b.calm, b.calling, b.call_every, mews = None, True, 10, 0
    for _ in range(30 * 45):
        b.step(1 / 30); b.look(); mews += b.cry is not None; b.cry = None
    assert b.state == "call" and math.dist((b.x, b.y), w.cursor) < 260 and 3 <= mews <= 6, (b.state, b.x, b.y, mews)
    assert not b.noticed; b.poke(); assert b.noticed
    b.calling = False; run(1); assert b.state != "call"
    # carried back into its house
    b.housed = False; b.grab((b.x, b.y - 40))
    for _ in range(60):
        b.held = tuple(h + (a - h) * .15 for h, a in zip(b.held, (236, 930))); b.step(1 / 30)
    b.drop(); assert b.housed and b.state == "home"
    # without a house it naps where it is, or sits quietly
    w, b, run, seen = scene(False, seed); b.calm = "sleep"; naps = 0
    for _ in range(600): run(1); naps += b.napping
    assert naps > 420 and "roam" not in seen[3:], (naps, seen)
    w, b, run, seen = scene(False, seed); b.calm = "quiet"; run(30); seen.clear(); run(400)
    assert set(seen) <= {"sit", "loaf", "sleep", "knead", "settle", "walk", "stretch", "groom"}, seen
    # a film: no calling over it
    w, b, run, seen = scene(False, seed); b.calling = True; w.update({"w": [dict(id="q", pid=3, g=[0, 0, 1920, 1080], cg=[0, 0, 1920, 1080], kind="win", full=True, active=True, movable=False)], "s": [[0, 0, 1920, 1080]], "c": [900, 500]})
    run(20); assert "call" not in seen
print("ok")
