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
# washing: all of the body from top to bottom, turning round meanwhile, with a look up now and then
from habits import BATH, WASHED  # noqa: E402
import sprites  # noqa: E402
place_of = {v: p for p, views in BATH.items() for v in views}
def bath(seed):
    w, b, run, log = scene(seed); b.hunt = False; b.land(w.ledge("floor0", b.x)); b.wash(7); seen, ways, looked = [], set(), [0]
    def lick(t):
        if b.state != "groom": return
        look = b.look(); looked[0] += look["pose"] == "sit"; ways.add(look["facing"])
        if look["pose"] == "groom" and look["frame"] // 2 not in seen[-1:]: seen.append(look["frame"] // 2)
    run(60, lick, until=lambda: b.state != "groom"); assert b.state == "sit"
    return [WASHED[i] for i in seen], ways, looked[0]
views, both, turned = set(), 0, []
for seed in range(120):          # one view of them comes in 5 baths of 100 only
    seen, ways, looked = bath(seed); views |= set(seen); both += len(ways) == 2
    order = [place_of[v] for v in seen]; assert list(dict.fromkeys(order)) == list(BATH) and order.count("leg") == 2, seen
    turned.append(sum(" " in v for v in seen)); assert turned[-1] >= 2 and len({v for v in seen if place_of[v] == "leg"}) == 2, seen       # not always towards us
assert views == set(WASHED) and both > 80 and sum(turned) / len(turned) > 4, (views, both, turned)
assert len({sprites.cat("groom", f).constBits().asstring(52 * 52 * 4) for f in range(2 * len(WASHED))}) == 2 * len(WASHED)
b_ = scene(3)[1]; b_.wash(only=("tail",)); assert b_.bath[0][0] == "tail"
w, b, run, log = scene(3); b.hunt = False; b.land(w.ledge("floor0", b.x))
b.enter("sit", .1); b.sticky = ("paw", "ear"); assert run(20, until=lambda: b.state == "groom") and len(b.bath) == 2 and not b.sticky
# before a nap: round on the spot, down, curled up, a last look at the user, and only then asleep
def nap(seed, **more):
    w, b, run, log = scene(seed, **more); b.hunt = b.ways["knead"] = False; b.land(w.ledge("floor0", b.x)); x = b.x; b._to_sleep(60); seen = []
    def see(t):
        w.cursor = (1200 + int(t) % 2 * 9, 700); q = b.look()
        if b.state == "settle" and seen[-1:] != [(q["pose"], q["facing"])]: seen.append((q["pose"], q["facing"]))
        if q["pose"] in ("rest", "ball") and b.state == "settle": eyes.add(q["eyes"])
    eyes = set(); assert run(40, see, until=lambda: b.state == "sleep") and abs(b.x - x) < 30, (b.state, b.x)
    return w, b, run, log, seen, eyes, see
ends = set()
for seed in range(20):
    w, b, run, log, seen, eyes, see = nap(seed); poses = [p for p, _ in seen]
    assert log[0] == "settle" and poses[:4] == ["walk", "rear", "walk", "sit"] and seen[0][1] == -seen[2][1] and poses[-2] == "lounge", seen
    assert {"half", "closed"} < eyes and any("," in e for e in eyes) and b.look()["pose"] == ("ball" if b.curl else "sleep"), eyes; ends.add(poses[-1])
assert ends == {"rest", "ball"}
# a sound: it looks up and goes on sleeping, and gets used to it; music: it stretches and is awake
w, b, run, log, *_, see = nap(3); b.left = 900; log.clear(); b.noise += 1; run(.2); assert b.state == "settle" and b.look()["eyes"] == "wide"
assert run(20, see, until=lambda: b.state == "sleep") and set(log) == {"settle", "sleep"} and b.left > 800, (log, b.left)
b.noise += 1; run(.2, see); assert b.state == "sleep"                        # too soon after the last one
times = 0
for _ in range(120):
    was = b.state; b.left = 900 if was == "sleep" else b.left; b.noise += 1; run(5, see); times += was == "sleep" and b.state == "settle"
assert 2 <= times <= 5, times
def song(b, on): b.beat = (120, .5, .5) if on else None
for home in (False, True):
    w, b, run, log, *_, see = nap(4)
    if home: b.house = (600, 900); b.go_home(); b._home("nap", 300)
    b.left = 300; song(b, True); run(1); assert b.napping; run(1); assert not b.napping and b.look()["pose"] == "stretch", b.state
    run(3); assert b.state not in ("sleep", "settle", "stretch") and not b.napping, b.state
    b.enter("sleep", 300); song(b, False); run(5, see); song(b, True); run(5, see); assert b.state == "sleep"       # the next song of the same music
    song(b, False); run(20, see); song(b, True); run(3, see); assert b.state != "sleep"
w, b, run, log, *_, see = nap(5); b.house = (600, 900); b.go_home(); b._home("nap", 300); w.cursor = (5, 5); run(60); b.noise += 1; run(1)
assert b.mood == "lounge" and b.state == "home"; run(20); assert b.mood == "nap"
w, b, run, log, *_, see = nap(6); b.left = 300; b.calm = "sleep"; b.noise += 1; song(b, True); run(5, see); assert b.state == "sleep"      # not while the user concentrates
w, b, run, log, *_, see = nap(6); b.left = 300; b.stroke(); b.noise += 1; run(.5, see); assert b.state == "sleep"      # nor from under a hand
# after rubbing against the pointer it sometimes turns round, tail up
def rubbed(seed):
    w, b, run, log = scene(seed); b.hunt = False; b.land(w.ledge("floor0", b.x)); b.enter("bunt", 1); poses = set()
    run(6, lambda t: poses.add(b.look()["pose"]), until=lambda: b.state == "sit"); return "rear" in poses
assert 2 < sum(rubbed(s) for s in range(12)) < 11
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
