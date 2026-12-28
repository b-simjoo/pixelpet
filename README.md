# PixelPet

<p align="center"><img src="docs/banner.gif" width="840" alt="A ginger pixel cat comes out of a portal and plays with the word PixelPet: it steals the dot of the i, a ball of wool, chases it over the letters and bats it back. Then it leaves through the next portal."></p>

A small pixel-art cat that lives on your desktop. It walks along the edges of your windows, jumps from one to the next,
hunts the pointer, naps in its house, nods to your music, and leaves you in peace when you need to focus.

| System | State |
| --- | --- |
| Linux, KDE Plasma 6 on Wayland | complete |
| macOS | works, some parts still to be tried; see `CLAUDE.md` |
| Windows 10 and 11 | first version, tried on Windows 10; see `CLAUDE.md` |

## What it does

Nearly all of it can be switched off in the settings, and much of it has a slider for how often or how much. "Show" beside a setting lets the cat do it at once.

### With you

<table>
<tr>
<td width="50%" valign="top"><img src="docs/petting.gif" width="100%" alt="The pointer strokes the cat, hearts rise, it lies down and rolls onto its back"><br><b>Pet it</b> with the wheel over it. It purrs, and in the end shows its belly.</td>
<td width="50%" valign="top"><img src="docs/hunt.gif" width="100%" alt="The cat crouches, jumps at the pointer, hangs from it and swings"><br><b>Tease it</b> by waving the pointer nearby: it creeps up, pounces and hangs on. A click or a good shake makes it let go.</td>
</tr>
<tr>
<td width="50%" valign="top"><img src="docs/carry.gif" width="100%" alt="The cat is carried by the scruff of its neck into its house and falls asleep there"><br><b>Pick it up</b> by dragging. Drop it on its house and it stays in for a while.</td>
<td width="50%" valign="top"><img src="docs/ball.gif" width="100%" alt="A ball of wool is thrown, the cat runs after it and brings it back"><br><b>Throw</b> the ball or a fish from its menu. It fetches the ball, and eats the fish. The ball may bounce off a window or button, or just miss it. After a good game the cat washes and takes a nap.</td>
</tr>
<tr>
<td width="50%" valign="top"><img src="docs/tricks.gif" width="100%" alt="The cat turns a somersault, then gets dizzy"><br><b>Click twice</b> for a somersault; too many clicks, and it is offended. Draw circles around it, and it gets dizzy.</td>
<td width="50%" valign="top"><img src="docs/music.gif" width="100%" alt="The cat wears headphones and nods beside a music player"><br><b>Play music.</b> It puts on headphones and nods to the beat.</td>
</tr>
<tr>
<td colspan="2" align="center"><img src="docs/hide.gif" width="50%" alt="The cat slips behind a window, peeps out at its sides and over its top, ducks when the pointer comes close, and is found by a click"><br><b>Play hide-and-seek.</b> Now and then it slips behind a window and peeps out at the edges. Come close and it ducks; a quick click finds it.</td>
</tr>
</table>

### On your desktop

<table>
<tr>
<td width="50%" valign="top"><img src="docs/windows.gif" width="100%" alt="The cat jumps from window to window and walks along their edges"><br><b>Lives on your windows.</b> It walks along their edges, takes aim, and jumps from one to the next.</td>
<td width="50%" valign="top"><img src="docs/portals.gif" width="100%" alt="The cat walks into a portal and comes out of another one on the window across"><br><b>Opens portals</b> when the way is long. Its eyes glow, and it walks through.</td>
</tr>
<tr>
<td width="50%" valign="top"><img src="docs/typing.gif" width="100%" alt="The cat sits beside a text window with a small keyboard and types along"><br><b>Types along</b> on a keyboard of its own while you write.</td>
<td width="50%" valign="top"><img src="docs/web.gif" width="100%" alt="The cat jumps between boxes of a web page and then watches the video in it"><br><b>Walks on web pages,</b> and lies down in front of a video. In Firefox and Chrome, with the extension below.</td>
</tr>
<tr>
<td width="50%" valign="top"><img src="docs/tug.gif" width="100%" alt="The cat pulls a window to the left, then back to the right"><br><b>Tugs at windows.</b> Off until you allow mischief in the settings. So is getting under the wheel: when you scroll, it comes under the pointer to be petted instead.</td>
<td width="50%" valign="top"><img src="docs/mess.gif" width="100%" alt="The cat fetches toys until the desktop is covered, then they are swept away"><br><b>Makes a mess</b> with its toys while you are away, if you allow it. The menu sweeps them up.</td>
</tr>
</table>

### By itself

<table>
<tr>
<td width="50%" valign="top"><img src="docs/washing.gif" width="100%" alt="The cat licks its paw, ear, chest, back, legs, belly and tail, turning every way"><br><b>Washes</b> all over: paw, ear, chest, back, legs, belly and tail.</td>
<td width="50%" valign="top"><img src="docs/sleep.gif" width="100%" alt="The cat turns round on the spot, lies down, sleeps with a night cap and enjoys being petted meanwhile"><br><b>Sleeps.</b> It turns round on the spot, curls up and watches you for a while first, and wears a cap at night. A sound makes it look up, music gets it on its feet. Petting does not wake it; three quick clicks do.</td>
</tr>
<tr>
<td width="50%" valign="top"><img src="docs/focus.gif" width="100%" alt="The cat sleeps in its house while somebody writes; at 10:25 it comes and calls"><br><b>Lets you focus.</b> It goes home and sleeps while you work, and calls you when it is time for a break.</td>
<td width="50%" valign="top"><img src="docs/looks.gif" width="100%" alt="The same cat in eight colours, from ginger to pink"><br><b>Looks as you like.</b> Eight ready-made cats, and a colour for every part.</td>
</tr>
</table>

The films show the real program on a made-up desktop: `docs/scenes.py`.

## Install

Take the newest file from [Releases](https://github.com/b-simjoo/pixelpet/releases/latest):

| System | File | |
| --- | --- | --- |
| Windows 10, 11 | `…-setup.exe` | needs no administrator; `…-windows-x64.zip` runs without installing |
| macOS, Apple silicon | `…-macos-arm64.zip` | macOS blocks the first start: see [On a Mac](#on-a-mac) |
| Debian 13, Ubuntu 24.04 or newer | `.deb` | `sudo apt install ./pixelpet_*.deb` |
| Fedora, openSUSE Tumbleweed | `.rpm` | `sudo dnf install ./pixelpet-*.rpm`, or `sudo zypper install --allow-unsigned-rpm ./pixelpet-*.rpm` |
| Arch | `.pkg.tar.zst` | `sudo pacman -U pixelpet-*.pkg.tar.zst` |
| Other Linux, x86-64 | `.AppImage` | `chmod +x PixelPet-*.AppImage`, then start it |

Nothing is signed by a known publisher, so Windows and macOS ask before the first start. On Windows: "More info", then "Run anyway".
On Linux the cat knows your windows only on KDE Plasma 6 with Wayland.

**New versions.** The cat asks GitHub once a day and tells you once when there is one. Under General in the settings you download the file that fits your
system, checked against GitHub's checksum, and are told how to install it. Nothing is downloaded by itself, and "Look for new versions" switches the asking off.
Version 2.0 does not have this yet.

Starting it a second time opens the settings. They are also in the menu: right-click the cat or its tray icon.

## Run from source

```bash
python3 pet.py
```

Linux needs Python 3.12, PyQt6, numpy, and `parec`, `pacat` and `pactl` for sound; `python3-gi` with Atspi lets the cat see buttons and typing.
On a Mac, build the app: see [On a Mac](#on-a-mac).

On Windows, with Python 3.13 or newer from python.org:

```bat
py -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python pet.py
```

`pythonw` instead of `python` starts it without a console window.

`python3 build_linux.py` makes the packages for Linux, `python build_windows.py --installer` the program and installer for Windows.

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

## Focus

Start it from the menu. The cat goes home and sleeps, and what you chose in the settings stops. When time is up it comes to you and
meows; click it, pet it or walk away, and the break begins. Put the cat back into its house to start the next round. The timer is
optional.

## Extensions

Each [release](https://github.com/b-simjoo/pixelpet/releases/latest) has them. They only talk to the cat, so it must be running.

- **VS Code**: the cat comes into the editor. `code --install-extension pixelpet-vscode-*.vsix`, or "Install from VSIX…" in the menu of the extensions.
- **Chrome** (Chromium, Edge and Brave should work, too): the cat walks on web pages. It is not in the Chrome Web Store, so:
  1. Unpack `pixelpet-chrome-*.zip` where the folder can stay: Chrome reads it from there at every start.
  2. Open `chrome://extensions`, switch on "Developer mode" and choose the folder `pixelpet-chrome` with "Load unpacked".
  3. The extension asks before it looks at a page: "Let the cat in". Reload pages that were open before.

  Chrome does not update it by itself: for a new version replace the files in the folder and press the round arrow at PixelPet in `chrome://extensions`.
- **Firefox**: the same. Until it is in Mozilla's store, load the `.xpi` in `about:debugging`; it stays until Firefox is closed.

The cat tells the browsers it finds where its helper is; after installing another browser, start it again. To build the extensions:
`python3 vscode/build.py`, `python3 firefox/build.py` and `python3 firefox/build.py chrome`. For the stores: `docs/store/README.md`.

## Privacy

Everything the cat sees and hears stays on your computer. The only thing it asks the internet is whether there is a new version, and you can switch that off. What the computer plays is listened to only for its beat and for when a sound begins, never the microphone. For
typing, only that something was typed and where the caret is; the text is read only when the cat may eat a word, which is off by
default. Password fields and terminals are left out. Web pages tell where their boxes are, never addresses, titles or text. More in
[PRIVACY.md](PRIVACY.md).

## Code

`pet.py` is the program, `brain.py` with its mixins the behaviour, `system/` everything that depends on the desktop. More in
`CLAUDE.md`. Tests: `python3 tests/run.py`. Settings are kept in `~/.config/pixelpet.json`.

## Licence

MIT, see `LICENSE`. The built programs contain PyQt6, which is under the GPL v3, so as a whole they are, too.
