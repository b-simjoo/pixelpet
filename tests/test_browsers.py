"""Telling the browsers where the helper is, and what goes into the extensions. Run: python3 tests/run.py browsers"""
import base64
import hashlib
import json
import os
import re
import sys
import tempfile
import zipfile
from pathlib import Path

home = Path(tempfile.mkdtemp())
os.environ.update(HOME=str(home), XDG_CONFIG_HOME=str(home / ".config"))
import browsers  # noqa: E402

ROOT = Path(browsers.__file__).parent
read = lambda name: json.loads((ROOT / name).read_text())
chrome, firefox, code = read("chrome/manifest.json"), read("firefox/manifest.json"), read("vscode/package.json")

# the names agree
known = "".join(chr(97 + int(c, 16)) for c in hashlib.sha256(base64.b64decode(chrome["key"])).hexdigest()[:32])
assert known in browsers.CHROME_IDS and firefox["browser_specific_settings"]["gecko"]["id"] == browsers.FIREFOX_IDS[0]
assert chrome["version"] == firefox["version"] and all(len(m["description"]) <= 132 for m in (chrome, firefox))
assert browsers.NAME in (ROOT / "firefox/background.js").read_text()

# only browsers that are there, only once, and again when the helper has gone
browsers.EVERYWHERE = ()
if sys.platform == "linux":
    assert browsers.register() == [] and not list(home.iterdir())
    (home / ".mozilla").mkdir(); (home / ".config/chromium").mkdir(parents=True)
    made = browsers.register(); assert len(made) == 2 and browsers.register() == []
    for path in made:
        there = json.loads(path.read_text()); assert os.access(there["path"], os.X_OK) and there["name"] == path.stem
    path = home / ".config/chromium/NativeMessagingHosts/io.github.pixelpet.json"
    for wrong in ("nonsense", "[]", json.dumps({**json.loads(path.read_text()), "path": "/gone"}),
                  json.dumps({**json.loads(path.read_text()), "allowed_origins": ["chrome-extension://another/"]})):
        path.write_text(wrong); assert browsers.register() == [path], wrong
    good = {**json.loads(path.read_text()), "path": "/bin/sh"}; path.write_text(json.dumps(good)); assert browsers.register() == []    # another copy of the pet
    assert len(browsers.remove()) == 2 and browsers.remove() == []
assert browsers.called(["pet", "chrome-extension://abc/"]) and all(browsers.called(["pet", "x.json", i]) for i in browsers.FIREFOX_IDS)
assert not any(browsers.called(["pet", *a]) for a in ([], ["--tell", "status"], ["--hands"]))

# every file that is named is packed, and nothing for development
for name in ("chrome", "firefox", "vscode"):
    made = Path(os.popen(f'"{sys.executable}" "{ROOT / ("vscode" if name == "vscode" else "firefox") / "build.py"}" {name}').read().split()[0])
    with zipfile.ZipFile(made) as z:
        names, text = set(z.namelist()), {n: z.read(n) for n in z.namelist()}
    assert not any("key.pem" in n or n.endswith(".py") for n in names)
    if name == "vscode":
        assert {"extension/" + n for n in (code["icon"], "README.md", "CHANGELOG.md", "LICENSE.txt", "package.json", "extension.js")} <= names, names
        assets = set(re.findall(r'Path="([^"]+)"', text["extension.vsixmanifest"].decode())); assert assets <= names, assets - names
        assert code["version"] in text["extension/CHANGELOG.md"].decode()
        continue
    m = json.loads(text["manifest.json"]); assert "key" not in m
    wanted = {*m["icons"].values(), "background.js", *m["content_scripts"][0]["js"]} | ({"welcome.html", "welcome.js"} if name == "chrome" else set())
    assert wanted <= names, wanted - names
print("ok")
