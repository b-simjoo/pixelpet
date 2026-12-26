"""The calls of the Windows API that windows.py needs, and nothing else. All coordinates are real pixels.

Of other windows only the place, the kind and the program's file name are read, never the title.
"""
import ctypes
import os
from ctypes import POINTER, byref, c_int, c_void_p, sizeof
from ctypes.wintypes import (BOOL, DWORD, HANDLE, HWND, LPARAM, LPCWSTR, LPWSTR, POINT, RECT, UINT)

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
dwmapi = ctypes.WinDLL("dwmapi")

STYLE, EX_STYLE = -16, -20
CAPTION = 0x00C00000
EX_TRANSPARENT, EX_TOOL, EX_NOACTIVATE = 0x20, 0x80, 0x08000000
FRAME, CLOAKED = 9, 14                       # DWMWA_...
ROOT = 2                                     # GA_ROOT
IN_MOVE = 2                                  # GUI_INMOVESIZE
NO_SIZE, NO_ORDER, NO_ACTIVATE, ASYNC = 0x1, 0x4, 0x10, 0x4000
SHOW_NO_ACTIVATE = 4
SHELL = {"Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd", "Windows.UI.Core.CoreWindow",
         "XamlExplorerHostIslandWindow"}     # desktop, taskbar, start menu, Alt-Tab


class _Thread(ctypes.Structure):             # GUITHREADINFO
    _fields_ = [("size", DWORD), ("flags", DWORD), *((k, HWND) for k in ("active", "focus", "capture", "menu", "moving", "caret")),
                ("box", RECT)]


class _Input(ctypes.Structure):              # LASTINPUTINFO
    _fields_ = [("size", UINT), ("time", DWORD)]


_Each = ctypes.WINFUNCTYPE(BOOL, HWND, LPARAM)


def _declare(lib, name, result, *args):
    f = getattr(lib, name)
    f.restype, f.argtypes = result, args


# a 32-bit Windows has only the names without Ptr
_LONG = "Ptr" if sizeof(c_void_p) == 8 else ""
_declare(user32, f"GetWindowLong{_LONG}W", ctypes.c_ssize_t, HWND, c_int)
_declare(user32, f"SetWindowLong{_LONG}W", ctypes.c_ssize_t, HWND, c_int, ctypes.c_ssize_t)
_get, _set = getattr(user32, f"GetWindowLong{_LONG}W"), getattr(user32, f"SetWindowLong{_LONG}W")
for _name, _result, *_args in (
        ("EnumWindows", BOOL, _Each, LPARAM), ("IsWindowVisible", BOOL, HWND), ("IsIconic", BOOL, HWND),
        ("IsZoomed", BOOL, HWND), ("IsHungAppWindow", BOOL, HWND), ("GetClassNameW", c_int, HWND, LPWSTR, c_int),
        ("GetWindowTextLengthW", c_int, HWND), ("GetWindowRect", BOOL, HWND, POINTER(RECT)),
        ("GetWindowThreadProcessId", DWORD, HWND, POINTER(DWORD)), ("GetForegroundWindow", HWND),
        ("GetAncestor", HWND, HWND, UINT), ("GetGUIThreadInfo", BOOL, DWORD, POINTER(_Thread)),
        ("SetWindowPos", BOOL, HWND, HWND, c_int, c_int, c_int, c_int, UINT), ("ShowWindowAsync", BOOL, HWND, c_int),
        ("GetLastInputInfo", BOOL, POINTER(_Input)), ("OpenInputDesktop", HANDLE, DWORD, BOOL, DWORD),
        ("CloseDesktop", BOOL, HANDLE), ("AllowSetForegroundWindow", BOOL, DWORD)):
    _declare(user32, _name, _result, *_args)
for _name, _result, *_args in (
        ("OpenProcess", HANDLE, DWORD, BOOL, DWORD), ("CloseHandle", BOOL, HANDLE), ("GetTickCount", DWORD),
        ("QueryFullProcessImageNameW", BOOL, HANDLE, DWORD, LPWSTR, POINTER(DWORD)),
        ("CreateMutexW", HANDLE, c_void_p, BOOL, LPCWSTR)):
    _declare(kernel32, _name, _result, *_args)
_declare(dwmapi, "DwmGetWindowAttribute", ctypes.c_long, HWND, DWORD, c_void_p, DWORD)
try:                                         # Windows 10 1903
    _declare(user32, "IsWindowArranged", BOOL, HWND)
    _arranged = user32.IsWindowArranged
except AttributeError:
    _arranged = lambda hwnd: False

_apps = {}                                   # (window, process) -> file name of the program


def _program(hwnd, pid):
    if (hwnd, pid) not in _apps:
        name = ""
        process = kernel32.OpenProcess(0x1000, False, pid)       # PROCESS_QUERY_LIMITED_INFORMATION
        if process:
            text, size = ctypes.create_unicode_buffer(1024), DWORD(1024)
            if kernel32.QueryFullProcessImageNameW(process, 0, text, byref(size)):
                name = os.path.basename(text.value)
            kernel32.CloseHandle(process)
        _apps[hwnd, pid] = name
    return _apps[hwnd, pid]


def _box(r):
    return [r.left, r.top, r.right - r.left, r.bottom - r.top]


def _look(hwnd):
    """What the cat has to know about a window, or None if it is none for the cat."""
    if not user32.IsWindowVisible(hwnd) or user32.IsIconic(hwnd):
        return None
    ex = _get(hwnd, EX_STYLE)
    if ex & (EX_TRANSPARENT | EX_TOOL | EX_NOACTIVATE):
        return None
    cloaked = DWORD()                        # on another virtual desktop, or an app that sleeps
    if dwmapi.DwmGetWindowAttribute(hwnd, CLOAKED, byref(cloaked), 4) == 0 and cloaked.value:
        return None
    pid = DWORD()
    user32.GetWindowThreadProcessId(hwnd, byref(pid))
    if pid.value == os.getpid():
        return None
    caption = _get(hwnd, STYLE) & CAPTION == CAPTION
    if not caption and not user32.GetWindowTextLengthW(hwnd):
        return None                          # helpers and overlays that no user would call a window
    kind = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(hwnd, kind, 256)
    if kind.value in SHELL:
        return None
    r = RECT()                               # without the invisible border that GetWindowRect counts in
    if dwmapi.DwmGetWindowAttribute(hwnd, FRAME, byref(r), sizeof(r)) and not user32.GetWindowRect(hwnd, byref(r)):
        return None
    return dict(id=hwnd, pid=pid.value, app=_program(hwnd, pid.value), g=_box(r), caption=caption,
                zoomed=bool(user32.IsZoomed(hwnd)), tiled=bool(_arranged(hwnd)))


def windows():
    """All windows the user sees, front to back."""
    found = []

    def each(hwnd, _):
        w = _look(hwnd)
        if w:
            found.append(w)
        return True
    user32.EnumWindows(_Each(each), 0)
    here = {(w["id"], w["pid"]) for w in found}
    for old in [k for k in _apps if k not in here]:
        del _apps[old]
    return found


def foreground():
    hwnd = user32.GetForegroundWindow()
    return hwnd and user32.GetAncestor(hwnd, ROOT)


def _held(hwnd):
    """The user is moving or sizing it, or it does not answer."""
    if user32.IsHungAppWindow(hwnd):
        return True
    info = _Thread(size=sizeof(_Thread))
    thread = user32.GetWindowThreadProcessId(hwnd, None)
    return bool(user32.GetGUIThreadInfo(thread, byref(info)) and info.flags & IN_MOVE)


def move(hwnd, dx, dy):
    """False if Windows does not let us, as with programs that run as administrator."""
    r = RECT()
    if _held(hwnd) or not user32.GetWindowRect(hwnd, byref(r)):
        return True
    return bool(user32.SetWindowPos(hwnd, None, r.left + dx, r.top + dy, 0, 0, NO_SIZE | NO_ORDER | NO_ACTIVATE | ASYNC))


def restore(hwnd):
    """From maximised to its usual size, without giving it the focus."""
    if not _held(hwnd):
        user32.ShowWindowAsync(hwnd, SHOW_NO_ACTIVATE)


def dress(hwnd, through=False):
    """A window of ours: never takes the focus, is not in Alt-Tab. through: clicks go to what is below."""
    old = _get(hwnd, EX_STYLE)
    new = (old | EX_TOOL | EX_NOACTIVATE) & ~EX_TRANSPARENT | (EX_TRANSPARENT if through else 0)
    if new != old:
        _set(hwnd, EX_STYLE, new)


def resting():
    """Seconds since the last key or mouse movement."""
    info = _Input(size=sizeof(_Input))
    if not user32.GetLastInputInfo(byref(info)):
        return 0.0
    return ((kernel32.GetTickCount() - info.time) & 0xFFFFFFFF) / 1000


def locked():
    """While the lock screen or a question of User Account Control is up, the input desktop is not ours to open."""
    desktop = user32.OpenInputDesktop(0, False, 1)
    if desktop:
        user32.CloseDesktop(desktop)
    return not desktop


_mutex = None


def only_one(name):
    """True for the first program of this login that asks for this name."""
    global _mutex
    ctypes.set_last_error(0)
    handle = kernel32.CreateMutexW(None, False, "Local\\" + name)
    if ctypes.get_last_error() == 183:       # ERROR_ALREADY_EXISTS
        kernel32.CloseHandle(handle)
        return False
    _mutex = handle                          # Windows lets go of it when we end, also after a crash
    return True


def let_others_in_front():
    """We were just started by the user; the pet that runs already may show its panel instead."""
    user32.AllowSetForegroundWindow(0xFFFFFFFF)
