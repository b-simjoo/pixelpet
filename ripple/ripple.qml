// Runs inside KWin as a declarative script. When the pet opens a portal (or knocks on something),
// a small click-through window appears there and shows the live picture below it, bent.
// The user's own windows are never touched: they keep drawing and taking input as usual.
import QtQml
import QtQuick
import QtQuick.Window
import Qt5Compat.GraphicalEffects
import org.kde.kwin as KWin

QtObject {
    id: root

    // window size -> film; sizes and times must match portal.py and make.py
    readonly property var films: ({
        178: { map: "portal.png", light: "light.png", frames: 51, life: 1700 },
        122: { map: "knock.png", light: "", frames: 14, life: 450 }
    })
    property int next: 0

    function ours(w) {
        return !w.managed && /pixelpet/i.test(w.resourceClass + " " + w.resourceName + " " + w.caption);
    }

    /** Windows in this square, bottom first: those seen directly, and what may shine through a see-through one. */
    function below(x, y, size) {
        const list = KWin.Workspace.stackingOrder, seen = [], behind = [];
        let covers = 0;
        for (let i = list.length - 1; i >= 0 && covers < 2; i--) {
            const w = list[i], g = w.frameGeometry;
            if (!w.managed || w.minimized || w.hidden || w.deleted || w.caption === "PixelPet ripple") continue;
            if (w.desktops.length && w.desktops.indexOf(KWin.Workspace.currentDesktop) < 0) continue;
            if (w.activities.length && w.activities.indexOf(KWin.Workspace.currentActivity) < 0) continue;
            if (g.x >= x + size || g.y >= y + size || g.x + g.width <= x || g.y + g.height <= y) continue;
            (covers ? behind : seen).unshift(w);
            if (g.x <= x && g.y <= y && g.x + g.width >= x + size && g.y + g.height >= y + size) covers++;
        }
        return { seen: seen, behind: behind };
    }

    readonly property Connections watcher: Connections {
        target: KWin.Workspace
        function onWindowAdded(w) {
            const g = w.frameGeometry;
            if (g.width !== g.height || !root.films[g.width] || !root.ours(w)) return;
            const lens = lenses.objectAt(root.next++ % lenses.count);
            lens.play(g.x, g.y, g.width);
        }
    }

    // not Items: a Window inside an Item without a window of its own would never show
    readonly property Instantiator lenses: Instantiator {
        model: 3

        QtObject {
            id: lens
            property var film: root.films[178]
            property var windows: ({ seen: [], behind: [] })
            property int size: 178
            property real progress: 0
            readonly property int frame: Math.min(film.frames - 1, Math.floor(progress * film.frames))
            readonly property int cells: Math.ceil(size / 4)

            function play(x, y, s) {
                run.stop();
                view.visible = false;
                size = s;
                film = root.films[s];
                view.x = x;
                view.y = y;
                progress = 0;
                windows = root.below(x, y, s);
                view.visible = true;
                run.duration = film.life;
                run.start();
            }

            readonly property NumberAnimation run: NumberAnimation {
                target: lens
                property: "progress"
                from: 0
                to: 1
                onFinished: {
                    view.visible = false;
                    lens.windows = { seen: [], behind: [] };   // lets go of the thumbnails
                }
            }

            readonly property Window view: Window {
                id: view
                title: "PixelPet ripple"
                width: lens.size
                height: lens.size
                visible: false
                color: "transparent"
                flags: Qt.BypassWindowManagerHint | Qt.FramelessWindowHint | Qt.WindowTransparentForInput
                       | Qt.WindowDoesNotAcceptFocus | Qt.WindowStaysOnTopHint

                Item {
                    id: picture
                    x: -2; y: -2          // Displace darkens the outermost pixels: keep them out of sight
                    width: lens.size + 4
                    height: lens.size + 4
                    clip: true
                    visible: false
                    layer.enabled: true
                    Item {
                        id: behind
                        anchors.fill: parent
                        visible: false
                        layer.enabled: true
                        Repeater {
                            model: lens.windows.behind
                            KWin.WindowThumbnail {
                                required property var modelData
                                wId: modelData.internalId
                                x: modelData.frameGeometry.x - view.x + 2
                                y: modelData.frameGeometry.y - view.y + 2
                                width: modelData.frameGeometry.width
                                height: modelData.frameGeometry.height
                            }
                        }
                    }
                    FastBlur {   // as KWin does behind see-through windows
                        anchors.fill: parent
                        source: behind
                        radius: 48
                    }
                    Repeater {
                        model: lens.windows.seen
                        KWin.WindowThumbnail {
                            required property var modelData
                            wId: modelData.internalId
                            x: modelData.frameGeometry.x - view.x + 2
                            y: modelData.frameGeometry.y - view.y + 2
                            width: modelData.frameGeometry.width
                            height: modelData.frameGeometry.height
                        }
                    }
                }

                Item {
                    id: map
                    width: lens.cells * 4
                    height: width
                    clip: true
                    visible: false
                    layer.enabled: true
                    layer.smooth: false
                    Image {
                        source: lens.film.map
                        smooth: false
                        width: lens.film.frames * map.width
                        height: map.height
                        x: -lens.frame * map.width
                    }
                }

                Item {
                    id: bentPicture
                    anchors.fill: parent
                    visible: false
                    layer.enabled: true

                    Displace {
                        anchors.fill: parent
                        anchors.margins: -2
                        source: picture
                        displacementSource: map
                        displacement: 100 / lens.size
                    }

                    Item {
                        anchors.fill: parent
                        clip: true
                        visible: lens.film.light !== ""
                        Image {
                            source: lens.film.light
                            smooth: false
                            width: lens.film.frames * map.width
                            height: map.height
                            x: -lens.frame * map.width
                        }
                    }
                }

                Image {
                    id: rim
                    anchors.fill: parent
                    source: "mask.png"
                    visible: false
                }

                OpacityMask {
                    anchors.fill: parent
                    source: bentPicture
                    maskSource: rim
                }
            }
        }
    }
}
