"""The pet's end of the Firefox extension in firefox/. Firefox talks to firefox/host.py, which connects here.

A page only ever tells where its pictures, headings and controls are and whether a video plays: no
address, no title, no text. Told back is only where the cat hits something.
"""
import json
import os
import re
import sys

from PyQt6.QtCore import QObject
from PyQt6.QtNetwork import QLocalServer

PATH = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "pixelpet-web.sock")
BROWSERS = re.compile(r"firefox|librewolf|waterfox|floorp|zen\b", re.I)
MOST = 80               # boxes


def numbers(row, n):
    """n sensible whole numbers, or ValueError."""
    if not isinstance(row, list) or len(row) != n:
        raise ValueError(row)
    row = [round(float(v)) for v in row]
    if any(abs(v) > 1e7 for v in row):
        raise ValueError(row)
    return row


def corner(view, outer, size):
    """Where the page starts inside the window as the desktop measures it: without the shadow Firefox counts in."""
    x, y, w, h = view
    if x == 0 and y == 0:                     # Firefox was told not to say: the page fills the window down to its bottom
        return max(0, size[0] - w), max(0, size[1] - h)
    wide, high = outer[0] - size[0], outer[1] - size[1]
    if not (0 < wide < 160 and 0 < high < 160):
        return x, y
    below = outer[1] - y - h                  # shadow, and perhaps a bar under the page
    return x - wide // 2, y - (high - below if high / 2 <= below < high else high * 4 // 9)


def drift(old, boxes, scroll):
    """How far the page moved since the last message, up is negative."""
    if not old:
        return 0
    before = {b[0]: b[2] for b in old["boxes"]}
    moves = sorted(b[2] - before[b[0]] for b in boxes if b[0] in before)
    return moves[len(moves) // 2] if moves else old["scroll"] - scroll


class WebLink(QObject):
    def __init__(self, world, brain):
        super().__init__()
        self.world, self.brain = world, brain
        self.server = QLocalServer(self)
        self.server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        self.server.newConnection.connect(self.accept)
        self.links = []
        self.current = None        # the browser whose page is known now
        self.bound = None          # (link, its number for the browser window) -> which window of the desktop
        self.page = self.size = None    # what it said, and how large its window was then
        self.told = None           # the last blow passed on
        self.early = None          # (link, message) of a browser that is not known to be in front yet

    def start(self):
        QLocalServer.removeServer(PATH)
        if not self.server.listen(PATH):
            print("No link to Firefox:", self.server.errorString(), file=sys.stderr)

    def stop(self):
        for link in list(self.links):
            link.abort()
        self.server.close()

    def accept(self):
        while self.server.hasPendingConnections():
            link = self.server.nextPendingConnection()
            self.links.append(link)
            link.readyRead.connect(lambda k=link: self.read(k))
            link.disconnected.connect(lambda k=link: self.drop(k))

    def drop(self, link):
        if link in self.links:
            self.links.remove(link)
        if self.early and self.early[0] is link:
            self.early = None
        if link is self.current:
            self.clear()
        link.deleteLater()

    def clear(self):
        self.current = self.bound = None
        if self.world.web:
            self.world.web = None
            self.world.rebuild()

    def read(self, link):
        message = None
        while link.canReadLine():
            try:
                message = json.loads(bytes(link.readLine()))
            except ValueError:
                message = None
        if isinstance(message, dict):      # while scrolling only the newest one matters
            self.heard(link, message)

    def heard(self, link, m):
        if self.early and self.early[0] is link:
            self.early = None                 # this one is newer
        if m.get("gone"):
            if link is self.current:
                self.clear()
            return
        try:
            view = numbers(m["view"], 4)
            outer, scroll = numbers(m["outer"], 2), numbers([m["scroll"]], 1)[0]
            video = numbers(m["video"], 4) if m.get("video") else None
            boxes = [numbers(b, 5) for b in m["boxes"][:MOST]]
            ident = link, int(m["window"])
        except (KeyError, TypeError, ValueError, OverflowError):
            return
        if self.bound is None or self.bound[0] != ident or not self.world.window(self.bound[1]):
            # the extension cannot say which window it is in, but the page in use is in the active one
            win = next((w for w in self.world.windows if w["active"] and w["kind"] == "win"
                        and BROWSERS.search(w.get("app") or "")), None)
            if not win:                       # it speaks once, and may be faster than the list of windows
                self.early = link, m
                return
            self.bound = ident, win["id"]
        self.current = link
        self.page = view, outer, scroll, boxes, video
        self.place()

    def place(self):
        """Put the page where its window is; again when the window gets another size, as the two learn of it in any order."""
        win = self.world.window(self.bound[1])
        self.size = win["cg"][2:]
        view, outer, scroll, boxes, video = self.page
        ox, oy = corner(view, outer, self.size)
        boxes = [(n, x + ox, y + oy, w, h) for n, x, y, w, h in boxes]
        self.world.web = {"owner": win["id"], "view": (ox, oy, *view[2:]), "scroll": scroll,
                          "moved": drift(self.world.web, boxes, scroll), "boxes": boxes,
                          "video": video and (video[0] + ox, video[1] + oy, *video[2:])}
        self.world.rebuild()

    def flush(self):
        """Called all the time. A blow with the paw makes the thing in the page wobble."""
        if self.early:
            self.heard(*self.early)
        win = self.world.web and self.world.window(self.bound[1])
        if win and win["cg"][2:] != self.size:
            self.place()
        knock, page = self.brain.knock, self.world.page()
        if not knock or knock is self.told:
            return
        self.told = knock
        if page and self.current and self.brain.web:
            x, y = knock[0] - page[0], knock[1] - page[1]
            if 0 <= x < page[2] and 0 <= y < page[3]:
                self.current.write((json.dumps({"cmd": "paw", "x": round(x), "y": round(y)}) + "\n").encode())
