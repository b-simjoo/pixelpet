"""Helper process on the accessibility bus. One JSON request per line in, one JSON message out.

{"boxes": pid}   -> positions of the visible controls of that app's active window
{"watch": true}  -> from now on, report where the text caret is whenever text is typed
{"scroll": true} -> from now on, report that a scroll bar has moved, and in which app
{"bite": true}   -> delete the last finished word before the caret in the field typed into last

Separate from the pet because a frozen app can block these calls for seconds. What is typed
is never looked at, except the few words before the caret when a bite is asked for.
Password fields and terminals are ignored altogether.
"""
import json
import sys
import time

import gi

from words import last_word

gi.require_version("Atspi", "2.0")
from gi.repository import Atspi, GLib  # noqa: E402

R, S = Atspi.Role, Atspi.StateType
WANTED = {R.PUSH_BUTTON, R.TOGGLE_BUTTON, R.PAGE_TAB, R.ENTRY, R.COMBO_BOX, R.SPIN_BUTTON,
          R.IMAGE, R.SLIDER, R.PROGRESS_BAR, R.CHECK_BOX, R.RADIO_BUTTON, R.TOOL_BAR}
if hasattr(R, "BUTTON"):
    WANTED.add(R.BUTTON)
OFF_LIMITS = {R.PASSWORD_TEXT, R.TERMINAL}

field = None        # where text was typed last
typed_at = 0.0
sent_at = 0.0
rolled_at = 0.0


def say(**message):
    print(json.dumps(message), flush=True)


def boxes(pid, budget=0.8, limit=1500):
    desktop = Atspi.get_desktop(0)
    queue = []
    for i in range(desktop.get_child_count()):
        app = desktop.get_child_at_index(i)
        if app and app.get_process_id() == pid:
            tops = [app.get_child_at_index(j) for j in range(app.get_child_count())]
            queue += [w for w in tops if w and w.get_state_set().contains(S.ACTIVE)]
    found, seen, end = [], 0, time.monotonic() + budget
    while queue and seen < limit and time.monotonic() < end:
        node = queue.pop(0)
        seen += 1
        try:
            if seen > 1 and not node.get_state_set().contains(S.SHOWING):
                continue
            if node.get_role() in WANTED:
                e = node.get_extents(Atspi.CoordType.WINDOW)
                if 20 <= e.width <= 900 and 12 <= e.height <= 400 and (e.x, e.y) != (0, 0):
                    found.append([e.x, e.y, e.width, e.height])
            queue += [c for c in (node.get_child_at_index(k)
                                  for k in range(min(node.get_child_count(), 200))) if c]
        except Exception:  # the control vanished while we were looking
            continue
    return found[:80]


def on_insert(event):
    global field, typed_at, sent_at
    try:
        # a few characters at a time is typing; more is pasting or a program writing
        if not 1 <= event.detail2 <= 3:
            return
        source = event.source
        states = source.get_state_set()
        if source.get_role() in OFF_LIMITS or not states.contains(S.FOCUSED):
            return
        now = time.monotonic()
        field, typed_at = source, now
        if now - sent_at < 0.08:
            return
        sent_at = now
        at = max(0, event.detail1 + event.detail2 - 1)
        e = Atspi.Text.get_character_extents(source, at, Atspi.CoordType.WINDOW)
        if e.height > 0:
            say(caret=[e.x + e.width, e.y, e.height], pid=source.get_process_id())
    except Exception:
        pass


def on_value(event):
    global rolled_at
    try:
        now = time.monotonic()
        if now - rolled_at > 0.05 and event.source.get_role() == R.SCROLL_BAR:
            rolled_at = now
            say(scroll=event.source.get_process_id())
    except Exception:
        pass


def bite():
    """Returns the deleted word, or None when it is not a safe or sensible place."""
    if not field or time.monotonic() - typed_at > 10:
        return None
    states = field.get_state_set()
    if (field.get_role() in OFF_LIMITS or not states.contains(S.EDITABLE)
            or not states.contains(S.FOCUSED) or not field.get_editable_text_iface()):
        return None
    caret = Atspi.Text.get_caret_offset(field)
    start = max(0, caret - 120)
    before = Atspi.Text.get_text(field, start, caret)
    span = last_word(before)
    if not span:
        return None
    if not Atspi.EditableText.delete_text(field, start + span[0], start + span[1]):
        return None
    return before[slice(*span)]


def request(channel, condition):
    line = sys.stdin.readline()
    if not line:
        loop.quit()
        return False
    ask = json.loads(line)
    if "boxes" in ask:
        try:
            found = boxes(ask["boxes"])
        except Exception:
            found = []
        say(boxes=found)
    if ask.get("watch"):
        listener.register("object:text-changed:insert")
    if ask.get("scroll"):
        bars.register("object:property-change:accessible-value")
    if ask.get("bite"):
        try:
            say(ate=bite())
        except Exception:
            say(ate=None)
    return True


Atspi.init()
Atspi.set_timeout(300, 1000)
listener, bars = Atspi.EventListener.new(on_insert), Atspi.EventListener.new(on_value)
loop = GLib.MainLoop()
sys.stdin.reconfigure(line_buffering=True)
GLib.io_add_watch(sys.stdin.fileno(), GLib.IO_IN | GLib.IO_HUP, request)
loop.run()
