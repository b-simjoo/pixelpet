# The extensions in the stores

What to upload for Firefox and VS Code is in every [release](https://github.com/b-simjoo/pixelpet/releases/latest), the pictures are in this folder, and the texts are below.
Pictures: `python3 docs/store.py` draws `small.png`, `large.png` and, with the word `icons`, the icons.

## Chrome Web Store

Not done: the store wants a fee for a developer account. Until then people load the extension from the release, see the README. For the store:

[Dashboard](https://chrome.google.com/webstore/devconsole), "Add new item", `chrome/dist/pixelpet-VERSION.zip` from `python3 firefox/build.py chrome`. The one in the
releases is not for the store: it has a `"key"`.

**After the first upload, before "Submit for review":** the store gives the extension an ID of its own, and the pet lets in only IDs it knows. Copy the public key
from "Package", "View public key", into `"key"` in `chrome/manifest.json`, and put the ID first in `CHROME_IDS` in `browsers.py`. Then make a release: the
extension from the store works only with a PixelPet that knows its ID.

| Field | |
| --- | --- |
| Category | Fun |
| Language | English |
| Store icon | `firefox/icon-128.png` |
| Screenshots | `chrome-1-sits.png`, `chrome-2-film.png`, `chrome-3-portal.png`, `chrome-4-asks.png` |
| Small promo tile, marquee | `small.png`, `large.png` |
| Homepage | https://github.com/b-simjoo/pixelpet |
| Support | https://github.com/b-simjoo/pixelpet/issues |
| Privacy policy | https://github.com/b-simjoo/pixelpet/blob/main/PRIVACY.md |

**Description**

> A small pixel-art cat walks on your web pages. It sits on pictures and headings, scrolls along with you, lies down beside a video and watches it, and comes and
> goes through portals.
>
> IT NEEDS THE PIXELPET PROGRAM, a free, open-source desktop cat for Windows, macOS and Linux: https://github.com/b-simjoo/pixelpet#install
> The extension alone shows nothing.
>
> • Click the button in the toolbar to keep the cat out of a site, and again to let it back in.
> • Nothing leaves your computer. The extension tells only the PixelPet program where boxes are on the page, how far it is scrolled and whether a video plays. Never addresses,
> titles, text or what you type. Pages with a password or card field are left out.
> • It asks you first.
>
> The cat does more outside the browser: it walks on your windows, plays with a ball, nods to your music and keeps quiet while you focus.

**Single purpose**

> Lets the PixelPet desktop cat walk on web pages, by telling the PixelPet program on the same computer where boxes and playing videos are on the page in front.

**Permissions**

| | |
| --- | --- |
| `nativeMessaging` | To talk to the PixelPet program on the same computer, which draws the cat. The extension is of no use without it. |
| `storage` | Keeps the user's consent and the list of sites the user closed to the cat. |
| `alarms` | Once a minute, looks whether the PixelPet program is running by now. |
| `activeTab` | When the user clicks the toolbar button: which site is to be closed or opened to the cat. |
| Host permissions (content script on http and https) | The cat can walk on any page the user visits, so the positions of pictures, headings and videos are needed there. No text, address or title is read out. |

**Remote code:** no. **Data use:** tick "Website content" and "User activity" (positions of elements, scrolling), as they go to the program on the same computer; and all three
certifications.

**Test instructions**

> 1. Install PixelPet from https://github.com/b-simjoo/pixelpet/releases/latest (Windows: the setup.exe, no administrator needed) and start it. A cat appears on the desktop.
> 2. Install the extension and click "Let the cat in" on the page that opens.
> 3. Open any page with pictures. Within a few minutes the cat jumps onto one; drop it onto the page with the mouse to see it at once. Scroll: it moves with the page.
> No account is needed.

## Firefox Add-ons

[Submit](https://addons.mozilla.org/developers/addon/submit/distribution), "On this site", `pixelpet-firefox-VERSION-unsigned.xpi`. The
first time as a new add-on, later as a new version of it. `pixelpet@pixelpet.local` was a private version, signed only for its author; never delete an add-on there to start anew, because its ID is lost then.

| Field | |
| --- | --- |
| Summary | A small pixel-art cat walks on your web pages, scrolls along and watches videos with you. Needs the free PixelPet program for Windows, macOS or Linux. |
| Description | As for Chrome, without the line "It asks you first" |
| Category | Other |
| Requires non-free services or additional software | Yes |
| Screenshots | `firefox-1-sits.png`, `firefox-2-film.png`, `firefox-3-portal.png` |
| Licence | MIT |
| Privacy policy | The text of `PRIVACY.md` |
| Source code | Not needed, as the files are packed as they are; `python3 firefox/build.py source` makes an archive if they want it |

**Notes for reviewers**

> The add-on talks to a native program through firefox/host.py (https://github.com/b-simjoo/pixelpet). It sends only positions of elements, the scroll offset and the place of a
> playing video, hence websiteContent and websiteActivity in data_collection_permissions. To test: install PixelPet from the releases page, start it, open any page with pictures and drop the cat
> on it.

## Visual Studio Marketplace

[Publishers](https://marketplace.visualstudio.com/manage/publishers), "Create publisher" with the ID `pixelpet`. The ID must be `publisher` in `vscode/package.json`: if it is taken, change it there. Then
"New extension", "Visual Studio Code", `pixelpet-vscode-VERSION.vsix`. Everything else, texts and icon too, is in the file.

## New versions

A store takes every version number only once, even if the upload was deleted: raise it in `chrome/manifest.json` and `firefox/manifest.json` (they stay the same), or in `vscode/package.json` with a line in `CHANGELOG.md`.
