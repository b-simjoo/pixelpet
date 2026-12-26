// Passes what the page in front says on to the pet, through host.py. The same file serves Firefox (a background page that stays)
// and Chrome (a service worker that is ended when it has nothing to do, and started again by an event).
"use strict";
const B = globalThis.browser ?? globalThis.chrome;
const CHROME = B.runtime.getManifest().manifest_version === 3;
const HOST = "io.github.pixelpet", HOME = "https://github.com/b-simjoo/pixelpet#install";
const BUTTON = B.action ?? B.browserAction;
const pages = new Map();            // tab id -> port
let native = null, joined = false, front = null, retry = null, wait = 5000, off = new Set(), agreed = false;

const host = (url) => { try { return new URL(url).hostname; } catch { return ""; } };
const site = (tab) => tab ? host(pages.get(tab.id)?.sender.url ?? tab.url) : "";

function connect() {
    retry = null;
    if (native || !agreed) return;
    native = B.runtime.connectNative(HOST);
    const mine = native;
    native.onMessage.addListener((m) => {
        if (m.ready) { wait = 5000; joined = true; follow(); }
    });
    native.onDisconnect.addListener(() => {
        void B.runtime.lastError;                                  // Chrome complains when nobody looks
        if (native === mine) native = null, joined = false;
        if (retry === null) retry = setTimeout(connect, wait);     // the pet is not running, or not installed yet
        wait = Math.min(wait * 2, 60000);
        badge();
    });
    badge();
}

function tell(message) {
    if (native) native.postMessage(message);
}

async function again() {
    const id = front;
    badge();
    if (id === null || !agreed) return;
    // a page lost its way to us when Chrome ended this worker, and an old page may have none yet
    if (!pages.has(id)) return B.tabs.sendMessage(id, { cmd: "hello" }, { frameId: 0 }).catch(() => { });
    const zoom = await B.tabs.getZoom(id).catch(() => 1);
    pages.get(id)?.postMessage({ cmd: "again", zoom });
}

async function follow() {
    await ready;
    const [tab] = await B.tabs.query({ active: true, lastFocusedWindow: true });
    const now = tab ? tab.id : null;
    if (now !== front) {
        front = now;
        tell({ gone: true });
    }
    again();
}

async function heard(port, m) {
    await ready;
    const tab = port.sender.tab;
    if (tab.id !== front || !agreed) return;
    if (m.gone || off.has(host(port.sender.url))) return tell({ gone: true });
    const zoom = await B.tabs.getZoom(tab.id);
    const all = (row, from = 0) => row.map((v, i) => i < from ? v : v * zoom);
    // Chrome gives the size of its window, and with it the corner of the page, in the pixels of the desktop
    const view = CHROME ? [...m.view.slice(0, 2), ...all(m.view.slice(2))] : all(m.view);
    tell({ window: tab.windowId, view, outer: CHROME ? m.outer : all(m.outer), scroll: m.scroll * zoom,
           boxes: m.boxes.map((b) => all(b, 1)), video: m.video && all(m.video) });
}

B.runtime.onConnect.addListener((port) => {
    const id = port.sender.tab && port.sender.tab.id;
    if (id === undefined || port.sender.frameId !== 0 || port.name !== "page") return;
    pages.set(id, port);
    port.onMessage.addListener((m) => heard(port, m));
    port.onDisconnect.addListener(() => {
        void B.runtime.lastError;
        if (pages.get(id) === port) pages.delete(id);
        if (id === front) tell({ gone: true });
    });
    follow();
});
B.tabs.onActivated.addListener(follow);
B.tabs.onZoomChange.addListener(again);
B.windows.onFocusChanged.addListener((id) => { if (id !== B.windows.WINDOW_ID_NONE) follow(); });

// the button: not on this site. As long as there is no cat it shows where to get one
BUTTON.onClicked.addListener(async (tab) => {
    await ready;
    if (!agreed) return welcome();
    if (!joined) return B.tabs.create({ url: HOME });
    const name = site(tab);
    if (!name) return;
    off.has(name) ? off.delete(name) : off.add(name);
    await B.storage.local.set({ off: [...off] });
    if (off.has(name)) tell({ gone: true });
    again();
});

async function badge() {
    const [tab] = await B.tabs.query({ active: true, lastFocusedWindow: true });
    const stopped = off.has(site(tab));
    BUTTON.setBadgeText({ text: !agreed ? "?" : stopped ? "✕" : joined ? "" : "…" });
    BUTTON.setTitle({ title: !agreed ? "PixelPet waits for your answer (click)"
        : stopped ? "The cat stays off this site (click to let it in)"
        : joined ? "The cat may come to this site (click to keep it out)" : "The cat is not running (click to get PixelPet)" });
}

// --- what the user agreed to: Firefox asks when it installs the extension, for Chrome welcome.html does ---------------
function welcome() { B.tabs.create({ url: B.runtime.getURL("welcome.html") }); }

if (CHROME) {
    B.runtime.onInstalled.addListener(async () => { await ready; if (!agreed) welcome(); });
    B.storage.onChanged.addListener((changes) => {
        if (!changes.agreed) return;
        agreed = changes.agreed.newValue === true;
        if (agreed) { connect(); follow(); return; }
        for (const port of pages.values()) port.disconnect();      // and the pages stop looking
        pages.clear();
        if (native) native.disconnect();
        native = null, joined = false;
        badge();
    });
    B.alarms.create("connect", { periodInMinutes: 1 });            // starts this worker again to look for the cat
    B.alarms.onAlarm.addListener(async () => { await ready; if (retry === null) connect(); });
}

const ready = B.storage.local.get({ off: [], agreed: !CHROME }).then((s) => { off = new Set(s.off); agreed = s.agreed === true; });
ready.then(() => { connect(); follow(); });
