"""Turns window geometry into things a cat can stand on or climb. No Qt in here."""
from dataclasses import dataclass

HEADROOM = 40   # a ledge closer than this to the top of the screen is useless
MIN_LEDGE = 24
DOCK_GAP = 8     # Plasma panels float: their window has this much empty margin


@dataclass
class Ledge:
    id: str
    kind: str       # floor | win | dock | note | elem
    y: int
    x0: int
    x1: int
    owner: str = ""  # window that carries it


@dataclass
class Wall:
    id: str
    x: int
    side: int       # +1: the wall is to the cat's right (a window's left edge), -1: to its left
    top: int
    bottom: int


def cut(pieces, a, b):
    out = []
    for p, q in pieces:
        if b <= p or a >= q:
            out.append((p, q))
        else:
            if a > p:
                out.append((p, a))
            if b < q:
                out.append((b, q))
    return out


class World:
    def __init__(self):
        self.screens = [(0, 0, 1920, 1080)]
        self.windows = []
        self.cursor = (0, 0)
        self.elements = []       # boxes relative to the client area of elem_owner
        self.elem_owner = ""
        self.web = None          # a page in a browser, see web.py: owner, top, bottom, boxes, video
        self.boxes = []          # the same, on screen and not covered
        self.solids = []         # (id, window, x, y, width, height) of all that a ball can bounce off, see play.py
        self.ledges = []
        self.walls = []
        self.ready = False

    def update(self, data):
        self.screens = [tuple(s) for s in data["s"]] or self.screens
        self.windows = data["w"]
        self.cursor = tuple(data["c"])
        self.rebuild()
        self.ready = True

    def page(self):
        """(x, y, width, height) of the visible web page on the screen, or None."""
        win = self.web and self.window(self.web["owner"])
        if win:
            x, y, w, h = self.web["view"]
            return win["cg"][0] + x, win["cg"][1] + y, w, h

    def video(self):
        """The same for a video playing in it, if nothing covers its middle."""
        win = self.web and self.web["video"] and self.window(self.web["owner"])
        if win:
            x, y, w, h = self.web["video"]
            x, y = win["cg"][0] + x, win["cg"][1] + y
            if self.top_at(x + w / 2, y + h / 2) == win["id"]:
                return x, y, w, h

    def window(self, wid):
        return next((w for w in self.windows if w["id"] == wid), None)

    def top_at(self, x, y):
        """Id of the topmost window at this point."""
        return next((w["id"] for w in reversed(self.windows)
                     if w["g"][0] <= x < w["g"][0] + w["g"][2] and w["g"][1] <= y < w["g"][1] + w["g"][3]), None)

    def busy(self):
        """A film, a game or a talk: leave the user alone."""
        return any(w["full"] and w["active"] for w in self.windows)

    def screen_at(self, x, y=None):
        hits = [s for s in self.screens if s[0] <= x < s[0] + s[2]]
        if y is not None:
            hits = [s for s in hits if s[1] <= y <= s[1] + s[3]] or hits
        return hits[0] if hits else min(self.screens, key=lambda s: abs(s[0] + s[2] / 2 - x))

    def bounds(self):
        return (min(s[0] for s in self.screens), max(s[0] + s[2] for s in self.screens),
                max(s[1] + s[3] for s in self.screens))

    def fullscreen(self, x, y):
        s = self.screen_at(x, y)
        return any(w["full"] and w["active"] and w["g"][0] <= x < w["g"][0] + w["g"][2]
                   and w["g"][0] >= s[0] - 1 and w["g"][1] <= s[1] + 1 for w in self.windows)

    def rebuild(self):
        ledges, walls = [], []
        self.boxes, self.solids = [], []
        wins = self.windows
        for i, w in enumerate(wins):
            x, y, ww, h = w["g"]
            above = [v["g"] for v in wins[i + 1:]]
            if w["kind"] == "dock":
                x, y, ww, h = x + DOCK_GAP, y + DOCK_GAP, ww - 2 * DOCK_GAP, h - 2 * DOCK_GAP
            self._ledge(ledges, w["id"], w["kind"], x, y, ww, above, w["id"])
            if w["kind"] != "dock" and not w["full"]:
                self.solids.append((w["id"], w["id"], x, y, ww, h))
            if w["kind"] != "note":
                for side, wx in ((1, x), (-1, x + ww)):
                    s = self.screen_at(wx, y)
                    if not s[0] + 30 < wx < s[0] + s[2] - 30 or y < s[1] + HEADROOM:
                        continue
                    probe = wx + side * 3
                    parts = [(y, min(y + h, s[1] + s[3]))]
                    for gx, gy, gw, gh in above:
                        if gx <= probe < gx + gw:
                            parts = cut(parts, gy, gy + gh)
                    if parts and parts[0][0] == y:
                        walls.append(Wall(w["id"], wx, side, y, parts[0][1]))
            page = self.web and self.web["owner"] == w["id"]
            if page:                          # the page itself knows better than the accessibility bus
                found = [(f"web{n}", *box) for n, *box in self.web["boxes"]]
            elif w["id"] == self.elem_owner:
                found = [(f"{w['id']}#{n}", *box) for n, box in enumerate(self.elements)]
            else:                             # our own settings bring theirs along
                found = [(f"{w['id']}#{n}", *box) for n, box in enumerate(w.get("boxes", ()))]
            cx, cy = w["cg"][:2]
            for lid, ex, ey, ew, eh in found:
                if self.top_at(cx + ex + ew / 2, cy + ey + eh / 2) == w["id"]:
                    self.boxes.append((cx + ex, cy + ey, ew, eh))
                    self.solids.append((lid, w["id"], cx + ex, cy + ey, ew, eh))
                self._ledge(ledges, lid, "elem", cx + ex, cy + ey, ew, above, w["id"])
        docks = [w["g"] for w in wins if w["kind"] == "dock"]
        for n, (sx, sy, sw, sh) in enumerate(self.screens):
            self._ledge(ledges, f"floor{n}", "floor", sx, sy + sh, sw, docks, "", grow=1)
        self.ledges, self.walls = ledges, walls

    def _ledge(self, out, lid, kind, x, y, w, above, owner, grow=0):
        s = self.screen_at(x + w / 2, y)
        if y < s[1] + HEADROOM or y > s[1] + s[3]:
            return
        pieces = [(max(x, s[0]), min(x + w, s[0] + s[2]))]
        for gx, gy, gw, gh in above:
            if gy <= y - grow < gy + gh:
                pieces = cut(pieces, gx, gx + gw)
        out += [Ledge(lid, kind, y, a, b, owner) for a, b in pieces if b - a >= MIN_LEDGE]

    def ledge(self, lid, x, slack=6):
        return next((p for p in self.ledges if p.id == lid and p.x0 - slack <= x <= p.x1 + slack), None)

    def landing(self, x, y0, y1, skip=None):
        """First ledge crossed when falling from y0 to y1."""
        hits = [p for p in self.ledges if p.id != skip and p.x0 <= x <= p.x1 and y0 <= p.y <= y1]
        return min(hits, key=lambda p: p.y) if hits else None
