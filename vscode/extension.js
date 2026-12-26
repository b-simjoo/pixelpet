// The editor side of PixelPet. The cat is drawn with decorations right at the caret.
// Talks to pet.py over a local socket. Sent: "someone is typing" and, after a bite, the eaten word.
"use strict";
const vscode = require("vscode");
const net = require("net");
const path = require("path");

const SOCKET = path.join(process.env.XDG_RUNTIME_DIR || "/tmp", "pixelpet.sock");
const SECRET = /(^|[\\/])\.env|\.(pem|key|crt|p12|kdbx)$|secret|credential|password/i;
const CAT = 52, GATE = 88;   // picture sizes in pixels, see EditorLink in pet.py

let socket = null, retry = null, buffer = "", lastSent = 0;
let status, frames = null, editor = null, pose = "sit", tick = 0, timer = null;
let shown = [], wobbling = null, busy = false, script = null;
const types = new Map();

const settings = () => vscode.workspace.getConfiguration("pixelpet");
const here = () => editor !== null;

function send(message) {
    if (socket && !socket.destroyed) socket.write(JSON.stringify(message) + "\n");
}

function connect() {
    retry = null;
    const s = net.createConnection(SOCKET);
    s.on("connect", () => { socket = s; buffer = ""; showStatus(); });
    s.on("data", (data) => {
        buffer += data;
        const lines = buffer.split("\n");
        buffer = lines.pop();
        for (const line of lines) if (line) command(JSON.parse(line));
    });
    s.on("error", () => { });
    s.on("close", () => {
        if (socket === s) socket = null;
        gone();
        if (retry === null) retry = setTimeout(connect, 5000);
    });
}

function command(m) {
    if (m.cmd === "enter") enter(m.frames);
    else if (m.cmd === "leave") leave();
    else if (m.cmd === "eat") eat();
    else if (m.cmd === "paw") paw();
}

function showStatus() {
    if (!status) return;
    status.text = here() ? "🐱 Shoo!" : "🐱";
    status.tooltip = here() ? "Chase the cat out of the editor" : "PixelPet is connected";
    socket ? status.show() : status.hide();
}

// --- drawing -------------------------------------------------------------------
function lineHeight() {
    const c = vscode.workspace.getConfiguration("editor", editor.document);
    const size = c.get("fontSize", 14), h = c.get("lineHeight", 0);
    return h === 0 ? Math.round(size * 1.35) : h < 8 ? Math.round(h * size) : h;
}

function picture(uri, size, left, top, z) {
    const key = [uri, left, top].join("|");
    if (!types.has(key)) {
        const css = `none; position:absolute; z-index:${z}; pointer-events:none; width:${size}px; ` +
            `height:${size}px; margin-left:${left}px; margin-top:${top}px; image-rendering:pixelated; ` +
            `background:url("${uri}") no-repeat`;
        types.set(key, vscode.window.createTextEditorDecorationType({
            before: { contentText: "​", textDecoration: css },
            rangeBehavior: vscode.DecorationRangeBehavior.ClosedClosed,
        }));
    }
    return types.get(key);
}

function draw(cat, gate) {
    if (!editor) return;
    const at = editor.selection.active, h = lineHeight();
    const spot = [new vscode.Range(at, at)];
    // near the top there is no room above the line: hang below it instead
    const top = editor.visibleRanges.some((r) => r.contains(at) && at.line - r.start.line < 2);
    const y = top ? 0 : h + 6 - CAT, next = [];
    if (gate) next.push(picture(gate, GATE, -52, y - 18, 40));
    if (cat) next.push(picture(cat, CAT, -34, y, 41));
    for (const t of next) editor.setDecorations(t, spot);
    for (const t of shown) if (!next.includes(t)) editor.setDecorations(t, []);
    shown = next;
}

function frame() {
    tick++;
    if (script) {
        const step = script.shift();
        if (step) return draw(step.cat, step.gate);
        const done = frame.done;
        script = frame.done = null;
        if (done) return done();
    }
    const set = frames[pose];
    draw(set[(tick >> (pose === "sit" ? 2 : 1)) % set.length]);
}

function play(steps, done) { script = steps; frame.done = done; }

function strike(name, ms) {
    pose = name;
    setTimeout(() => { if (pose === name) pose = "sit"; }, ms);
}

// --- coming and going --------------------------------------------------------------
function enter(pictures) {
    const active = vscode.window.activeTextEditor;
    if (!active || !settings().get("enabled")) return send({ shoo: true });
    gone();
    frames = pictures;
    editor = active;
    pose = "sit";
    const g = frames.portal;
    play(g.map((gate, i) => ({ gate, cat: i > g.length / 2 ? frames.happy[0] : null })));
    timer = setInterval(frame, 110);
    showStatus();
}

function leave() {
    if (!here() || frame.leaving) return;
    frame.leaving = true;
    const g = frames.portal;
    play(g.map((gate, i) => ({ gate, cat: i < g.length / 2 ? frames.happy[0] : null })), () => {
        prints(editor);
        gone();
    });
}

function gone() {
    if (timer) clearInterval(timer);
    timer = script = frame.done = null;
    frame.leaving = false;
    for (const t of types.values()) t.dispose();
    types.clear();
    shown = [];
    if (wobbling) wobbling();
    editor = null;
    showStatus();
}

/** Paw prints that fade away. */
function prints(ed) {
    const line = ed.selection.active.line;
    const type = vscode.window.createTextEditorDecorationType({
        after: { contentText: "  🐾", textDecoration: "none; opacity:0.55; pointer-events:none" },
    });
    const lines = [1, 2, 3].map((d) => line + d).filter((n) => n < ed.document.lineCount);
    ed.setDecorations(type, lines.map((n) => ed.document.lineAt(n).range));
    setTimeout(() => type.dispose(), 4000);
}

// --- pranks ------------------------------------------------------------------------
/** Knock a word near the caret askew for a moment. Only the picture moves, not the text. */
function paw() {
    if (!here() || script || wobbling) return;
    const doc = editor.document, line = editor.selection.active.line, words = [];
    for (let n = Math.max(0, line - 3); n <= Math.min(doc.lineCount - 1, line + 3); n++) {
        for (const m of doc.lineAt(n).text.matchAll(/[\p{L}\p{N}_]{3,}/gu))
            words.push(new vscode.Range(n, m.index, n, m.index + m[0].length));
    }
    if (!words.length) return;
    const target = [words[Math.floor(Math.random() * words.length)]], ed = editor;
    const kinds = [[9, 4], [-7, 6], [5, 3], [-3, 1]].map(([turn, drop]) =>
        vscode.window.createTextEditorDecorationType({
            textDecoration: `none; display:inline-block; transform:rotate(${turn}deg) translateY(${drop}px)`,
        }));
    strike("paw", 900);
    let i = 0;
    const step = () => {
        if (i) ed.setDecorations(kinds[i - 1], []);
        if (i === kinds.length) return wobbling();
        ed.setDecorations(kinds[i++], target);
    };
    const clock = setInterval(step, 260);
    wobbling = () => { clearInterval(clock); kinds.forEach((k) => k.dispose()); wobbling = null; };
    step();
}

/** Delete the last finished word on the line. One undo brings it back. */
async function eat() {
    if (!here() || script || !settings().get("eatWords") || SECRET.test(editor.document.fileName)) return;
    const ed = editor;
    for (let attempt = 0; attempt < 3; attempt++) {  // fails when a key arrives at the same moment
        const at = ed.selection.active;
        const before = ed.document.lineAt(at.line).text.slice(0, at.character);
        let words = [...before.matchAll(/\S+/g)];
        if (/\S$/.test(before)) words = words.slice(0, -1);
        const word = words.pop();
        if (!word || word[0].length < 2 || word[0].length > 30 || !/[\p{L}\p{N}]/u.test(word[0])) return;
        const range = new vscode.Range(at.line, word.index, at.line, word.index + word[0].length);
        busy = true;
        const done = await ed.edit((e) => e.delete(range), { undoStopBefore: true, undoStopAfter: true });
        busy = false;
        if (done) {
            strike("chew", 1600);
            send({ ate: word[0] });
            vscode.window.setStatusBarMessage(`🐱 The cat ate “${word[0]}” on line ${at.line + 1}! (Undo brings it back)`, 15000);
            return;
        }
    }
}

// --- noticing typing ------------------------------------------------------------------
function changed(e) {
    const active = vscode.window.activeTextEditor;
    if (busy || !socket || !active || e.document !== active.document || e.reason !== undefined) return;
    if (!["file", "untitled", "vscode-remote"].includes(e.document.uri.scheme)) return;
    if (!settings().get("enabled")) return;
    // a few characters at a time is typing; more is pasting or a tool at work
    if (!e.contentChanges.some((c) => c.text.length >= 1 && c.text.length <= 3)) return;
    const now = Date.now();
    if (now - lastSent > 60) { lastSent = now; send({ typing: true }); }
}

function activate(context) {
    status = vscode.window.createStatusBarItem(vscode.StatusBarAlignment.Right, 0);
    status.command = "pixelpet.shoo";
    context.subscriptions.push(
        status,
        vscode.commands.registerCommand("pixelpet.shoo", () => { if (here()) send({ shoo: true }); }),
        vscode.workspace.onDidChangeTextDocument(changed),
        vscode.window.onDidChangeTextEditorSelection((e) => {
            if (e.textEditor === editor && !script && frames) draw(frames[pose][0]);
        }),
        vscode.window.onDidChangeActiveTextEditor((e) => { if (here() && e !== editor) send({ shoo: true }); }),
        vscode.workspace.onDidChangeConfiguration(() => {
            if (here() && !settings().get("enabled")) send({ shoo: true });
        }));
    connect();
    return { state: () => ({ connected: socket !== null, here: here(), pose }) };  // for tests
}

function deactivate() {
    gone();
    if (retry) clearTimeout(retry);
    retry = 0;
    if (socket) socket.destroy();
}

module.exports = { activate, deactivate };
