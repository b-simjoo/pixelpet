"""How often the pranks happen at each level. Run: python3 tests/run.py pranks"""
import random
from concurrent.futures import ProcessPoolExecutor

from brain import Brain
from world import World


# the amounts: more of a prank at a higher level, none when it is off
def pranks(key, state, level, seed=11, **win):
    random.seed(seed); n = 0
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


def hour(job):
    (key, state, more), level, seed = job
    return pranks(key, state, level, seed, **more)


if __name__ == "__main__":
    with ProcessPoolExecutor(4) as pool:
        # roaming differs least from level to level: one hour alone may come out the wrong way round
        jobs = [(kind, level, seed) for kind in KINDS for level in (0, 1, 3, 5) for seed in ((11, 12, 13) if kind[0] == "roam" else (11,))]
        done = list(zip(jobs, pool.map(hour, jobs)))
        for kind in KINDS:
            key = kind[0]
            counts = [sum(n for job, n in done if job[:2] == (kind, level)) for level in (0, 1, 3, 5)]
            print("per hour at levels off, 1, 3, 5:", key, counts)
            assert counts[0] == 0 and counts[1] < counts[2] < counts[3], (key, counts)
    print("ok")
