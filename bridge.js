// Runs inside KWin. Sends window geometry to the pet; its reply may carry window nudges.
var SERVICE = "io.github.pixelpet", last = "", lastSent = 0, lastReply = Date.now();

function rect(g) { return [Math.round(g.x), Math.round(g.y), Math.round(g.width), Math.round(g.height)]; }

function snapshot() {
    var wins = [], list = workspace.stackingOrder;
    for (var i = 0; i < list.length; i++) {
        var c = list[i];
        if (!(c.normalWindow || c.dialog || c.dock || c.notification || c.criticalNotification)) continue;
        if (c.caption === "PixelPet ripple") continue;
        if (c.minimized || c.hidden || c.deleted) continue;
        if (!c.onAllDesktops && c.desktops.indexOf(workspace.currentDesktop) < 0) continue;
        if (c.activities.length && c.activities.indexOf(workspace.currentActivity) < 0) continue;
        wins.push({
            id: "" + c.internalId, pid: c.pid, app: "" + c.resourceClass, g: rect(c.frameGeometry), cg: rect(c.clientGeometry),
            kind: c.dock ? "dock" : (c.notification || c.criticalNotification) ? "note" : "win",
            full: c.fullScreen, active: c.active, max: c.maximizeMode === 3 && !c.fullScreen, movable: c.moveable && c.maximizeMode === 0 && !c.fullScreen && !c.tile
        });
    }
    return {
        w: wins,
        s: workspace.screens.map(function (s) { return rect(s.geometry); }),
        c: [Math.round(workspace.cursorPos.x), Math.round(workspace.cursorPos.y)]
    };
}

function apply(reply) {
    lastReply = Date.now();
    if (!reply) return;
    var cmd = JSON.parse(reply), list = workspace.stackingOrder;
    if (cmd.tick && timer.interval !== cmd.tick) timer.interval = cmd.tick;
    if (!cmd.id) return;
    for (var i = 0; i < list.length; i++) {
        var c = list[i];
        if ("" + c.internalId !== cmd.id || !c.moveable || c.move || c.resize) continue;
        var g = c.frameGeometry;
        if (cmd.restore) { c.setMaximize(false, false); continue; }
        c.frameGeometry = { x: g.x + (cmd.dx || 0), y: g.y + (cmd.dy || 0), width: g.width, height: g.height };
    }
}

var timer = new QTimer();
timer.interval = 50;
timer.timeout.connect(function () {
    var now = Date.now();
    if (now - lastReply > 6000) { timer.stop(); return; }  // the pet is gone
    var s = JSON.stringify(snapshot());
    if (s === last && now - lastSent < (timer.interval < 50 ? 30 : 400)) return;
    last = s; lastSent = now;
    callDBus(SERVICE, "/pet", SERVICE, "report", s, apply);
});
timer.start();
