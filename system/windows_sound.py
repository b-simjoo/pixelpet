"""Sound on Windows. Out: the cat's voice through waveOut. In: what the loudspeakers play, never the microphone,
through WASAPI loopback, for beat.BeatTracker. Nothing is stored or sent anywhere."""
import ctypes
import time
import uuid
from ctypes import POINTER, byref, c_int64, c_uint32, c_uint64, c_void_p, c_wchar_p, sizeof
from ctypes import c_uint16 as WORD, c_uint32 as DWORD

import numpy as np

import beat
from system import mixer

BLOCKS = 4                 # waiting in the loudspeaker's queue: about 90 ms


class Format(ctypes.Structure):              # WAVEFORMATEX
    _pack_, _layout_ = 1, "ms"
    _fields_ = [("tag", WORD), ("channels", WORD), ("rate", DWORD), ("bytes", DWORD), ("frame", WORD), ("bits", WORD), ("more", WORD)]


# --- out ---------------------------------------------------------------------------------
class _Header(ctypes.Structure):             # WAVEHDR
    _fields_ = [("data", c_void_p), ("size", DWORD), ("recorded", DWORD), ("user", c_void_p), ("flags", DWORD), ("loops", DWORD),
                ("next", c_void_p), ("reserved", c_void_p)]


class WaveOut:
    """Takes blocks of samples and waits while it has enough of them."""
    WAITING = 0x10                           # WHDR_INQUEUE

    def __init__(self):
        self.lib = ctypes.WinDLL("winmm")
        self.kernel = ctypes.WinDLL("kernel32")
        self.kernel.CreateEventW.restype = c_void_p
        self.lib.waveOutOpen.argtypes = [POINTER(c_void_p), DWORD, POINTER(Format), c_void_p, c_void_p, DWORD]
        for name in ("waveOutPrepareHeader", "waveOutUnprepareHeader", "waveOutWrite"):
            getattr(self.lib, name).argtypes = [c_void_p, POINTER(_Header), DWORD]
        self.handle, self.queue, self.at = c_void_p(), [], 0
        self.done = c_void_p(self.kernel.CreateEventW(None, False, False, None))
        rate = mixer.RATE
        try:
            self.check(self.lib.waveOutOpen(byref(self.handle), 0xFFFFFFFF, byref(Format(1, 1, rate, 2 * rate, 2, 16, 0)),
                                            self.done, None, 0x50000))        # the default device; tell through an event
            for _ in range(BLOCKS):
                room = ctypes.create_string_buffer(2 * mixer.BLOCK)
                head = _Header(data=ctypes.addressof(room), size=len(room))
                self.check(self.lib.waveOutPrepareHeader(self.handle, byref(head), sizeof(head)))
                self.queue.append((head, room))
        except OSError:
            self.close(at_once=True)
            raise

    @staticmethod
    def check(status):
        if status:
            raise OSError(status, f"waveOut: {status}")

    def wait(self, head):
        end = time.monotonic() + 2
        while head.flags & self.WAITING:
            self.kernel.WaitForSingleObject(self.done, 200)
            if time.monotonic() > end:
                raise OSError("the loudspeaker does not answer")

    def write(self, data):
        head, room = self.queue[self.at]
        self.at = (self.at + 1) % len(self.queue)
        self.wait(head)
        ctypes.memmove(room, data, len(data))
        self.check(self.lib.waveOutWrite(self.handle, byref(head), sizeof(head)))

    def close(self, at_once=False):
        if self.handle:
            try:
                for head, _ in () if at_once else self.queue:
                    self.wait(head)
            except OSError:
                pass
            self.lib.waveOutReset(self.handle)
            for head, _ in self.queue:
                self.lib.waveOutUnprepareHeader(self.handle, byref(head), sizeof(head))
            self.lib.waveOutClose(self.handle)
            self.handle = c_void_p()
        if self.done:
            self.kernel.CloseHandle(self.done)
            self.done = c_void_p()


class Voice(mixer.Voice):
    def open(self):
        return WaveOut()


# --- in ----------------------------------------------------------------------------------
class _Guid(ctypes.Structure):
    _fields_ = [("raw", ctypes.c_ubyte * 16)]


class _Key(ctypes.Structure):                # PROPERTYKEY
    _fields_ = [("set", _Guid), ("id", DWORD)]


class _Value(ctypes.Structure):              # PROPVARIANT, as far as we look into it
    _fields_ = [("kind", WORD), ("_", WORD * 3), ("text", c_void_p), ("_2", c_void_p)]


def guid(text):
    return _Guid((ctypes.c_ubyte * 16)(*uuid.UUID(text).bytes_le))


ENUMERATOR, I_ENUMERATOR = guid("BCDE0395-E52F-467C-8E3D-C4579291692E"), guid("A95664D2-9614-4F35-A746-DE8DB63617E6")
I_CLIENT, I_CAPTURE = guid("1CB9AD4C-DBFA-4C32-B178-C2F568A703B2"), guid("C8ADBD64-E71E-48A0-A4DE-185C395CD317")
BUS = _Key(guid("A45C254E-DF1C-4EFD-8020-67D146A850E0"), 24)     # PKEY_Device_EnumeratorName: BTHENUM, USB, HDAUDIO ...
LOOPBACK, SILENT = 0x20000, 2


class Com:
    """A COM object, called by the place of the method in its table. A failure is an OSError."""

    def __init__(self, pointer):
        self.pointer = pointer

    def __call__(self, place, *args):
        """args: (type, value) pairs."""
        table = ctypes.cast(self.pointer, POINTER(POINTER(c_void_p)))[0]
        kinds, values = [k for k, _ in args], [v for _, v in args]
        return ctypes.WINFUNCTYPE(ctypes.HRESULT, c_void_p, *kinds)(table[place])(self.pointer, *values)

    def give(self, place, *args, kind=c_void_p):
        """The same for methods whose last argument is where the answer goes."""
        out = kind()
        self(place, *args, (POINTER(kind), byref(out)))
        return out

    def release(self):
        if self.pointer:
            table = ctypes.cast(self.pointer, POINTER(POINTER(c_void_p)))[0]
            ctypes.WINFUNCTYPE(ctypes.c_ulong, c_void_p)(table[2])(self.pointer)
            self.pointer = None


def samples(raw, form, sub):
    """Bytes as Windows mixes them -> mono floats."""
    kind = {(3, 32): "<f4", (1, 16): "<i2", (1, 32): "<i4"}.get((sub, form.bits))
    if not kind:
        raise OSError(f"unknown sound format {sub}/{form.bits}")
    x = np.frombuffer(raw, kind).reshape(-1, form.channels).mean(1)
    return x if kind == "<f4" else x / 2 ** (form.bits - 1)


class Listener(beat.Listener):
    """Runs the tracker on what the default loudspeakers play."""
    GAP = 0.2              # seconds without a word from Windows: nobody plays anything

    def run(self):
        self.ole = ctypes.OleDLL("ole32")
        self.ole.CoTaskMemFree.argtypes, self.ole.CoTaskMemFree.restype = [c_void_p], None
        self.ole.CoCreateInstance.argtypes = [POINTER(_Guid), c_void_p, DWORD, POINTER(_Guid), POINTER(c_void_p)]
        self.ole.CoInitializeEx(None, 0)
        try:
            super().run()
        finally:
            self.ole.CoUninitialize()

    def _device(self):
        out = c_void_p()
        self.ole.CoCreateInstance(byref(ENUMERATOR), None, 23, byref(I_ENUMERATOR), byref(out))
        books = Com(out)
        try:
            return Com(books.give(4, (DWORD, 0), (DWORD, 0)))      # GetDefaultAudioEndpoint(eRender, eConsole)
        finally:
            books.release()

    def _title(self, device):
        text = device.give(5)                                      # GetId
        try:
            return ctypes.cast(text, c_wchar_p).value
        finally:
            self.ole.CoTaskMemFree(text)

    def _sink(self):
        try:
            device = self._device()
        except OSError:                                            # no loudspeaker at all
            return ""
        try:
            return self._title(device)
        finally:
            device.release()

    def _wireless(self, device):
        shelf = Com(device.give(4, (DWORD, 0)))                    # OpenPropertyStore, to read
        try:
            value = shelf.give(5, (POINTER(_Key), byref(BUS)), kind=_Value)
            name = ctypes.cast(value.text, c_wchar_p).value if value.kind == 31 and value.text else ""
            self.ole.PropVariantClear(byref(value))
            return name.upper().startswith("BTH")
        except OSError:
            return False
        finally:
            shelf.release()

    def _capture(self, sink):
        device = self._device()
        client = capture = None
        form = c_void_p()
        try:
            self.delay = beat.BLUETOOTH_DELAY if self._wireless(device) else 0.0
            client = Com(device.give(3, (POINTER(_Guid), byref(I_CLIENT)), (DWORD, 23), (c_void_p, None)))
            form = client.give(8)                                  # GetMixFormat
            shape = ctypes.cast(form, POINTER(Format))[0]
            sub = c_uint32.from_address(form.value + 24).value if shape.tag == 0xFFFE else shape.tag
            client(3, (DWORD, 0), (DWORD, LOOPBACK), (c_int64, 2_000_000), (c_int64, 0), (c_void_p, form), (c_void_p, None))
            capture = Com(client.give(14, (POINTER(_Guid), byref(I_CAPTURE))))
            client(10)                                             # Start
            self.error = None
            self._listen(capture, shape, sub, sink)
            client(11)
        finally:
            if form:
                self.ole.CoTaskMemFree(form)
            for thing in (capture, client, device):
                if thing:
                    thing.release()

    def _listen(self, capture, shape, sub, sink):
        slower = beat.Slower(shape.rate)
        last = check = time.monotonic()
        while not self.stopping:
            parts = []
            while size := capture.give(5, kind=c_uint32).value:    # GetNextPacketSize
                data, frames, flags = c_void_p(), c_uint32(), DWORD()
                capture(3, (POINTER(c_void_p), byref(data)), (POINTER(c_uint32), byref(frames)), (POINTER(DWORD), byref(flags)),
                        (POINTER(c_uint64), None), (POINTER(c_uint64), None))
                size = frames.value
                parts.append(np.zeros(size) if flags.value & SILENT else samples(ctypes.string_at(data, size * shape.frame), shape, sub))
                capture(4, (c_uint32, size))                       # ReleaseBuffer
            now = time.monotonic()
            if parts:
                last = now
                self._hear(slower(np.concatenate(parts)), now)
            elif now - last > self.GAP:                            # Windows says nothing instead of sending silence
                self._hear(np.zeros(round((now - last) * beat.RATE)), now)
                last = now
            if now - check > 3:
                check = now
                if self._sink() != sink:                           # moved, e.g. to headphones
                    return
            time.sleep(0.01)
