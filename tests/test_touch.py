"""Two fingers on the trackpad. Run: python3 tests/run.py touch"""
import math
import random

from brain import Brain
from play import FISH, OPTIONS, RADIUS, YARN
from world import World

SCREEN = [[0, 0, 1920, 1080]]


def scene(seed=1, tricks=True, x=600.0, wins=()):
    random.seed(seed)
    w = World()
    w.update({"w": list(wins), "s": SCREEN, "c": [600, 1050]})
    b = Brain(w, x, 1000.0)
    b.magic = b.hunt = False
    b.likes = dict.fromkeys(OPTIONS, tricks)
    b.invite_rest = b.rest = 1e9
    log = []

    def run(secs, each=None, until=None):
        """each(t) is called 60 times a second, as the trackpad does"""
        t0 = b.clock
        for _ in range(int(secs * 60)):
            if each:
                each(b.clock - t0)
            b.step(1 / 60)
            b.look(), b.lift
            assert -20 < b.x < 1940 and -300 < b.y <= 1081, (b.state, b.x, b.y)
            if log[-1:] != [b.state]:
                log.append(b.state)
            if until and until():
                return True
        return False
    run(2)
    assert b.grounded
    b.enter("sit", 5)
    b.facing = 1
    log.clear()
    return w, b, run, log


# slow, with the fur: closed eyes; then the belly
w, b, run, log = scene()
run(1.5, lambda t: b.rub(-4, 0, b.clock))
assert b.state == "petted" and b.look()["eyes"] == "closed" and log == ["petted"], log
run(6, lambda t: b.rub(0, 4, b.clock)); assert b.look()["pose"] == "belly" and log == ["petted"], log
assert b.humming > .9; run(1); assert not b.humming
# to and fro without hurry is petting as well
for wide in (60, 150):
    w, b, run, log = scene()
    run(5, lambda t: b.rub(-wide * math.pi / 60 * math.cos(math.pi * t), 0, b.clock)); assert log == ["petted"], (wide, log)
# against the fur, or in a rush: bristles, and calms down
for dx, dy in ((9, 0), (0, -9), (-60, 0)):
    w, b, run, log = scene()
    looks = []
    run(1.2, lambda t: b.rub(dx, dy, b.clock), until=lambda: b.state == "ruffled"); assert b.state == "ruffled", (dx, dy, log)
    run(1.7, lambda t: looks.append((b.look()["pose"], b.look()["frame"]))); assert b.state == "sit"
    assert {p for p, _ in looks[:-10]} == {"puff"}, looks
# quick left and right: tickled while it lasts
w, b, run, log = scene()
run(3, lambda t: b.rub(14 * math.copysign(1, math.sin(t * 2 * math.pi * 4)), 0, b.clock))
assert b.state == "tickled" and "ruffled" not in log and b.look()["pose"] == "belly", log
run(1.2); assert b.state == "happy", b.state
# rolled: with the fingers, on to its feet, then giddy
for way in (1, -1):
    w, b, run, log = scene()
    x = b.x
    run(.5, lambda t: b.twist(3 * way, b.clock)); assert b.state == "rolled" and (b.x - x) * way > 20 and b.look()["pose"] == "ball"
    assert b.lift[1] * way > 60
    b.release(); assert run(2, until=lambda: b.state == "dizzy") and b.giddy
    x = b.x; run(1); assert abs(b.x - x) > 5 and b.look()["pose"] == "walk"
    assert run(4, until=lambda: b.state == "sit")
w, b, run, log = scene(); run(.15, lambda t: b.twist(2, b.clock)); b.release(); run(1); assert log[-2:] == ["rolled", "sit"], log   # hardly turned
w, b, run, log = scene(); run(.5, lambda t: b.twist(3, b.clock)); assert run(3, until=lambda: b.state == "dizzy")      # no word of the end
# pinched: asleep, not woken by petting, wakes with a yawn; spread: a yawn at once
w, b, run, log = scene()
run(.4, lambda t: (b.pinch(-.02, b.clock), b.twist(.3, b.clock))); assert log == ["sit", "curled"], log
run(5); assert b.state == "curled" and any(p[0] == "zed" for p in b.particles)
run(1, lambda t: b.rub(-4, 0, b.clock)); assert b.state == "curled" and b.humming
run(.5); run(.4, lambda t: b.pinch(.03, b.clock)); run(.5); assert b.state == "stretch" and b.look()["eyes"] == "yawn"
w, b, run, log = scene(); run(.4, lambda t: b.pinch(-.02, b.clock)); assert run(55, until=lambda: b.state == "stretch")
w, b, run, log = scene(); run(.4, lambda t: b.pinch(-.02, b.clock)); b.poke(); assert b.state == "happy"
# turning that pinches a little stays turning
w, b, run, log = scene(); run(.8, lambda t: (b.twist(3, b.clock), b.pinch(-.012, b.clock))); assert log == ["sit", "rolled"], log
# two taps: up on the pointer, along with it, and down again
w, b, run, log = scene()
b.hop_on(); assert not b.grounded; w.cursor = (900, 500); run(1); assert b.state == "perch" and math.dist((b.x, b.y), (900, 497)) < 5
run(1, lambda t: setattr(w, "cursor", (900 + 300 * t, 500))); assert abs(b.x - w.cursor[0]) < 60 and b.facing == 1 and b.state == "perch"
run(14); assert b.state != "perch" and b.grounded
w, b, run, log = scene(); b.hop_on(); run(.5)
run(1.5, lambda t: setattr(w, "cursor", (900 + 100 * math.sin(t * 30), 500)), until=lambda: b.state == "fall"); assert b.state == "fall"   # shaken off
w.cursor = (900, 3); w, b, run, log = scene(); w.cursor = (900, 3); b.hop_on(); run(1); assert b.y >= 54                            # room for it at the top
# the ball goes with the fingers and then flies the way they went; from the ground, from the air, from the pointer
def resting(kind=YARN):
    w, b, run, log = scene()
    b.give(kind); b.ball.held, b.ball.on = False, "bottom"; b.ball.x, b.ball.y = 900, 1080 - RADIUS; b.enter("offer", 12)
    return w, b, run, log
def flick(b, run, dx, dy, hold=0.0, end=True):
    run(.12, lambda t: b.push_ball(dx, dy, b.clock)); x, y = b.ball.x, b.ball.y
    if hold: run(hold)
    if end: b.let_ball(b.clock)
    return b.ball.vx, b.ball.vy
for degrees in range(0, 360, 30):
    dx, dy = 12 * math.cos(math.radians(degrees)), 12 * math.sin(math.radians(degrees))
    for start in ("ground", "air", "pointer"):
        w, b, run, log = resting()
        if start == "air": b.ball.on, b.ball.y = None, 400
        if start == "pointer": w.cursor = (900, 500); b.give(YARN)
        vx, vy = flick(b, run, dx, dy)
        off = (math.degrees(math.atan2(vy, vx)) - degrees + 180) % 360 - 180
        assert not b.ball.held and abs(off) < 2 and 600 < math.hypot(vx, vy) < 1100, (start, degrees, off, vx, vy)
        run(1); assert b.ball is None or b.ball.y <= 1080
vx, vy = flick(*resting()[1:3], 60, -45); assert abs(vy / vx + .75) < .02 and vx <= 1500                       # too fast: slower, not another way
w, b, run, log = resting(); flick(b, run, 8, -8, end=False); run(.15, lambda t: b.push_ball(1, -1, b.clock)); run(.3); b.let_ball(b.clock); assert (b.ball.vx, b.ball.vy) == (0, 0) and not b.ball.held                   # stopped, then lifted: it drops
w, b, run, log = resting(); flick(b, run, 9, -9, end=False); run(.3); assert not b.ball.held and b.ball.vx > 300, b.ball      # never told that they are off
w, b, run, log = resting(); flick(b, run, .5, 0, end=False); assert b.ball.held; run(1.2); assert not b.ball.held
w, b, run, log = scene(); b.give(YARN); flick(b, run, 1, 0); assert b.ball.held and not b.ball.swept                # a touch while it hangs on the pointer
for kind in (YARN, FISH):
    w, b, run, log = resting(kind); flick(b, run, 9, -6)
    assert run(14, until=lambda: b.state in ("bring", "munch")), log
w, b, run, log = scene(); b.give(YARN); b.throw_ball(900, -400); run(.6, lambda t: b.push_ball(3, -2, b.clock)); assert not b.ball.held and b.ball.vx > 300, b.ball      # a Magic Mouse scrolls while the button is let go
run(3); b.ball.mouth = False; b.push_ball(9, 0, b.clock); assert b.ball.held and b.ball.swept       # later two fingers take it again
w, b, run, log = resting(); b.ball.mouth = True; b.push_ball(9, 0, b.clock); b.let_ball(b.clock); assert not b.ball.held and not b.ball.vx
# left alone: no tricks, asleep in the house, in the air, a cat at play
w, b, run, log = scene(tricks=False)
run(1, lambda t: (b.twist(4, b.clock), b.pinch(-.05, b.clock), b.hop_on())); assert not {"rolled", "curled", "perch"} & set(log), log
run(1, lambda t: b.rub(40, 0, b.clock)); assert b.state == "petted"
for state in ("fall", "watch"):
    w, b, run, log = scene(); b.enter(state, 5)
    for i in range(20):
        b.twist(5, i / 60); b.pinch(-.1, i / 60 + 1)
    b.hop_on(); assert b.state == state
w, b, run, log = scene(); b.house = (300, 900); b.go_home(); run(1, lambda t: b.rub(-4, 0, b.clock)); assert b.state == "home" and b.mood == "happy"
# what it says, and when it is quiet
for do, what in ((lambda b: b.hop_on(), "trill"), (lambda b: b.grab((600, 900)), "mew"), (lambda b: b._yawn(), "yawn"), (lambda b: b.enter("ruffled", 1), "hiss")):
    w, b, run, log = scene(); b.cry = None; b.said_at = -9; do(b); assert b.cry == what
    b.cry = None; b.enter("sit"); do(b); assert b.cry is None
from voice import VARIANTS, sound  # noqa: E402
assert all(sound(n, i)[:4] == b"RIFF" for n, k in VARIANTS.items() for i in range(k))
# the edge of a window holds
w, b, run, log = scene(wins=[dict(id="q", pid=3, g=[400, 600, 300, 300], cg=[400, 600, 300, 300], kind="win", full=False, active=True, movable=True)])
b.fall(); b.x, b.y = 650, 550; run(1.5); assert b.ledge == "q"; b.enter("sit", 5)
run(2, lambda t: b.twist(6, b.clock)); assert b.state == "rolled" and b.ledge == "q" and b.x <= 700
# anything at any time
for seed in range(30):
    w, b, run, log = scene(seed)
    r = random.Random(seed)
    b.may = dict.fromkeys(b.may, bool(seed % 2)); b.magic = b.hunt = True; b.rest = 5; b.house = (200, 900)

    def fuzz(_):
        if r.random() < .02:
            fuzz.what = r.choice(("rub", "tickle", "twist", "pinch", "none", "none"))
            fuzz.v = (r.uniform(-60, 60), r.uniform(-40, 40))
        t, (p, q) = b.clock, fuzz.v
        if fuzz.what == "rub": b.rub(p, q, t)
        if fuzz.what == "tickle": b.rub(math.copysign(12, math.sin(t * 25)), 0, t)
        if fuzz.what == "twist": b.twist(p / 6, t)
        if fuzz.what == "pinch": b.pinch(q / 600, t)
        if r.random() < .004: b.hop_on()
        if r.random() < .01: b.release()
        if r.random() < .002: b.give(r.choice((YARN, FISH)))
        if r.random() < .003 and b.ball and b.ball.held: b.throw_ball(p * 10, q * 10)
        if r.random() < .05: b.push_ball(p, q, t)
        if r.random() < .02: b.let_ball(t)
        if r.random() < .002: b.poke()
        if r.random() < .001: b.travel()
        if r.random() < .01: w.cursor = (r.randint(0, 1919), r.randint(0, 1079))
    fuzz.what, fuzz.v = "none", (0, 0)
    run(60, fuzz)
    b.ball = None; w.cursor = (5, 5)
    assert run(120, until=lambda: b.state in ("sit", "walk", "sleep", "roam", "home")), (seed, b.state)
print("ok")
