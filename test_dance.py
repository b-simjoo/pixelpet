"""Run: python3 test_dance.py"""
import collections
import random

from brain import Brain
from dance import HIGH, HOP, NOD, SWAY, TASTE
from world import World

for kind in ("cat", "dog", "mouse"):
    for x0, width in ((0, 1920), (700, 90)):               # on the floor, and on a narrow window near its edge
        random.seed(4)
        w = World()
        wins = [] if width > 99 else [{"id": "n", "pid": 5, "g": [x0, 500, width, 200], "full": False, "active": False, "title": 1, "kind": "win", "cg": [x0, 500, width, 200]}]
        w.update({"w": wins, "s": [[0, 0, 1920, 1080]], "c": [5, 5]})
        ledge = next((p for p in w.ledges if p.owner == "n"), w.ledges[0])
        b = Brain(w, x0 + width - 20, ledge.y, kind)
        b.land(ledge); b.hunt = b.magic = False; b.enter("sit", 1)
        seen, last, order = collections.Counter(), None, []
        for i in range(60 * 240):
            t = i / 60
            b.beat = (120, t * 2 % 1, .5, ((.2, 0), None, (.9, 1))[int(t / 80)])
            mood = (0, 1, 2)[int(t / 80)]
            if b.state != "dance":
                b.enter("sit", 1)
            b.step(1 / 60)
            look, (up, turn) = b.look(), b.lift
            if b.state != "dance":
                continue
            p = w.ledge(b.ledge, b.x)
            assert p and p.x0 <= b.x <= p.x1 and b.y == ledge.y, (b.x, b.move)
            assert 0 <= up <= HIGH * 1.4 and abs(turn) <= 10 and look["phones"]
            on = b.beat[1] < 0.02
            if b.move == HOP and on: assert up < 1                    # lands on the beat
            if b.move == SWAY and on: assert abs(turn) > 9 or not mood
            if last is not None and b.move != last:
                order.append(b.move)
                assert TASTE[b.move][mood] or b.move == NOD, (b.move, mood)
            last = b.move; seen[b.move] += 1
        assert set(seen) == set(TASTE), seen
        assert all(a != c for a, c in zip(order, order[1:]))
b.beat = None; b.enter("dance", 5); b.step(1 / 60); b.look(); assert b.state == "sit" and b.lift == (0, 0)
print("ok")
