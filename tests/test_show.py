"""The "Show" buttons of the settings, the cat's side. The window's side is at the end. Run: python3 tests/run.py show"""
import copy
import os
import random
import tempfile
from concurrent.futures import ProcessPoolExecutor

os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["XDG_CONFIG_HOME"] = os.environ["XDG_RUNTIME_DIR"] = tempfile.mkdtemp()
from brain import Brain
from show import OWN, SHY
from world import World

DT = 1 / 30
# what is shown -> the states without which it was not
WANT = dict(roam="roam", pace="walk", sleep="settle sleep", elements="ready jump", groom="groom", knead="knead settle", zoom="zoom", bunt="bunt",
            clumsy="ready jump", cap="sleep", hunt="stalk pounce hang", tricks="flip dizzy", invite="bring offer", hide="roam hide", greet="greet happy",
            typist="typist", typing="block", eat="block", push="shove", tug="tug", shrink="yank", beg="beg", clutter="haul", magic="cast emerge",
            web="walk", music="sit", purr="petted", meow="sit", call="call", home="tohome home")
MOVES = {"push", "tug"}


class Desk:
    """The settings in front of a window of the user, which nobody may touch."""

    def __init__(self, seed=1, on=False, start="sit", settings=(520, 260, 880, 600), web=True):
        random.seed(seed)
        self.w = World()
        self.own = dict(id=OWN, pid=1, g=list(settings), cg=[settings[0], settings[1] + 30, settings[2], settings[3] - 30], kind="win", full=False, active=True,
                        max=False, movable=True)
        self.user = dict(id="user", pid=3, g=[100, 150, 1600, 800], cg=[100, 150, 1600, 800], kind="win", full=False, active=False, max=False, movable=True)
        self.cursor = [settings[0] + 800, settings[1] + 200]
        self.b = b = Brain(self.w, 200.0, 1070.0)
        self.feed()
        for box in (b.may, b.likes, b.ways):
            for k in box: box[k] = on
        b.push = b.hunt = b.magic = b.web = on
        b.may["clutter"] = False
        b.house = (1700, 1000)
        b.stagehand = self.hand; self.hands = []
        b.say = lambda what, say=b.say: (self.said.append(what), say(what)); self.said = []
        if web:
            self.w.web = {"owner": "user", "view": (0, 80, 1600, 720), "scroll": 0, "moved": 0, "video": None, "boxes": [[7, 40, 300, 300, 200]]}
        self.run(2)
        if start == "home": b.go_home()
        if start == "nap": b.enter("sleep", 99)
        if start == "far": b.x, b.y, b.free = 30, 90, True

    def hand(self, what):
        self.hands.append(what)
        if what in ("large", "small"): self.own.update(max=what == "large", g=[0, 0, 1920, 1080] if what == "large" else [520, 260, 880, 600])

    def feed(self):
        if self.b.demo == "elements": self.own["boxes"] = [[60, 60 + 60 * n, 200, 24] for n in range(7)]
        else: self.own.pop("boxes", None)
        self.w.update({"w": [self.user, self.own], "s": [[0, 0, 1920, 1080]], "c": tuple(self.cursor)})

    def run(self, secs, until=None, each=None):
        for i in range(round(secs / DT)):
            if i % 2 == 0: self.feed()
            b = self.b; b.step(DT); b.look(); b.lift
            if each: each()
            c = b.take_command()
            if c:
                assert c["id"] == OWN or not b.demo, (b.demo, c)      # between shows it lives as usual
                if c["id"] == OWN and c.get("restore"): self.hand("small")
                elif c["id"] == OWN: self.own["g"][0] += c["dx"]; self.own["cg"][0] += c["dx"]
            assert not b.want_bite, b.demo
            if until and until(): return i * DT
        return None if until else secs


def flags(b):
    return copy.deepcopy((b.may, b.likes, b.ways, b.push, b.hunt, b.magic, b.web, b.calling, b.caret, b.keys, b.block_rest > 1e6, b.binge))


def shows(job):
    key, on, start, seed = job
    d = Desk(seed, on, start); b = d.b; b.keys, b.eat_rest = [b.clock] * 9 if key == "eat" else [], 0.0
    if key == "eat": b.block_rest = 9e9
    was, at, seen, near, chewed = flags(b), d.own["g"][0], set(), [], []
    b.show(key); assert b.demo == key and b.excuse is None, (job, b.excuse)
    def note():
        seen.add(b.state)
        if b.state != "tostage": near.append(b.clock)
        chewed.append(b.clock - b.chomped < 1.6)
    took = d.run(80, lambda: not b.demo, note)
    assert took and b.excuse is None and set(WANT[key].split()) <= seen, (job, took, b.excuse, seen)
    assert flags(b) == was or key == "home", (job, [p for p in zip(flags(b), was) if p[0] != p[1]])
    assert (abs(d.own["g"][0] - at) > 40) == (key in MOVES) and d.user["g"][0] == 100, (job, d.own["g"], at)
    assert any(chewed) == (key == "eat") and (key != "meow" or d.said[-3:] == ["mew", "meow", "trill"]), (job, d.said)
    if key == "shrink": assert d.hands[0] == "large" and not d.own["max"]
    if key == "magic": assert d.hands == ["ripple", "still"]
    d.run(6); assert not b.toys and b.demo is None, (job, len(b.toys))
    return key, took


def corners():
    # it begins at once, wherever the cat is, and says why when it cannot
    for start in ("sit", "home", "nap", "far"):
        d = Desk(3, True, start); d.b.show("tricks"); assert d.run(3, lambda: d.b.state == "flip") is not None, start
    d = Desk(); d.own["g"] = [20, 100, 1880, 900]; d.b.show("tug"); d.run(9, lambda: d.b.excuse); assert d.b.excuse == SHY and not d.b.demo and not d.b.may["tug"]
    d = Desk(web=False); d.b.show("web"); d.run(9, lambda: d.b.excuse); assert "web page" in d.b.excuse and not d.b.web
    d = Desk(); d.b.house = None; d.b.show("home"); d.run(DT * 2); assert "house" in d.b.excuse
    d = Desk(); d.user.update(full=True, active=True); d.feed(); d.b.show("zoom"); assert "fills the screen" in d.b.excuse and not d.b.demo
    d = Desk(); d.b.grab((500, 500)); d.b.show("zoom"); assert d.b.excuse and d.b.state == "drag"
    # the user takes the cat, asks for another one, or stops it: all is given back
    for end in (lambda b: b.grab((900, 500)), lambda b: b.show("tricks"), lambda b: b.show_over()):
        for key in ("hide", "hunt", "typing", "tug", "shrink", "call", "clutter", "magic"):
            d = Desk(5); was = flags(d.b); d.b.show(key); d.run(3); assert d.b.demo == key; end(d.b); d.run(12)
            now = flags(d.b); assert now == was and not d.own["max"], (key, [p for p in zip(now, was) if p[0] != p[1]], d.own["max"])
    # without the pointer moving on, a cat that hangs from it lets go; toys that lay there stay
    d = Desk(); b = d.b; b.binge = 5; d.run(40, lambda: not b.binge and b.state != "haul"); n = len(b.toys); assert n == 5
    b.show("clutter"); d.run(60, lambda: not b.demo); d.run(5); assert len(b.toys) > n


def window():
    """The panel: a button for every row, New where it belongs, and the pet that takes the settings for a window."""
    from PyQt6.QtWidgets import QApplication, QLabel
    app = QApplication([])
    import panel, pet as pets, system
    system.load_ripple = system.unload_ripple = lambda: None
    p = pets.Pet(); p.panel = q = panel.Panel(p); q.show(); app.processEvents()
    keys = {r[0] for rows in (panel.DAILY, panel.PLAY, panel.TYPING, panel.PRANKS, panel.WORLD, panel.SOUNDS) for r in rows}
    assert set(q.shows) == keys | {"pace", "call", "home", "notify"} and set(q.shows) - {"notify"} == set(WANT)
    marks = [m for m in q.findChildren(QLabel) if m.objectName() == "new"]
    assert len(marks) == 1 and marks[0].parent() is q.boxes["hide"].parent() is not q.boxes["tricks"].parent()
    was, panel.VERSION = panel.VERSION, "2.3"; late = panel.Panel(p); assert not [m for m in late.findChildren(QLabel) if m.objectName() == "new"]; panel.VERSION = was
    # one of the windows, in its place, under the size the system gives; the cat and its things are not
    feed = lambda *w: (p.bridge.feed({"w": list(w), "s": [[0, 0, 1920, 1080]], "c": [5, 5]}), [v["id"] for v in p.world.windows])
    win = lambda wid, pid, g, kind="win": dict(id=wid, pid=pid, g=list(g), cg=list(g), kind=kind, full=False, active=False, max=False, movable=True)
    me, g = p.bridge.pid, q.frameGeometry().getRect()
    a, b, dock, cat = win("a", 3, (0, 100, 900, 900)), win("b", 3, (50, 100, 900, 900)), win("dock", 4, (0, 1040, 1920, 40), "dock"), win("cat", me, (9, 9, 100, 90))
    mine = win("77", me, (g[0] - 4, g[1] - 4, g[2] + 8, g[3] + 8))
    assert feed(a, mine, b, dock, cat)[1] == ["a", OWN, "b", "dock"] and p.world.window(OWN)["g"] == mine["g"] and not p.world.window(OWN)["movable"]
    q.isActiveWindow = lambda: True; assert feed(a, b, dock, cat)[1] == ["a", "b", OWN, "dock"]
    q.isActiveWindow = lambda: False; assert feed(a, b, dock, cat)[1] == ["a", "b", "dock"]
    q.hide(); assert feed(a, mine, dock)[1] == ["a", "dock"]; q.show()
    # the buttons: start, stop, why not; and a switch thrown meanwhile is what counts afterwards
    brain = p.brain; brain.x, brain.y = 500, 900
    q.shows["tug"].click(); feed(a, mine); assert brain.demo == "tug" and brain.push is False and p.world.window(OWN)["movable"]
    p.last -= .03; p.tick(); assert q.shows["tug"].text() == "Stop" and brain.may["tug"]
    q.shows["tug"].click(); p.tick(); assert not brain.demo and q.shows["tug"].text() == "Show" and not brain.may["tug"]
    q.shows["tug"].click(); p.tick(); q.boxes["tug"].setChecked(True); assert brain.may["tug"] and not brain.demo and p.settings["tug"]
    q.shows["tug"].click(); p.tick(); q.boxes["tug"].setChecked(False); assert not brain.may["tug"]
    brain.house = None; q.shows["home"].click(); p.tick(); p.tick(); assert q.hint.isVisible() and "house" in q.hint.text()
    q.shows["groom"].click(); p.tick(); assert not q.hint.isVisible(); brain.show_over()
    x = q.x(); brain.nudge(OWN, 7); reply, _ = feed(a, mine); assert q.x() == x + 7 and "id" not in reply
    q.showMaximized(); brain.nudge(OWN, restore=True); feed(a, mine); assert not q.isMaximized()
    q.open_page("daily"); app.processEvents(); assert len(q.boxes_now()) > 9 and all(0 <= x < q.width() and 0 <= y < q.height() for x, y, *_ in q.boxes_now())
    q.shows["cap"].click(); p.tick(); assert brain.night; brain.show_over()
    q.shows["music"].click()
    for _ in range(99): p.last -= .05; p.tick()
    assert brain.beat and brain.beat[0] == 110; brain.show_over(); p.tick(); assert not brain.beat


if __name__ == "__main__":
    with ProcessPoolExecutor(8) as pool:
        rest = [pool.submit(corners), pool.submit(window)]
        times = list(pool.map(shows, [(key, on, start, seed) for key in WANT for seed, (on, start) in enumerate(((False, "sit"), (True, "home"), (False, "far"), (True, "nap")))]))
        for r in rest: r.result()
    print("seconds:", {k: round(max(t for q, t in times if q == k)) for k in WANT})
    print("ok")
