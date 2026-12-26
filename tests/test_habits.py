"""Cat habits, hunting, typing along, petting in its sleep. Run: python3 tests/run.py habits"""
import collections
import math
import random

from brain import Brain
from world import World

SCREEN = [[0, 0, 1920, 1080]]


def win(g, **more):
    return dict(id="q", pid=3, g=g, cg=g, kind="win", full=False, active=True, movable=True, **more)


def scene(seed=1, wins=(), roam=False, cursor=(5, 5)):
    random.seed(seed)
    w = World(); w.update({"w": list(wins), "s": SCREEN, "c": cursor})
    b = Brain(w, 600.0, 1070.0); b.magic = False; b.may["roam"] = roam
    b.zoom_rest = b.wash_rest = 1e9
    log = []

    def run(secs, each=None, until=None):
        for i in range(int(secs * 30)):
            if each:
                each(i / 30)
            b.step(1 / 30); b.look(); b.lift
            if log[-1:] != [b.state]:
                log.append(b.state)
            if until and until():
                return True
        return False
    run(1); log.clear()
    return w, b, run, log


# petted in its sleep, out in the open and in its house: it likes it and sleeps on
for home in (False, True):
    w, b, run, log = scene()
    if home:
        b.house = (600, 900); b.go_home(); b._home("nap", 60)
    else:
        b.enter("sleep", 60)
    b.said_at = -9
    poses = []
    def pet(t):
        w.cursor = (b.x + 8 * math.sin(t * 9), b.y - 20)
        if int(t * 30) % 6 == 0:
            b.stroke()
        q = b.look(); poses.append(q["pose"]); assert q["eyes"] in ("happy", "closed"), q
    run(3, pet); assert b.napping and b.dozing and b.humming and "nuzzle" in poses, (b.state, poses)
    assert any(p[0] == "heart" for p in b.particles)
    run(5, pet); assert b.napping and poses[-1] == "belly", poses[-1]
    run(6); assert b.napping and not b.dozing and not b.humming and b.look()["pose"] in ("sleep", "ball")
    b.poke(); assert b.napping and b.dozing                     # a pat as well
    run(.2); b.poke(); run(.2); b.poke(); assert not b.napping  # but three clicks wake it
# jumps: gets ready, stretches, flies; misses now and then, and always when the window moves away or closes meanwhile
def leap(what, seed, clumsy=1, up=250):
    g = [500, 1080 - up, 500, up]
    w, b, run, log = scene(seed); b.hunt = False; b.ways["clumsy"] = clumsy > 1; b.level["clumsy"] = clumsy
    w.update({"w": [win(g)], "s": SCREEN, "c": (5, 5)}); b.known = {"q"}
    b.x = 420.0; b.land(w.ledge("floor0", 420)); b.enter("sit", 9); log.clear()
    b.jump(w.ledge("q", 560), 560); looks = []
    run(1.2, lambda t: looks.append((b.look()["pose"], b.lift[1])), until=lambda: b.state == "jump")
    assert log[0] == "ready" and looks[5][0] == "crouch" and looks[-2][0] == "leap" and looks[-2][1] < -10, looks
    run(.15)
    if what == "gone": w.update({"w": [], "s": SCREEN, "c": (5, 5)})
    if what == "moved": w.update({"w": [win([g[0] + 40, g[1] + 10, *g[2:]])], "s": SCREEN, "c": (5, 5)})
    run(3, until=lambda: b.state not in ("jump", "fall"))
    assert b.state in ("sit", "groom", "look"), b.state
    return b.y < 1000
assert all(leap("fine", s) for s in range(10))
assert not any(leap(what, s) for what in ("gone", "moved") for s in range(10))
misses = sum(not leap("fine", s, 5) for s in range(60)); print("missed jumps of 60, very clumsy:", misses); assert 15 < misses < 45
# through a portal: the eyes glow first, then every bit that is gone here is there
for seed in range(10):
    w, b, run, log = scene(seed, [win([1000, 300, 600, 400])]); b.magic = True; b.hunt = False
    b.land(w.ledge("floor0", b.x)); assert b.travel([(w.ledge("q", 1300), 1300)])
    run(.4); assert b.look()["eyes"] == "glow" and not b.portals
    halves = []
    while b.state == "cast":
        run(1 / 30)
        if b.twin:
            (gx, gy, _, _), (ox, oy, _, _) = b.portals
            assert abs((b.x - gx) - (b.twin[0] - ox)) < .01 and abs((b.y - gy) - (b.twin[1] - oy)) < .01 and abs(b.x + b.cut[0] - gx) < .01
            halves.append(b.cut[0] * b.facing)
    assert max(halves) > 25 and min(halves) < -25 and b.twin is None, halves
    run(2); assert b.ledge == "q", (b.ledge, b.state)
# types along: beside the text, a press for every key, until the typing ends; never when off
for caret in (True, False):
    for g in ([0, 0, 1920, 1040], [300, 200, 900, 700]):
        w, b, run, log = scene(2, [win(g)]); b.may["typist"] = True; b.pause["typist"] = 0
        frames = set()
        def keys(t):
            if int(t * 30) % 8 == 0:
                b.typed((700, 500, 18)) if caret else b.ed_typed()
            if b.state == "typist": frames.add(b.look()["frame"])
        assert run(20, keys, until=lambda: b.state == "typist"), log
        run(3, keys); assert b.state == "typist" and frames == {0, 1, 2} and b.look()["pose"] == "type", (b.state, frames)
        assert 20 <= b.x <= 1900 and abs(b.x - 700) > 130, b.x
        run(8); assert b.state != "typist"; assert b.pause["typist"] > 20
        run(15, keys); assert b.state != "typist"
w, b, run, log = scene(2, [win([0, 0, 1920, 1040])]); b.pause["typist"] = 0
run(20, lambda t: b.typed((700, 500, 18))); assert "typist" not in log
print("ok")
