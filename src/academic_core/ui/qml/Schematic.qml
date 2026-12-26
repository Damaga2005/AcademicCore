// SPDX-License-Identifier: MIT
// Pinta los trazos de `circuit_scene` con el origen en (ox, oy) y la escala k. Con `dots`, la rejilla.
import QtQuick

Canvas {
    id: root
    property var drawing
    property real k: 1
    property real ox: 0
    property real oy: 0
    property bool dots: false
    onDrawingChanged: requestPaint()
    onKChanged: requestPaint()
    onOxChanged: requestPaint()
    onOyChanged: requestPaint()
    onDotsChanged: requestPaint()
    Connections { target: Theme; function onValueChanged() { root.requestPaint() } }
    onPaint: {
        var c = getContext("2d"), s = drawing
        c.reset()
        if (!s) return
        c.translate(ox, oy)
        c.scale(k, k)
        if (dots) {
            var G = s.step
            c.fillStyle = Theme.border_control
            for (var gx = Math.ceil(-ox / k / G); gx <= (width - ox) / k / G; gx++)
                for (var gy = Math.ceil(-oy / k / G); gy <= (height - oy) / k / G; gy++) c.fillRect(gx * G - 0.6, gy * G - 0.6, 1.2, 1.2)
        }
        c.lineCap = "round"; c.lineJoin = "round"
        s.items.forEach(function(it) {
            if (it.d !== undefined) {
                c.path = it.d
                if (it.fill) { c.fillStyle = Theme[it.fill]; c.fill() }
                if (it.stroke && it.w > 0) { c.strokeStyle = Theme[it.stroke]; c.lineWidth = it.w; c.stroke() }
                return
            }
            c.font = (it.bold ? "600 " : "") + Math.round(it.size) + "px '" + Theme.font + "'"
            c.textAlign = it.anchor
            c.fillStyle = Theme[it.color]
            c.fillText(it.t, it.x, it.y)
        })
    }
}
