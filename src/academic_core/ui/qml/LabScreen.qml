// SPDX-License-Identifier: MIT
// La pantalla del osciloscopio: 10 × 8 divisiones, los canales, el disparo y los dos cursores, que se arrastran.
import QtQuick

Rectangle {
    id: root
    property var shot
    property string held: ""  // el cursor que se está arrastrando
    property real at: 0
    readonly property var marks: shot.cursors ?? null
    readonly property real xa: held === "a" ? at : marks?.xa ?? 0
    readonly property real xb: held === "b" ? at : marks?.xb ?? 0
    function tone(id) { return Theme.scope_series[({"1": 4, "2": 0, "m": 1})[id]] }
    color: Theme.scope_card
    border.color: Theme.scope_hairline
    clip: true
    Accessible.role: Accessible.Graphic
    Accessible.name: "Pantalla del osciloscopio"
    Accessible.description: shot.traces.map(t => t.name + ", " + t.scale).join("; ") + (shot.time ? "; " + shot.time : "")
    Canvas {
        id: paper
        anchors.fill: parent
        property var shot: root.shot
        onShotChanged: requestPaint()
        Connections { target: Theme; function onValueChanged() { paper.requestPaint() } }
        onPaint: {
            const c = getContext("2d"), w = width / 10, h = height / 8
            c.reset()
            c.lineWidth = 1
            c.strokeStyle = Theme.scope_hairline
            c.beginPath()
            for (let i = 1; i < 10; i++) { c.moveTo(Math.round(i * w) + 0.5, 0); c.lineTo(Math.round(i * w) + 0.5, height) }
            for (let j = 1; j < 8; j++) { c.moveTo(0, Math.round(j * h) + 0.5); c.lineTo(width, Math.round(j * h) + 0.5) }
            c.stroke()
            c.strokeStyle = Theme.scope_secondary
            c.beginPath()
            for (let i = 0; i <= 50; i++) { c.moveTo(i * w / 5, height / 2 - 2); c.lineTo(i * w / 5, height / 2 + 2) }
            for (let j = 0; j <= 40; j++) { c.moveTo(width / 2 - 2, j * h / 5); c.lineTo(width / 2 + 2, j * h / 5) }
            c.stroke()
            c.lineWidth = 2
            c.lineJoin = "round"
            for (const t of root.shot.traces) {
                c.strokeStyle = root.tone(t.id)
                c.beginPath()
                for (let k = 0; k < t.points.length; k += 2) c.lineTo(t.points[k] * w, height / 2 - t.points[k + 1] * h)
                c.stroke()
            }
        }
    }
    Repeater {  // dónde está el 0 V de cada canal
        model: root.shot.traces
        AcText { required property var modelData; x: 3; y: Math.max(0, Math.min(root.height - height, root.height / 2 - modelData.zero * root.height / 8 - height / 2)); text: ({"1": "1▸", "2": "2▸", "m": "M▸"})[modelData.id]; font.pixelSize: 11; font.weight: Font.DemiBold; color: root.tone(modelData.id) }
    }
    AcText { objectName: "triggerMark"; visible: root.shot.level !== null && root.shot.level !== undefined; anchors.right: parent.right; anchors.rightMargin: 3; y: Math.max(0, Math.min(root.height - height, root.height / 2 - (root.shot.level ?? 0) * root.height / 8 - height / 2)); text: "◂T"; font.pixelSize: 11; font.weight: Font.DemiBold; color: Theme.scope_ink }
    component Cursor: Item {
        property string name
        property real at
        visible: !!root.marks
        x: at * root.width; width: 1; height: root.height
        Rectangle { width: 1; height: parent.height; color: Theme.scope_ink; opacity: 0.7 }
        AcText { x: parent.at > 0.95 ? -12 : 4; y: 2; text: parent.name; font.pixelSize: 11; color: Theme.scope_ink }
    }
    Cursor { objectName: "cursorA"; name: "A"; at: root.xa }
    Cursor { objectName: "cursorB"; name: "B"; at: root.xb }
    MouseArea {
        objectName: "screenArea"
        anchors.fill: parent
        enabled: !!root.marks
        cursorShape: Qt.SizeHorCursor
        preventStealing: true
        function put(x) { root.at = Math.max(0, Math.min(1, x / width)) }
        onPressed: mouse => { const s = mouse.x / width; const which = Math.abs(s - root.marks.xa) <= Math.abs(s - root.marks.xb) ? "a" : "b"; put(mouse.x); root.held = which }
        onPositionChanged: mouse => put(mouse.x)
        onReleased: { const which = root.held, share = root.at; lab.dragCursor(which, share); root.held = "" }
        onCanceled: root.held = ""
    }
    AcText { anchors.centerIn: parent; width: parent.width - 40; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap; visible: root.shot.error !== "" || !root.shot.ready; text: root.shot.error || "Midiendo…"; color: Theme.scope_ink }
}
