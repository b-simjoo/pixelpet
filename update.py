"""Asks GitHub whether there is a newer version, and downloads the file for this system when the user wants it.

Nothing is downloaded or started by itself. The answer of GitHub is not trusted further than needed: the address of the file is made here,
and the file counts only if it has the size and the SHA-256 that GitHub names.
"""
import hashlib
import json
import os
import re
import tempfile
import time
from collections import namedtuple
from pathlib import Path

from PyQt6.QtCore import QObject, QStandardPaths, QTimer, QUrl, pyqtSignal
from PyQt6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest, QSslSocket

from version import VERSION

PAGE = "https://github.com/b-simjoo/pixelpet/releases"
API = "https://api.github.com/repos/b-simjoo/pixelpet/releases/latest"
DAY, HOUR = 86400, 3600
FIRST = 60                  # seconds after the start: the computer has better things to do then
SILENCE = 30000             # milliseconds without a byte until we give up
MOST = 500 << 20            # bytes; no file of ours comes near
# name is None while the release has no file for this system: the one for macOS comes later than the others
Release = namedtuple("Release", "version name size sha")


def number(version):
    """2.0 and 2 are the same."""
    parts = [int(n) for n in version.split(".")]
    while parts and not parts[-1]:
        parts.pop()
    return parts


def read(data, pattern):
    """What GitHub says about its newest release. pattern: the name of our file, {} is the version."""
    data = json.loads(data)
    version = re.fullmatch(r"v(\d{1,6}(?:\.\d{1,6}){0,3})", data["tag_name"], re.ASCII)[1]
    for a in data["assets"]:
        sha = re.fullmatch(r"sha256:([0-9a-f]{64})", a.get("digest") or "")
        if a["name"] == pattern.format(version) and sha and isinstance(a["size"], int) and 0 < a["size"] < MOST:
            return Release(version, a["name"], a["size"], sha[1])
    return Release(version, None, 0, None)


def digest(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


class Updates(QObject):
    changed = pyqtSignal()

    def __init__(self, pattern, parent=None):
        super().__init__(parent)
        self.pattern = pattern
        self.on = False             # look by itself
        self.release = None         # the newest one, once we know it
        self.looked = None          # when that was
        self.trouble = None         # what went wrong last, in words
        self.file = None            # where the download lies
        self.got = 0
        self.asking = self.loading = None
        self.net = None
        self.next = time.time() + FIRST
        self.timer = QTimer(self, interval=60000, timeout=self.minute)      # not one long timer: those stop while the computer sleeps

    @staticmethod
    def possible():
        return QSslSocket.supportsSsl()

    @property
    def newer(self):
        """The version that is newer than this one, or None."""
        return self.release.version if self.release and number(self.release.version) > number(VERSION) else None

    @property
    def ready(self):
        """The newer version, if there is also a file for this system."""
        return self.newer if self.release and self.release.name else None

    @property
    def page(self):
        return f"{PAGE}/tag/v{self.newer}" if self.newer else PAGE

    def use(self, on):
        self.on = on
        self.timer.start() if on else self.timer.stop()

    def minute(self):
        if self.on and time.time() >= self.next:
            self.look()

    def _get(self, url):
        self.net = self.net or QNetworkAccessManager(self)
        request = QNetworkRequest(QUrl(url))
        request.setHeader(QNetworkRequest.KnownHeaders.UserAgentHeader, "PixelPet")     # no version: nobody needs to know
        request.setRawHeader(b"Accept-Encoding", b"identity")
        request.setTransferTimeout(SILENCE)
        return self.net.get(request)

    # --- is there a new one? ---------------------------------------------------------
    def look(self):
        if self.asking or self.loading:
            return
        self.trouble = None
        self.asking = self._get(API)
        self.asking.finished.connect(self._answered)
        self.changed.emit()

    def _answered(self):
        reply, self.asking = self.asking, None
        reply.deleteLater()
        self.next = time.time() + HOUR
        if reply.error() != QNetworkReply.NetworkError.NoError:
            self.trouble = "GitHub does not answer. Are you online?"
        else:
            try:
                new = read(bytes(reply.readAll()), self.pattern)
            except (ValueError, KeyError, TypeError, AttributeError):
                self.trouble = "GitHub gave an answer that the cat does not understand."
            else:
                if new != self.release:
                    self.release, self.file = new, None
                self.looked = time.time()
                self.next = self.looked + DAY
        self.changed.emit()

    # --- the file --------------------------------------------------------------------
    def download(self):
        if self.loading or self.asking or not self.ready:
            return
        self.trouble, self.got = None, 0
        folder = Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DownloadLocation))
        new = self.release
        try:
            folder.mkdir(parents=True, exist_ok=True)
            there = folder / new.name
            if there.is_file() and there.stat().st_size == new.size and digest(there) == new.sha:
                self._have(there)
                return
            handle, part = tempfile.mkstemp(".part", new.name + ".", folder)
        except OSError:
            self.trouble = f"Cannot write to {folder}."
            self.changed.emit()
            return
        self.part, self.out, self.sum = Path(part), os.fdopen(handle, "wb"), hashlib.sha256()
        self.loading = self._get(f"{PAGE}/download/v{new.version}/{new.name}")
        self.loading.readyRead.connect(self._more)
        self.loading.finished.connect(self._loaded)
        self.changed.emit()

    def _more(self):
        data = bytes(self.loading.readAll())
        before = self.got * 100 // self.release.size
        self.got += len(data)
        try:
            if self.got > self.release.size:
                self.trouble = "The file is not the one that was announced."
            else:
                self.sum.update(data)
                self.out.write(data)
        except OSError:
            self.trouble = "Cannot write the file. Is the disk full?"
        if self.trouble:
            self.loading.abort()
        elif self.got * 100 // self.release.size != before:
            self.changed.emit()

    def cancel(self):
        if self.loading:
            self.trouble = "Stopped."
            self.loading.abort()            # this calls _loaded

    def _loaded(self):
        reply, new = self.loading, self.release
        if not reply:
            return
        good = reply.error() == QNetworkReply.NetworkError.NoError
        if good and reply.bytesAvailable():
            self._more()
        self.loading = None
        reply.deleteLater()
        try:
            self.out.close()
            if not self.trouble and not good:
                self.trouble = "The download broke off."
            elif not self.trouble and (self.got != new.size or self.sum.hexdigest() != new.sha):
                self.trouble = "The file is not the one that was announced."
            if not self.trouble:
                self.part.chmod(0o755 if new.name.endswith(".AppImage") else 0o644)
                self._have(self._put(new.name))
                return
        except OSError:
            self.trouble = "Cannot write the file. Is the disk full?"
        self.part.unlink(missing_ok=True)
        self.changed.emit()

    def _put(self, name):
        """Never over a file of the user's."""
        there, n = self.part.with_name(name), 1
        while there.exists():
            there, n = self.part.with_name(f"{n}-{name}"), n + 1
        return self.part.rename(there)

    def _have(self, path):
        self.file, self.got = path, self.release.size
        self.changed.emit()

    def stop(self):
        self.timer.stop()
        self.cancel()
