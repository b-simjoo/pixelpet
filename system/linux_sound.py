"""The cat's voice on Linux: one quiet stream to the sound server."""
import fcntl
import subprocess

from system import mixer
from system.mixer import RATE

PLAYER = ["pacat", "--playback", "--raw", "--format=s16le", f"--rate={RATE}", "--channels=1", "--latency-msec=60",
          "--client-name=PixelPet", "--stream-name=PixelPet"]


class Pacat:
    def __init__(self):
        self.proc = subprocess.Popen(PLAYER, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=0)
        fcntl.fcntl(self.proc.stdin, fcntl.F_SETPIPE_SZ, 4096)        # else a second of sound waits in there
        self.write = self.proc.stdin.write

    def close(self, at_once=False):
        if at_once:
            self.proc.kill()
        else:
            self.proc.stdin.close()
        try:
            self.proc.wait(5)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait()


class Voice(mixer.Voice):
    def open(self):
        return Pacat()
