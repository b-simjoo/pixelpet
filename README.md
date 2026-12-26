# PixelPet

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
On a Mac: `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt && .venv/bin/python pet.py`, or build the app with
`build_mac.py`.

On Windows, with Python 3.13 or newer from python.org:

```bat
py -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python pet.py
```

`pythonw` instead of `python` starts it without a console window.

Starting it a second time opens the settings. They are also in the menu: right-click the cat or its tray icon.

Without Python: every run of the "Build" workflow on GitHub keeps `PixelPet.app` (Apple silicon) and a folder with `PixelPet.exe`
under its artifacts. Neither is signed by a known publisher, so macOS and Windows ask before the first start.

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
