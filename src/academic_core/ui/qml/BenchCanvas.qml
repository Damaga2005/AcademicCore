// SPDX-License-Identifier: MIT
// El esquema: pinta los trazos que calcula `circuit_scene` y pasa los clics al puente en pasos de rejilla.
import QtQuick
import QtQuick.Controls.Basic

Rectangle {
    id: root
    property real zoom: 1
    property var box: bench.drawing
    property bool dragging: false
    property var under: ({"tip": "", "line": []})
    property bool keyed: false              // se está señalando con las flechas
    property point cell: Qt.point(0, 0)     // dónde, en pasos de rejilla
    readonly property var now: bench.drawing
    readonly property bool drawing: bench.circuit.tool !== "sel"
    onNowChanged: { if (!dragging) box = now; over.requestPaint() }
    Connections { target: Theme; function onValueChanged() { over.requestPaint() } }
    implicitHeight: Math.max(250, Math.min(520, box.h * Math.min(1.25, (width - 16) / box.w) + 16))
    radius: 10
    color: Theme.card
    border.width: keys.activeFocus ? 2 : 1
    border.color: keys.activeFocus ? Theme.accent : Theme.hairline
    function step(dx, dy) {
        const G = now.step
        if (!keyed) { cell = Qt.point(Math.round((box.x + box.w / 2) / G), Math.round((box.y + box.h / 2) / G)); keyed = true }
        else cell = Qt.point(Math.max(Math.ceil(page.gx(0)), Math.min(Math.floor(page.gx(page.width)), cell.x + dx)), Math.max(Math.ceil(page.gy(0)), Math.min(Math.floor(page.gy(page.height)), cell.y + dy)))
        look()
        const x = page.ox + cell.x * G * page.k, y = page.oy + cell.y * G * page.k      // ampliado, que no se salga de la vista
        view.contentX = Math.max(0, Math.min(view.contentWidth - view.width, Math.max(x + 40 - view.width, Math.min(x - 40, view.contentX))))
        view.contentY = Math.max(0, Math.min(view.contentHeight - view.height, Math.max(y + 40 - view.height, Math.min(y - 40, view.contentY))))
    }
    function look() { under = bench.hover(cell.x, cell.y); over.requestPaint() }
    function zoomBy(k) { zoom = Math.max(1, Math.min(6, zoom * k)) }

    Item {
        id: keys
        objectName: "sheet"
        anchors.fill: parent
        activeFocusOnTab: true
        Accessible.role: Accessible.Graphic
        Accessible.name: "Esquema del circuito"
        Accessible.description: bench.circuit.text + ". Las mismas piezas están en la pestaña Netlist y en la tabla de valores." + (root.keyed ? " Señalas la columna " + root.cell.x + ", fila " + root.cell.y + (root.under.tip ? ": " + root.under.tip : "") + "." : " Con las flechas señalas un punto y con Intro lo pulsas.")
        onActiveFocusChanged: if (!activeFocus) { root.keyed = false; over.requestPaint() }
        Keys.onPressed: e => {
            var ctrl = e.modifiers & Qt.ControlModifier
            var name = ({[Qt.Key_Left]: "left", [Qt.Key_Right]: "right", [Qt.Key_Up]: "up", [Qt.Key_Down]: "down", [Qt.Key_Escape]: "esc",
                         [Qt.Key_Delete]: "del", [Qt.Key_Backspace]: "del"})[e.key] ?? ""
            const far = e.modifiers & Qt.ShiftModifier ? 5 : 1
            const way = ({[Qt.Key_Left]: [-far, 0], [Qt.Key_Right]: [far, 0], [Qt.Key_Up]: [0, -far], [Qt.Key_Down]: [0, far]})[e.key]
            if (!ctrl && way && (root.drawing || !bench.here.ref)) { root.step(way[0], way[1]); e.accepted = true; return }      // con una pieza elegida, las flechas la mueven
            if (root.keyed && (e.key === Qt.Key_Return || e.key === Qt.Key_Enter || e.key === Qt.Key_Space)) {
                bench.click(root.cell.x, root.cell.y, (e.modifiers & Qt.ShiftModifier) !== 0)
                root.look(); e.accepted = true; return
            }
            if (ctrl && e.key === Qt.Key_Z) { if (e.modifiers & Qt.ShiftModifier) bench.redo(); else bench.undo(); e.accepted = true; return }
            if (ctrl && e.key === Qt.Key_Y) { bench.redo(); e.accepted = true; return }
            if (ctrl) name = ({[Qt.Key_R]: "turn", [Qt.Key_D]: "copy"})[e.key] ?? ""
            else if (e.key === Qt.Key_Plus || e.key === Qt.Key_Minus) { root.zoomBy(e.key === Qt.Key_Plus ? 1.25 : 0.8); e.accepted = true; return }
            else if (name === "" && e.key >= Qt.Key_A && e.key <= Qt.Key_Z) name = String.fromCharCode(e.key).toLowerCase()
            e.accepted = name !== "" && bench.key(name)
        }
    }
    Flickable {
        id: view
        anchors.fill: parent
        anchors.margins: 8
        clip: true
        interactive: false  // arrastrar mueve piezas
        contentWidth: width * root.zoom
        contentHeight: height * root.zoom
        ScrollBar.vertical: ScrollBar { interactive: true }
        ScrollBar.horizontal: ScrollBar { interactive: true }
        Item {
            id: page
            width: view.contentWidth
            height: view.contentHeight
            readonly property real k: Math.min(1.25 * root.zoom, width / root.box.w, height / root.box.h)
            readonly property real ox: (width - root.box.w * k) / 2 - root.box.x * k
            readonly property real oy: (height - root.box.h * k) / 2 - root.box.y * k
            onKChanged: { over.requestPaint() }
            function gx(px) { return (px - ox) / k / root.now.step }
            function gy(py) { return (py - oy) / k / root.now.step }

            Schematic { id: paper; anchors.fill: parent; drawing: root.now; k: page.k; ox: page.ox; oy: page.oy; dots: root.drawing }
            Canvas {
                id: over
                anchors.fill: parent
                onPaint: {
                    var c = getContext("2d"), G = root.now.step
                    c.reset()
                    if (!root.keyed && (!root.drawing || !mouse.containsMouse || !root.under.at)) return
                    c.translate(page.ox, page.oy)
                    c.scale(page.k, page.k)
                    c.strokeStyle = Theme.accent; c.fillStyle = Theme.accent; c.lineWidth = 2
                    if (root.under.line.length > 1) {
                        c.beginPath()
                        root.under.line.forEach(function(p, i) { if (i) c.lineTo(p[0] * G, p[1] * G); else c.moveTo(p[0] * G, p[1] * G) })
                        c.stroke()
                    }
                    const at = root.keyed ? [root.cell.x, root.cell.y] : root.under.at
                    c.beginPath(); c.arc(at[0] * G, at[1] * G, root.drawing ? 4 : 7, 0, 2 * Math.PI)
                    if (root.drawing) c.fill(); else c.stroke()
                }
            }
            MouseArea {
                id: mouse
                objectName: "sheetMouse"
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: root.drawing ? Qt.CrossCursor : root.under.tip ? Qt.PointingHandCursor : Qt.ArrowCursor
                onPressed: e => { root.keyed = false; keys.forceActiveFocus(Qt.MouseFocusReason); root.dragging = bench.press(page.gx(e.x), page.gy(e.y)) }
                onPositionChanged: e => {
                    if (pressed && root.dragging) { bench.drag(page.gx(e.x), page.gy(e.y)); return }
                    root.keyed = false
                    root.under = bench.hover(page.gx(e.x), page.gy(e.y))
                    over.requestPaint()
                }
                onExited: if (!root.keyed) { root.under = {"tip": "", "line": []}; over.requestPaint() }
                onReleased: e => {
                    var moved = bench.drop()
                    root.dragging = false
                    if (!moved) bench.click(page.gx(e.x), page.gy(e.y), (e.modifiers & Qt.ShiftModifier) !== 0)
                    root.box = root.now
                }
                onCanceled: { bench.drop(); root.dragging = false; root.box = root.now }
                onWheel: e => { if (e.modifiers & Qt.ControlModifier) root.zoomBy(e.angleDelta.y > 0 ? 1.25 : 0.8); else e.accepted = false }
            }
        }
    }
    Rectangle {
        objectName: "tip"
        visible: (root.keyed || mouse.containsMouse) && root.under.tip !== "" && !mouse.pressed
        readonly property point at: !visible ? Qt.point(0, 0) : root.keyed ? Qt.point(8 - view.contentX + page.ox + root.cell.x * root.now.step * page.k, 8 - view.contentY + page.oy + root.cell.y * root.now.step * page.k) : mouse.mapToItem(root, mouse.mouseX, mouse.mouseY)
        x: Math.max(4, Math.min(root.width - width - 4, at.x + 14)); y: at.y + 14 + height > root.height ? at.y - height - 8 : at.y + 14
        width: tipText.implicitWidth + 18; height: tipText.implicitHeight + 10
        radius: 7
        color: Theme.ink
        AcText { id: tipText; anchors.centerIn: parent; text: root.under.tip; color: Theme.card; font.pixelSize: 12 }
    }
    Row {
        anchors { right: parent.right; bottom: parent.bottom; margins: 8 }
        spacing: 4
        AcButton { small: true; text: "−"; enabled: root.zoom > 1; Accessible.name: "Alejar"; onClicked: root.zoomBy(0.8) }
        AcButton { small: true; text: "+"; Accessible.name: "Acercar"; onClicked: root.zoomBy(1.25) }
        AcButton { small: true; visible: root.zoom > 1; text: "Ajustar"; onClicked: root.zoom = 1 }
    }
}
