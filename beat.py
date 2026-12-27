"""Listens to what the speakers play (never the microphone) and tracks tempo and beats.

Audio is analysed in memory only; nothing is stored or sent anywhere.
"""
import os
import subprocess
import threading
import time

import numpy as np


RATE = 22050
HOP = 256
WIN = 1024
FPS = RATE / HOP
HISTORY = int(8 * FPS)
BLUETOOTH_DELAY = 0.18  # headphones play this much later than the monitor we hear
MIN_FILL = int(4 * FPS)
BPM_MIN, BPM_MAX = 65, 185


class BeatTracker:
    """Feed it mono float samples; read .bpm, .confidence and .phase(t)."""

    def __init__(self):
        self.window = np.hanning(WIN)
        freqs = np.fft.rfftfreq(WIN, 1 / RATE)
        edges = [30, 60, 100, 160, 250, 400, 700, 1200, 2200, 4000, 9000]
        self.bands = np.array([(freqs >= a) & (freqs < b) for a, b in zip(edges, edges[1:])], float)
        self.bands /= self.bands.sum(1, keepdims=True)
        self.weights = np.array([2, 2, 2, 1.5, 1, 1, 1, 1, 1, 1.0])
        self.lags = np.arange(int(60 * FPS / BPM_MAX), int(60 * FPS / BPM_MIN) + 2)
        self.noises = 0         # how often something began to sound after a silence
        self.heard_at = -99.0
        self.reset()

    def reset(self):
        self.tail = np.zeros(0)
        self.prev = None
        self.env = np.zeros(0)
        self.since = 0
        self.level = 0.0
        self.quiet = 0
        self.locked = False
        self.confidence = 0.0
        self.period = None      # seconds
        self.anchor = 0.0       # time of one beat
        self.votes = 0

    @property
    def bpm(self):
        return 60 / self.period if self.locked and self.period else None

    def phase(self, t):
        """0 exactly on a beat, rising to 1 at the next."""
        return ((t - self.anchor) / self.period) % 1 if self.locked else None

    def feed(self, samples, now):
        """now: clock time at which the last of these samples arrived."""
        data = np.concatenate([self.tail, samples])
        n = 0 if len(data) < WIN else (len(data) - WIN) // HOP + 1
        for i in range(n):
            frame = data[i * HOP:i * HOP + WIN]
            rms = float(np.sqrt(np.mean(frame ** 2)))
            self.quiet = self.quiet + 1 if rms < 0.0008 else 0
            if rms > 0.003:
                self.noises += now - self.heard_at > 1
                self.heard_at = now
            # log compression relative to loudness, so the volume knob does not matter
            self.level = max(rms, self.level * 0.999, 1e-4)
            spec = np.abs(np.fft.rfft(frame * self.window)) / (self.level * WIN)
            bands = np.log1p(200 * (self.bands @ spec))
            flux = 0.0 if self.prev is None else float(self.weights @ np.maximum(bands - self.prev, 0))
            self.prev = bands
            self.env = np.append(self.env[-HISTORY + 1:], flux)
            self.since += 1
        self.tail = data[n * HOP:]
        if self.quiet > 1.2 * FPS:
            if self.locked or len(self.env):
                self.reset()
            return
        if self.since >= FPS / 2 and len(self.env) >= MIN_FILL:
            self.since = 0
            # centre of the newest analysis frame
            newest = now - (len(self.tail) + HOP - WIN / 2) / RATE
            self._estimate(newest)

    def _estimate(self, newest):
        env = self.env - np.convolve(self.env, np.ones(43) / 43, "same")
        env = np.convolve(np.maximum(env, 0), [0.25, 0.5, 0.25], "same")
        x = env - env.mean()
        size = 2 * len(x)
        ac = np.fft.irfft(np.abs(np.fft.rfft(x, size)) ** 2)[:len(x)]
        if ac[0] <= 0:
            return
        ac = ac / ac[0] * len(x) / np.arange(len(x), 0, -1)
        grid = np.arange(len(ac))
        lags = np.arange(self.lags[0], self.lags[-1], 0.05)
        parts = [np.interp(lags * k, grid, ac) for k in (1, 2, 4)]
        strength = (parts[0] + parts[1] + parts[2]) / 3
        prior = np.exp(-0.5 * (np.log2(60 * FPS / lags / 118) / 0.75) ** 2)
        score = strength * prior
        if self.locked:  # prefer the tempo we are already following
            score = score * (1 + 0.25 * np.exp(-0.5 * ((lags / FPS / self.period - 1) / 0.03) ** 2))
        best = int(np.argmax(score))
        period = lags[best] / FPS
        self.confidence = float(strength[best])

        agrees = self.period and abs(period / self.period - 1) < 0.04
        if self.confidence < (0.12 if self.locked else 0.22):
            self.votes -= 1
        elif agrees:
            self.votes = min(self.votes + 1, 6)
        elif not self.locked or self.votes <= 1:
            self.period, self.votes, self.locked = period, 1, False
        else:
            self.votes -= 1
            return
        if self.votes <= 0:
            self.locked = False
            self.votes = 0
            return
        if self.votes < 2 and not self.locked:
            return

        lag = lags[best] if agrees else self.period * FPS
        offsets = np.arange(0, lag, 0.25)
        beats = np.arange(int(len(env) / lag))
        pos = (len(env) - 1) - offsets[:, None] - beats[None, :] * lag
        hits = np.interp(pos, grid, env, left=0) * 0.93 ** beats
        back = offsets[int(np.argmax(hits.sum(1)))]
        beat = newest - back / FPS
        if not self.locked:
            self.period, self.anchor, self.locked = period, beat, True
            return
        self.period += 0.3 * (lag / FPS - self.period)
        error = (beat - self.anchor) / self.period
        error -= round(error)
        gain = 0.5 if abs(error) < 0.2 else 0.25
        turns = round((beat - self.anchor) / self.period)
        self.anchor += turns * self.period + gain * error * self.period


class Slower:
    """To the rate the tracker works at, seamlessly from one piece to the next."""

    def __init__(self, rate):
        self.step = rate / RATE
        self.blur = max(1, round(self.step))
        self.rest, self.at = np.zeros(0), 0.0

    def __call__(self, samples):
        data = np.concatenate([self.rest, samples])
        n = len(data) - self.blur + 1               # so many averages of `blur` neighbours
        if n < 2:
            self.rest = data
            return np.zeros(0)
        soft = np.convolve(data, np.ones(self.blur) / self.blur, "valid")
        spots = np.arange(self.at, n - 1, self.step)
        out = np.interp(spots, np.arange(n), soft)
        self.at = (spots[-1] + self.step if len(spots) else self.at) - (n - 1)
        skip = n - 1
        if self.at < 0:
            skip, self.at = skip + int(np.floor(self.at)), self.at - np.floor(self.at)
        self.rest = data[skip:]
        return out


class Listener(threading.Thread):
    """Runs the tracker on the monitor of the default output."""
    deaf = False             # someone plays, but we get only silence
    own = staticmethod(lambda: 0.0)      # how loud the cat itself is: that comes out of the same loudspeaker

    def __init__(self):
        super().__init__(daemon=True)
        self.tracker = BeatTracker()
        self.lock = threading.Lock()
        self.proc = None
        self.stopping = False
        self.error = None
        self.delay = 0.0

    def _sink(self):
        if os.environ.get("PIXELPET_SINK"):  # listen to one particular output instead
            return os.environ["PIXELPET_SINK"]
        try:
            return subprocess.run(["pactl", "get-default-sink"], capture_output=True, text=True,
                                  timeout=3).stdout.strip()
        except (OSError, subprocess.TimeoutExpired) as e:
            self.error = str(e)
            return ""

    def run(self):
        while not self.stopping:
            sink = self._sink()
            if sink:
                try:
                    self._capture(sink)
                except OSError as e:
                    self.error = str(e)
            with self.lock:
                self.tracker.reset()
            for _ in range(20):
                if self.stopping:
                    return
                time.sleep(0.1)

    def _hear(self, data, now):
        own = self.own()
        if not (own and len(data) and np.sqrt((data ** 2).mean()) < 1.5 * own):      # else it is mostly the cat
            with self.lock:
                self.tracker.feed(data, now)

    def _capture(self, sink):
        self.delay = BLUETOOTH_DELAY if sink.startswith("bluez") else 0.0
        self.proc = subprocess.Popen(
            ["parec", "-d", sink + ".monitor", "--format=s16le", f"--rate={RATE}", "--channels=1",
             "--latency-msec=20", "--client-name=PixelPet",
             # never let the sound server move us to another source, such as a microphone
             "--property=state.restore-target=false", "--property=node.dont-reconnect=true",
             "--property=node.dont-fallback=true"],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        check = time.monotonic() + 5
        rest = b""
        while not self.stopping:
            chunk = self.proc.stdout.read1(8192)
            if not chunk:
                break
            now = time.monotonic()
            chunk = rest + chunk
            cut = len(chunk) & ~1
            rest = chunk[cut:]
            self._hear(np.frombuffer(chunk[:cut], "<i2") / 32768, now)
            if now > check:
                check = now + 5
                if self._sink() not in ("", sink):  # output moved, e.g. to headphones
                    break
        self.proc.terminate()
        self.proc.wait()

    def state(self):
        """(bpm, phase, beat period) or None while there is no steady beat."""
        with self.lock:
            t = self.tracker
            if not t.locked:
                return None
            return t.bpm, t.phase(time.monotonic() - self.delay), t.period

    def report(self):
        return {"sure": round(self.tracker.confidence, 2), "delay": self.delay, "error": self.error}

    def stop(self):
        self.stopping = True
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
