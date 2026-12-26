# PixelPet

A small pixel-art cat opens a portal, jumps into your editor and sits on what you type.

![The cat sits on the line that is being typed](https://raw.githubusercontent.com/b-simjoo/pixelpet/main/docs/store/vscode.png)

**It needs the PixelPet program**, a free desktop cat for Windows, macOS and Linux:
[get it here](https://github.com/b-simjoo/pixelpet#install). The extension alone does nothing. When both run, 🐱 appears in the status bar.

- The cat comes now and then while you type, stays at the caret and leaves paw prints when it goes.
- Click 🐱 in the status bar, or run "PixelPet: Chase the cat out of the editor", and it goes away for a while.
- If you allow it in the cat's settings, it eats a word now and then. Undo brings it back. This is off until you turn it on, and never happens in files that
  look like they hold secrets.

## Settings

| Setting | |
| --- | --- |
| `pixelpet.enabled` | Let the cat come into the editor |
| `pixelpet.eatWords` | If the cat may eat words at all, let it do so here, too |

## Privacy

The extension talks only to the PixelPet program on your computer, over a local socket. It says that something was typed, never what, and
after a bite the one word that was eaten. Nothing is sent to the internet.

## Help

Problems and ideas: [GitHub issues](https://github.com/b-simjoo/pixelpet/issues). In a remote window the extension runs on your own computer, where the cat is.
