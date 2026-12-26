// SPDX-License-Identifier: MIT
// Evolución de la nota sobre 10, con la línea del aprobado. `points`: [{mark, text, day, title}].
import QtQuick

Item {
    id: root
    property var points: []
    readonly property int padLeft: 28
    readonly property int padRight: 66
    readonly property int padTop: 18
    readonly property int padBottom: 24
    implicitHeight: 160
    function px(i) { return padLeft + (points.length > 1 ? i * (width - padLeft - padRight) / (points.length - 1) : 0) }
    function py(v) { return padTop + (10 - v) * (height - padTop - padBottom) / 10 }
    Accessible.role: Accessible.Chart
    Accessible.name: "Evolución de la nota de los simulacros"
    Accessible.description: points.map(p => p.day + ": " + p.text).join("; ")
    onPointsChanged: lines.requestPaint()
    Connections { target: Theme; function onValueChanged() { lines.requestPaint() } }

    Canvas {
        id: lines
        anchors.fill: parent
        onWidthChanged: requestPaint()
        onHeightChanged: requestPaint()
        onPaint: {
            var c = getContext("2d"), end = width - root.padRight
            c.reset()
            c.lineWidth = 1
            c.strokeStyle = Theme.hairline
            for (var v of [0, 10]) { c.beginPath(); c.moveTo(root.padLeft, root.py(v)); c.lineTo(end, root.py(v)); c.stroke() }
            c.strokeStyle = Theme.tertiary
            for (var x = root.padLeft; x < end; x += 8) { c.beginPath(); c.moveTo(x, root.py(5)); c.lineTo(Math.min(x + 4, end), root.py(5)); c.stroke() }
            c.strokeStyle = Theme.accent
            c.lineWidth = 2
            c.lineJoin = "round"
            c.beginPath()
            for (var i = 0; i < root.points.length; i++) c.lineTo(root.px(i), root.py(root.points[i].mark))
            c.stroke()
        }
    }
    component Note: AcText { font.pixelSize: 11; color: Theme.tertiary; Accessible.ignored: true }
    Repeater { model: [0, 5, 10]; Note { required property int modelData; x: root.padLeft - 8 - width; y: root.py(modelData) - height / 2; text: modelData } }
    Note { x: root.width - root.padRight + 6; y: root.py(5) - height / 2; text: "aprobado" }
    Repeater {
        model: root.points
        Item {
            id: dot
            required property int index
            required property var modelData
            readonly property bool last: index === root.points.length - 1
            // con muchos simulacros no caben todas las fechas: una de cada tantas, y siempre la última
            readonly property int every: Math.max(1, Math.ceil(root.points.length * 48 / Math.max(1, root.width - root.padLeft - root.padRight)))
            objectName: "mark"
            x: root.px(index); y: root.py(modelData.mark)
            Rectangle { x: -5; y: -5; width: 10; height: 10; radius: 5; color: Theme.accent; border.width: 2; border.color: Theme.card }
            Note { visible: (root.points.length - 1 - dot.index) % dot.every === 0; x: -width / 2; y: root.height - root.padBottom + 6 - dot.y; text: dot.modelData.day }
            Note { visible: dot.last || hover.hovered; x: 8; y: dot.modelData.mark < 5 ? 3 : -height - 3; text: dot.modelData.text; font.pixelSize: 12; font.weight: Font.DemiBold; color: Theme.ink }
            Item { x: -14; y: -14; width: 28; height: 28; HoverHandler { id: hover } }
        }
    }
}
