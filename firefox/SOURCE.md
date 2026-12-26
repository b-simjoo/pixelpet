# PixelPet VERSION for Firefox: source code

The add-on is plain JavaScript. Nothing is minified, bundled, transpiled or generated, and there are no third-party libraries.
The files in the .xpi are the files in `firefox/` as they are.

## Build

Needs Python 3.9 or newer, on any system, and nothing else (no Node, no packages, no network):

    python3 firefox/build.py

This writes `firefox/dist/pixelpet-VERSION.xpi`. It only packs these files into a zip:

- `manifest.json` (written out again as JSON, the same content)
- `background.js`: passes what the page in front says on to the native program
- `page.js`: the content script, finds the positions of boxes and playing videos
- `icon-16.png`, `icon-32.png`, `icon-48.png`, `icon-128.png`

`background.js` and `page.js` also serve Chrome, so a few lines ask which browser it is. The Chrome files are not part of this add-on.

## Not in the add-on, here for reference

- `firefox/host.py`: the native messaging host, passes messages to the PixelPet program over a local socket
- `browsers.py`, `firefox/install.py`: write the native messaging manifest, for this add-on (`pixelpet@b-simjoo.github.io`) and an older private one of the same author
- `web.py`: the end of it in the program, shows what is done with the messages
- `PRIVACY.md`: the privacy policy

The whole program: https://github.com/b-simjoo/pixelpet
