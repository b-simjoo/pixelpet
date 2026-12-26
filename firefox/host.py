#!/usr/bin/env python3
"""Started by Firefox for the PixelPet extension: passes messages between Firefox (length, then JSON) and
the pet's local socket (one JSON per line). Ends when either side does."""
import json
import os
import socket
import struct
import sys
import threading


def path():
    folder = os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"
    return os.path.join(folder if os.path.isdir(folder) else "/tmp", "pixelpet-web.sock")


def say(message):
    data = json.dumps(message).encode()
    sys.stdout.buffer.write(struct.pack("=I", len(data)) + data)
    sys.stdout.buffer.flush()


def from_pet(pet):
    with pet.makefile() as lines:
        for line in lines:
            say(json.loads(line))
    os._exit(0)              # the pet is gone; the extension tries again later


def main():
    pet = socket.socket(socket.AF_UNIX)
    try:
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
