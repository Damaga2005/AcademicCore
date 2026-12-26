// SPDX-License-Identifier: MIT
// UI-23: cronograma. Niveles H/L en texto y disparo con línea discontinua: el color no es la única señal.
import QtQuick
import AcademicCore 1.0

Item {
    id: root
    property alias figure: model.figure
    property alias inputs: model.inputs
    implicitWidth: 560
    implicitHeight: model ? model.contentHeight : 90
    activeFocusOnTab: true
    Accessible.role: Accessible.Chart
    Accessible.name: "Cronograma"
    Accessible.description: model ? model.summary : ""

    TimingModel { id: model; objectName: "timingModel"; onChanged: canvas.requestPaint() }
    Connections { target: Theme; function onValueChanged() { canvas.requestPaint() } }

    Canvas {
        id: canvas
        width: root.width
        height: root.implicitHeight
        onWidthChanged: model.resize(width)
        Component.onCompleted: model.resize(width)
        onPaint: {
            var c = getContext("2d")
            c.reset()
            var g = model.scene
            if (!g) return
            c.font = "11px '" + Theme.font + "'"
            c.fillStyle = Theme.ink
            if (g.message) { c.fillText(g.message, 8, 20); return }
            function line(x0, y0, x1, y1) { c.beginPath(); c.moveTo(x0, y0); c.lineTo(x1, y1); c.stroke() }
            var axisY = g.height - g.axis + 6
            if (g.pre_region) {
                c.globalAlpha = 0.07
                c.fillRect(g.pre_region[0], g.top - 4, g.pre_region[1] - g.pre_region[0], g.height - g.top - g.axis + 4)
                c.globalAlpha = 1
                c.fillText("pre-trigger", g.pre_region[0] + 4, g.top - 12)
                c.fillText("post-trigger", g.post_region[0] + 4, g.top - 12)
            }
            c.strokeStyle = Theme.hairline
            g.ticks.forEach(function(t) { line(t[0], g.top - 4, t[0], axisY) })
            g.lanes.forEach(function(lane) {
                c.fillStyle = Theme.ink
                var color = lane.role === "" ? Theme.accent : Theme.series[lane.role === "entrada" ? 0 : 1]
                c.fillText(lane.label, 8, (lane.y_high + lane.y_low) / 2 + (lane.role ? -1 : 4))
                if (lane.role) { c.fillStyle = Theme.tertiary; c.fillText(lane.role, 8, (lane.y_high + lane.y_low) / 2 + 12); c.fillStyle = Theme.ink }
                c.fillText("H", g.left - 16, lane.y_high + 4)
                c.fillText("L", g.left - 16, lane.y_low + 4)
                c.strokeStyle = color
                c.lineWidth = 2
                lane.segments.forEach(function(s) { var y = s[2] === "HIGH" ? lane.y_high : lane.y_low; line(s[0], y, s[1], y) })
                lane.edges.forEach(function(e) {
                    line(e.x, lane.y_high, e.x, lane.y_low)
                    if (e.count > 1) c.fillText("×" + e.count, e.x + 3, lane.y_high - 2)
                })
            })
            c.lineWidth = 1
            c.strokeStyle = Theme.hairline
            line(g.x_start, axisY, g.x_end, axisY)
            c.fillStyle = Theme.secondary
            c.textAlign = "center"
            g.ticks.forEach(function(t) { line(t[0], axisY, t[0], axisY + 4); c.fillText(t[1], t[0], axisY + 18) })
            c.textAlign = "left"
            c.fillText("t (s)", 8, axisY + 18)
            if (g.trigger_x !== null && g.trigger_x !== undefined) {
                c.strokeStyle = Theme.accent
                for (var y = 20; y < axisY; y += 8) line(g.trigger_x, y, g.trigger_x, Math.min(y + 5, axisY))
                c.fillStyle = Theme.ink
                c.fillText(g.trigger_label, Math.min(g.trigger_x + 4, Math.max(g.x_end - 360, g.x_start)), 16)
            }
        }
    }
    Rectangle { anchors.fill: parent; color: "transparent"; border.color: Theme.accent; border.width: 2; visible: root.activeFocus }
}
