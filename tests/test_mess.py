"""Toys everywhere while the user is away. Run: python3 tests/run.py mess"""
import random

from brain import Brain
from world import World


# the user is away: toys everywhere, in reach, and all gone after a sweep
for start in ("floor", "home"):
    random.seed(8)
    w = World(); w.update({"w": [], "s": [[0, 0, 1920, 1080], [1920, 0, 1280, 1024]], "c": [5, 5]})
    b = Brain(w); b.may["clutter"] = True; b.magic = False
    b.land(w.ledges[0])
    if start == "home":
        b.house = (300, 900); b.go_home()
    for t in range(30 * 20):
        b.step(1 / 30)
    assert not b.toys, "only when away"
    b.away_now(True)
    t = 0
    while not b._full() and t < 30 * 1500:
        b.step(1 / 30); t += 1
    for _ in range(300):
        b.step(1 / 30)
    assert b._full() and b.state != "haul" and not b.carry, (len(b.toys), b.state)
    for q in b.toys:
        assert not q.moving and any(s[0] <= q.x <= s[0] + s[2] and s[1] <= q.y <= s[1] + s[3] for s in w.screens), q
    cells = {(int(q.x // 400), int(q.y // 360)) for q in b.toys}
    assert len(cells) >= 20, cells
    print("full after", t // 30, "s with", len(b.toys), "toys")
    old = list(b.toys); b.sweep()
    for _ in range(120):
        b.step(1 / 30)
    assert not any(t in old for t in b.toys) and b.state == "haul"           # still away: starts over
    while not b.carry:
        b.step(1 / 30)
    b.away_now(False)                                 # caught
    assert b.state == "look" and not b.carry and 0 < b.x < 3200
    n = len(b.toys)
    for _ in range(30 * 60):
        b.step(1 / 30)
    assert len(b.toys) == n
    b.binge = 5; b.may["clutter"] = False
    for _ in range(30 * 90):
        b.step(1 / 30)
    assert min(n + 5, 700) <= len(b.toys) <= n + 45, (n, len(b.toys))
print("ok")
