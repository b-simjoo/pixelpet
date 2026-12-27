"""Finding and downloading a newer version, from a web server of our own. Run: python3 tests/run.py update"""
import hashlib
import http.server
import json
import os
import sys
import tempfile
import threading
import time
import types
from pathlib import Path

home = Path(tempfile.mkdtemp())
os.environ.update(HOME=str(home), XDG_CONFIG_HOME=str(home / ".config"), XDG_RUNTIME_DIR=str(home), PIXELPET_PLATFORM="offscreen",
                  QT_QPA_PLATFORM="offscreen", DBUS_SESSION_BUS_ADDRESS="unix:path=/nowhere")
for name in ("http_proxy", "https_proxy", "all_proxy"):
    os.environ.pop(name, None), os.environ.pop(name.upper(), None)

import pet as P  # noqa: E402
import system  # noqa: E402
import update  # noqa: E402
from PyQt6.QtCore import QEventLoop, QStandardPaths  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402
from version import VERSION  # noqa: E402

ROOT = Path(update.__file__).parent
QStandardPaths.setTestModeEnabled(False)
app = QApplication([])
down = Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DownloadLocation))
assert home in down.parents, down                  # never the real one


def turn(until, seconds=10):
    end = time.monotonic() + seconds
    while not until():
        assert time.monotonic() < end, "took too long"
        app.processEvents(QEventLoop.ProcessEventsFlag.AllEvents, 20)


# --- the server --------------------------------------------------------------------------
BODY = os.urandom(3_000_000)
S = types.SimpleNamespace(answer=b"", status=200, body=BODY, asked=[], slow=False)


class Server(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        S.asked.append((self.path, dict(self.headers)))
        data, status = (S.answer, S.status) if self.path == "/latest" else (S.body, 200)
        self.send_response(status)
        self.send_header("Content-Length", str(len(BODY) if data is S.body else len(data)))
        self.end_headers()
        try:
            for i in range(0, len(data), 65536):
                self.wfile.write(data[i:i + 65536])
                time.sleep(0.05 if S.slow else 0)
        except OSError:
            pass

    def log_message(self, *_):
        pass


server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Server)
threading.Thread(target=server.serve_forever, daemon=True).start()
update.PAGE = f"http://127.0.0.1:{server.server_port}"
update.API = update.PAGE + "/latest"
PATTERN = "pixelpet_{}_all.deb"


def release(version, names=None, body=BODY, **more):
    asset = {"size": len(body), "digest": "sha256:" + hashlib.sha256(body).hexdigest(), **more}
    return json.dumps({"tag_name": "v" + version, "assets": [{"name": n, **asset} for n in names or ["other.zip", PATTERN.format(version)]]}).encode()


# --- reading the answer ------------------------------------------------------------------
assert update.number("2.0") == update.number("2") < update.number("2.0.1") < update.number("2.9") < update.number("2.10") < update.number("10")
assert update.read(release("9.1"), PATTERN) == ("9.1", "pixelpet_9.1_all.deb", len(BODY), hashlib.sha256(BODY).hexdigest())
for bad in ({"digest": None}, {"digest": "md5:1"}, {"size": 0}, {"size": "1"}, {"size": 1 << 40}):       # nothing to check it with: no file
    assert update.read(release("9.1", **bad), PATTERN).name is None, bad
assert update.read(release("9.1", ["other.zip"]), PATTERN).name is None

# --- asking ------------------------------------------------------------------------------
u = update.Updates(PATTERN)


def look(answer, status=200):
    S.answer, S.status = answer, status
    u.look()
    turn(lambda: not u.asking)


look(release(VERSION))
assert u.newer is u.ready is u.trouble is None and u.looked and u.next > time.time() + 80000
look(release("1.0"))
assert u.newer is None
heads = S.asked[0][1]
assert heads["User-Agent"] == "PixelPet" and VERSION not in str(heads) and "Cookie" not in heads
for bad in (b"", b"[]", b"{}", b"null", b'{"tag_name": 5}', b'{"tag_name": "nightly", "assets": []}', b'{"tag_name": "v9/../../x", "assets": []}',
            b'{"tag_name": "v9.9", "assets": [3]}', b"\xff\xfe"):
    look(bad)
    assert u.trouble and u.newer is None and u.next < time.time() + 4000, bad
look(release("9.1"), status=403)
assert u.trouble and u.newer is None
look(release("9.1", ["other.zip"]))                # as on a Mac before its file has come
assert u.newer == "9.1" and u.ready is None and not u.trouble
look(release("9.1"))
assert u.ready == "9.1" and u.page.endswith("/tag/v9.1")
look(b"", status=500)
assert u.trouble and u.ready == "9.1", "what is known stays known"

# only by itself when switched on, and not at once
count = len(S.asked)
u.next = 0
u.minute()
assert not u.asking and not u.timer.isActive()
u.use(True)
u.minute()
turn(lambda: not u.asking)
u.minute()
assert len(S.asked) == count + 1 and u.timer.isActive()
u.use(False)

# --- the file ------------------------------------------------------------------------------
look(release("9.1"))


def download():
    u.download()
    turn(lambda: not u.loading)
    return u.file


def rest():
    return sorted(p.name for p in down.iterdir())


file = download()
assert file == down / "pixelpet_9.1_all.deb" and file.read_bytes() == BODY and not u.trouble and rest() == [file.name]
assert S.asked[-1][0] == "/download/v9.1/pixelpet_9.1_all.deb"
count = len(S.asked)
u.file = None
assert download() == file and len(S.asked) == count, "it was there already"
file.write_text("something of the user's")
second = download()
assert second.name == "1-pixelpet_9.1_all.deb" and file.read_text().startswith("something") and len(rest()) == 2
second.unlink(), file.unlink()

for body in (BODY[:-1] + bytes([BODY[-1] ^ 1]), BODY[:-1000], BODY[:0]):       # changed, broken off, nothing
    S.body, u.file = body, None
    assert download() is None and u.trouble and rest() == [], u.trouble
S.body = BODY
look(release("9.1", body=BODY[:1000]))             # more than was announced
assert download() is None and u.trouble and rest() == []

look(release("9.1"))
S.slow = True
u.download()
assert u.loading and u.download() is None
turn(lambda: u.got > 100_000)
u.cancel()
assert not u.loading and u.file is None and rest() == []
u.download()
turn(lambda: u.got > 100_000)
u.stop()                                           # the cat is asked to quit meanwhile
assert not u.loading and rest() == []
S.slow = False
down.rmdir()
down.write_text("not a folder")
assert download() is None and "write" in u.trouble
down.unlink()

look(release("9.1", ["cat.AppImage"]))
u.pattern = "cat.AppImage"
look(release("9.1", ["cat.AppImage"]))
assert os.access(download(), os.X_OK)
u.file.unlink()

# --- which file is ours -------------------------------------------------------------------
if system.NAME == "linux":
    L = sys.modules["system.linux"]
    text = (ROOT / "build_linux.py").read_text() + (ROOT / ".github/workflows/build.yml").read_text() + (ROOT / ".github/release.md").read_text()
    known = lambda: system.package()[0].replace("{}", "VERSION") in text
    assert "source" in system.package()[0] and known()
    here, L.HERE = L.HERE, Path("/usr/share/pixelpet")
    assert known() and "sudo" in system.package()[1]
    L.HERE, L.FROZEN = here, True
    assert "AppImage" in system.package()[0] and (known() or os.uname().machine != "x86_64")
    L.FROZEN = False

# --- the panel, the menu and the message ----------------------------------------------------
cat = P.Pet()
cat.updates.pattern = system.package()[0]
opened, said = [], []
system.launch = opened.append
system.reveal = opened.append
system.bring_up = lambda widget: None
cat.tray.showMessage = lambda title, *_: said.append(title)
name = system.package()[0].format("9.1")
S.answer = release("9.1", [name])
cat.change("updates", False)
assert not cat.updates.timer.isActive()
cat.change("updates", True)
assert cat.updates.timer.isActive() and json.loads(P.CONFIG.read_text())["updates"] is True
cat.describe()
assert not cat.newer.isVisible()

cat.focus.start()                                  # not now
cat.updates.look()
turn(lambda: not cat.updates.asking)
assert cat.updates.ready == "9.1" and not said
cat.focus.stop()
said.clear()
cat.tell_news(), cat.tell_news()
assert said == ["PixelPet 9.1 is out"] and cat.settings["told"] == "9.1", said
cat.describe()
assert cat.newer.isVisible() and "9.1" in cat.newer.text()
cat.tray.messageClicked.emit()
panel = cat.panel
assert panel.isVisible() and panel.on_page("general")
assert "9.1" in panel.news.text() and panel.act.text().startswith("Download (3.0 MB") and panel.boxes["updates"].isChecked()
S.slow = True
panel.act.click()
assert panel.act.text() == "Stop" and panel.bar.isVisible() and not panel.where.isVisible()
turn(lambda: cat.updates.got > 100_000)
panel.act.click()
assert panel.act.text().startswith("Download") and panel.advice.text() == "Stopped." and not panel.bar.isVisible()
S.slow = False
panel.act.click()
turn(lambda: not cat.updates.loading)
assert panel.where.isVisible() and name in panel.news.text() and panel.advice.isVisible()
panel.where.click(), panel.whats.click()
assert opened == [down / name, update.PAGE + "/tag/v9.1"]
if system.NAME == "linux":
    package = system.package
    system.package = lambda: ("x", "sudo apt install {file}", True)
    panel.show_news()
    assert str(down / name) in panel.advice.text() and panel.act.text() == "Install…"
    panel.act.click()
    assert opened[-1] == down / name
    system.package = package
(down / name).unlink()
panel.act.click()                                  # the file has gone: it can be had again
assert cat.updates.loading and not opened[2:3] == [None]
turn(lambda: not cat.updates.loading)
cat.updates.stop()
print("ok")
