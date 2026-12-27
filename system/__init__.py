"""Everything that differs between desktops. linux.py is KDE Plasma on Wayland, mac.py is macOS,
windows.py is Windows.

All offer the same names; the rest of the pet only uses these:

    prepare(), ready()          before and after QApplication is made
    Bridge(world, brain)        tells the world where windows, screens and the pointer are, and moves
                                windows for the cat; start() is False when a pet already runs
    adopt(widget)               for every window of ours, once, when it is made
    set_clickable(widget, rects) which parts of it take clicks
    bring_up(widget)            to the front, with the keyboard
    Access(world, brain)        controls and caret of the active window
    Listener                    beats of the music that plays, or None
    Idle(changed)               calls changed(True) when the user has gone, changed(False) on return
    screen_locked()
    load_ripple(), unload_ripple()   the bent light around portals
    autostart_on(), set_autostart(on)
    tell(words)                 the command line's way to talk to a running pet
    permission(), ask_permission()   what the user still has to allow, in words, or None; and asking for it
    CAN_ASK                     whether asking makes sense the way the pet was started
    MISSING, NOTES              settings that do nothing here yet, and remarks for the panel
    TRAY_OPENS_PANEL            a plain click on the tray icon is ours to use
    overhear(widget, heard)     True if trackpad gestures over it are told to heard(), as in trackpad.py, instead of by Qt
    package()                   the file of a release that fits the way the pet was installed: (its name, {} is the version | what to do with it,
                                {file} is its path | whether opening it installs it), see update.py
    launch(what), reveal(path)  open a file or web page with what the user has for it; show a file in its folder
    TAPS_CLICK                  two fingers tapping are a right click, so two of those in a row are a double tap
    hum(wav, volume)            play this WAV file over and over, 0..1; 0 stops it
    cry(wav, volume)            play it once
"""
import os
import sys

NAME = os.environ.get("PIXELPET_SYSTEM") or ({"darwin": "mac", "win32": "windows"}.get(sys.platform, "linux"))


def place(name):
    """Where programs of this user meet us: a socket, or on Windows a named pipe. vscode/ and firefox/host.py know it, too."""
    if sys.platform == "win32":
        return rf"\\.\pipe\{name}-{os.environ.get('USERNAME', '')}"
    return os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), f"{name}.sock")


if NAME == "mac":
    from system.mac import *  # noqa: F401,F403
elif NAME == "windows":
    from system.windows import *  # noqa: F401,F403
else:
    from system.linux import *  # noqa: F401,F403
