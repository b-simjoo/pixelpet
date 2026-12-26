"""What the Mac plays, never the microphone: a Core Audio process tap (macOS 14.2), feeding beat.BeatTracker.

macOS asks the user the first time ("System Audio Recording Only"). Without the permission a tap works, but hears
only zeros. The tap exists only while another program plays something. Nothing is stored or sent anywhere.
"""
import ctypes
import os
import sys
import threading
import time
from collections import deque
from ctypes import POINTER, byref, c_double, c_float, c_int32, c_uint32, c_uint64, c_void_p

import numpy as np
import objc

from beat import BLUETOOTH_DELAY, RATE, BeatTracker

SYSTEM = 1                # kAudioObjectSystemObject
LINGER = 3.0              # seconds without anyone playing until we let go
DEAF = 5.0                # seconds of pure zeros from someone who plays
RETRY = 15.0


def code(four):
    return int.from_bytes(four.encode(), "big")


class _Address(ctypes.Structure):
    _fields_ = [("what", c_uint32), ("scope", c_uint32), ("element", c_uint32)]


class _Buffer(ctypes.Structure):
    _fields_ = [("channels", c_uint32), ("size", c_uint32), ("data", c_void_p)]


class _Buffers(ctypes.Structure):
    _fields_ = [("count", c_uint32), ("first", _Buffer)]


class _Stamp(ctypes.Structure):
    _fields_ = [("sample", c_double), ("host", c_uint64)]          # and more that we do not need


class _Format(ctypes.Structure):
    _fields_ = [("rate", c_double)] + [(k, c_uint32) for k in ("id", "flags", "packet", "frames", "frame", "channels", "bits", "_")]


_Heard = ctypes.CFUNCTYPE(c_int32, c_uint32, c_void_p, POINTER(_Buffers), POINTER(_Stamp), c_void_p, c_void_p, c_void_p)


class Core:
    """The few calls of Core Audio we need."""

    def __init__(self):
        lib = self.lib = ctypes.CDLL("/System/Library/Frameworks/CoreAudio.framework/CoreAudio")
        lib.AudioObjectGetPropertyData.argtypes = [c_uint32, POINTER(_Address), c_uint32, c_void_p, POINTER(c_uint32), c_void_p]
        lib.AudioObjectGetPropertyDataSize.argtypes = [c_uint32, POINTER(_Address), c_uint32, c_void_p, POINTER(c_uint32)]
        lib.AudioHardwareCreateProcessTap.argtypes = [c_void_p, POINTER(c_uint32)]
        lib.AudioHardwareDestroyProcessTap.argtypes = [c_uint32]
        lib.AudioHardwareCreateAggregateDevice.argtypes = [c_void_p, POINTER(c_uint32)]
        lib.AudioHardwareDestroyAggregateDevice.argtypes = [c_uint32]
        lib.AudioDeviceCreateIOProcID.argtypes = [c_uint32, _Heard, c_void_p, POINTER(c_void_p)]
        for name in ("AudioDeviceStart", "AudioDeviceStop", "AudioDeviceDestroyIOProcID"):
            getattr(lib, name).argtypes = [c_uint32, c_void_p]
        base = (c_uint32 * 2)()
        ctypes.CDLL(None).mach_timebase_info(base)
        self.tick = base[0] / base[1] / 1e9         # time.monotonic() counts the same ticks

    def get(self, thing, what, kind=c_uint32, scope="glob", about=None):
        """One value, or None."""
        out, size = kind(), c_uint32(ctypes.sizeof(kind))
        extra = (ctypes.sizeof(about), ctypes.cast(byref(about), c_void_p)) if about is not None else (0, None)
        bad = self.lib.AudioObjectGetPropertyData(thing, byref(_Address(code(what), code(scope), 0)), *extra, byref(size), byref(out))
        return None if bad else getattr(out, "value", out)

    def many(self, thing, what, scope="glob"):
        where, size = _Address(code(what), code(scope), 0), c_uint32()
        if self.lib.AudioObjectGetPropertyDataSize(thing, byref(where), 0, None, byref(size)) or not size.value:
            return []
        out = (c_uint32 * (size.value // 4))()
        if self.lib.AudioObjectGetPropertyData(thing, byref(where), 0, None, byref(size), byref(out)):
            return []
        return list(out)[:size.value // 4]

    def players(self):
        """Process ids of everyone else who plays sound."""
        ids = (self.get(p, "ppid", c_int32) for p in self.many(SYSTEM, "prs#") if self.get(p, "piro"))
        return {i for i in ids if i and i != os.getpid()}

    def process(self, pid):
        return self.get(SYSTEM, "id2p", about=c_int32(pid))

    def delay(self):
        """How much later than the tap the ear hears it, in seconds."""
        out = self.get(SYSTEM, "dOut")
        rate = out and self.get(out, "nsrt", c_double)
        if not rate:
            return 0.0
        frames = sum(self.get(out, k, scope="outp") or 0 for k in ("ltnc", "saft", "fsiz"))
        frames += max((self.get(s, "ltnc") or 0 for s in self.many(out, "stm#", "outp")), default=0)
        late = frames / rate
        return max(late, BLUETOOTH_DELAY) if self.get(out, "tran") in (code("blue"), code("blea")) else late


class Tap:
    """Hands (samples, when the first was heard) to `sink`, on a thread of Core Audio."""

    def __init__(self, core, sink, only=None):
        import Foundation
        self.core, self.sink = core, sink
        self.tap = self.device = 0
        self.proc = c_void_p()
        kind = objc.lookUpClass("CATapDescription")
        if only:
            who = kind.alloc().initMonoMixdownOfProcesses_([only])
        else:                                       # not our own purring
            mine = core.process(os.getpid())
            who = kind.alloc().initMonoGlobalTapButExcludeProcesses_([mine] if mine else [])
        who.setName_("PixelPet")
        who.setPrivate_(True)
        who.setMuteBehavior_(0)                     # it keeps playing as before
        try:
            tap = c_uint32()
            self.check(core.lib.AudioHardwareCreateProcessTap(objc.pyobjc_id(who), byref(tap)), "tap")
            self.tap = tap.value
            uid = str(who.UUID().UUIDString())
            shape = Foundation.NSDictionary.dictionaryWithDictionary_({
                "uid": f"io.github.pixelpet.{uid}", "name": "PixelPet", "private": True, "stacked": False, "tapautostart": False,
                "taps": [{"uid": uid, "drift": True}]})
            device = c_uint32()
            self.check(core.lib.AudioHardwareCreateAggregateDevice(objc.pyobjc_id(shape), byref(device)), "device")
            self.device = device.value
            form = core.get(self.tap, "tfmt", _Format)
            self.rate = form.rate if form is not None and form.rate else 48000.0
            self.heard = _Heard(self._heard)        # Core Audio keeps no reference
            self.check(core.lib.AudioDeviceCreateIOProcID(self.device, self.heard, None, byref(self.proc)), "listen")
            self.check(core.lib.AudioDeviceStart(self.device, self.proc), "start")
        except BaseException:
            self.close()
            raise

    @staticmethod
    def check(status, what):
        if status:
            raise OSError(status, f"Core Audio: {what} {status}")

    def _heard(self, device, now, data, at, out, then, _):
        if data and data[0].count and data[0].first.data:
            first = data[0].first
            self.sink((ctypes.string_at(first.data, first.size), first.channels, at[0].host if at else 0))
        return 0

    def close(self):
        lib = self.core.lib
        if self.proc:
            lib.AudioDeviceStop(self.device, self.proc)
            lib.AudioDeviceDestroyIOProcID(self.device, self.proc)
            self.proc = c_void_p()
        if self.device:
            lib.AudioHardwareDestroyAggregateDevice(self.device)
        if self.tap:
            lib.AudioHardwareDestroyProcessTap(self.tap)
        self.tap = self.device = 0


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
    """Runs the tracker on what other programs play."""

    def __init__(self, allowed=None):
        super().__init__(daemon=True)
        self.tracker, self.lock = BeatTracker(), threading.Lock()
        # started any other way, macOS would ask on behalf of the terminal or Python we run in
        self.allowed = bool(getattr(sys, "frozen", False)) if allowed is None else allowed
        self.only = int(os.environ.get("PIXELPET_LISTEN_PID") or 0)      # for tests: hear this program and nothing else
        self.over = threading.Event()
        self.delay, self.error = 0.0, None
        self.playing = self.listening = self.deaf = False
        self.loud = 0.0

    def run(self):
        if not self.allowed:
            return
        try:
            core = Core()
        except (OSError, AttributeError) as e:      # older than macOS 14.2
            self.error = str(e)
            return
        while not self.over.wait(1.0):
            if self.wanted(core):
                try:
                    self.listen(core)
                    self.error = None
                except Exception as e:              # no music is no reason to lose the thread
                    self.error = repr(e)
                self.listening = False
                with self.lock:
                    self.tracker.reset()
                if self.error or self.deaf:
                    self.over.wait(RETRY)

    def wanted(self, core):
        players = core.players()
        self.playing = self.only in players if self.only else bool(players)
        return self.playing

    def listen(self, core):
        heard = deque(maxlen=400)
        tap = Tap(core, heard.append, core.process(self.only) if self.only else None)
        try:
            self.listening = True
            self.delay = core.delay()
            slower = Slower(tap.rate)
            start = seen = check = time.monotonic()
            silent = True                           # nothing but zeros so far
            while not self.over.wait(0.02):
                while heard:
                    raw, channels, host = heard.popleft()
                    x = np.frombuffer(raw, "<f4").reshape(-1, max(1, channels)).mean(1)
                    now = host * core.tick + len(x) / tap.rate if host else time.monotonic()
                    if len(x):
                        self.loud = max(self.loud * 0.99, float(np.abs(x).max()))
                        silent = silent and self.loud == 0
                    if not silent:
                        self.deaf = False
                    with self.lock:
                        self.tracker.feed(slower(x), now)
                now = time.monotonic()
                if now - check > 1:
                    check = now
                    self.delay = core.delay()       # the output may have moved to headphones
                    if self.wanted(core):
                        seen = now
                    elif now - seen > LINGER:
                        return
                    if silent and now - start > DEAF:
                        self.deaf = True            # maybe not allowed: a new tap finds out whether that changed
                        return
        finally:
            tap.close()

    def state(self):
        """(bpm, phase, beat period, mood) or None while there is no steady beat."""
        with self.lock:
            t = self.tracker
            if not t.locked:
                return None
            return t.bpm, t.phase(time.monotonic() - self.delay), t.period, t.feel

    def report(self):
        return {"playing": self.playing, "listening": self.listening, "deaf": self.deaf, "loud": round(self.loud, 4),
                "delay": round(self.delay, 3), "sure": round(self.tracker.confidence, 2), "error": self.error}

    def stop(self):
        self.over.set()
        if self.is_alive():
            self.join(1.0)
