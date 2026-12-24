// SPDX-License-Identifier: MIT
// Papel para dibujar la curva: un toque pone o quita un punto; arrastrando, un trazo que sustituye a lo que hubiera debajo.
import QtQuick
import QtQuick.Layouts

Column {
    id: root
    readonly property var b: mathgraph.board
    spacing: 10
    AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary; text: "Arrastra para dibujar la curva. Un toque pone un punto, y otro encima lo quita." }
    Canvas {
        id: paper
        objectName: "graphPaper"
        width: parent.width
        height: Math.round(width * 0.66)
        property var data_: root.b
        property var stroke: []
        property real u: 0.5
        property real v: 0.5
        property bool aim: false
        property var tones: [Theme.card, Theme.hairline, Theme.tertiary, Theme.secondary, Theme.series[0], Theme.series[1], Theme.error_ink]
        activeFocusOnTab: true
        Accessible.role: Accessible.Graphic
        Accessible.name: "Papel para dibujar"
        Accessible.description: "Con las flechas se mueve la mira y con Intro se pone o se quita un punto. Hay " + root.b.points.length + " puntos."
        function px(x) { return (x - root.b.axes[0]) / (root.b.axes[1] - root.b.axes[0]) * width }
        function py(y) { return (root.b.axes[3] - y) / (root.b.axes[3] - root.b.axes[2]) * height }
        function at(x, y) { return [root.b.axes[0] + x / width * (root.b.axes[1] - root.b.axes[0]), root.b.axes[3] - y / height * (root.b.axes[3] - root.b.axes[2])] }
        onData_Changed: requestPaint()
        onTonesChanged: requestPaint()
        onActiveFocusChanged: requestPaint()
        Keys.onPressed: event => {
            const step = event.modifiers & Qt.ShiftModifier ? 0.05 : 0.01
            const way = ({ [Qt.Key_Left]: [-1, 0], [Qt.Key_Right]: [1, 0], [Qt.Key_Up]: [0, -1], [Qt.Key_Down]: [0, 1] })[event.key]
            if (way) { aim = true; u = Math.min(1, Math.max(0, u + way[0] * step)); v = Math.min(1, Math.max(0, v + way[1] * step)); requestPaint(); event.accepted = true }
            else if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter || event.key === Qt.Key_Space) { mathgraph.draw([at(u * width, v * height)]); event.accepted = true }
        }
        onPaint: {
            const c = getContext("2d")
            c.reset()
            c.fillStyle = tones[0]; c.fillRect(0, 0, width, height)
            c.font = "11px '" + Theme.font + "'"
            const line = (x0, y0, x1, y1) => { c.beginPath(); c.moveTo(x0, y0); c.lineTo(x1, y1); c.stroke() }
            c.lineWidth = 1
            c.strokeStyle = tones[1]
            root.b.xs.forEach(t => line(px(t[0]), 0, px(t[0]), height))
            root.b.ys.forEach(t => line(0, py(t[0]), width, py(t[0])))
            c.strokeStyle = tones[2]
            const ox = Math.min(width - 1, Math.max(0, px(0))), oy = Math.min(height - 1, Math.max(0, py(0)))
            line(ox, 0, ox, height); line(0, oy, width, oy)
            c.fillStyle = tones[3]
            root.b.xs.forEach(t => { if (t[0] === 0) return; const w = c.measureText(t[1]).width; c.fillText(t[1], Math.min(width - w - 2, Math.max(2, px(t[0]) - w / 2)), oy > height - 20 ? oy - 6 : oy + 14) })
            root.b.ys.forEach(t => { if (t[0] === 0) return; const w = c.measureText(t[1]).width; c.fillText(t[1], ox < w + 8 ? ox + 5 : ox - w - 5, Math.min(height - 3, Math.max(11, py(t[0]) + 4))) })
            c.strokeStyle = tones[5]; c.lineWidth = 2
            root.b.curve.forEach(run => { c.beginPath(); run.forEach((q, i) => i ? c.lineTo(px(q[0]), py(q[1])) : c.moveTo(px(q[0]), py(q[1]))); c.stroke() })
            c.fillStyle = tones[4]
            const many = root.b.points.length > 40
            root.b.points.concat(stroke).forEach(q => { c.beginPath(); c.arc(px(q[0]), py(q[1]), many ? 2.5 : 4.5, 0, 2 * Math.PI); c.fill() })
            if (activeFocus && aim) { c.strokeStyle = tones[6]; c.lineWidth = 1; line(u * width - 12, v * height, u * width + 12, v * height); line(u * width, v * height - 12, u * width, v * height + 12) }
            c.strokeStyle = activeFocus ? Theme.accent : tones[1]; c.lineWidth = activeFocus ? 4 : 2; c.strokeRect(0, 0, width, height)
        }
        MouseArea {
            anchors.fill: parent
            preventStealing: true
            cursorShape: Qt.CrossCursor
            property point last
            onPressed: mouse => { paper.forceActiveFocus(); paper.aim = false; last = Qt.point(mouse.x, mouse.y); paper.stroke = [paper.at(mouse.x, mouse.y)]; paper.requestPaint() }
            onPositionChanged: mouse => {
                if (Math.hypot(mouse.x - last.x, mouse.y - last.y) < 6 || mouse.x < 0 || mouse.y < 0 || mouse.x > width || mouse.y > height) return
                last = Qt.point(mouse.x, mouse.y)
                paper.stroke = paper.stroke.concat([paper.at(mouse.x, mouse.y)])
                paper.requestPaint()
            }
            onReleased: { const s = paper.stroke; paper.stroke = []; mathgraph.draw(s) }
            onCanceled: { paper.stroke = []; paper.requestPaint() }
        }
    }
    GridLayout {
        width: parent.width
        columns: width < 420 ? 2 : 4
        columnSpacing: 8
        rowSpacing: 8
        Repeater {
            model: ["x mínima", "x máxima", "y mínima", "y máxima"]
            ColumnLayout {
                id: limit
                required property string modelData
                required property int index
                Layout.fillWidth: true
                spacing: 3
                AcText { text: limit.modelData; font.pixelSize: 12; color: Theme.secondary }
                CommitField { objectName: "graphAxis:" + limit.index; Layout.fillWidth: true; Layout.minimumWidth: 50; name: limit.modelData; value: root.b.words[limit.index]; onCommitted: text => mathgraph.axis(limit.index, text) }
            }
        }
    }
    WarnNote { visible: root.b.error !== ""; width: parent.width; text: root.b.error }
    Flow {
        width: parent.width
        spacing: 8
        AcButton { objectName: "boardUndo"; text: "Deshacer"; enabled: root.b.undo; onClicked: mathgraph.undo() }
        AcButton { objectName: "boardClear"; visible: root.b.points.length > 0; text: "Borrar todo"; onClicked: mathgraph.clear(false) }
        AcButton { objectName: "boardToTable"; visible: root.b.points.length > 0; text: "Pasar a la tabla"; kind: "ghost"; onClicked: mathgraph.toTable() }
    }
}
