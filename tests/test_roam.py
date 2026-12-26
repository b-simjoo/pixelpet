"""A cat that may walk anywhere does not drop out of the air. Run: python3 tests/run.py roam"""
import random

from brain import Brain
from world import World

SCREEN = [[0, 0, 1920, 1080]]


def win(i, x, y, w, h):
    return {"id": i, "pid": 5, "g": [x, y, w, h], "cg": [x, y, w, h], "full": False, "active": i == "a", "title": 1, "kind": "win", "movable": True}


def open_one(wins, k):
    y = random.randint(300, 900)                # down to the floor, so that the cat can push it
    wins[k] = [random.randint(0, 1200), y, random.randint(200, 700), 1080 - y]


def drops(roam, seed, minutes=20):
    """Falls of more than a small hop, with windows that open, move and close under the cat."""
    random.seed(seed)
    w = World(); wins = {"a": [300, 700, 700, 380], "b": [1100, 500, 500, 580]}
    tell = lambda: w.update({"w": [win(k, *g) for k, g in wins.items()], "s": SCREEN, "c": [5, 5]})
    tell()
    b = Brain(w, 300.0, 1080.0); b.may["roam"] = roam; b.hunt = b.magic = False
    count = seated = 0; top = None; story = []
    for i in range(minutes * 60 * 30):
        if i % 600 == 599:
            k = random.choice("abc")
            wins.pop(k, None) if random.random() < .5 else open_one(wins, k)
            tell()
        flop = b.flop                           # a jump that went wrong ends with a fall
        b.step(1 / 30); b.look(); w.cursor = (5 + i // 300 % 2 * 9, 5)
        assert 0 <= b.x <= 1920 and 0 < b.y <= 1080, (b.state, b.x, b.y)
        if b.state in ("fall", "jump") and flop: top = None
        elif b.state == "fall":
            top = b.y if top is None else min(top, b.y)
        elif top is not None:
            if b.y - top > 60 and i > 90 and not flop: count += 1; story.append(i)
            top = None
        seated += bool(b.may["roam"] and b.ledge and b.w.ledge(b.ledge, b.x) and b.w.ledge(b.ledge, b.x).kind == "win")
    return count, seated


for seed in range(5):
    count, seated = drops(True, seed)
    assert count == 0, (seed, count)
    assert seated > 300, seated                 # still comes to sit on windows
fell = [drops(False, seed)[0] for seed in range(3)]
print("without the switch it falls, as ever:", fell)
assert all(fell)
print("ok")
