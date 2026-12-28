"""KWin's scripts run again after it was silent for a while. Run: python3 tests/run.py linux"""
import sys

if not sys.platform.startswith("linux"):
    sys.exit()

from system import linux


class KWin:
    """Its /Scripting, as in KWin 6.6: a new script gets the number of scripts there are, and "run" at a number reaches the first that got it."""
    scripts, paths = [], {}

    def loadScript(self, path, name):
        if any(s["name"] == name for s in self.scripts):
            return [-1]
        n = len(self.scripts)
        self.scripts.append(dict(name=name, n=n, runs=False))
        self.paths.setdefault(n, self.scripts[-1])
        return [n]
    loadDeclarativeScript = loadScript

    def unloadScript(self, name):
        for s in [s for s in self.scripts if s["name"] == name]:
            self.scripts.remove(s)
            if self.paths.get(s["n"]) is s:
                del self.paths[s["n"]]
        return [True]

    def start(self):
        for s in self.scripts:
            s["runs"] = True
        return []

    def run(self, n):
        if n in self.paths:
            self.paths[n]["runs"] = True
        return []


class Interface:
    def __init__(self, service, path, *_):
        assert service == "org.kde.KWin", service
        self.n = path.removeprefix("/Scripting/Script") if "Script/" not in path and path != "/Scripting" else None

    def call(self, name, *args):
        self.reply = kwin.run(int(self.n)) if self.n else getattr(kwin, name)(*args)
        return self

    def arguments(self):
        return self.reply


kwin = KWin()
linux.QDBusInterface = Interface
bridge = linux.Bridge(None, None)
running = lambda: sorted(s["name"] for s in kwin.scripts if s["runs"])
both = sorted((linux.WATCHER, linux.SCRIPT))

kwin.loadScript("", "somebody else's"); kwin.start()
bridge.load(); linux.load_ripple()
assert running() == sorted((*both, "somebody else's")), running()
for _ in range(3):                       # what Pet.tick does when KWin has been silent
    bridge.load(); linux.load_ripple()
    assert running() == sorted((*both, "somebody else's")), running()
kwin.unloadScript("somebody else's")     # the user switches one of their own off
bridge.load()
assert running() == both, running()
bridge.unload(); linux.unload_ripple()
assert not kwin.scripts
print("ok")
