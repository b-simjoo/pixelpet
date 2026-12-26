"""How often the cat hunts and follows its habits. Run: python3 tests/run.py often"""
import math
import random
from concurrent.futures import ProcessPoolExecutor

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


# teased: hunts, also on the way somewhere; a pointer at work is hunted now and then, more at higher levels, never when off
def hunts(level, teased, minutes=40, hunt=True, typing=False, seed=0):
    w, b, run, log = scene(seed, [win([300, 300, 900, 600])], roam=True)
    b.hunt = hunt; b.level["hunt"] = level
    r = random.Random(seed); aim = [900, 600]
    def user(t):
        nonlocal aim
        if teased and t % 60 < 5:
            w.cursor = (b.x + 110 * math.sin(t * 4), b.y - 90 + 20 * math.sin(t * 7)); return
        if t % 12 < 1 / 30:
            aim = [r.uniform(50, 1870), r.uniform(50, 1000)]
        w.cursor = tuple(c + (a - c) * .15 for c, a in zip(w.cursor, aim)) if t % 12 < 4 else w.cursor
        if typing and int(t * 30) % 9 == 0:
            b.typed((700, 500, 18))
    n = 0; was = None
    for i in range(minutes * 60 * 30):
        user(i / 30); b.step(1 / 30); n += b.state == "stalk" != was; was = b.state
    return n * 60 // minutes
# habits happen, more at higher levels, and never when off
def count(key, state, level, hours=2):
    w, b, run, log = scene(5); b.ways = dict.fromkeys(b.ways, False); b.hunt = False
    b.ways[key], b.level[key] = bool(level), level or 5
    if key == "knead": b.ways["sleep"], b.level["sleep"] = True, 5
    b.zoom_rest = b.wash_rest = 60.0; n = 0; was = None
    for i in range(hours * 3600 * 30):
        if i % 300 == 0: w.cursor = (5 + i // 300 % 2 * 9, 5)
        b.step(1 / 30); n += b.state == state != was; was = b.state
        assert 0 <= b.x <= 1920 and b.y <= 1080
    return n


HABITS = (("groom", "groom"), ("zoom", "zoom"), ("sleep", "sleep"), ("knead", "knead"))
if __name__ == "__main__":
    with ProcessPoolExecutor(4) as pool:
        free = [pool.submit(hunts, level, False) for level in (1, 3, 5)]
        teased, off = pool.submit(hunts, 3, True), pool.submit(hunts, 5, True, 10, False)
        typing = pool.submit(hunts, 5, False, 10, True, True)
        often = {key: [pool.submit(count, key, state, level) for level in (0, 1, 3, 5)] for key, state in HABITS}
        free = [f.result() for f in free]
        print("hunts per hour, pointer at work, levels 1, 3, 5:", free, " teased once a minute:", teased.result())
        assert free[0] <= free[1] < free[2] <= 40 and 2 <= free[1] <= 14 and teased.result() > 20
        assert off.result() == typing.result() == 0
        for key, n in often.items():
            n = [f.result() for f in n]
            print("in two hours at off, 1, 3, 5:", key, n)
            assert n[0] == 0 and n[1] <= n[2] < n[3], (key, n)
    print("ok")
