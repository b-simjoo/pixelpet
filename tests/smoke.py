"""Does a built or installed program run at all? python3 tests/smoke.py path/to/PixelPet [what Firefox reads to find its helper, a .json]
Starts it, asks it for its state, starts it again, talks to it the way Firefox does, and asks it to quit."""
import json
import os
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path

program = sys.argv[1]
env = {**os.environ, "XDG_CONFIG_HOME": tempfile.mkdtemp()}
pet = subprocess.Popen([program], env=env)


def tell(word):
    return subprocess.run([program, "--tell", word], env=env, timeout=30).returncode


try:
    end = time.monotonic() + 60
    while tell("status"):
        assert pet.poll() is None, f"ended with {pet.returncode}"
        assert time.monotonic() < end, "does not answer"
        time.sleep(1)
    time.sleep(5)
    assert pet.poll() is None, f"ended with {pet.returncode}"
    again = subprocess.run([program], env=env, timeout=30).returncode
    assert again == 1, f"a second start ended with {again}"
    assert tell("status") == 0, "silent after a second start"
    if sys.argv[2:]:
        entry = Path(sys.argv[2])
        host = subprocess.Popen([entry.parent / json.loads(entry.read_text())["path"], str(entry), "pixelpet@pixelpet.local"],
                                env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        size, = struct.unpack("=I", host.stdout.read(4))
        assert json.loads(host.stdout.read(size)) == {"ready": True}, "no way for Firefox"
        host.stdin.close()
        assert host.wait(20) == 0
    assert tell("quit") == 0, "does not want to quit"
    assert pet.wait(20) == 0, f"quit with {pet.returncode}"
finally:
    pet.kill()
print("ok")
