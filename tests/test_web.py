"""The pet's end of the Firefox extension. Run: python3 tests/run.py web (needs no Firefox and no desktop)"""
import json
import os
import random
import tempfile

home = tempfile.mkdtemp()
os.environ.update(QT_QPA_PLATFORM="offscreen", XDG_RUNTIME_DIR=home)

import web  # noqa: E402
from brain import Brain  # noqa: E402
from world import World  # noqa: E402

DESK = [0, 0, 1920, 1080]


def window(n, g, app="firefox", active=True):
    return dict(id=n, pid=3, g=g, cg=g, kind="win", full=False, active=active, movable=True, app=app)


class Link:                 # stands for the socket
    def __init__(self): self.out = []
    def write(self, data): self.out.append(json.loads(data))


def scene(*wins, seed=1):
    random.seed(seed)
    w = World(); w.update({"w": list(wins), "s": [DESK], "c": [5, 5]})
    b = Brain(w, 900.0, 200.0); b.magic = b.hunt = False
    return w, b, web.WebLink(w, b), Link()


def page(boxes, y=85, scroll=0, **more):
    return {"window": 1, "view": [0, y, 1000, 700 - y], "outer": [1000, 700], "scroll": scroll, "boxes": boxes, "video": None, **more}


# the shadow around a window is not part of it, at any size of the bars
assert web.corner([0, 85, 1280, 715], [1280, 800], [1280, 800]) == (0, 85)
assert web.corner([26, 108, 948, 503], [1000, 640], [948, 588]) == (0, 85)
assert web.corner([26, 108, 948, 440], [1000, 640], [948, 588]) == (0, 85)      # a bar below the page
assert web.corner([0, 0, 948, 503], [948, 503], [948, 588]) == (0, 85)          # resistFingerprinting
# a page that moves was scrolled, if the pointer is over it
w, b, link, k = scene(window("ff", [100, 100, 1000, 700]))
for at, n in (((5, 5), 0), ((500, 500), 4)):
    w.cursor, b.scrolls = at, []
    for i in range(5):
        link.heard(k, page([[7, 50, 400 - 60 * i, 200, 90]], scroll=60 * i))
    link.heard(k, page([[7, 50, 160, 200, 90]], scroll=240))
    link.heard(k, page([[7, 50, 400, 200, 90]]))
    b.scrolls = b.scrolls[:-1]
    assert len(b.scrolls) == n, b.scrolls
# which window: only an active browser; then it keeps its page behind others
ff, other = window("ff", [100, 100, 1000, 700]), window("ed", [100, 0, 900, 900], "code")
w, b, link, k = scene({**ff, "active": False}, other)
link.heard(k, page([[7, 50, 100, 200, 90]])); assert w.web is None
w.update({"w": [{**other, "active": False}, ff], "s": [DESK], "c": [5, 5]})
link.heard(k, page([[7, 50, 100, 200, 90]]))
p = next(p for p in w.ledges if p.id == "web7"); assert (p.y, p.x0, p.x1) == (285, 150, 350) and w.boxes == [(150, 285, 200, 90)]
w.elem_owner, w.elements = "ff", [[1, 300, 99, 99]]; w.rebuild(); assert len(w.boxes) == 1       # not the bus as well
w.update({"w": [{**ff, "active": False}, other], "s": [DESK], "c": [5, 5]}); assert w.web and not w.boxes
# the page may hear of a new size before the desktop tells us
w, b, link, k = scene(window("ff", [0, 0, 1280, 800]))
link.heard(k, {**page([[7, 26, 108, 200, 90]]), "view": [26, 108, 948, 503], "outer": [1000, 640]}); assert w.page()[:2] == (26, 108)
w.update({"w": [window("ff", [0, 0, 948, 588])], "s": [DESK], "c": [5, 5]}); link.flush(); assert w.page()[:2] == (0, 85)
w, b, link, k = scene(ff); link.heard(k, page([[7, 50, 100, 200, 90]]))
# the browser speaks once, before the desktop has told that it is in front now: kept until then, and forgotten when it takes it back
behind, before = window("m9", [205, 0, 1400, 900], "Firefox", False), window("m8", [519, 84, 600, 700], "Claude")
front = [{**before, "active": False}, {**behind, "active": True}]
for taken_back in (False, True):
    w, b, link, k = scene(behind, before)
    link.heard(k, page([[7, 50, 100, 200, 90]], video=[100, 100, 480, 270])); link.flush(); assert w.web is None
    if taken_back: link.heard(k, {"gone": True})
    w.update({"w": front, "s": [DESK], "c": [5, 5]}); link.flush()
    assert (w.web is None) if taken_back else w.video(), w.web
w, b, link, k = scene(ff); link.heard(k, page([[7, 50, 100, 200, 90]]))
# nonsense is ignored
for bad in ({}, page([[1, 2, 3]]), page([[1, "x", 3, 4, 5]]), page([[1, 1e99, 3, 4, 5]]), page([[1, float("nan"), 3, 4, 5]]),
            page([[1, float("inf"), 3, 4, 5]]), {**page([]), "view": 5}, {**page([]), "window": None}, {**page([]), "boxes": 3}):
    before = w.web; link.heard(k, bad); assert w.web is before, bad
link.heard(Link(), {"gone": True}); assert w.web       # another browser
link.heard(k, {"gone": True}); assert w.web is None and w.page() is None and w.video() is None
# scrolling: it rides along, holds on to the edge when its seat leaves over the top, and falls when it leaves below
for steps, ends in (([-30] * 5, "sit"), ([-30] * 3 + [-300], "cling"), ([-40] * 9, "cling"), ([60] * 12, "fall")):
    w, b, link, k = scene(ff)
    y = 300; link.heard(k, page([[7, 50, y, 200, 90]])); b.land(w.ledge("web7", 200)); b.x = 250; b.enter("sit", 99)
    states = set()
    for d in steps:
        y += d
        link.heard(k, page([[7, 50, y, 200, 90]] if 0 <= y < 600 else [], scroll=300 - y)); b.step(1 / 30); b.look(); states.add(b.state)
        if b.state == "sit":
            assert b.y == 185 + y
    assert ends in states and (ends == "sit" or b.state != "sit"), (steps, states)
    if ends == "cling":
        assert b.y == 185 + 50, b.y
        for _ in range(120): b.step(1 / 30); states.add(b.state)
        assert b.state != "cling" and "fall" in states
# a film: goes there, stays while it plays, leaves when it stops or on request; follows scrolling
w, b, link, k = scene(ff)
film = [100, 100, 480, 270]
link.heard(k, page([[7, 50, 20, 200, 60]], video=film)); b.enter("sit", 5); b.y = 1000; b.free = True
for _ in range(400): b.step(1 / 30); b.look()
assert b.state == "movie" and (b.x, b.y) == (100 + 100 + 480 + 32, 185 + 100 + 270) and b.facing == -1, (b.state, b.x, b.y)
link.heard(k, page([[7, 50, 20, 200, 60]], video=[100, 60, 480, 270])); b.step(1 / 30); assert b.y == 185 + 330
b.grab((b.x, b.y)); assert b.state == "drag"; b.drop(); b.movie_rest = 99
for _ in range(200): b.step(1 / 30)
assert b.state != "movie"; b.movie_rest = 0; b.enter("sit", 5)
for _ in range(400): b.step(1 / 30)
assert b.state == "movie"
link.heard(k, page([[7, 50, 20, 200, 60]])); b.step(1 / 30); assert b.state != "movie" and b.movie_rest > 60
b.web = False; b.movie_rest = 0; link.heard(k, page([], video=film)); b.enter("sit", 5)
for _ in range(60): b.step(1 / 30)
assert b.state != "movie"
os.rmdir(home)
print("ok")
