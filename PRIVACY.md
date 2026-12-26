# Privacy

This is about PixelPet, the program, and its extensions for Firefox, Chrome and VS Code. In short: nothing leaves your computer. There is no server, no
account, no statistics and no advertising.

## The extension for Firefox and Chrome

While a web page is in front, the extension tells the PixelPet program on the same computer:

- the positions and sizes of boxes on the page, such as pictures, headings, tables and buttons,
- how far the page is scrolled, and the size and place of the page in its window,
- whether a video is playing, and where on the page it is.

The cat uses this to walk on the page, scroll along and watch a video with you. The program keeps only the newest message in memory, writes none of it to
the disk and passes it on to nobody.

The extension never tells the address or title of a page, its text or pictures, or what you type. While a page shows a field for a
password, a card number or a one-time code, it tells nothing. It does not run in private windows.

Kept in the browser: the names of the sites you closed to the cat with the button in the toolbar, and in Chrome your answer to whether it may look at pages. They go away
when you remove the extension.

You decide: Chrome asks before the first page is looked at, and Firefox when the extension is installed. The button in the toolbar keeps the cat out of a site;
"Live in web pages" in the cat's settings, or removing the extension, ends it altogether.

## The extension for VS Code

It tells the PixelPet program on the same computer that something was typed, never what. If you allowed the cat to eat words, which is off by
default, it also tells the one word that was eaten, so that you can have it back; the program keeps the last one in memory only.

## The program

It sees where windows are, whether you are there, and, if you switch it on, where buttons and the text caret are. Music is listened to only for its beat, from
what the computer plays, never the microphone. Settings are kept in `~/.config/pixelpet.json`.

Limited use: what the Chrome extension receives is used only for what is described here, in line with the
[Chrome Web Store User Data Policy](https://developer.chrome.com/docs/webstore/program-policies/limited-use), including its Limited Use requirements.

Questions: [GitHub issues](https://github.com/b-simjoo/pixelpet/issues). Changes to this page are in its
[history](https://github.com/b-simjoo/pixelpet/commits/main/PRIVACY.md).
