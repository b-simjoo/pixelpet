"""Hide-and-seek behind windows. Run: python3 tests/run.py hide"""
import os
import random
from concurrent.futures import ProcessPoolExecutor

os.environ["QT_QPA_PLATFORM"] = "offscreen"
from brain import Brain
from world import World

DT = 1 / 30


def win(wid, g, **more):
    return dict(dict(id=wid, pid=3, g=list(g), cg=list(g), kind="win", full=False, active=False, movable=True, max=False), **more)


def scene(wins, seed=1, roam=True):
    random.seed(seed)
    w = World(); w.update({"w": wins, "s": [[0, 0, 1920, 1080]], "c": (1900, 60)})
    b = Brain(w, 300.0, 1070.0); b.magic = b.hunt = False; b.may["roam"] = roam; b.likes["hide"] = True
    b.zoom_rest = b.wash_rest = b.nap_rest = 1e9
    said = []; b.say = said.append

    def run(secs, until=None, each=None):
        for i in range(round(secs / DT)):
            if each:
                each(i * DT)
            b.step(DT); b.look(); b.lift; b.take_command()
            if until and until():
                return True
        return not until
    run(2)
    return w, b, run, said


def begin(b, run, spot=(-1, 300)):
    b._go(("hide", "a", spot))
    assert run(20, lambda: b.state == "hide"), (b.state, b.x, b.y)


does = lambda b: b.nook["does"] if b.state == "hide" else b.state


def rules():
    a = win("a", (600, 300, 700, 500))
    # goes behind it, looks out several times at different edges, comes out by itself; without a user it is not over the moon
    for seed in range(6):
        w, b, run, said = scene([a], seed); begin(b, run); spots = []
        def note(t):
            if b.state != "hide": return
            assert b.veil == tuple(a["g"])
            if does(b) == "dark":                 # nothing of it is to be seen
                assert 600 <= b.x - 26 and b.x + 26 <= 1300 and b.y - 40 >= 300 and b.y <= 800, (b.x, b.y, b.nook)
            if does(b) == "peep" and (not spots or spots[-1] != b.nook["spot"]): spots.append(b.nook["spot"])
        assert run(90, lambda: b.state != "hide", note) and b.veil is None and b.state in ("sit", "happy") and not said, (b.state, said)
        assert 2 <= len(spots) <= 5 and all(p[0] != q[0] for p, q in zip(spots, spots[1:])), spots
    # the pointer comes close: a moment of fright, then away; it comes out happy, and sleeps after a good game
    w, b, run, said = scene([a], 3); begin(b, run); found = 0
    while b.state == "hide":
        if not run(40, lambda: does(b) not in ("in", "dark", "back", "duck", "start") and (does(b) != "peep" or b.age > 1.2)) or does(b) != "peep": break
        w.cursor = (b.x + 40, b.y - 60); found += 1
        run(.1); assert does(b) == "start"; run(.7); assert does(b) in ("duck", "dark"), does(b)
        w.cursor = (1900, 60 + found)
    assert run(9, lambda: b.state == "happy") and 4 <= found <= 9 and said == ["trill"] and b.tired, (b.state, found, said, b.tired)
    # a pointer that only rests there does not count
    w, b, run, said = scene([a], 4); begin(b, run); run(30, lambda: does(b) == "peep"); run(.5)
    w.cursor = (b.x + 300, b.y); run(1); b.cursor_still = 5; w.cursor = b.last_cursor; run(1); assert does(b) == "peep"
    # a click finds it
    b.poke(); assert run(5, lambda: b.state == "happy") and said == ["mew", "trill"] and not b.nook["seen"], (b.state, said)
    # the window goes, fills the screen or is switched off meanwhile: there it stands, or falls when it may not walk anywhere
    for roam in (True, False):
        for change in ("gone", "max", "off", "film"):
            a2 = win("a", (600, 300, 700, 500)); w, b, run, said = scene([a2], 5, roam); begin(b, run); run(30, lambda: does(b) == "dark")
            if change == "gone": w.update({"w": [], "s": [[0, 0, 1920, 1080]], "c": w.cursor})
            if change == "max": a2["max"] = True
            if change == "off": b.likes["hide"] = False
            if change == "film": a2.update(full=True, active=True)
            run(.1); assert b.state == ("sit" if roam else "fall") and b.veil is None, (roam, change, b.state)
            assert run(5, lambda: b.grounded)
    # it goes along when the window is moved, and is carried, petted and called out like any cat
    a3 = win("a", (600, 300, 700, 500)); w, b, run, said = scene([a3], 6); begin(b, run); run(30, lambda: does(b) == "peep"); run(1)
    x = b.x; a3["g"][0] += 120; w.rebuild(); run(DT); assert abs(b.x - x - 120) < 8 and b.veil[0] == 720
    b.stroke(); assert b.state == "petted" and b.veil is None
    begin(b, run); b.grab((900, 500)); assert b.state == "drag" and b.veil is None; b.drop(); run(5)
    begin(b, run); w.cursor = (900, 500); b.give(); run(.2); assert b.state == "watch" and b.veil is None
    b.ball = None; run(3); b.portals = []; begin(b, run); assert b.travel() and b.veil is None; b.portals = []
    # at the upper edge it comes to sit on the window, and goes where that goes
    for seed in range(30):
        w, b, run, said = scene([win("a", (600, 300, 700, 500))], seed); begin(b, run); run(90, lambda: b.state != "hide")
        if b.ledge == "a": break
    assert b.y == 300 and not b.free; w.windows[0]["g"][0] += 30; x = b.x; w.rebuild(); run(DT); assert abs(b.x - x - 30) < .01
    # where: never at edges that are covered or at the edge of the screen, nor behind small or maximised windows
    nooks = lambda *wins, seed=0: (random.seed(seed), World())[1]
    def sides(*wins):
        w, b, *_ = scene(list(wins)); return {s for _ in range(40) for s, _ in b._nooks(w.windows[0])}
    assert sides(a) == {-1, 0, 1}
    assert sides(a, win("b", (1200, 200, 500, 800))) == {-1, 0} and sides(a, win("b", (500, 200, 900, 700))) == set()
    assert sides(win("a", (0, 0, 960, 1080))) == {1} and sides(win("a", (0, 0, 1920, 1080), max=True)) == sides(win("a", (500, 500, 100, 100))) == set()
    assert sides(win("a", (600, 1040, 700, 500))) == {0}


def drawing():
    """What is behind the window is not drawn and takes no click; the rest is where it was."""
    from PyQt6.QtWidgets import QApplication
    app = QApplication([])  # noqa: F841
    import pet
    w, b, run, _ = scene([win("a", (600, 300, 700, 500))]); f = pet.Figure(b); areas = []
    pet.set_clickable = lambda widget, rects: areas.append(rects)
    begin(b, run); seen = {}
    solid = lambda: [(x + f.x(), y + f.y()) for x in range(0, f.width(), 2) for y in range(0, f.height(), 2) if f.frame.pixelColor(x, y).alpha() > 40]
    for i in range(1500):
        b.step(DT); f.draw(); f.place()
        if b.state != "hide": break
        dots = solid(); seen.setdefault(does(b), []).append(len(dots))
        assert not any(600 <= x < 1300 and 300 <= y < 800 for x, y in dots), (b.nook, f.pos())
        assert not any(600 <= x + f.x() < 1299 and 300 <= y + f.y() < 799 for x, y, *_ in areas[-1])
        if does(b) == "dark": assert not dots and not areas[-1]
    assert max(seen["peep"]) > 60 and "dark" in seen, {k: max(v) for k, v in seen.items()}


def often(job):
    level, wins, still, seed = job
    w, b, run, _ = scene([win("a", (600, 300, 700, 500))] if wins else [win("a", (0, 0, 1920, 1080), max=True)], seed)
    b.likes["hide"], b.level["hide"] = bool(level), level or 5
    n, was = 0, None
    for i in range(int(2 * 3600 / DT)):
        if i % 300 == 0 and not still: w.cursor = (1900, 60 + i // 300 % 2 * 9)
        b.step(DT); b.take_command(); n += b.state == "hide" != was; was = b.state
    return n / 2


if __name__ == "__main__":
    with ProcessPoolExecutor(5) as pool:
        first = [pool.submit(rules), pool.submit(drawing)]
        n = list(pool.map(often, [(level, True, False, 2) for level in (0, 1, 3, 5)] + [(5, False, False, 2), (5, True, True, 2)]))
        for f in first: f.result()
    print("per hour at levels off, 1, 3, 5:", n[:4], " no place to hide, nobody there:", n[4:])
    assert n[0] == 0 < n[1] < n[2] < n[3] and 3 <= n[2] <= 12 and n[4] == 0 and n[5] <= 1, n
    print("ok")
