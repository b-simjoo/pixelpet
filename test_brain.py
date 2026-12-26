"""Hours of simulated cat life among moving windows. Run: python3 test_brain.py"""
import collections
import random

from brain import Brain
from world import World

DOCK = dict(id="dock", pid=1, g=[247, 1024, 1426, 56], cg=[247, 1024, 1426, 56], kind="dock",
            full=False, active=False, movable=False)


def win(i, r):
    g = [r.randint(-200, 1500), r.randint(0, 800), r.randint(200, 1100), r.randint(100, 700)]
    return dict(id=f"w{i}", pid=9, g=g, cg=g, kind="win", full=False, active=i == 0, movable=True)


bites = 0
seen, moods = collections.Counter(), collections.Counter()
for seed in range(40):
    random.seed(seed)
    r = random.Random(seed)
    w = World()
    wins, cursor, n = [win(i, r) for i in range(3)], [500, 500], 3
    w.update({"w": wins + [DOCK], "s": [[0, 0, 1920, 1080]], "c": cursor})
    b = Brain(w)
    b.push = seed % 2 == 0
    for key in b.may:
        b.may[key] = seed % 4 > 1
    b.house = (r.randint(0, 1800), r.randint(100, 1000)) if seed % 3 else None
    for t in range(30 * 600):
        if r.random() < .002:
            wins = wins[1:]
        if r.random() < .002 and len(wins) < 6:
            wins = wins + [win(n, r)]; n += 1
        if wins and t % 300 < 30:
            wins[0]["g"][0] += 3
            wins[0]["g"][1] += 1
        if r.random() < .002:
            cursor = [r.randint(0, 1919), r.randint(0, 1079)]
        if seed % 4 < 2 and t % 900 > 700:  # wiggle the pointer near the cat, later shake it hard
            b.rest = 0  # skip the wait between hunts
            amp = 100 if t % 900 < 850 else 300
            cursor = [int(b.x if t % 900 == 701 else cursor[0]) + r.randint(-amp // 9, amp // 9),
                      int(b.y - 100 if t % 900 == 701 else cursor[1])]
            if amp == 300:
                cursor[0] += 120 if t // 4 % 2 else -120
            cursor[0] = max(0, min(1919, cursor[0])); cursor[1] = max(0, min(1079, cursor[1]))
        if wins and r.random() < .001:
            wins[-1].update(g=[0, 0, 1920, 1080], max=True, movable=False)
        if t % 4000 > 3700 and t % 5 == 0:
            b.typed((700 + t % 4000 - 3700, 500, 18))
        w.elem_owner, w.elements = (wins[0]["id"], [[20, 40, 90, 30], [200, 100, 60, 25]]) if wins else ("", [])
        dock = [DOCK] if t // 2000 % 2 == 0 else []
        w.update({"w": wins + dock, "s": [[0, 0, 1920, 1080]], "c": cursor})
        if t % 2500 == 1500:
            b.grab((b.x, b.y - 40))
        if b.state == "drag":
            home = b.house and seed % 2
            aim = (b.house[0] + 36, b.house[1] + 30) if home else (900, 400)
            b.held = tuple(h + (a - h) * .15 for h, a in zip(b.held, aim))
            if b.age > 1.5:
                b.drop()
                assert not home or b.state == "home"
        if t % 1800 < 60 and t % 5 == 0:
            b.stroke()
        moods[b.mood if b.state == "home" else "-"] += 1
        b.beat = (120, t / 15 % 1, .5) if t // 3000 % 3 == 1 else None
        b.step(1 / 30)
        b.look()
        c = b.take_command()
        for q in wins:
            if c and q["id"] == c["id"]:
                q["g"][0] += c["dx"]
                if c.get("restore"):
                    q.update(g=win(0, r)["g"], max=False, movable=True)
        seen[b.state] += 1
        bites += b.want_bite
        b.want_bite = False
        assert seed % 4 > 1 or b.state not in ("roam", "yank", "tug", "block", "paw")
        if b.state != "climb" and b.grounded:
            assert w.ledges and 0 <= b.x <= 1920 and 0 < b.y <= 1080, (seed, t, b.state, b.x, b.y)
        assert -400 < b.x < 2300 and -800 < b.y < 1200, (seed, t, b.state, b.x, b.y)
# long petting: sit, lie down, roll over; then back up when it stops
for home in (False, True):
    w = World(); w.update({"w": [], "s": [[0, 0, 1920, 1080]], "c": [5, 5]})
    b = Brain(w); b.land(w.ledges[0])
    if home:
        b.house = (600, 500); b.go_home()
    poses = []
    for t in range(30 * 13):
        if t < 30 * 7 and t % 6 == 0:
            b.stroke()
        b.step(1 / 30)
        if t < 30 * 7 or b.petted:
            q = b.look()["pose"]
            poses += [q] if poses[-1:] != [q] else []
    want = ["lounge", "roll", "belly", "roll"]
    assert poses == (want if home else ["sit"] + want), poses
    assert not b.petted
# a portal leads onto the new window, and never when magic is off
for magic in (True, False):
    trips = 0
    for seed in range(20):
        random.seed(seed)
        w = World(); scene = {"w": [], "s": [[0, 0, 1920, 1080]], "c": [5, 5]}; w.update(scene)
        b = Brain(w); b.magic = magic; b.spell = 0; b.whim = 1e9
        b.land(w.ledges[0]); b.x = 200
        b.step(1 / 30)
        g = [1000, 300, 600, 400]
        w.update({**scene, "w": [dict(id="n", pid=2, g=g, cg=g, kind="win", full=False, active=True, movable=True)]})
        went = False
        for t in range(90):
            b.step(1 / 30)
            went |= b.state == "emerge"
        trips += went
        assert not went or b.ledge == "n", (seed, b.state, b.ledge)
        assert b.scale == 1 or b.state in ("cast", "emerge")
    print("portal trips to a new window:", trips, "of 20, magic", magic)
    assert trips > 8 if magic else trips == 0
# typing in VS Code: into the editor, some pranks, and back out when typing stops
for magic in (True, False):
    random.seed(4)
    w = World(); g = [0, 0, 1920, 1080]
    w.update({"w": [dict(id="code", pid=3, g=g, cg=g, kind="win", full=False, active=True, movable=False)],
              "s": [g], "c": [5, 5]})
    b = Brain(w); b.magic = magic; b.may.update(typing=True, eat=True, elements=True); b.eat_rest = 0
    b.land(w.ledges[0]); b.ed_open = True
    states, orders = [], []
    for t in range(30 * 25):
        if t < 30 * 12 and t % 5 == 0:
            b.ed_typed()
        b.step(1 / 30)
        states += [b.state] if states[-1:] != [b.state] else []
        orders += b.ed_orders; b.ed_orders = []
        assert not b.portals or magic
    assert "away" in states and states[states.index("away") + 1:][:2] == ["emerge", "fall"], states
    assert orders[0] == "enter" and orders[-1] == "leave" and {"eat", "paw"} <= set(orders), orders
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
for key, state, more in (("tug", "tug", {}), ("shrink", "yank", {"max": True}), ("roam", "roam", {}), ("push", "push", {})):
    counts = [pranks(key, state, level, **more) for level in (0, 1, 3, 5)]
    print("per hour at levels off, 1, 3, 5:", key, counts)
    assert counts[0] == 0 and counts[1] < counts[2] < counts[3], (key, counts)
# quarrels: every phase, everybody comes out on the screen, more often at higher levels
from feud import Feud
for seed in range(12):
    random.seed(seed)
    w = World(); g = [400, 300, 700, 500]
    w.update({"w": [dict(id="q", pid=3, g=g, cg=g, kind="win", full=False, active=True, movable=True)],
              "s": [[0, 0, 1920, 1080]], "c": [5, 5]})
    zoo = [Brain(w, 300.0 + 500 * i, 200.0, k) for i, k in enumerate(("cat", "dog", "mouse"))]
    much = (0.25, 1.0, 4.0)[seed % 3]
    f = Feud(w, lambda: much)
    phases, starts, plots, hidden = collections.Counter(), 0, collections.Counter(), []
    mouse, gone = zoo[2], None
    for i in range(30 * 1800):
        if i % 300 == 0:
            w.cursor = (5 + i // 300 % 2 * 9, 5)
        was, cast = f.phase, [a.kind for a in f.cast]
        for a in zoo:
            a.step(1 / 30)
        f.step(1 / 30, zoo)
        now = [a.kind for a in f.cast]
        assert set(now) != {"dog", "mouse"} and len(now) in (0, 2), now
        starts += f.phase == "glare" and was is None
        if now and now != cast:
            plots["+".join(now) + (" after mouse+cat" if cast else "")] += 1
        if was == "brawl" and "mouse" in cast:
            assert f.phase == "brawl" or mouse.state == "flee", mouse.state
        if mouse.state == "hidden" and gone is None:
            gone = i
        elif mouse.state != "hidden" and gone is not None:
            hidden.append((i - gone) / 30); gone = None
        phases[f.phase] += 1
        if f.phase and i % 7000 == 6999:       # the user picks one up in the middle
            f.cast[0].grab((f.cast[0].x, f.cast[0].y - 30))
        for a in zoo:
            if a.state == "drag" and i % 60 == 0:
                a.drop()
            assert (a.state == "feud") <= (a in f.cast), (a.kind, a.state)
            assert a.state == "drag" or -80 < a.x < 2000 and -300 < a.y <= 1081, (a.kind, a.state, a.x, a.y)
            assert a.scale == 1 or f.phase == "brawl" or a.state in ("cast", "emerge"), (a.kind, a.state)
    assert (hidden or much < 1) and all(110 < h < 305 for h in hidden), hidden
    assert much < 1 or plots["mouse+cat"] and plots["cat+dog"] + plots["dog+cat"], plots
    pleas = globals().setdefault("pleas", []); pleas.append(plots["cat+dog after mouse+cat"])
    assert phases["glare"] and phases["chase"] and phases["brawl"], phases
    if seed < 3:
        print("quarrels in half an hour, amount", much, ":", starts, dict(plots))
    if f.phase:
        f.stop()
    assert not f.start(zoo[:1]) and not f.start(zoo[1:])   # nothing without the cat
    while not f.start(zoo):
        for a in zoo: a.step(1 / 30)
    f.step(1 / 30, [a for a in zoo if a is not f.cast[0]])   # one is switched off
    assert not f.phase and all(a.state != "feud" for a in zoo)
assert sum(pleas) > 5, pleas
# the user brings the mouse to the cat, also when it sleeps or sits in its house, or takes it away again
for seed in range(24):
    random.seed(seed)
    w = World(); w.update({"w": [], "s": [[0, 0, 1920, 1080]], "c": [5, 5]})
    zoo = [Brain(w, 300.0 + 500 * i, 1000.0, k) for i, k in enumerate(("cat", "dog", "mouse"))]
    cat, dog, mouse = zoo
    f = Feud(w, lambda: 1); f.rest = 1e9; log = []

    def run(secs, hold=None):
        for _ in range(int(secs * 30)):
            if hold:
                mouse.held = hold
            for a in zoo:
                a.step(1 / 30)
            f.step(1 / 30, zoo)
            if log[-1:] != [f.phase]:
                log.append(f.phase)
    run(3)
    if seed % 4 == 1:
        cat.enter("sleep", 60)
    if seed % 4 == 2:
        cat.house = (200, 900); cat.go_home()
    mouse.grab((mouse.x, mouse.y - 30)); run(1)
    assert not f.phase
    run(3, (cat.x + 90, cat.y - 90))
    assert f.phase == "tempt" and cat.state == "feud" and mouse.state == "drag", (seed, f.phase, cat.state)
    if seed % 4 == 3:
        run(3, (1500, 300)); assert not f.phase and cat.state != "feud", (cat.state, f.phase)
        continue
    mouse.drop(); run(3); assert "chase" in log, log
    run(25); assert "brawl" in log and mouse.state in ("flee", "hidden"), (seed, log, mouse.state)
# at home: watch, nap, stretch, then out and about
w = World(); w.update({"w": [], "s": [[0, 0, 1920, 1080]], "c": [5, 5]})
b = Brain(w); b.land(w.ledges[0]); b.house = (600, 500); b.go_home()
story = []
for t in range(30 * 240):
    b.step(1 / 30)
    q = b.mood if b.state == "home" else b.state
    story += [q] if story[-1:] != [q] else []
assert story[:3] == ["lounge", "nap", "stretch"] and "walk" in story[3:7], story[:8]
# sleeping in the open ends with a stretch and a walk
w = World(); w.update({"w": [], "s": [[0, 0, 1920, 1080]], "c": [5, 5]})
b = Brain(w); b.land(w.ledges[0]); b.enter("sleep", 1)
order = []
for t in range(200):
    w.cursor = (5 + t, 5)
    b.step(1 / 30)
    order += [b.state] if order[-1:] != [b.state] else []
assert order[:3] == ["sleep", "stretch", "walk"], order
seen["stretch"] += 1
assert bites
print(dict(seen), dict(moods))
missing = {"walk", "sit", "climb", "jump", "fall", "push", "sleep", "dance", "look", "stalk", "pounce", "hang", "petted", "drag", "home", "stretch", "cast", "emerge", "roam", "yank", "tug", "block", "paw"} - set(seen)
assert not missing, missing
assert {"lounge", "nap", "happy"} <= set(moods)
print("ok")
