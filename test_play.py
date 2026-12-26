"""Games with the user. Run: python3 test_play.py"""
import collections
import math
import random

from brain import Brain
from play import FISH, GAME, OPTIONS, YARN
from world import World

SCREEN = [[0, 0, 1920, 1080]]


def scene(seed=1, wins=(), x=300.0):
    random.seed(seed)
    w = World()
    w.update({"w": list(wins), "s": SCREEN, "c": [900, 600]})
    b = Brain(w, x, 1000.0)
    b.magic = False
    b.likes = dict.fromkeys(OPTIONS, True)
    b.invite_rest = 1e9
    b.rest = 1e9
    log = []

    def run(secs, move=None, until=None):
        for i in range(int(secs * 30)):
            if move:
                w.cursor = tuple(move(i / 30))
            b.step(1 / 30)
            b.look()
            b.lift
            if log[-1:] != [b.state]:
                log.append(b.state)
            assert -60 < b.x < 1980 and -300 < b.y <= 1081, (b.state, b.x, b.y)
            if b.ball:
                assert 0 <= b.ball.x <= 1920 and -900 < b.ball.y <= 1080, (b.ball)
            if until and until():
                return True
        return False
    run(2)
    log.clear()
    return w, b, run, log


def win(g, **more):
    return dict(id="q", pid=3, g=g, cg=g, kind="win", full=False, active=True, movable=True, **more)


# fetch: watch, chase, bring it to the pointer, wait; ignored, the cat takes the ball away
batted = 0
for seed in range(30):
    g = [500, 500, 700, 400]
    w, b, run, log = scene(seed, [win(g)] if seed % 2 else [])
    if seed % 5 == 1:
        b.enter("sleep", 60)
    if seed % 5 == 2:
        b.house = (200, 900); b.go_home()
    b.give(YARN)
    run(3, lambda t: (900 + 200 * math.sin(t * 5), 500))
    assert b.state == "watch" and b.ball.held, (seed, b.state)
    b.throw_ball(random.uniform(-1500, 1500), random.uniform(-1300, 300))
    assert run(20, until=lambda: b.state == "offer"), (seed, log)
    assert log[:1] and "fetch" in log and "bring" in log, log
    batted += "bat" in log
    assert math.dist((b.x, b.y), w.cursor) < 100 and b.ball.lying
    if seed % 3 == 0:                      # throw again from its feet
        b.take_ball(); run(0.5); assert b.state == "watch"
        b.throw_ball(0, 0); assert run(20, until=lambda: b.state == "offer"), (seed, log)
    assert run(14, until=lambda: b.ball is None) and b.state == "sit"
    run(20); assert b.state not in GAME
assert batted > 5, batted
# after a few rounds: a nap; and the ball does not stay for ever
w, b, run, log = scene()
b.give(YARN); run(1)
for n in range(20):
    b.throw_ball(500, -500); run(20, until=lambda: b.state in ("offer", "sleep"))
    if b.state == "sleep":
        break
    b.take_ball(); run(0.3)
assert n == 5 and b.state == "sleep", (n, b.state)
run(60); assert b.ball is None
# fish
w, b, run, log = scene(3)
b.give(FISH); run(1); b.throw_ball(600, -300)
assert run(20, until=lambda: b.ball is None) and "munch" in log and b.state == "happy", log
# picked up with the ball in its mouth, fullscreen in the middle, the ball taken back
w, b, run, log = scene(4)
b.give(YARN); run(1); b.throw_ball(900, -300); assert run(20, until=lambda: b.state == "bring")
b.grab((b.x, b.y - 40)); run(1); assert b.state == "drag" and not b.ball.mouth
b.drop(); run(5); assert b.state not in GAME and b.ball
b.take_ball(); run(1); assert b.state == "watch"
w.update({"w": [win([0, 0, 1920, 1080])], "s": SCREEN, "c": [5, 5]}); w.windows[0]["full"] = True
run(1); assert b.ball is None and b.state not in GAME
w, b, run, log = scene(4)
b.give(YARN); run(1); b.ball = None; run(1); assert b.state not in GAME
# the ball rides on a window and falls when it closes
w, b, run, log = scene(5, [win([500, 500, 700, 400])])
b.give(YARN); b.throw_ball(1, 1); b.ball.x, b.ball.y, b.ball.vx, b.ball.vy = 800, 300, 0, 0
b.ball.live = False
run(3); y = b.ball.y; assert b.ball.on == "q" and y == 489
w.update({"w": [win([520, 540, 700, 400])], "s": SCREEN, "c": [5, 5]}); run(.1)
assert (b.ball.x, b.ball.y) == (820, 529), b.ball
w.update({"w": [], "s": SCREEN, "c": [5, 5]}); run(3); assert b.ball.y == 1069
# clicks: a heart, a somersault, and too many
w, b, run, log = scene(6)
b.enter("sit", 9); b.poke(); assert b.state == "happy"
run(.2); b.poke(); assert b.state == "flip"; run(.3); assert b.lift[0] > 40
run(1); assert b.state == "happy" and b.lift == (0, 0)
run(5); b.enter("sit", 9)
for _ in range(6):
    b.poke(); run(.2)
assert "fall" in log, log
b.likes["tricks"] = False; run(9); b.enter("sit", 9); b.poke(); run(.1); b.poke(); assert b.state == "happy"
# circles make it dizzy, either way round; other movements do not
circle = lambda way, r=90: lambda t: (b.x + r * math.cos(way * t * 9), b.y - 25 + r * math.sin(way * t * 9))
for way in (1, -1):
    w, b, run, log = scene(7); b.enter("sit", 30)
    assert run(6, circle(way), until=lambda: b.state == "dizzy"), b.circling
    run(5, lambda t: (5, 5)); assert b.state != "dizzy"
for name, move in (("past", lambda t: (b.x + 200 * math.sin(t * 9), b.y - 60)), ("once", lambda t: circle(1)(min(t, 1))),
                   ("shake", lambda t: (b.x + random.uniform(-90, 90), b.y - 25 + random.uniform(-90, 90)))):
    w, b, run, log = scene(8); b.enter("sit", 60); run(20, move); assert "dizzy" not in log, name
w, b, run, log = scene(7); b.likes["tricks"] = False; b.enter("sit", 30); run(6, circle(1)); assert "dizzy" not in log
# the welcome: only after a long absence
for away, on, home in ((400, True, False), (400, True, True), (100, True, False), (400, False, False)):
    w, b, run, log = scene(9); b.likes["greet"] = on
    if home:
        b.house = (200, 900); b.go_home()
    b.away_now(True); run(away); log.clear(); b.away_now(False)
    run(12, lambda t: (1200 + t, 400))
    assert ("greet" in log) == (on and away > 180), (away, on, log)
    if "greet" in log:
        assert "happy" in log, log
# behind the lock screen or a film it waits
w, b, run, log = scene(9); shut = [True]; b.locked = lambda: shut[0]; b.house = (200, 900); b.go_home()
b.away_now(True); run(300); b.away_now(False); run(9); assert b.returned and "greet" not in log
shut[0] = False; run(9); assert "greet" in log and "happy" in log, log
# the user comes before any prank
def prank(state, seed):
    w, b, run, log = scene(seed, [win([500, 300, 700, 500])])
    b.may.update(roam=True, tug=True, typing=True, elements=True)
    w.elem_owner, w.elements = "q", [[20, 40, 90, 30]]; w.rebuild()
    keys = lambda: [b.typed((800, 500, 18)) for _ in range(8)]
    keys()
    b._go({"roam": ("spot", 1500, 200), "tug": ("tug", "q", -1), "block": ("type",), "paw": ("paw", w.boxes[0])}[state])
    for _ in range(300):
        keys(); run(.04)
        if b.state == state:
            break
    assert b.state == state, (state, b.state)
    log.clear()
    return w, b, run, log
for state in ("roam", "tug", "block", "paw"):
    w, b, run, log = prank(state, 3); b.give(YARN); run(.5); assert b.state == "watch", (state, log)
    b.throw_ball(600, -500); assert run(20, until=lambda: b.state == "offer"), (state, log)
    w, b, run, log = prank(state, 4); b.returned = True; run(1.5); assert "greet" in log, (state, log)
w, b, run, log = prank("roam", 5); assert run(5, circle(1), until=lambda: b.state == "dizzy"), log
# invitations: rare, more at higher levels, none when off, while typing or when nobody is there
def invites(level, person="busy"):
    w, b, run, log = scene(10); b.level["invite"] = level or 3; b.likes["invite"] = bool(level); b.invite_rest = 1500
    b.likes["greet"] = False
    n, was = 0, None
    for i in range(30 * 7200):
        if person != "away" and i % 60 == 0:
            w.cursor = (900 + i // 60 % 2 * 9, 600)
        if person == "typing" and i % 60 == 0:
            b.typed((5, 5, 10))
        b.step(1 / 30)
        n += b.state == "bring" != was
        was = b.state
    return n
counts = [invites(level) for level in (0, 1, 3, 5)]
print("invitations in two hours at off, 1, 3, 5:", counts)
assert counts[0] == 0 and counts[1] <= 1 and 2 <= counts[2] <= 6 < counts[3], counts
assert invites(5, "typing") == 0 and invites(5, "away") == 0
# the other animals do not join in
random.seed(1); w = World(); w.update({"w": [], "s": SCREEN, "c": [5, 5]}); d = Brain(w, 300, 1000, "dog")
for i in range(90): d.step(1 / 30)
d.enter("sit", 9); d.poke(); d.poke(); assert d.state == "happy"
print("ok")
