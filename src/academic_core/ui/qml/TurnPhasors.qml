// SPDX-License-Identifier: MIT
// Diagrama fasorial: una flecha por tensión, todas a la misma escala. `arrows`: [{name, re, im}].
import QtQuick

Column {
    id: root
    property var arrows: []
    readonly property real peak: Math.max(1e-30, ...arrows.map(a => Math.hypot(a.re, a.im)))
    spacing: 6
    AcText { text: "Diagrama fasorial"; font.pixelSize: 12; font.weight: Font.DemiBold; color: Theme.tertiary }
    Canvas {
        id: board
        width: parent.width
        height: Math.min(width * 0.8, 320)
        Accessible.role: Accessible.Graphic
        Accessible.name: "Diagrama fasorial: " + root.arrows.map(a => a.name).join(", ")
        onWidthChanged: requestPaint()
        Connections { target: root; function onArrowsChanged() { board.requestPaint() } }
        Connections { target: Theme; function onValueChanged() { board.requestPaint() } }
        onPaint: {
            var c = getContext("2d"), ox = width / 2, oy = height / 2, k = (Math.min(width, height) / 2 - 14) / root.peak
            c.reset()
            c.strokeStyle = Theme.hairline; c.lineWidth = 1
            c.beginPath(); c.moveTo(6, oy); c.lineTo(width - 6, oy); c.moveTo(ox, 6); c.lineTo(ox, height - 6); c.stroke()
            root.arrows.forEach(function(a, i) {
                var x = ox + a.re * k, y = oy - a.im * k, long = Math.hypot(x - ox, y - oy)
                if (long < 2) return
                var u = (x - ox) / long, v = (y - oy) / long, head = Math.min(9, long / 2)
                c.strokeStyle = c.fillStyle = Theme.series[i % Theme.series.length]
                c.lineWidth = 2
                c.beginPath(); c.moveTo(ox, oy); c.lineTo(x - u * head, y - v * head); c.stroke()
                c.beginPath(); c.moveTo(x, y); c.lineTo(x - u * head - v * head * 0.45, y - v * head + u * head * 0.45); c.lineTo(x - u * head + v * head * 0.45, y - v * head - u * head * 0.45); c.closePath(); c.fill()
            })
        }
    }
    Flow {
        width: parent.width
        spacing: 12
        Repeater {
            model: root.arrows
            Row {
                required property var modelData
                required property int index
                spacing: 6
                Rectangle { anchors.verticalCenter: parent.verticalCenter; width: 12; height: 3; radius: 1; color: Theme.series[parent.index % Theme.series.length] }
                AcText { text: parent.modelData.name; font.pixelSize: 12; color: Theme.secondary }
            }
        }
    }
}
