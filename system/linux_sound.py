"""The cat's voice on Linux: one quiet stream to the sound server, open only while there is something to hear."""
import fcntl
import io
import subprocess
import threading
import time
import wave
from functools import lru_cache

import numpy as np

RATE = 22050
BLOCK = 512                 # samples, 23 ms: how fast a new volume is heard
LINGER = 1.5                # seconds of silence before the stream is closed
PLAYER = ["pacat", "--playback", "--raw", "--format=s16le", f"--rate={RATE}", "--channels=1", "--latency-msec=60",
          "--client-name=PixelPet", "--stream-name=PixelPet"]


@lru_cache(None)
def samples(wav):
    with wave.open(io.BytesIO(wav)) as f:
        assert (f.getframerate(), f.getnchannels(), f.getsampwidth()) == (RATE, 1, 2)
        return np.frombuffer(f.readframes(f.getnframes()), "<i2") / 32768


class Voice:
    def __init__(self):
        self.lock = threading.Condition()
        self.loop, self.at = None, 0          # what is played over and over, and where in it we are
        self.volume = self.want = 0.0
        self.cries = []                       # [wav, place, volume]
        self.thread = None
        self.loudest, self.until = 0.0, 0.0   # what a listener hears of us, and how long
        self.broken = -99.0                   # when the sound server refused

    def hum(self, wav, volume):
        with self.lock:
            self.want = volume
            if volume > 0:
                self.loop = wav
                self._wake()

    def cry(self, wav, volume):
        with self.lock:
            self.cries = [c for c in self.cries if c[0] is not wav] + [[wav, 0, volume]]
            self._wake()

    def _wake(self):
        if time.monotonic() - self.broken < 10:
            self.cries = []
        elif not self.thread:
            self.thread = threading.Thread(target=self._run, daemon=True)
            self.thread.start()

    def loud(self):
        """How loud we are now (rms), so that the cat does not take its own purring for music."""
        return self.loudest if time.monotonic() < self.until else 0.0

    def _block(self):
        """The next bit of sound, or None if there is nothing to play."""
        if not self.cries and not self.volume and not self.want:
            return None
        out = np.zeros(BLOCK)
        if self.loop is not None:
            tune = samples(self.loop)
            out += tune[(self.at + np.arange(BLOCK)) % len(tune)] * np.linspace(self.volume, self.want, BLOCK)
            self.at = (self.at + BLOCK) % len(tune)
        self.volume = self.want
        if not self.volume:
            self.at = 0                        # the next purr begins at its beginning
        for c in self.cries:
            part = samples(c[0])[c[1]:c[1] + BLOCK]
            out[:len(part)] += part * c[2]
            c[1] += BLOCK
        self.cries = [c for c in self.cries if c[1] < len(samples(c[0]))]
        return out

    def _run(self):
        proc, silent = None, 0
        try:
            proc = subprocess.Popen(PLAYER, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=0)
            fcntl.fcntl(proc.stdin, fcntl.F_SETPIPE_SZ, 4096)        # else a second of sound waits in there
            while True:
                with self.lock:
                    out = self._block()
                    silent = 0 if out is not None else silent + BLOCK
                    if silent > LINGER * RATE:
                        self.thread = None
                        break
                if out is None:
                    out = np.zeros(BLOCK)
                else:
                    now = time.monotonic()
                    self.loudest = max(float(np.sqrt((out ** 2).mean())), self.loudest * 0.95 if now < self.until else 0.0)
                    self.until = now + 0.6
                proc.stdin.write((np.clip(out, -1, 1) * 32767).astype("<i2").tobytes())
            proc.stdin.close()
            proc.wait(5)
        except (OSError, subprocess.TimeoutExpired):
            if proc:
                proc.kill()
                proc.wait()
            with self.lock:
                self.thread, self.cries, self.volume, self.broken = None, [], 0.0, time.monotonic()
