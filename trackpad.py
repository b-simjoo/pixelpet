"""Pinch, turn and double tap, worked out from where the fingers are. No Qt.

Lengths are in heights of the trackpad, x to the right and y up; turns come out clockwise, in degrees.
"""
import math

SURE = 0.05        # this far in one way, and we know what the fingers are doing
STILL = 0.04       # a tap moves less
TAP = 0.28         # and is shorter
AGAIN = 0.4        # seconds between two taps


class Trackpad:
    def __init__(self, heard):
        self.heard = heard          # called with "pinch" | "twist" | "taps" | "again" | "end", value
        self.forget()

    def forget(self):
        self.fresh = False          # seen it without fingers: what comes next is a beginning
        self.quiet()

    def quiet(self):
        self.began = None           # when the first finger came down
        self.most = 0
        self.pair = self.first = self.last = None
        self.what = None            # pinch | twist | scroll
        self.moved = 0.0
        self.tapped = -9.0

    @property
    def busy(self):
        return self.what in ("pinch", "twist")

    def frame(self, t, fingers):
        """fingers: (id, x, y) of all that touch now."""
        n = len(fingers)
        if n == 0:
            self._up(t)
            self.fresh = True
            return
        if not self.fresh:
            return
        if self.began is None:
            self.began, self.most, self.moved = t, 0, 0.0
        self.most = max(self.most, n)
        if n != 2:
            return self._part()
        a, b = sorted(fingers)
        dx, dy = b[1] - a[1], b[2] - a[2]
        now = (a[1] + b[1]) / 2, (a[2] + b[2]) / 2, max(0.02, math.hypot(dx, dy)), math.degrees(math.atan2(dy, dx))
        if self.pair != (a[0], b[0]):
            self._part()
            self.pair, self.first, self.last = (a[0], b[0]), now, now
            if t - self.tapped < AGAIN:
                self.heard("again", 0.0)
            return
        first, last = self.first, self.last
        travel = math.dist(now[:2], first[:2])
        stretch = abs(now[2] - first[2])
        arc = math.radians(abs(self._turn(first, now))) * first[2]
        self.moved = max(self.moved, travel, stretch, arc)
        if self.what is None:
            most = max(travel, stretch, arc)
            if most < SURE:
                return
            self.what = "scroll" if most == travel else "pinch" if most == stretch else "twist"
            last = first                       # from the very beginning
        self.last = now
        if self.what == "pinch":
            self.heard("pinch", (now[2] - last[2]) / first[2])
        elif self.what == "twist":
            self.heard("twist", -self._turn(last, now))

    @staticmethod
    def _turn(old, new):
        return (new[3] - old[3] + 180) % 360 - 180

    def _part(self):
        """No longer the same two fingers."""
        if self.busy:
            self.heard("end", 0.0)
        self.pair = self.what = None

    def _up(self, t):
        if self.began is None:
            return
        tap = self.most == 2 and t - self.began < TAP and self.moved < STILL
        again = tap and self.began - self.tapped < AGAIN
        self._part()
        self.began = None
        self.tapped = t if tap and not again else -9.0
        if again:
            self.heard("taps", 0.0)
