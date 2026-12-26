#!/usr/bin/env python3
"""Draws the films that ripple.qml plays: how far each little square of the picture is pushed.

Red and green hold the push (0.5 = none, full range = +-REACH/2 pixels); the light film holds the bright crests.
"""
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
CELL, REACH = 4, 100.0                     # pixels; REACH must match ripple.qml
smooth = lambda a, b, v: (lambda t: t * t * (3 - 2 * t))(np.clip((v - a) / (b - a), 0, 1))


def grid(size):
    n = -(-size // CELL)
    v = (np.arange(n) + 0.5) * CELL - size / 2
    return np.meshgrid(v, v)


def film(name, frames):
    img = np.concatenate(frames, 1)
    Image.fromarray(np.round(img).clip(0, 255).astype(np.uint8)).save(HERE / name, optimize=True)


def push(dx, dy):
    return np.dstack([128 - dx / REACH * 255, 128 + dy / REACH * 255, np.full_like(dx, 128)])


def portal(size=178, count=51):
    x, y = grid(size)
    r = np.hypot(x, y)
    k = r / (size / 2)
    maps, lights = [], []
    for t in (np.arange(count) + 0.5) / count:
        s = smooth(0, 0.22, t) * (1 - smooth(0.72, 1, t))
        fall = np.where(k < 1, (1 - k) ** 2, 0)
        turn = s * 1.5 * fall
        wave = np.sin(r * 0.30 - t * 42) * 11 * np.clip(1 - k, 0, 1)
        along = s * (wave - 34 * fall * smooth(0, 0.25, k)) / np.maximum(r, 0.001)
        maps.append(push(x * np.cos(turn) - y * np.sin(turn) - x + x * along,
                         x * np.sin(turn) + y * np.cos(turn) - y + y * along))
        crest = np.clip(np.sin(r * 0.30 - t * 42), 0, 1) * np.clip(1 - k, 0, 1) * s
        lights.append(np.dstack([np.full_like(r, 170), np.full_like(r, 150), np.full_like(r, 255), crest * 70]))
    film("portal.png", maps)
    film("light.png", lights)


def knock(size=122, count=14):
    x, y = grid(size)
    n = np.hypot(x, y) / (size / 2)
    maps = []
    for t in (np.arange(count) + 0.5) / count:
        power = np.clip(1 - n * n, 0, 1) * (1 - t)
        maps.append(push(-np.sin(t * 26) * 9 * power, -np.sin(t * 19) * 4 * power))
    film("knock.png", maps)


def mask(size=178):
    """Round, with a soft rim, so that the lens has no visible border."""
    v = np.arange(size) + 0.5 - size / 2
    k = np.hypot(*np.meshgrid(v, v)) / (size / 2)
    film("mask.png", [np.dstack([np.full_like(k, 255)] * 3 + [255 * (1 - smooth(0.8, 0.98, k))])])


portal()
knock()
mask()
