// Runs in every page: says where there is something to sit on. Never reads or sends text, titles or addresses.
"use strict";
const B = globalThis.browser ?? globalThis.chrome;
const THINGS = "img, picture, video, canvas, h1, h2, h3, button, input, select, textarea, nav, aside, table, pre, " +
    "blockquote, figure, [role=button], [role=article]";
const PRIVATE = "input[type=password], input[autocomplete^=cc-], input[autocomplete=one-time-code]";
const MOST = 60, OFTEN = 40, SELDOM = 1000;      // milliseconds
const ids = new WeakMap();
let zoom = 1, corner = [0, 0];                    // Chrome does not say where the page is in its window: the pointer does
let next = 1, things = [], looked = -1e9, last = "", sent = 0, waiting = null, timer = null, port = null, asked = false;

function number(el) {
    if (!ids.has(el)) ids.set(el, next++);
    return ids.get(el);
}

const seen = (r) => r.width > 0 && r.height > 0 && r.bottom > 0 && r.top < innerHeight && r.right > 0 && r.left < innerWidth;

function secret() {
    return [...document.querySelectorAll(PRIVATE)].some((el) => seen(el.getBoundingClientRect()));
}

function playing() {
    let best = null;
    for (const v of document.querySelectorAll("video")) {
        const r = v.getBoundingClientRect();
        if (v.paused || v.ended || v.readyState < 2 || r.width < 240 || r.height < 130) continue;
        if (r.top < -r.height / 3 || r.bottom > innerHeight + r.height / 3 || !seen(r)) continue;
        if (!best || r.width > best[2]) best = [r.left, r.top, r.width, r.height];
    }
    return best;
}

function boxes() {
    const now = performance.now();
    if (now - looked > 2000) {
        looked = now;
        things = [...document.querySelectorAll(THINGS)].slice(0, 3000);
    }
    const out = [];
    for (const el of things) {
        const r = el.getBoundingClientRect();
        if (r.width < 48 || r.height < 14 || r.top < 0 || r.top > innerHeight - 20 || r.left < 0 || r.right > innerWidth + 1) continue;
        if (out.some((b) => Math.abs(b[2] - r.top) < 6 && b[1] <= r.left + 2 && b[1] + b[3] >= r.right - 2)) continue;
        const top = document.elementFromPoint(r.left + r.width / 2, r.top + 3);     // hidden, or under a menu?
        if (!top || !(el.contains(top) || top.contains(el))) continue;
        out.push([number(el), r.left, r.top, r.width, r.height]);
        if (out.length >= MOST) break;
    }
    return out;
}

function look() {
    waiting = null;
    if (!port || !asked || document.hidden) return;
    const m = secret() ? { gone: true } : {
        // the page's corner inside the browser window: in the page's own pixels, but for Chrome in those of the desktop
        view: [...("mozInnerScreenX" in window ? [mozInnerScreenX - screenX, mozInnerScreenY - screenY] : corner), innerWidth, innerHeight],
        outer: [outerWidth, outerHeight], scroll: scrollY,
        boxes: boxes(), video: playing(),
    };
    const round = JSON.stringify(m, (k, v) => typeof v === "number" ? Math.round(v) : v);
    if (round === last) return;
    last = round;
    sent = performance.now();
    port.postMessage(m);
}

function soon() {
    if (waiting === null) waiting = setTimeout(look, Math.max(0, OFTEN - (performance.now() - sent)));
}

function pointed(e) {
    const now = [e.screenX - screenX - e.clientX * zoom, e.screenY - screenY - e.clientY * zoom];
    if (now.some((v, i) => Math.abs(v - corner[i]) > 2)) { corner = now.map((v) => Math.max(0, v)); soon(); }
}

function start() {
    if (port) return;
    port = B.runtime.connect({ name: "page" });
    port.onMessage.addListener((m) => {
        if (m.cmd !== "again") return;
        if (!asked) timer = setInterval(look, SELDOM);       // nothing is looked at before it is wanted
        asked = true;
        zoom = m.zoom || 1;
        last = "";
        look();
    });
    port.onDisconnect.addListener(() => { void B.runtime.lastError; port = null; asked = false; clearInterval(timer); });
}

function listen() {
    addEventListener("scroll", soon, { passive: true, capture: true });
    addEventListener("resize", soon, { passive: true });
    for (const what of ["play", "pause", "ended"]) document.addEventListener(what, soon, true);
    document.addEventListener("visibilitychange", soon);
    if (!("mozInnerScreenX" in window)) addEventListener("pointermove", pointed, { passive: true, capture: true });
    B.runtime.onMessage.addListener((m) => { if (m.cmd === "hello") start(); });
}
listen();
start();
