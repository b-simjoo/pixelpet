# PixelPet

A small pixel-art cat that lives on the user's windows. Runs on KDE Plasma
(Wayland), where it is complete; the macOS and Windows versions are being built in stages.

## Rules
- Everything in the repository is English, the UI too.
- Only the cat: no other animals, no dancing. Nodding to music stays.
- Keep the pet small and calm: new things should mostly answer something the user does.
- Never test sound on music that somebody is playing: use `test-beat-126bpm.wav`.
- Screenshots of a desktop show private things: crop close to the pet, delete them afterwards.

## Map
- No Qt, all behaviour: `brain.py` with the mixins `mischief.py`, `clutter.py`, `play.py`, `hide.py` (hide-and-seek), `touch.py`, `habits.py` (what makes it a cat), `focus.py` (timer and what the cat does about it), `show.py` (the "Show" buttons in the settings); `world.py`, `swing.py`.
- Drawing: `sprites.py`, `toys.py` (text grids, one letter is two screen pixels), `fine.py` (turns them into real pixels: round edges, light, fur), `voice.py` (sounds), `portal.py`, `ball.py`. Windows and settings: `pet.py`, `panel.py`, `customize.py`, `update.py` (new versions).
- `system/`: everything that depends on the desktop. `__init__.py` lists the interface; `linux.py`, `mac.py`, `windows.py`, and
  `controls.py` (what both can be asked from outside). Nothing outside `system/` may import D-Bus, gi, X11, PyObjC or win32.
- `beat.py` (tempo tracking is portable, its `Listener` uses parec), `elements.py`, `idle.py`, `xshape.py`, `bridge.js`, `ripple/` serve Linux.
- `firefox/`: the extension for Firefox and Chrome (`background.js`, `page.js` serve both; `chrome/` has only what differs: manifest, the page that asks), `host.py`
  (started by the browser, joins it to the pet); `web.py` is the pet's end. Only shapes and "a video plays" leave the page: never addresses, titles or text.
  A change there needs a review by both stores, so prefer to fix things in `web.py`. If it tells more, `PRIVACY.md`, `chrome/welcome.html` and the stores must say so.
- `browsers.py` writes the files by which browsers find `host.py`, when the pet starts. `CHROME_IDS`: Chrome lets only these in; the store gives its own ID.
- `docs/store/README.md`: texts, pictures and steps for the three stores. Stores take a version number only once.
- `docs/banner.py` draws the README's banner, `docs/social.py` the picture for links (uploaded by hand: GitHub, Settings, Social preview), `docs/scenes.py [name ...]` films what the pet can do: the real brain and drawing on a made-up desktop
  (all need Pillow). Run them again when the cat looks or acts differently.
- `vscode/`: the extension; `build.py` packs it without Node, releases use Microsoft's `vsce`. It finds the pet at `$XDG_RUNTIME_DIR/pixelpet.sock` or `/tmp/pixelpet.sock`.

## Settings
A setting is a key in `DEFAULTS` (`pet.py`), a row in `panel.py`, and a line in `Pet.apply`. How often or how much: `levels`, 1 to 5,
read with `Brain.much`. It also needs `_show_<key>` in `show.py`; `tests/test_show.py` wants it. Code asks `Pet.wants(key)`, never `settings[key]`: focus switches things off for a while (`PAUSED`).
- `show.py`: the cat does it at once, also when it is off. What a show lends itself goes into `returns` and is given back however it ends. It bothers only the settings
  window (`OWN`, which `Controls.with_settings` puts among the windows, movable only in a show), never a window of the user, and never deletes text.
- `NEW` in `panel.py`: settings with a "New" mark, and the version that brings them; the next minor version drops the mark by itself. Only what the owner asks for.

## Updates
`update.py` asks GitHub's `releases/latest` a minute after the start and then daily (`updates`), and downloads on a click; it never starts or installs anything by itself. `system.package()` says
which file fits the way the pet was installed: a file renamed in a build script must be renamed there, too. A release without our file (macOS comes later) is not announced. The file must have the
size and `digest` that GitHub names. `told` keeps it to one message for each version, never during focus or a full screen. `PRIVACY.md` says what the request tells: nothing.
- [ ] macOS and Windows: `launch`, `reveal`, and `https` in `--tell status` of the built programs (`smoke.py` looks)

## Movement
- Never vertically up a wall: it jumps. `jump()` gets ready (`ready`: crouch, aim, stretch), `_leap()` flies. A jump goes wrong now and
  then (`clumsy`), and always when the window it aims at closes or moves meanwhile (`flop`): then it falls, whatever "roam" says.
- Portals: the eyes glow, the portals open, then the cat walks through; `cut` and `twin` show each half where it is.
- Pushing: from the floor (`push` in `_walk`), and with "roam", when it is hardly ever down there, as a mission like dragging (`shove`).
- Hunting must keep working while it roams (`_prey_near` in `step`) and without being teased (`PROWL`): `tests/test_often.py`.
- The ball bounces off the edges of windows and buttons by chance (`_meets` in `play.py`): after a hit rather a miss, and the other way round. What it
  missed it flies past until it is clear of it (`front`); where it bounced it also comes to rest (`firm`). Floor and docks always stop it.
- Hide-and-seek (`hide.py`): the pet's window stays above all others; what of the cat lies inside `veil`, the window it hides behind, is not drawn and takes no click.
  After a fright it waits `START` seconds before it ducks, else no click could ever find it.
- Under the wheel (`beg` in `mischief.py`, off at first): the user scrolls, the cat comes under the pointer, and the wheel pets it for `ENOUGH` seconds at most. A click, or the pointer moving off, sends it
  away; while it hurries off (`off_until`) neither holds it up. `scrolled()` is told by `web.py` (the page moved), on Linux by `elements.py` (scroll bars; each notch is one message in Kate, Dolphin, Konsole),
  on macOS by the time since the last scroll. Not noticed: VS Code on Linux and Windows, and on Windows everything but web pages (raw input would tell).
- Washing (`wash` in `habits.py`, `_wash` in `sprites.py`). It goes over the whole body and turns meanwhile: front, side, back, lying (`BATH`), not always towards the user.
- After a good game or a fish (`wind_down` in `habits.py`) it washes, goes into its house or down to an edge, and sleeps a minute or two; a new ball ends that.
- Petting a sleeping cat never wakes it; three quick clicks do. Before a nap it goes round on the spot, lies down and watches (`_settle_down`: `settle`). A sound of
  the computer after a silence (`noises` in `beat.py`) makes it look up, less and less often; music makes it stretch and get up (`_listen`). Not while the user focuses.

## Falling
With "roam" on the cat never drops by itself: `lose_ground` lets it stay in the air when a window goes, and it walks down to an edge (`_seat`).
Only what the user does (dropping, throwing, a hunt or game that ends in the air) makes it fall. New code: `lose_ground`, not `fall`.

## Tests
`python3 tests/run.py [name ...]` runs `tests/test_*.py`, each a plain script, several at a time. `test_mac.py` and `test_hands.py` use stand-ins for Apple's frameworks and prove nothing about macOS.

`.github/workflows/build.yml` runs them on Linux, builds everything for all systems, installs and starts it (`tests/smoke.py`, `tests/install.sh` in
containers, `tests/setup_windows.py`), and makes a release from a tag `v*`, which must be `VERSION` in `version.py`; its text is
`.github/release.md` (write what is new there first). The file for macOS comes after the release, when GitHub has a Mac free.

## Packages
`build_linux.py`: `.deb`, `.rpm`, Arch (the program as it is, with the distribution's Python) and, in an old container, the AppImage (PyInstaller; there
`FROZEN` in `system/linux.py`: `elements.py` runs with the system's `python3`). A new file of the program must be in `stage()` and, if it is not Python, in `appimage()`.
`build_windows.py --installer`: `dist/PixelPet`, with `PixelPetBrowser.exe` as the browsers' helper (elsewhere the frozen pet is it itself: `browsers.called`), and the installer from `build_windows.iss`, which asks a running
cat to go (`--tell quit`) and takes the autostart entry away again.
KWin's scripts (`bridge.js`, `ripple/`) are loaded again when KWin has been silent for 8 s. Never start one by its number (`_run_in_kwin`): two may have the same.
If windows do not move, look first whether `--tell look` follows the pointer.
Talk to a running pet on Linux: `python3 pet.py --tell status`, as on the other systems.

## macOS
Setup: `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt`, then `.venv/bin/python pet.py`.
Talk to it: `.venv/bin/python pet.py --tell status` (or `look`, `portal`, `focus 1`, `mess 12`, `toss ball 700 -600`).

### Stage 1, written without a Mac: check every line
- [x] starts; no Dock icon; one at a time; never takes the focus (macOS 27.2.1, two Qt variables in `prepare()`)
- [ ] menu bar icon with a working menu; the panel opens in front and takes the keyboard
- [ ] transparent background, no shadow, stays visible while another app is active
- [x] `--tell look`: windows bottom to top, right sizes, `active` right, ledges on their top edges; the Dock's ledge is at its top
- [ ] the Dock is treated as as wide as the screen; its real width needs Accessibility. Dock at the side and hidden Dock
- [x] click, drag, scroll on the cat work; clicks right beside it reach the app below; a menu-given ball can be thrown
- [ ] clicking the cat probably takes the focus from typing (accepted)
- [ ] all Spaces, Mission Control, a fullscreen app hides it (see `fills()`, also with a notch), second screen
- [ ] smooth after minutes in the background (App Nap); CPU at rest: listing the windows was 5-6% of a core at 20/s, now asked for 7/s while nothing moves: measure again
- [ ] nobody there for two minutes, welcome, lock screen; autostart after login
- [ ] VS Code extension connects
- [x] Stage Manager: the cat may sit on the pictures in its strip, on purpose; each counts once (`STRIP` in `convert`)
- [ ] `Strip` holds those pictures through a ~2 s swap that was seen only in a test script restarting Qt's event loop: do not tune it
  until the real pet shows one.
- [x] a cat on a Stage Manager picture that is clicked rides the growing window (`Stage` in `system/mac.py`, `Brain.inherit`): tried by hand
- [x] the open panel can be found again: Dock icon, Cmd-Tab, Mission Control (activation policy in `bring_up`): tried by hand
### Stage 2, written without a Mac: moving windows, controls, caret, eating words
`system/mac_hands.py` is a process of its own that alone uses the Accessibility API; `Hands` in `system/mac.py` starts it only while a
setting needs it. The permission is asked for only by the button in the panel, and only in
PixelPet.app (`mac_app/`): started otherwise it would go to the terminal, Claude or a shared Python, and all they run. The app is its own helper (`--hands`).
Build: `./build_mac.sh` (`build_mac.py` in a `.venv`), gives `dist/PixelPet.app`; `--install` also replaces the one in Applications. It never watches keys, and never looks at password fields,
terminals, password managers or VS Code (which has its extension). Keep it that way.
- [x] PixelPet.app: starts, is the responsible process of itself and of its helper, also when launchd starts it; runs no script or PYTHON... it is given
- [x] hardened runtime (`build_mac.py`) with one entitlement: DYLD_INSERT_LIBRARIES no longer gets into the pet or its helper
- [ ] the real autostart switch and a login, with the app
- [ ] ad-hoc signed, so every build probably needs the permission again; a signing identity of one's own would avoid that
- [ ] the panel's button, the switch in System Settings, and the row disappearing without a restart; taking the permission away again
- [ ] tug, push, shrink on real windows; `--tell status` shows `hands`; windows are matched by pid and frame
- [ ] caret in TextEdit, Notes, Safari, Firefox; nothing in password fields and terminals; CPU while typing
- [ ] eating a word deletes exactly that word, also with Persian and emoji, and undo brings it back
- [ ] controls: boxes sit on the real buttons
- [ ] `beg`: `Access.feel_wheel` notices scrolling without a permission, and the next scroll goes to the cat under the pointer
### Trackpad (`touch.py`): two fingers over the cat or the ball
Never tried on Linux: no trackpad there. Qt's xcb gives wheels no phase, so scrolling pets the cat as before and does not
move the ball; pinch and turn may arrive as Qt gestures.
`Figure.wheelEvent` and `Figure.feel` hand scrolls, pinches, turns and the double tap to the brain; `fingers()` in `ball.py` tells a trackpad from
a wheel and drops the momentum. No permission needed. The trackpad tried has neither pressure nor haptics.
- [x] AppKit events handed to the pet's own view arrive through Qt with the right signs (macOS 27.2.1, PyQt6 6.10.2)
- macOS 27.2.1 gives scrolls to the pet, but pinch, turn and double tap to nobody, not even to a global monitor (tried by hand). So `Fingers` in
  `system/mac.py` reads the finger positions from MultitouchSupport, a private framework, only while the pointer is over the cat, and
  `trackpad.py` finds the gestures. No permission needed. Two right clicks in a row count as a double tap, too.
- [ ] pinch, turn and double tap; `--tell status`, `touch.heard` says which way each came: "fingers", "clicks", "qt"
- [ ] `voice.py` makes every sound, `system/mixer.py` mixes them for Linux and Windows; `Brain.say` asks for one, `cry()` and `hum()` play it (NSSound; on Linux
  `system/linux_sound.py`, one pacat stream that is open only while needed). The first purr was too loud and not cute: keep everything very soft, only in answer to the user, never while `busy()`
- [ ] `CALM`, `RUSH`, `WRONG`, `TICKLE` are guesses: tune by hand, `--tell status` shows `touch` (speed, fur, flips, grip)
- Two fingers on the ball: it goes with them (`Ball.swept`) and flies the way they went in the last 0.1 s (`push_ball`, `let_ball`); also off the
  pointer. Qt reports the momentum after a lift as a second `ScrollBegin`: `fingers()` ignores those.
- [ ] throws with real fingers: `THROW`, `FLICK` and the 1.2 in `_flick`
### Music (`system/mac_sound.py`): what the Mac plays, never the microphone
A Core Audio process tap feeds `beat.BeatTracker`; it exists only while another program plays. Only in PixelPet.app: started otherwise macOS would
ask for the terminal or Python. No permission means only zeros: `deaf` in `--tell status`, `music`. `PIXELPET_LISTEN_PID` limits it to one program, for tests.
- [x] the built app hears `test-beat-126bpm.wav` played by afplay: 126.0 BPM, lets go when it ends (macOS 27.2.1)
- [ ] the nod is on the beat for eye and ear, also with Bluetooth headphones (`Core.delay`, `BLUETOOTH_DELAY`); real songs
- [ ] typing along uses the caret messages of `mac_hands.py`: it never sees keys
### Later
4. The bent light around portals: live capture of the small area under it. Must not freeze or hide the window below, nor disturb typing.
5. Remove finished settings from `MISSING`/`NOTES` in `system/mac.py`.

## Windows
Setup and start: see `README.md`. Talk to it: `.venv\Scripts\python pet.py --tell status` (or `look`, `portal`, ... as on the Mac).
`system/win32.py` holds the bare API calls, `system/windows.py` what is made of them, `system/windows_sound.py` waveOut and WASAPI loopback.
`test_windows.py` replaces `win32.py` by a stand-in and proves nothing about Windows. Windows gives real pixels, the brain knows only Qt's: `smaller()`.
Clicks: a layered window gets those on every pixel that is not wholly transparent; `_Grip` paints the margin with 1/255 black.
### Stage 1, written without a Windows: check every line on a real one
[x] was seen on Windows 10 (19045) in VirtualBox, one screen at 100 %, Python 3.13.1, PyQt6 6.10.2. Wine 10 agrees, but there clicks beside the cat do
not pass, and it knows nothing about scaling, cloaked windows, the taskbar and the lock screen.
- [x] starts, draws see-through, sits on the taskbar; moves, tugs and shrinks windows of another program and rides along; portals; autostart entry
- [x] a click on the cat and a little around it is taken without taking the focus; right beside it, it reaches the window below; none in mid-air
- [x] a sound goes out without an error; 126.0 BPM from loopback; 5-12 % of a core
- [x] ten second starts in a row opened the panel. Before `_ask` waited for its words to leave, one of two did not; never seen again, the old way neither,
  so the cause is a guess
- [ ] not in the taskbar or Alt-Tab; never takes the focus; the panel of a second start is in front
- [ ] `--tell look`: right windows and sizes, nothing invisible among them (overlays, sleeping Store apps), taskbar ledge at its top
- [ ] scaling 125-200 %, two monitors with different scales, taskbar at the side or hidden, virtual desktops
- [ ] drag, wheel, ball
- [ ] the cat's menu closes when the user clicks elsewhere
- [ ] push; programs run as administrator are left alone; nothing jumps while the user drags or snaps a window
- [ ] fullscreen film or game hides it; away for two minutes, lock screen, autostart after login
- [ ] purr and meow by ear; the nod on the beat; silence ends it; change of the default device; Bluetooth
- [ ] CPU at rest; VS Code; Firefox (`python firefox\install.py`, `Pipe` in `host.py`)
### Later
1. UI Automation for controls, caret and eating words, in a process of its own like `mac_hands.py`; then empty `MISSING`.
2. The bent light: `Windows.Graphics.Capture` of the small area; portals work without it.
3. A signature, so that Windows does not warn.
