"""Everything that differs between desktops. linux.py is KDE Plasma on Wayland, mac.py is macOS.

Both offer the same names; the rest of the pet only uses these:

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
    TAPS_CLICK                  two fingers tapping are a right click, so two of those in a row are a double tap
    hum(wav, volume)            play this WAV file over and over, 0..1; 0 stops it
    cry(wav, volume)            play it once
"""
import os
import sys

NAME = os.environ.get("PIXELPET_SYSTEM") or ("mac" if sys.platform == "darwin" else "linux")
if NAME == "mac":
    from system.mac import *  # noqa: F401,F403
else:
    from system.linux import *  # noqa: F401,F403
