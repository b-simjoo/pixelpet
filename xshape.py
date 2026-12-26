"""Sets which part of a window takes clicks, without touching how it is drawn.

Qt's setMask() clips the picture as well, and every change of it flashes black specks.
"""
import ctypes
import ctypes.util

import numpy as np
from PyQt6.QtGui import QGuiApplication, QRegion

INPUT, SET = 2, 0
# by default Xlib ends the program on any error, even for a window that just closed
_HANDLER = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p)
_ignore = _HANDLER(lambda display, error: 0)
_x = None


class _Rect(ctypes.Structure):
    _fields_ = [("x", ctypes.c_short), ("y", ctypes.c_short),
                ("w", ctypes.c_ushort), ("h", ctypes.c_ushort)]


def _open():
    global _x
    if _x is None:
        _x = False
        try:
            xlib = ctypes.CDLL(ctypes.util.find_library("X11") or "libX11.so.6")
            xext = ctypes.CDLL(ctypes.util.find_library("Xext") or "libXext.so.6")
            xlib.XOpenDisplay.restype = ctypes.c_void_p
            xlib.XOpenDisplay.argtypes = [ctypes.c_char_p]
            xlib.XFlush.argtypes = [ctypes.c_void_p]
            xext.XShapeCombineRectangles.argtypes = [
                ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                ctypes.POINTER(_Rect), ctypes.c_int, ctypes.c_int, ctypes.c_int]
            xlib.XSetErrorHandler(_ignore)
            display = xlib.XOpenDisplay(None)
            if display:
                _x = xlib, xext, display
        except (OSError, AttributeError):
            pass
    return _x


def visible_rects(image, margin=0, cell=2):
    """Rectangles covering the opaque parts of an ARGB32 image, grown by margin pixels."""
    bits = image.constBits()
    bits.setsize(image.sizeInBytes())
    rows = np.frombuffer(bits, np.uint8).reshape(image.height(), image.bytesPerLine())
    solid = rows[::cell, 3:image.width() * 4:4 * cell] > 40
    grown = solid.copy()
    for step in range(margin // cell):
        solid = grown.copy()
        grown[1:] |= solid[:-1]
        grown[:-1] |= solid[1:]
        grown[:, 1:] |= solid[:, :-1]
        grown[:, :-1] |= solid[:, 1:]
    rects = []
    for y, row in enumerate(grown):
        edges = np.flatnonzero(np.diff(np.concatenate(([0], row.view(np.int8), [0]))))
        rects += [(int(a) * cell, y * cell, int(b - a) * cell, cell) for a, b in zip(edges[::2], edges[1::2])]
    return rects


def set_clickable(widget, rects):
    """rects: (x, y, w, h) in pixels; none at all lets every click through."""
    if QGuiApplication.platformName() != "xcb":
        return
    x = _open()
    if not x:
        region = QRegion()
        for r in rects:
            region = region.united(QRegion(*r))
        if rects:
            widget.setMask(region)
        return
    xlib, xext, display = x
    data = (_Rect * max(1, len(rects)))(*(_Rect(*r) for r in rects))
    xext.XShapeCombineRectangles(display, int(widget.winId()), INPUT, 0, 0, data, len(rects), SET, 0)
    xlib.XFlush(display)
