"""The Accessibility helper against a stand-in for Apple's API; runs anywhere. python3 test_hands.py

Says nothing about how the real macOS answers.
"""
import sys
import types

said, state = [], dict(trusted=False, asked=0, button=False, key=9.0, focus=None, looks=0)


class El:
    def __init__(self, role, box=(0, 0, 0, 0), pid=20, fixed=(), **more):
        self.a = {"AXRole": role, "AXPosition": (1, box[:2]), "AXSize": (2, box[2:]), **more}
        self.pid, self.fixed, self.log = pid, fixed, []

    def get(self, name):
        if name == "AXNumberOfCharacters":
            return units(self.text) if self.text is not None else None
        if name == "AXSelectedText":
            state["looks"] += 1
            a, n = self.a["AXSelectedTextRange"][1]
            return cut(self.text, a, n)
        return self.a.get(name)

    text = None

    def put(self, name, value):
        if name in self.fixed:
            return -25200
        self.log.append((name, value))
        if name == "AXSelectedText":
            a, n = self.a["AXSelectedTextRange"][1]
            self.text = cut(self.text, 0, a) + value + cut(self.text, a + n, 9999)
            self.a["AXSelectedTextRange"] = (4, (a, 0))
        else:
            self.a[name] = value
        return 0


def units(t): return len(t.encode("utf-16-le")) // 2
def cut(t, a, n): return t.encode("utf-16-le")[2 * a:2 * (a + n)].decode("utf-16-le")


def param(el, name, value, _):
    a, n = value[1]
    if name == "AXBoundsForRange":
        return 0, (3, ((100 + 8 * a, 200), (8 * n, 16)))
    state["looks"] += 1
    return 0, cut(el.text, a, n)


apps = {}
AX = types.ModuleType("ApplicationServices")
AX.__dict__.update(
    AXUIElementCreateApplication=lambda pid: apps[pid], AXUIElementCreateSystemWide=lambda: El("sys", AXFocusedUIElement=state["focus"]),
    AXUIElementSetMessagingTimeout=lambda el, s: 0, AXUIElementGetPid=lambda el, _: (0, el.pid),
    AXUIElementCopyAttributeValue=lambda el, n, _: (0, el.get(n)) if el.get(n) is not None else (-25212, None),
    AXUIElementSetAttributeValue=lambda el, n, v: el.put(n, v), AXUIElementIsAttributeSettable=lambda el, n, _: (0, n not in el.fixed),
    AXUIElementCopyParameterizedAttributeValue=param, AXValueCreate=lambda kind, v: (kind, v),
    AXValueGetValue=lambda v, kind, _: (v[0] == kind, v[1]), AXIsProcessTrusted=lambda: state["trusted"],
    AXIsProcessTrustedWithOptions=lambda o: state.update(asked=state["asked"] + 1), kAXTrustedCheckOptionPrompt="prompt")
Quartz = types.ModuleType("Quartz")
Quartz.CGEventSourceButtonState = lambda s, b: state["button"]
Quartz.CGEventSourceSecondsSinceLastEventType = lambda s, k: state["key"]
AppKit = types.ModuleType("AppKit")
names = {20: "com.apple.TextEdit", 30: "com.apple.Terminal", 40: "com.microsoft.VSCode"}
AppKit.NSRunningApplication = types.SimpleNamespace(
    runningApplicationWithProcessIdentifier_=lambda pid: types.SimpleNamespace(bundleIdentifier=lambda: names.get(pid)))
sys.modules.update(ApplicationServices=AX, Quartz=Quartz, AppKit=AppKit)

from system import mac_hands as M  # noqa: E402

assert isinstance(M.secret_input(), bool) if sys.platform == "darwin" else M.secret_input() is True   # unknown here, so assumed
M.say = lambda **m: said.append(m)
M.secret_input = lambda: state.get("secret", False)


def heard():
    out = said[:]
    said.clear()
    return out


W = dict(AXSubrole="AXStandardWindow")
inner = [El("AXGroup", (100, 100, 800, 600), AXChildren=[El("AXButton", (150, 160, 90, 30)), El("AXStaticText", (150, 200, 90, 30)),
         El("AXButton", (150, 990, 90, 30)), El("AXButton", (150, 160, 4, 4))]),
         El("AXScrollArea", (100, 5000, 800, 600), AXChildren=[El("AXButton", (200, 200, 90, 30))])]
win = El("AXWindow", (100, 100, 800, 600), AXChildren=inner, **W)
sheet = El("AXWindow", (300, 300, 200, 200), AXSubrole="AXDialog")
stiff = El("AXWindow", (0, 0, 500, 500), fixed=("AXPosition",), **W)
apps[20] = El("AXApplication", AXWindows=[sheet, stiff, win])
box = [100, 100, 800, 600]
h = M.Hands()
# nothing at all without the permission, and the question only on request
h.check_trust(0); assert heard() == [{"trusted": False}] and not state["asked"]
h.answer([{"can": ["m1", 20, box]}, {"move": ["m1", 20, box, 5, 0]}, {"boxes": ["m1", 20, box]}, {"bite": True}], 0)
assert heard() == [{"boxes": [], "id": "m1"}] and not win.log
h.answer([{"ask": True}], 1); assert state["asked"] == 1 and not heard()
state["trusted"] = True; h.check_trust(1.5); assert not heard(); h.check_trust(4); assert heard() == [{"trusted": True}]
# windows
h.answer([{"can": ["m1", 20, box]}, {"can": ["m2", 20, [300, 300, 200, 200]]}, {"can": ["m3", 20, [0, 0, 500, 500]]},
          {"can": ["m4", 20, [9, 9, 9, 9]]}], 5)
assert [m["can"] for m in heard()] == [["m1", True], ["m2", False], ["m3", False], ["m4", None]]
h.answer([{"move": ["m1", 20, box, 3, 0]}, {"move": ["m1", 20, box, 4, 1]}], 5); assert win.log == [("AXPosition", (1, (107, 101)))]     # at once
h.answer([{"move": ["m1", 20, box, 3, 0]}], 5); assert win.a["AXPosition"][1] == (110, 101)       # found again although it moved
state["button"] = True; h.answer([{"move": ["m1", 20, box, 3, 0]}], 5); assert win.a["AXPosition"][1] == (110, 101); state["button"] = False
win.a["AXPosition"] = (1, (100, 100))
h.answer([{"boxes": ["m1", 20, box]}], 5); assert heard() == [{"boxes": [[50, 60, 90, 30]], "id": "m1"}]
h.answer([{"restore": ["m1", 20, box, [0, 30, 1000, 900]]}], 5)
assert win.a["AXSize"][1] == (720, 684) and win.a["AXPosition"][1] == (140, 120)
# typing
field = El("AXTextArea", AXSelectedTextRange=(4, (0, 0)))
def text(t, el=field): el.text = t; el.a["AXSelectedTextRange"] = (4, (units(t), 0)); state["focus"] = el
text("one two"); h.look(6); assert h.last is None                         # no key was pressed: does not even look
state["key"] = 0.05; h.look(6); assert not heard()
text("one two t"); h.look(6.1); assert heard() == [{"caret": [100 + 8 * 9, 200, 16], "pid": 20}]
h.look(6.2); assert not heard()                                          # nothing new
field.a["AXSelectedTextRange"] = (4, (3, 0)); h.look(6.3); field.a["AXSelectedTextRange"] = (4, (4, 0)); h.look(6.4); assert not heard()   # arrows
text("one two three four five"); h.look(6.5); assert not heard()          # pasted
# not in secret places
for el in (El("AXTextField", AXSubrole="AXSecureTextField"), El("AXTextArea", pid=30), El("AXTextArea", pid=40), El("AXButton")):
    el.a["AXSelectedTextRange"] = (4, (0, 0))
    text("abc", el); h.look(7); text("abcd", el); h.look(7.1); assert not heard() and h.last is None
state["secret"] = True; text("abc"); h.look(7); text("abcd"); h.look(7.1); assert not heard(); state["secret"] = False
assert state["looks"] == 0                                               # nobody has read a word so far
# biting
def bite(before, after="", now=8.1, **more):
    text(before[:-1]); field.text += after; h.look(8)
    text(before); field.text += after; field.a["AXSelectedTextRange"] = (4, (units(before), 0)); h.look(8.1); heard()
    h.answer([{"bite": True}], now)
    return heard()[-1]["ate"], field.text, field.a["AXSelectedTextRange"][1]
assert bite("one two three four fi", " end") == ("four", "one two three  fi end", (17, 0))
assert bite("یک دو 😀 چهار پنج ش")[:2] == ("پنج", "یک دو 😀 چهار  ش")
assert bite("one tw")[0] is None and field.text == "one tw"
assert bite("one two three four fi", now=30)[0] is None                 # long ago
field.fixed = ("AXSelectedText",); assert bite("one two three four fi") == (None, "one two three four fi", (21, 0)); field.fixed = ()
real = El.get
El.get = lambda s, n: "other" if n == "AXSelectedText" else real(s, n)   # the text changed under us
assert bite("one two three four fi") == (None, "one two three four fi", (21, 0)); El.get = real
long = "word " * 60 + "last x"
assert bite(long)[:2] == ("last", "word " * 60 + " x")
state["trusted"] = False; h.check_trust(99); assert heard() == [{"trusted": False}]
print("ok")
