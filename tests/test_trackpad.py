"""Gestures from fingers. Run: python3 tests/run.py trackpad"""
import math
import random

from trackpad import Trackpad


def play(*parts, seed=0, shake=.002):
    """parts: (seconds, f) with f(0..1) -> the places of the fingers"""
    r, got, t = random.Random(seed), [], 0.0
    pad = Trackpad(lambda k, v: got.append((k, v)))
    pad.frame(0, [])
    for secs, f in parts:
        n = max(1, int(secs * 100))
        for i in range(n):
            t += .01
            pad.frame(t, [(j, x + r.gauss(0, shake), y + r.gauss(0, shake)) for j, (x, y) in enumerate(f(i / n))])
    return got


def two(x=.8, y=.5, d=.4, a=0.0):
    c, s = d / 2 * math.cos(math.radians(a)), d / 2 * math.sin(math.radians(a))
    return [(x - c, y - s), (x + c, y + s)]


def total(got, kind):
    return sum(v for k, v in got if k == kind)


kinds = lambda got: {k for k, _ in got}
off = (.1, lambda u: [])
for seed in range(40):
    r = random.Random(seed)
    tilt = r.uniform(-80, 80)
    got = play((.5, lambda u: two(d=.6 - .35 * u, a=tilt)), off, seed=seed); assert kinds(got) == {"pinch", "end"} and -.65 < total(got, "pinch") < -.5, got
    got = play((.5, lambda u: two(d=.25 + .4 * u, a=tilt, x=.8 + .05 * u)), off, seed=seed); assert kinds(got) == {"pinch", "end"} and total(got, "pinch") > 1.2
    # the thumb rests, the other finger comes to it
    got = play((.4, lambda u: [(.5, .3), (1.0 - .35 * u, .7 - .28 * u)]), off, seed=seed); assert kinds(got) == {"pinch", "end"} and total(got, "pinch") < -.4
    for way in (1, -1):
        got = play((.5, lambda u: two(a=tilt + way * 60 * u, d=.4 - .04 * u)), off, seed=seed)
        assert kinds(got) == {"twist", "end"} and abs(total(got, "twist") + way * 60) < 8, got       # y goes up: clockwise is negative there
    # scrolling, slowly, quickly and to and fro, is none of these
    got = play((.8, lambda u: two(y=.2 + .6 * u, d=.3 + .06 * u, a=tilt + 8 * u)), off, seed=seed); assert not got, got
    got = play((1, lambda u: two(x=.8 + .25 * math.sin(u * 25), d=.3 + .03 * math.sin(u * 9))), off, seed=seed); assert not got, got
    # taps
    tap, gap = (.08, lambda u: two()), (.12, lambda u: [])
    got = play(tap, gap, tap, gap, seed=seed); assert [k for k, _ in got] == ["again", "taps"], got
    assert not play(tap, gap, gap, gap, gap, tap, gap, seed=seed) and not play(tap, gap, seed=seed)
    assert "taps" not in kinds(play(tap, gap, (.6, lambda u: two()), gap, seed=seed))
    assert not play(*[(.08, lambda u: [(.5, .5)]), gap] * 3, seed=seed)                        # one finger
    assert not play(*[(.08, lambda u: two() + [(.3, .3)]), gap] * 2, seed=seed)                # three
    # the fingers do not land together
    ragged = ((.03, lambda u: two()[:1]), (.06, lambda u: two()), (.02, lambda u: two()[1:]), gap); assert "taps" in kinds(play(*ragged, *ragged, seed=seed))
# begun before we looked
got = []; pad = Trackpad(lambda k, v: got.append(k)); [pad.frame(i / 100, [(1, .5 + i / 100, .5), (2, 1.0, .5)]) for i in range(30)]; assert not got
print("ok")
