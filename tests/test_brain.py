"""Hours of simulated cat life among moving windows. Run: python3 tests/run.py brain"""
import collections
import random
from concurrent.futures import ProcessPoolExecutor

from brain import Brain
from world import World

DOCK = dict(id="dock", pid=1, g=[247, 1024, 1426, 56], cg=[247, 1024, 1426, 56], kind="dock",
            full=False, active=False, movable=False)


def win(i, r):
    g = [r.randint(-200, 1500), r.randint(0, 800), r.randint(200, 1100), r.randint(100, 700)]
    return dict(id=f"w{i}", pid=9, g=g, cg=g, kind="win", full=False, active=i == 0, movable=True)


def life(seed):
    """Ten minutes with one cat."""
    bites, seen, moods = 0, collections.Counter(), collections.Counter()
    random.seed(seed)
    r = random.Random(seed)
    w = World()
    wins, cursor, n = [win(i, r) for i in range(3)], [500, 500], 3
    w.update({"w": wins + [DOCK], "s": [[0, 0, 1920, 1080]], "c": cursor})
    b = Brain(w)
    b.push = b.likes["hide"] = seed % 2 == 0; b.hide_rest = 20
    b.zoom_rest = 30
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
        for q in wins:
            q["active"] = q is wins[0]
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
        assert seed % 4 > 1 or b.mission and b.mission[0] in ("prowl", "hide") or b.state not in ("roam", "yank", "tug", "shove", "block")
        if b.grounded:
            assert w.ledges and 0 <= b.x <= 1920 and 0 < b.y <= 1080, (seed, t, b.state, b.x, b.y)
        assert -400 < b.x < 2300 and -800 < b.y < 1200, (seed, t, b.state, b.x, b.y)
    return bites, seen, moods


def stories():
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
        assert orders[0] == "enter" and orders[-1] == "leave" and "eat" in orders, orders
    # at home: watch, nap, stretch, then out and about
    w = World(); w.update({"w": [], "s": [[0, 0, 1920, 1080]], "c": [5, 5]})
    b = Brain(w); b.land(w.ledges[0]); b.house = (600, 500); b.go_home()
    story = []
    for t in range(30 * 240):
        b.step(1 / 30)
        q = b.mood if b.state == "home" else b.state
        story += [q] if story[-1:] != [q] else []
    assert story[:3] == ["lounge", "nap", "stretch"] and "walk" in story[3:12], story[:8]
    # sleeping in the open ends with a stretch and a walk
    w = World(); w.update({"w": [], "s": [[0, 0, 1920, 1080]], "c": [5, 5]})
    b = Brain(w); b.land(w.ledges[0]); b.enter("sleep", 1)
    order = []
    for t in range(200):
        w.cursor = (5 + t, 5)
        b.step(1 / 30)
        order += [b.state] if order[-1:] != [b.state] else []
    assert order[:3] == ["sleep", "stretch", "walk"], order


if __name__ == "__main__":
    stories()
    bites, seen, moods = 0, collections.Counter(), collections.Counter()
    with ProcessPoolExecutor(6) as pool:
        for n, s, m in pool.map(life, range(40)):
            bites += n
            seen += s
            moods += m
    assert bites
    print(dict(seen), dict(moods))
    missing = {"walk", "sit", "ready", "jump", "fall", "push", "sleep", "loaf", "groom", "zoom", "typist", "look", "stalk", "pounce", "hang", "petted", "drag", "home", "stretch", "cast", "emerge", "hide", "roam", "yank", "tug", "shove", "block"} - set(seen)
    assert not missing, missing
    assert {"lounge", "nap", "happy"} <= set(moods)
    print("ok")
