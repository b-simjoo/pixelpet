"""Does a built or installed program run at all? python3 tests/smoke.py path/to/PixelPet [what a browser reads to find its helper, a .json ...]
Starts it, asks it for its state, starts it again, talks to it the way browsers do, and asks it to quit."""
import json
import os
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path

program = sys.argv[1]
home = Path(tempfile.mkdtemp())
env = {**os.environ, "HOME": str(home), "XDG_CONFIG_HOME": str(home / ".config")}
for used in (".mozilla", ".config/google-chrome", "Library/Application Support/Firefox", "Library/Application Support/Google/Chrome"):
    (home / used).mkdir(parents=True)               # as if these browsers were there: the pet should tell them where its helper is
pet = subprocess.Popen([program], env=env)


def tell(word):
    return subprocess.run([program, "--tell", word], env=env, timeout=30).returncode


def status():
    """In words; a program without a console may have none."""
    said = subprocess.run([program, "--tell", "status"], env=env, timeout=30, capture_output=True, text=True).stdout.strip()
    return json.loads(said) if said else {}


try:
    end = time.monotonic() + 60
    while tell("status"):
        assert pet.poll() is None, f"ended with {pet.returncode}"
        assert time.monotonic() < end, "does not answer"
        time.sleep(1)
    time.sleep(5)
    now = status()
    print("version", now.get("version"), "https", now.get("https"))
    if not program.startswith("/usr/"):            # what we built must bring all that asking for updates needs
        assert now.get("https", True), "cannot speak https"
    assert pet.poll() is None, f"ended with {pet.returncode}"
    again = subprocess.run([program], env=env, timeout=30).returncode
    assert again == 1, f"a second start ended with {again}"
    assert tell("status") == 0, "silent after a second start"
    entries = [Path(p).resolve() for p in sys.argv[2:]] + list(home.rglob("io.github.pixelpet.json"))
    asked = [json.loads(e.read_text()) for e in entries]
    assert {k for a in asked for k in a if k.startswith("allowed")} == {"allowed_extensions", "allowed_origins"}, entries
    for entry, there in zip(entries, asked):
        words = [str(entry), *there["allowed_extensions"]] if "allowed_extensions" in there else there["allowed_origins"][:1]
        host = subprocess.Popen([entry.parent / there["path"], *words], env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        size, = struct.unpack("=I", host.stdout.read(4))
        assert json.loads(host.stdout.read(size)) == {"ready": True}, f"no way for {entry}"
        host.stdin.close()
        assert host.wait(20) == 0
    assert tell("quit") == 0, "does not want to quit"
    assert pet.wait(20) == 0, f"quit with {pet.returncode}"
finally:
    pet.kill()
print("ok")
