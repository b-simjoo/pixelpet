// Passes what the page in front says on to the pet, through host.py.
"use strict";
const HOST = "io.github.pixelpet";
const pages = new Map();            // tab id -> port
let native = null, front = null, retry = null, wait = 5000, off = new Set();

const host = (url) => { try { return new URL(url).hostname; } catch { return ""; } };

function connect() {
    retry = null;
    native = browser.runtime.connectNative(HOST);
    const mine = native;
    native.onMessage.addListener((m) => {
        if (m.ready) { wait = 5000; again(); }
        else if (m.cmd === "paw" && front !== null && pages.has(front)) pages.get(front).postMessage(m);
    });
    native.onDisconnect.addListener(() => {
        if (native === mine) native = null;
        if (retry === null) retry = setTimeout(connect, wait);     // the pet is not running, or not installed yet
        wait = Math.min(wait * 2, 60000);
        badge();
    });
    badge();
}

function tell(message) {
    if (native) native.postMessage(message);
}

function again() {
    if (front !== null && pages.has(front)) pages.get(front).postMessage({ cmd: "again" });
    badge();
}

async function follow() {
    const [tab] = await browser.tabs.query({ active: true, lastFocusedWindow: true });
    const now = tab ? tab.id : null;
    if (now !== front) {
        front = now;
        tell({ gone: true });
    }
    again();
}

async function heard(port, m) {
    const tab = port.sender.tab;
    if (tab.id !== front) return;
    if (m.gone || off.has(host(port.sender.url))) return tell({ gone: true });
    const zoom = await browser.tabs.getZoom(tab.id);
    const all = (row, from = 0) => row.map((v, i) => i < from ? v : v * zoom);
    tell({ window: tab.windowId, view: all(m.view), outer: all(m.outer), scroll: m.scroll * zoom, boxes: m.boxes.map((b) => all(b, 1)), video: m.video && all(m.video) });
}

browser.runtime.onConnect.addListener((port) => {
    const id = port.sender.tab && port.sender.tab.id;
    if (id === undefined || port.sender.frameId !== 0) return;
    pages.set(id, port);
    port.onMessage.addListener((m) => heard(port, m));
    port.onDisconnect.addListener(() => {
        if (pages.get(id) === port) pages.delete(id);
        if (id === front) tell({ gone: true });
    });
    follow();
});
browser.tabs.onActivated.addListener(follow);
browser.tabs.onZoomChange.addListener(again);
browser.windows.onFocusChanged.addListener((id) => { if (id !== browser.windows.WINDOW_ID_NONE) follow(); });

// the button: not on this site
browser.browserAction.onClicked.addListener(async (tab) => {
    const site = host(tab.url);
    if (!site) return;
    off.has(site) ? off.delete(site) : off.add(site);
    await browser.storage.local.set({ off: [...off] });
    if (off.has(site)) tell({ gone: true });
    again();
});

async function badge() {
    const [tab] = await browser.tabs.query({ active: true, lastFocusedWindow: true });
    const stopped = tab && off.has(host(tab.url));
    browser.browserAction.setBadgeText({ text: stopped ? "✕" : native ? "" : "…" });
    browser.browserAction.setTitle({ title: stopped ? "The cat stays off this site (click to let it in)"
        : native ? "The cat may come to this site (click to keep it out)" : "Not connected to the cat" });
}

browser.storage.local.get({ off: [] }).then((s) => { off = new Set(s.off); connect(); follow(); });
