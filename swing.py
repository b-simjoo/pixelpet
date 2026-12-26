"""A cat hanging by its paws: two masses (chest, hips) on stiff links under a moving pivot.

Positions are integrated in screen space, so inertia comes for free: when the pivot moves,
the body stays behind until the links drag it along.
"""
import math

GRAVITY = 3200.0               # stronger than for jumps, so the cat feels heavy
CHEST, HIPS = 26.0, 22.0       # link lengths in screen pixels
DRAG = 0.7                     # air drag, 1/s
GRIP = 5.0                     # friction of the paws around the pointer, 1/s
SPINE = 10.0                   # how quickly the waist stops wobbling, 1/s
STIFF = 60.0                   # how strongly the waist straightens, 1/s^2
STEP = 1 / 600
MAX_SPEED = 2600.0


class Swing:
    def __init__(self, pivot, velocity=(0.0, 0.0), grip=None):
        self.grip = grip
        px, py = pivot
        self.pivot = (float(px), float(py))
        self.p = [[px, py + CHEST], [px, py + CHEST + HIPS]]
        self.v = [list(velocity), list(velocity)]

    def step(self, pivot, dt):
        n = max(1, math.ceil(dt / STEP))
        h = dt / n
        (x0, y0), (x1, y1) = self.pivot, pivot
        for i in range(1, n + 1):  # the pointer is sampled coarsely: glide between samples
            self._sub(x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n, h)

    def _sub(self, px, py, h):
        a, b = self.p
        old = [a[:], b[:]]
        self._waist(h, (px - self.pivot[0]) / h, (py - self.pivot[1]) / h)
        was, self.pivot = self.pivot, (px, py)
        grip = GRIP if self.grip is None else self.grip
        for p, v in zip(self.p, self.v):
            v[1] += GRAVITY * h
            for k, pv in ((0, (px - was[0]) / h), (1, (py - was[1]) / h)):
                v[k] -= (DRAG * v[k] + grip * (v[k] - pv)) * h
                p[k] += v[k] * h
        for _ in range(6):
            dx, dy = a[0] - px, a[1] - py
            f = CHEST / (math.hypot(dx, dy) or 1e-6)
            a[0], a[1] = px + dx * f, py + dy * f
            dx, dy = b[0] - a[0], b[1] - a[1]
            d = math.hypot(dx, dy) or 1e-6
            f = (d - HIPS) / d / 2
            a[0] += dx * f
            a[1] += dy * f
            b[0] -= dx * f
            b[1] -= dy * f
        # finish exactly on the pivot, moving both masses alike
        dx, dy = a[0] - px, a[1] - py
        f = CHEST / (math.hypot(dx, dy) or 1e-6) - 1
        for p in (a, b):
            p[0] += dx * f
            p[1] += dy * f
        for p, o, v in zip(self.p, old, self.v):
            v[0], v[1] = (p[0] - o[0]) / h, (p[1] - o[1]) / h
            speed = math.hypot(*v)
            if speed > MAX_SPEED:
                v[0] *= MAX_SPEED / speed
                v[1] *= MAX_SPEED / speed

    def _waist(self, h, pvx, pvy):
        """Muscles: a damped spring that keeps the hips in line with the chest."""
        a, b = self.p
        ux, uy = (b[0] - a[0]) / HIPS, (b[1] - a[1]) / HIPS
        nx, ny = uy, -ux                       # direction of growing hip angle
        t = self.angle
        wa = (self.v[0][0] - pvx) * math.cos(t) - (self.v[0][1] - pvy) * math.sin(t)
        rel = (self.v[1][0] - self.v[0][0]) * nx + (self.v[1][1] - self.v[0][1]) * ny
        pivot_part = wa * HIPS / CHEST         # hip speed if the body were rigid
        push = (-STIFF * self.bend * HIPS - SPINE * (rel - pivot_part)) * h / 2
        self.v[1][0] += push * nx
        self.v[1][1] += push * ny
        # the reaction on the chest includes the paws' share, so no net torque appears
        react = push * HIPS / CHEST
        self.v[0][0] -= push * nx + react * math.cos(t)
        self.v[0][1] -= push * ny - react * math.sin(t)

    @property
    def angle(self):
        """Of the chest: 0 hangs straight down, positive leans right."""
        return math.atan2(self.p[0][0] - self.pivot[0], self.p[0][1] - self.pivot[1])

    @property
    def bend(self):
        a, b = self.p
        d = math.atan2(b[0] - a[0], b[1] - a[1]) - self.angle
        return (d + math.pi) % (2 * math.pi) - math.pi

    @property
    def velocity(self):
        return tuple((self.v[0][k] + self.v[1][k]) / 2 for k in (0, 1))
