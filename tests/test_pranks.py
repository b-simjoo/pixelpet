"""How often the pranks happen at each level. Run: python3 tests/run.py pranks"""
import random
from concurrent.futures import ProcessPoolExecutor

from brain import Brain
from world import World


# the amounts: more of a prank at a higher level, none when it is off
def pranks(key, state, level, **win):
    random.seed(11); n = 0
    w = World(); g = [500, 300, 700, 780 if key == "push" else 500]
    w.update({"w": [dict(id="q", pid=3, g=g, cg=g, kind="win", full=False, active=True, movable=True, **win)],
              "s": [[0, 0, 1920, 1080]], "c": [5, 5]})
    b = Brain(w); b.magic = False; b.may[key] = bool(level); b.level[key] = level or 5
    b.push = key == "push" and bool(level)
    was = None
    for i in range(30 * 3600):
        if i % 300 == 0:
            w.cursor = (5 + i // 300 % 2 * 9, 5)      # somebody is there: no long naps
        b.step(1 / 30); b.take_command()
        n += b.state == state != was
        was = b.state
    return n
KINDS = (("tug", "tug", {}), ("shrink", "yank", {"max": True}), ("roam", "roam", {}), ("push", "push", {}))


def levels(kind):
    key, state, more = kind
    return key, [pranks(key, state, level, **more) for level in (0, 1, 3, 5)]


if __name__ == "__main__":
    with ProcessPoolExecutor(4) as pool:
        for key, counts in pool.map(levels, KINDS):
            print("per hour at levels off, 1, 3, 5:", key, counts)
            assert counts[0] == 0 and counts[1] < counts[2] < counts[3], (key, counts)
    print("ok")
