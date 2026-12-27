"""Games with the user. Run: python3 tests/run.py play"""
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
    b.throw_ball(500, -500); run(20, until=lambda: b.state in ("offer", "groom"))
    if b.state == "groom":
        break
    b.take_ball(); run(0.3)
assert n == 5 and b.state == "groom", (n, b.state)
run(90, until=lambda: b.state == "sleep"); run(5); assert b.state == "sleep" and not b.free, (b.state, log)
run(50); assert b.ball is None
# after six rounds, after three when nobody goes on, and after a fish: it washes, goes to bed and sleeps a minute or two; not after one round
def evening(seed, what, home=False, roam=False, **ways):
    w, b, run, log = scene(seed); b.hunt = False; b.may["roam"] = roam; b.ways.update(ways); b.house = (1500, 900) if home else None
    b.wash_rest = b.zoom_rest = b.home_rest = 1e9; b.give(FISH if what == "fish" else YARN); run(.5); end = lambda: b.state not in GAME or b.state == "offer"
    for n in range(1 if what == "fish" else what):
        if n: b.take_ball(); run(.3)
        b.throw_ball(500, -500); assert run(25, until=end), log
    log.clear(); slept = 0.0
    def count():
        nonlocal slept; slept += b.napping / 30; return slept > 5 and not b.napping
    done = run(200, lambda t: (900 + int(t) % 2 * 9, 600), until=count)            # somebody is there: it would not doze off for them
    return b, [s for s in log if s in ("groom", "tohome", "home", "sleep")][:3], slept if done else 0
for seed in range(6):
    for what in (6, 3, "fish"):
        for home in (False, True):
            b, order, slept = evening(seed, what, home, roam=seed % 2)
            assert order == (["groom", "tohome", "home"] if home else order[:1] + ["sleep"]) and order[0] == "groom" and 55 < slept < 130, (seed, what, home, order, slept)
b, order, slept = evening(1, 3, groom=False); assert order[0] == "sleep" and slept > 55, order
b, order, slept = evening(1, 3, sleep=False); assert order[0] == "groom" and not slept, (order, slept)
assert not any(evening(seed, 1, sleep=False)[1] for seed in range(5))
# the ball wakes it again, also in its house
for home in (False, True):
    w, b, run, log = scene(2); b.hunt = False; b.house = (1500, 900) if home else None; b.give(YARN); run(.5); b.rounds = 5; b.throw_ball(500, -500)
    assert run(90, until=lambda: b.napping), log
    b.give(YARN); assert run(3, until=lambda: b.state == "watch") and not b.tired, (home, b.state)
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
b.ball.live, b.ball.firm = False, "q"           # sure to stop there
run(3); y = b.ball.y; assert b.ball.on == "q" and y == 489
w.update({"w": [win([520, 540, 700, 400])], "s": SCREEN, "c": [5, 5]}); run(.1)
assert (b.ball.x, b.ball.y) == (820, 529), b.ball
w.update({"w": [], "s": SCREEN, "c": [5, 5]}); run(3); assert b.ball.y == 1069
# the ball bounces off windows and buttons, but not every time
def shot(b, run, x, y, vx, vy, secs=.5):
    """Where it was, 30 times a second. The cat does not want it."""
    b.take_ball(); b.throw_ball(200, 200); b.ball.live = False; b.ball.x, b.ball.y, b.ball.vx, b.ball.vy = x, y, vx, vy
    way = []; run(secs, until=lambda: way.append((b.ball.x, b.ball.y, b.ball.vx, b.ball.vy))); return way
box, over = win([600, 300, 700, 500]), {**win([500, 250, 300, 600]), "id": "over"}
edges = {"left": ((560, 500, 900, -300), lambda s: s[-1][0] < 589), "right": ((1340, 500, -900, -300), lambda s: s[-1][0] > 1311),
         "left, from inside": ((640, 500, -900, -300), lambda s: s[-1][0] > 611), "top": ((900, 250, 0, 300), lambda s: max(p[1] for p in s) <= 289),
         "below": ((900, 850, 0, -900), lambda s: min(p[1] for p in s) >= 811), "top, from inside": ((900, 350, 0, -900), lambda s: min(p[1] for p in s) >= 311)}
for name, (start, stopped) in edges.items():
    w, b, run, log = scene(11, [box]); b.enter("sit", 1e9); b.give(YARN);
    hits = [stopped(shot(b, run, *start)) for _ in range(200)]
    same = sum(p == q for p, q in zip(hits, hits[1:]))
    print(f"{name}: {sum(hits)} of 200, {same} times the same as before"); assert 80 < sum(hits) < 120 and 20 < same < 80, (name, sum(hits), same)
w, b, run, log = scene(11, [box, over]); b.enter("sit", 1e9); b.give(YARN);
b.luck = collections.defaultdict(lambda: False)       # where another window covers the edge there is nothing to hit
assert all(shot(b, run, 560, 500, 900, -300, .1)[-1][0] > 600 for _ in range(40))
w, b, run, log = scene(12, [win([300, 200, 1300, 800])]); b.enter("sit", 1e9); b.give(YARN);
w.elem_owner, w.elements = "q", [[600, 400, 90, 40]]; w.rebuild()                                  # a button at 900, 600
hits = [shot(b, run, 860, 620, 900, -100, .1)[-1][0] < 889 for _ in range(200)]; assert 80 < sum(hits) < 120, sum(hits)
hits = [min(p[1] for p in shot(b, run, 945, 690, 0, -900, .2)) >= 651 for _ in range(200)]; assert 80 < sum(hits) < 120, sum(hits)
inside = [shot(b, run, 945, 620, 600, 0, .2)[-1][0] > 990 for _ in range(40)]; assert all(inside)       # out of it, it never bounces
# wherever it is thrown, it comes to rest: on something, never in the middle of nowhere
random.seed(13); rests = collections.Counter()
for n in range(150):
    wins = [{**win([random.randrange(0, 1500), random.randrange(60, 800), random.randrange(150, 900), random.randrange(100, 700)]), "id": f"w{k}"} for k in range(4)]
    w, b, run, log = scene(n, wins); b.enter("sit", 1e9); b.give(YARN);
    shot(b, run, random.randrange(20, 1900), random.randrange(20, 1000), random.uniform(-500, 500), random.uniform(-500, 500), 0)
    assert run(25, until=lambda: b.ball.on and not b.ball.vx), (n, b.ball)
    rests["window" if b.ball.on[0] == "w" else "bottom"] += 1
print("came to rest:", dict(rests)); assert len(rests) == 2 and min(rests.values()) > 8, rests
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
    b._go({"roam": ("spot", 1500, 200), "tug": ("tug", "q", -1), "block": ("type",)}[state])
    for _ in range(300):
        keys(); run(.04)
        if b.state == state:
            break
    assert b.state == state, (state, b.state)
    log.clear()
    return w, b, run, log
for state in ("roam", "tug", "block"):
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
print("ok")
