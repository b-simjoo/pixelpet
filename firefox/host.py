#!/usr/bin/env python3
"""Started by the browser for the PixelPet extension: passes messages between the browser (length, then JSON) and
the pet's local socket (one JSON per line). Ends when either side does."""
import json
import os
import socket
import struct
import sys
import threading
import time


class Pipe:
    """The pet's named pipe on Windows. Two threads must not wait on it at the same time, so reading looks first."""

    def __init__(self):
        import ctypes
        import msvcrt
        self.file = open(rf"\\.\pipe\pixelpet-web-{os.environ.get('USERNAME', '')}", "r+b", buffering=0)
        self.handle = ctypes.c_void_p(msvcrt.get_osfhandle(self.file.fileno()))
        self.look, self.count = ctypes.WinDLL("kernel32").PeekNamedPipe, ctypes.c_ulong()
        self.there = ctypes.byref(self.count)
        self.sendall = self.file.write

    def lines(self):
        rest = b""
        while self.look(self.handle, None, 0, None, self.there, None):       # fails when the pet is gone
            if not self.count.value:
                time.sleep(0.2)
                continue
            *whole, rest = (rest + self.file.read(self.count.value)).split(b"\n")
            yield from whole


def path():
    folder = os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"
    return os.path.join(folder if os.path.isdir(folder) else "/tmp", "pixelpet-web.sock")


def say(message):
    data = json.dumps(message).encode()
    sys.stdout.buffer.write(struct.pack("=I", len(data)) + data)
    sys.stdout.buffer.flush()


def from_pet(pet):
    try:
        for line in pet.lines() if sys.platform == "win32" else pet.makefile():
            say(json.loads(line))
    except OSError:
        pass
    os._exit(0)              # the pet is gone; the extension tries again later


def main():
    try:
        if sys.platform == "win32":
            pet = Pipe()
        else:
            pet = socket.socket(socket.AF_UNIX)
            pet.connect(path())
    except OSError:
        return 1
    say({"ready": True})
    threading.Thread(target=from_pet, args=(pet,), daemon=True).start()
    read = sys.stdin.buffer.read
    while len(head := read(4)) == 4:
        size = struct.unpack("=I", head)[0]
        if size > 1 << 20:
            return 1
        try:
            pet.sendall(json.dumps(json.loads(read(size))).encode() + b"\n")
        except OSError:
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
