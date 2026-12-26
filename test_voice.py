"""The cat's voice on Linux, into a stand-in for pacat: python3 test_voice.py (makes no sound)"""
import os
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

if sys.platform != "linux":
    print("ok (skipped: only for Linux)")
    sys.exit()

home = tempfile.mkdtemp()
fake = Path(home, "pacat")          # swallows sound as fast as a loudspeaker would
fake.write_text(f"""#!{sys.executable}
import sys, time
start, n = time.monotonic(), 0
with open({home!r} + "/heard", "ab", buffering=0) as f:
    while data := sys.stdin.buffer.raw.read(1024):
        f.write(data); n += len(data)
        time.sleep(max(0, start + n / 44100 - time.monotonic()))
open({home!r} + "/ended", "a").write("x")
""")
fake.chmod(0o755)
os.environ["PATH"] = home + os.pathsep + os.environ["PATH"]

from system import linux_sound as L  # noqa: E402
from voice import sound  # noqa: E402


def heard():
    return np.fromfile(home + "/heard", "<i2") / 32768 if os.path.exists(home + "/heard") else np.zeros(0)


v = L.Voice()
v.hum(None, 0)
assert v.thread is None and v.loud() == 0                      # silence needs no stream
v.hum(sound("purr"), 0.18); time.sleep(1.2)
assert v.loud() > 0.003
v.cry(sound("mew", 1), 0.09); time.sleep(0.2); v.hum(None, 0); before = time.monotonic()
time.sleep(1.0); assert v.loud() == 0 and not Path(home, "ended").exists()
a = heard(); assert 0.02 < np.abs(a).max() < 0.2, np.abs(a).max()             # soft
quiet = np.abs(a[-RATE:] if (RATE := L.RATE // 4) else a).max(); assert quiet == 0, quiet       # and it does stop
assert np.abs(np.diff(a)).max() < 0.06                        # without a click
while v.thread and time.monotonic() - before < 5: time.sleep(.05)
time.sleep(.4); assert v.thread is None and Path(home, "ended").read_text() == "x"      # closed when nothing is to be heard
v.cry(sound("trill"), 0.09); time.sleep(.5); assert len(heard()) > len(a) and v.thread
v.hum(None, 0)
# a sound server that is not there does no harm
w = L.Voice(); L.PLAYER = ["/nowhere/pacat"]
w.cry(sound("mew"), 0.09); time.sleep(.3); assert w.thread is None and not w.cries
w.cry(sound("mew"), 0.09); assert w.thread is None and not w.cries       # and is not asked again at once
w.hum(sound("purr"), .1); w.hum(None, 0)
# its own purring is not music
from beat import Listener  # noqa: E402
import system  # noqa: E402,F401
assert Listener.own() == 0.0
print("ok")
