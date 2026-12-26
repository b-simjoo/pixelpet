"""system/mac_sound.py without Core Audio: python3 test_sound.py (on a Mac; plays and records nothing)"""
import sys
import threading
import time
import types
import wave
from pathlib import Path

import numpy as np

try:
    import objc  # noqa: F401
except ImportError:
    sys.modules["objc"] = types.ModuleType("objc")
sys.path.insert(0, str(Path(__file__).parents[1] / "system"))
import mac_sound as m  # noqa: E402  by its short name: the package would load Qt
from beat import RATE, BeatTracker  # noqa: E402

with wave.open(str(Path(__file__).with_name("test-beat-126bpm.wav"))) as f:
    n, rate = f.getnchannels(), f.getframerate()
    song = np.frombuffer(f.readframes(f.getnframes()), "<i2").reshape(-1, n).mean(1) / 32768
for hz in (44100, 48000, 96000, 16000):
    t = np.arange(hz) / hz
    tone, slow = np.sin(2 * np.pi * 220 * t), m.Slower(hz)
    whole = m.Slower(hz)(tone)
    parts = np.concatenate([slow(tone[i:i + 471]) for i in range(0, hz, 471)])
    assert abs(len(parts) - RATE) < 5 and np.allclose(parts[:RATE - 5], whole[:RATE - 5], atol=1e-6), hz
    x = np.interp(np.arange(0, len(song) / rate, 1 / hz), np.arange(len(song)) / rate, song)
    x, slow, tracker = np.tile(x, int(12 * hz / len(x)) + 1)[:12 * hz], m.Slower(hz), BeatTracker()
    for i in range(0, len(x), 512):
        tracker.feed(slow(x[i:i + 512]), min(i + 512, len(x)) / hz)
    assert tracker.bpm and min(abs(tracker.bpm / 126 / k - 1) for k in (.5, 1)) < .02, (hz, tracker.bpm)


class Core:
    tick, who = 1e-9, {7}
    players = lambda self: self.who
    delay = lambda self: 0.02
    process = lambda self, pid: pid


class Tap:
    rate, level, made, closed = 48000.0, 0.0, 0, 0

    def __init__(self, core, sink, only=None):
        Tap.made += 1
        self.on = True

        def play():
            while self.on:
                sink((np.full(480, Tap.level, "<f4").tobytes(), 1, 0))
                time.sleep(0.01)
        threading.Thread(target=play, daemon=True).start()

    def close(self):
        self.on = False
        Tap.closed += 1


def until(test, secs=5):
    end = time.monotonic() + secs
    while not test() and time.monotonic() < end:
        time.sleep(0.01)
    assert test()


m.Core, m.Tap, m.DEAF, m.LINGER, m.RETRY = Core, Tap, 1.0, 0.5, 0.2
ears = m.Listener(allowed=False); ears.start(); ears.join(1); assert not ears.is_alive() and not Tap.made
Core.who = set()
ears = m.Listener(allowed=True); ears.start(); time.sleep(1.3); assert not Tap.made          # nobody plays: no tap
Core.who = {7}
until(lambda: ears.deaf)                                                      # zeros only: say so, try again
Tap.level = 0.3; until(lambda: ears.listening and not ears.deaf and ears.loud > 0.2)
Core.who = set(); until(lambda: not ears.listening)                           # let go when the music stops
assert Tap.made == Tap.closed
Core.who = {7}; until(lambda: ears.listening); ears.stop(); assert not ears.is_alive() and Tap.made == Tap.closed
assert ears.state() is None and ears.report()["error"] is None
print("ok")
