"""Tells when the user is away: no mouse and no keyboard for a while.

Speaks just enough of the Wayland protocol to use ext_idle_notifier_v1, the compositor's own idea of
idleness. A film that keeps the screen awake counts as presence.
"""
import os
import socket
import struct
import sys

from PyQt6.QtCore import QObject, QSocketNotifier

AWAY = 120  # seconds
REGISTRY, SEAT, NOTIFIER, WATCH = 2, 3, 4, 5  # our object ids


def _text(s):
    raw = s.encode() + b"\0"
    return struct.pack("=I", len(raw)) + raw + b"\0" * (-len(raw) % 4)


class Idle(QObject):
    def __init__(self, changed):
        super().__init__()
        self.changed = changed
        self.sock = self.notifier = None

    def start(self):
        self.stop()
        path = os.path.join(os.environ.get("XDG_RUNTIME_DIR", ""), os.environ.get("WAYLAND_DISPLAY", "wayland-0"))
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM | socket.SOCK_CLOEXEC)
        self.sock.settimeout(1)
        self.data, self.found = b"", {}
        try:
            self.sock.connect(path)
            self._send(1, 1, struct.pack("=I", REGISTRY))
        except OSError as e:
            print("Cannot tell when the user is away:", e, file=sys.stderr)
            return self.stop()
        self.notifier = QSocketNotifier(self.sock.fileno(), QSocketNotifier.Type.Read, self)
        self.notifier.activated.connect(self._read)

    def stop(self):
        if self.notifier:
            self.notifier.setEnabled(False)
            self.notifier = None
        if self.sock:
            self.sock.close()
            self.sock = None
        self.changed(False)

    def _send(self, target, opcode, body):
        self.sock.sendall(struct.pack("=II", target, (8 + len(body)) << 16 | opcode) + body)

    def _read(self):
        try:
            data = self.sock.recv(65536)
        except OSError:
            data = b""
        if not data:
            return self.stop()
        self.data += data
        while len(self.data) >= 8:
            target, word = struct.unpack_from("=II", self.data)
            size = word >> 16
            if len(self.data) < size:
                break
            body, self.data = self.data[8:size], self.data[size:]
            self._event(target, word & 0xffff, body)

    def _event(self, target, opcode, body):
        if target == REGISTRY and opcode == 0:
            name, length = struct.unpack_from("=II", body)
            kind = body[8:8 + length - 1].decode()
            slot = {"wl_seat": SEAT, "ext_idle_notifier_v1": NOTIFIER}.get(kind)
            if slot and slot not in self.found:
                self.found[slot] = name, kind
                if len(self.found) == 2:
                    self._watch()
        elif target == WATCH:
            self.changed(opcode == 0)   # 0: idled, 1: resumed
        elif target == 1 and opcode == 0:
            print("Idle watcher refused:", body[12:].rstrip(b"\0").decode(errors="replace"), file=sys.stderr)

    def _watch(self):
        for slot in (SEAT, NOTIFIER):   # ids must be handed out in order
            name, kind = self.found[slot]
            self._send(REGISTRY, 0, struct.pack("=I", name) + _text(kind) + struct.pack("=II", 1, slot))
        self._send(NOTIFIER, 1, struct.pack("=III", WATCH, int(AWAY * 1000), SEAT))
