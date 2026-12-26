"""Helper process for macOS's Accessibility API. One JSON request per line in, one JSON message out.

{"ask": true}                       -> let macOS show its question about the permission
{"can": [id, pid, box]}             -> may this window be moved? true, false, or null when it was not found
{"move": [id, pid, box, dx, dy]}    -> push a window
{"restore": [id, pid, box, free]}   -> make a window that fills the screen smaller
{"boxes": [id, pid, box]}           -> positions of the controls in that window
{"watch": true or false}            -> report where the caret is while text is typed
{"bite": true}                      -> delete the last finished word before the caret

Separate from the pet because a frozen app can block these calls. Keys are never watched: macOS only tells how long
ago one was pressed. What is typed is never looked at, except the few words before the caret when a bite is asked
for. Password fields, terminals and password managers are ignored altogether.
"""
import ctypes
import json
import os
import select
import sys
import time

import AppKit
import ApplicationServices as AX
import Quartz

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from words import last_word  # noqa: E402

POINT, SIZE, RECT, RANGE = 1, 2, 3, 4         # kAXValue...Type
KEY_DOWN = 10
WANTED = {"AXButton", "AXTextField", "AXComboBox", "AXPopUpButton", "AXMenuButton", "AXImage", "AXSlider",
          "AXProgressIndicator", "AXCheckBox", "AXRadioButton", "AXToolbar", "AXIncrementor"}
TEXT = {"AXTextField", "AXTextArea", "AXComboBox", "AXWebArea"}
# terminals, password managers, and VS Code, which has an extension of its own (and a terminal inside)
OFF_LIMITS = ("com.apple.terminal", "com.googlecode.iterm2", "net.kovidgoyal.kitty", "org.alacritty", "com.mitchellh.ghostty",
              "com.github.wez.wezterm", "dev.warp.", "co.zeit.hyper", "org.tabby", "com.apple.passwords",
              "com.apple.keychainaccess", "com.1password", "com.agilebits", "com.bitwarden", "org.keepassxc",
              "com.apple.securityagent", "com.microsoft.vscode", "com.vscodium", "com.todesktop.")


def say(**message):
    print(json.dumps(message), flush=True)


def secret_input():
    """Some app is taking a password right now. When that cannot be found out, assume it."""
    try:
        call = ctypes.CDLL("/System/Library/Frameworks/Carbon.framework/Carbon").IsSecureEventInputEnabled
        call.restype = ctypes.c_ubyte
        return bool(call())
    except (OSError, AttributeError):
        return True


# --- thin wrappers ----------------------------------------------------------------------
def get(el, name):
    err, value = AX.AXUIElementCopyAttributeValue(el, name, None)
    return None if err else value


def put(el, name, value):
    return AX.AXUIElementSetAttributeValue(el, name, value) == 0


def settable(el, name):
    err, yes = AX.AXUIElementIsAttributeSettable(el, name, None)
    return not err and bool(yes)


def about(el, name, param):
    err, value = AX.AXUIElementCopyParameterizedAttributeValue(el, name, param, None)
    return None if err else value


def plain(value, kind):
    if value is None:
        return None
    ok, inside = AX.AXValueGetValue(value, kind, None)
    return inside if ok else None


def frame(el):
    at, size = plain(get(el, "AXPosition"), POINT), plain(get(el, "AXSize"), SIZE)
    if at is None or size is None:
        return None
    (x, y), (w, h) = at, size
    return [x, y, w, h]


def application(pid):
    app = AX.AXUIElementCreateApplication(pid)
    AX.AXUIElementSetMessagingTimeout(app, 0.3)
    return app


def bundle(pid):
    app = AppKit.NSRunningApplication.runningApplicationWithProcessIdentifier_(pid)
    return (app and app.bundleIdentifier() or "").lower()


def units(text):
    """Length as macOS counts it: an emoji is two."""
    return len(text.encode("utf-16-le")) // 2


# --- windows ----------------------------------------------------------------------------
class Hands:
    def __init__(self):
        self.trusted = None
        self.asked_trust = -99.0
        self.windows = {}          # id -> element
        self.watching = False
        self.last = None           # (field, characters in it, caret) at the last look
        self.field = None          # (field, when) typed into last
        self.apps = {}             # pid -> off limits?

    def check_trust(self, now, ask=False):
        if ask:
            AX.AXIsProcessTrustedWithOptions({AX.kAXTrustedCheckOptionPrompt: True})
        elif now - self.asked_trust < 2:
            return
        self.asked_trust = now
        trusted = bool(AX.AXIsProcessTrusted())
        if trusted != self.trusted:
            self.trusted = trusted
            self.windows.clear()
            say(trusted=trusted)

    def window(self, wid, pid, box):
        """The one with this frame: the two lists have no number in common."""
        if wid not in self.windows:
            for el in get(application(pid), "AXWindows") or []:
                f = frame(el)
                if f and all(abs(a - b) <= 2 for a, b in zip(f, box)):
                    if len(self.windows) > 200:
                        self.windows.clear()
                    self.windows[wid] = el
                    break
        return self.windows.get(wid)

    def can(self, wid, pid, box):
        el = self.window(wid, pid, box)
        if el is None:
            return None
        return (get(el, "AXSubrole") == "AXStandardWindow" and not get(el, "AXFullScreen")
                and settable(el, "AXPosition"))

    def move(self, wid, pid, box, dx, dy):
        el = self.window(wid, pid, box)
        if el is None or Quartz.CGEventSourceButtonState(0, 0):       # the user may be holding it
            return
        at = plain(get(el, "AXPosition"), POINT)
        if at is None or not put(el, "AXPosition", AX.AXValueCreate(POINT, (at[0] + dx, at[1] + dy))):
            self.windows.pop(wid, None)

    def restore(self, wid, pid, box, free):
        el = self.window(wid, pid, box)
        if el is None or not settable(el, "AXSize") or Quartz.CGEventSourceButtonState(0, 0):
            return
        x, y, w, h = free
        size = AX.AXValueCreate(SIZE, (round(w * 0.72), round(h * 0.76)))
        if put(el, "AXSize", size):
            put(el, "AXPosition", AX.AXValueCreate(POINT, (x + round(w * 0.14), y + round(h * 0.1))))

    def boxes(self, wid, pid, box, budget=0.8, limit=1500):
        top = self.window(wid, pid, box)
        if top is None:
            return []
        queue, found, seen, end = [top], [], 0, time.monotonic() + budget
        while queue and seen < limit and len(found) < 80 and time.monotonic() < end:
            el = queue.pop(0)
            seen += 1
            if seen > 1:
                f = frame(el)
                if f:
                    x, y, w, h = f[0] - box[0], f[1] - box[1], f[2], f[3]
                    if w > 0 and h > 0 and (x >= box[2] or y >= box[3] or x + w <= 0 or y + h <= 0):
                        continue             # scrolled out of sight, and all in it
                    inside = x >= 0 and y >= 0 and x + w <= box[2] and y + h <= box[3]
                    if inside and 20 <= w <= 900 and 12 <= h <= 400 and get(el, "AXRole") in WANTED:
                        found.append([round(v) for v in (x, y, w, h)])
            queue += list(get(el, "AXChildren") or [])[:200]
        return found

    # --- text ---------------------------------------------------------------------------
    def private(self, el):
        """Not a place to look at."""
        err, pid = AX.AXUIElementGetPid(el, None)
        if err or secret_input():
            return True
        if pid not in self.apps:
            self.apps[pid] = bundle(pid).startswith(OFF_LIMITS)
        role = get(el, "AXRole")
        return self.apps[pid] or role not in TEXT or "Secure" in (get(el, "AXSubrole") or "")

    def focused(self):
        system = AX.AXUIElementCreateSystemWide()
        AX.AXUIElementSetMessagingTimeout(system, 0.3)
        el = get(system, "AXFocusedUIElement")
        return None if el is None or self.private(el) else el

    def caret(self, el):
        """Where it is, if nothing is selected."""
        span = plain(get(el, "AXSelectedTextRange"), RANGE)
        return span[0] if span is not None and span[1] == 0 else None

    def look(self, now):
        if Quartz.CGEventSourceSecondsSinceLastEventType(0, KEY_DOWN) > 0.25:
            return
        el = self.focused()
        count, at = (get(el, "AXNumberOfCharacters"), self.caret(el)) if el is not None else (None, None)
        if count is None or at is None:
            self.last = None
            return
        last, self.last = self.last, (el, count, at)
        # a few characters at a time is typing; more is pasting or a program writing
        if not last or last[0] != el or not 1 <= count - last[1] <= 3 or not 1 <= at - last[2] <= 3:
            return
        self.field = el, now
        box = plain(about(el, "AXBoundsForRange", AX.AXValueCreate(RANGE, (at - 1, 1))), RECT)
        if box is None:
            return
        (x, y), (w, h) = box
        if h > 0:
            say(caret=[round(x + w), round(y), round(h)], pid=AX.AXUIElementGetPid(el, None)[1])

    def bite(self, now):
        """Returns the deleted word, or None when it is not a safe or sensible place."""
        if not self.field or now - self.field[1] > 10:
            return None
        el = self.focused()
        if el is None or el != self.field[0] or not settable(el, "AXSelectedText") or not settable(el, "AXSelectedTextRange"):
            return None
        at = self.caret(el)
        if at is None:
            return None
        start = max(0, at - 120)
        before = about(el, "AXStringForRange", AX.AXValueCreate(RANGE, (start, at - start)))
        if not before or units(before) != at - start:
            return None
        span = last_word(str(before))
        if not span:
            return None
        word = before[span[0]:span[1]]
        first, size = start + units(before[:span[0]]), units(word)
        put(el, "AXSelectedTextRange", AX.AXValueCreate(RANGE, (first, size)))
        gone = False
        if get(el, "AXSelectedText") == word:          # else the user typed on meanwhile, or the app counts differently
            count = get(el, "AXNumberOfCharacters")
            put(el, "AXSelectedText", "")
            gone = get(el, "AXNumberOfCharacters") == count - size
        put(el, "AXSelectedTextRange", AX.AXValueCreate(RANGE, (at - size if gone else at, 0)))
        self.last = None
        return str(word) if gone else None

    # --- talking to the pet -------------------------------------------------------------
    def answer(self, asks, now):
        moves = {}
        for ask in asks:
            if "watch" in ask:
                self.watching, self.last = bool(ask["watch"]), None
            elif "ask" in ask:
                self.check_trust(now, ask=True)
            elif not self.trusted:
                if "boxes" in ask:
                    say(boxes=[], id=ask["boxes"][0])
            elif "move" in ask:
                wid, pid, box, dx, dy = ask["move"]
                old = moves.get(wid, (0, 0, 0, 0))
                moves[wid] = pid, box, old[2] + dx, old[3] + dy
            elif "can" in ask:
                say(can=[ask["can"][0], self.can(*ask["can"])])
            elif "restore" in ask:
                self.restore(*ask["restore"])
            elif "boxes" in ask:
                say(boxes=self.boxes(*ask["boxes"]), id=ask["boxes"][0])
            elif "bite" in ask:
                say(ate=self.bite(now))
        for wid, move in moves.items():
            self.move(wid, *move)

    def run(self):
        rest = b""
        while True:
            self.check_trust(time.monotonic())
            busy = self.watching and self.trusted
            if select.select([0], [], [], 0.1 if busy else 1.0)[0]:
                data = os.read(0, 1 << 16)
                if not data:
                    return                              # the pet is gone
                *lines, rest = (rest + data).split(b"\n")
                self.answer([json.loads(line) for line in lines if line.strip()], time.monotonic())
            elif busy:
                self.look(time.monotonic())


if __name__ == "__main__":
    Hands().run()
