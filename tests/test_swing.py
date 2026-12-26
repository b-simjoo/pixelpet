"""Compare the swing with textbook pendulum results. Run: python3 tests/run.py swing"""
import math
import random

import swing
from swing import CHEST, GRAVITY, HIPS, Swing


def near(name, got, want, tol):
    print(f"{name}: {got:.3f} (theory {want:.3f})")
    assert abs(got - want) <= tol, name


swing.GRIP, grip = 0.0, swing.GRIP
# small free swings: period of a nearly rigid body with two equal masses
swing.DRAG, drag = 0.0, swing.DRAG
swing.STIFF, stiff = 4000.0, swing.STIFF
s = Swing((0, 0))
for i, r in enumerate((CHEST, CHEST + HIPS)):
    s.p[i] = [r * math.sin(.15), r * math.cos(.15)]
cross, last, t = [], s.angle, 0
while len(cross) < 5:
    s.step((0, 0), 1 / 60); t += 1 / 60
    if last < 0 <= s.angle:
        cross.append(t - 1 / 60 * s.angle / (s.angle - last))
    last = s.angle
R = CHEST + HIPS
want = 2 * math.pi * math.sqrt((CHEST ** 2 + R ** 2) / (GRAVITY * (CHEST + R)))
near("period (s)", (cross[-1] - cross[0]) / 4, want, want * .03)
swing.DRAG, swing.STIFF = drag, stiff

# steady acceleration: leans back by atan(a / g)
swing.DRAG = 0.0
s, a = Swing((0, 0)), 600.0
angles = []
for i in range(1, 1200):
    t = i / 60
    s.step((a * t * t / 2 if t < 3.5 else 0, 0), 1 / 60) if t < 3.5 else None
    if 1.5 < t < 3.5:
        angles.append(s.angle)
near("lean under acceleration (rad)", sum(angles) / len(angles), -math.atan(a / GRAVITY), .08)
swing.DRAG = drag

swing.GRIP = grip
# comes to rest, links keep their length, survives violent and uneven motion
s, r, p = Swing((500, 500), (400, 0)), random.Random(3), [500, 500]
widest = 0
for i in range(6000):
    if i < 3000 and r.random() < .7:
        p = [r.randint(0, 1900), r.randint(0, 1000)] if r.random() < .02 else [
            p[0] + r.randint(-80, 80), p[1] + r.randint(-80, 80)]
    s.step(p, r.choice((.008, .016, .033, .1)))
    assert abs(math.dist(s.p[0], s.pivot) - CHEST) < .5
    assert abs(math.dist(*s.p) - HIPS) < 3, math.dist(*s.p)
    widest = max(widest, abs(s.angle))
print("widest swing while thrashed:", round(math.degrees(widest)), "deg")
assert abs(s.angle) < .02 and abs(s.bend) < .02
print("ok")
