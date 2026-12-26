# PixelPet

<p align="center"><img src="docs/banner.gif" width="840" alt="A ginger pixel cat comes out of a portal and plays with the word PixelPet: it steals the dot of the i, a ball of wool, chases it over the letters and bats it back. Then it leaves through the next portal."></p>

A small pixel-art cat that lives on your desktop. It walks along the edges of your windows, jumps from one to the next,
hunts the pointer, naps in its house, nods to your music, and leaves you in peace when you need to focus.

| System | State |
| --- | --- |
| Linux, KDE Plasma 6 on Wayland | complete |
| macOS | works, some parts still to be tried; see `CLAUDE.md` |
| Windows 10 and 11 | first version, tried on Windows 10; see `CLAUDE.md` |

## Run

```bash
python3 pet.py
```

Linux needs PyQt6, numpy, and `parec`, `pacat` and `pactl` for sound; `python3-gi` with Atspi lets the cat see buttons and typing.
On a Mac, build the app: see below.

On Windows, with Python 3.13 or newer from python.org:

```bat
py -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python pet.py
```

`pythonw` instead of `python` starts it without a console window.

Starting it a second time opens the settings. They are also in the menu: right-click the cat or its tray icon.

Without Python: every successful run of the "Build" workflow on GitHub keeps `PixelPet.app` (Apple silicon) and a folder with
`PixelPet.exe` under its artifacts. Neither is signed by a known publisher, so macOS and Windows ask before the first start.

## On a Mac

You need Apple's command line tools (`xcode-select --install`) and Python 3.13 or newer, from python.org or with
`brew install python@3.13`. Then, in Terminal:

```bash
git clone https://github.com/b-simjoo/pixelpet.git
cd pixelpet
./build_mac.sh --install
```

This builds `PixelPet.app`, puts it into Applications and starts it. There is no Dock icon: the cat is on the screen and its
icon in the menu bar. Without `--install` the app stays in `dist/`. Tried on Apple silicon with macOS 27.

**Permissions.** The cat runs without any. Two things need one, and macOS asks for it:

- *Accessibility*, to move windows and to see buttons and typing: "Allow…" at the bottom of the settings, then switch PixelPet on
  in System Settings, Privacy & Security, Accessibility.
- *System audio recording*, to nod to your music: macOS asks when something plays; later it is under Privacy & Security, Screen & System Audio
  Recording. It needs macOS 14.2 or newer.

**Update.** Quit the cat (right-click it, then Quit), then `git pull` and `./build_mac.sh --install`. For macOS every build is a new
app, so it may want the permissions again. If PixelPet is switched on in the list but nothing happens, remove it there with "−" and
press "Allow…" once more.

**Downloaded instead of built.** macOS blocks the first start. Try to open it once, then press "Open Anyway" in System Settings,
Privacy & Security. An app you built yourself is not blocked.

**Remove.** Switch off "Start after login" in the settings, quit the cat, and delete `PixelPet.app` and `~/.config/pixelpet.json`.

**From source.** After a build, `.venv/bin/python pet.py` runs the cat without the app; moving windows, buttons, typing and music
work only in the app.

## With the cat

- **Pet** it with the wheel over it; it purrs, and in the end shows its belly. It enjoys that in its sleep, too.
- **Pick it up** by dragging. Drop it on its house and it stays in for a while.
- **Tease** it by waving the pointer nearby: it creeps up, pounces and hangs on. A click or a good shake makes it let go.
- **Click** twice for a somersault. Too many clicks, and it is offended.
- **Throw** the ball or a fish from its menu.

## Focus

Start it from the menu. The cat goes home and sleeps, and what you chose in the settings stops. When time is up it comes to you and
meows; click it, pet it or walk away, and the break begins. Put the cat back into its house to start the next round. The timer is
optional, and so is nearly everything else about it.

## Extensions

- **VS Code** (`vscode/`): the cat comes into the editor. `python3 vscode/build.py`, then
  `code --install-extension vscode/pixelpet.vsix`.
- **Firefox** (`firefox/`): the cat walks on web pages. `python3 firefox/install.py`, then load `firefox/manifest.json` in
  `about:debugging`. `python3 firefox/build.py` packs it for signing.

## Privacy

Everything stays on your computer. Music is listened to only for its beat, from what the computer plays, never the microphone. For
typing, only that something was typed and where the caret is; the text is read only when the cat may eat a word, which is off by
default. Password fields and terminals are left out. Web pages tell where their boxes are, never addresses, titles or text.

## Code

`pet.py` is the program, `brain.py` with its mixins the behaviour, `system/` everything that depends on the desktop. More in
`CLAUDE.md`. Tests: `python3 tests/run.py`. Settings are kept in `~/.config/pixelpet.json`.

## Licence

MIT, see `LICENSE`. The built programs contain PyQt6, which is under the GPL v3, so as a whole they are, too.
