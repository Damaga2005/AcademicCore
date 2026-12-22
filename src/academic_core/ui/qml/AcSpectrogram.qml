// SPDX-License-Identifier: MIT
// UI-23: espectrograma (tiempo en horizontal, frecuencia en vertical, nivel en dB por color).
import QtQuick
import AcademicCore 1.0

Item {
    id: root
    property alias figure: model.figure
    implicitWidth: 560
    implicitHeight: 260
    activeFocusOnTab: true
    Accessible.role: Accessible.Chart
    Accessible.name: "Espectrograma"
    Accessible.description: model ? model.summary : ""

    SpectrogramModel { id: model; objectName: "spectrogramModel"; onChanged: canvas.requestPaint() }
    Connections { target: Theme; function onValueChanged() { canvas.requestPaint() } }

    Canvas {
        id: canvas
        anchors.fill: parent
        onPaint: {
            var c = getContext("2d")
            c.reset()
            var s = model.scene
            c.font = "11px '" + Theme.font + "'"
            c.fillStyle = Theme.secondary
            if (!s || s.empty) { c.fillText("Sin datos de espectrograma", 8, 20); return }
            var x = 58, y = 14, w = width - x - 62, h = height - y - 24
            var rows = s.cells.length, cols = s.cells[0].length
            for (var r = 0; r < rows; r++)
                for (var k = 0; k < cols; k++) {
                    c.fillStyle = s.cells[r][k]
                    c.fillRect(x + k * w / cols, y + h - (r + 1) * h / rows, w / cols + 0.5, h / rows + 0.5)
                }
            s.bar.forEach(function(color, i) { c.fillStyle = color; c.fillRect(x + w + 8, y + h - (i + 1) * h / 64, 10, h / 64 + 0.5) })
            c.fillStyle = Theme.secondary
            c.textAlign = "right"
            s.freqs.forEach(function(t, i) { c.fillText(t, x - 6, y + h - i * h / 4 + 4) })
            c.textAlign = "center"
            s.times.forEach(function(t, i) { c.fillText(t, x + i * w / 4, y + h + 16) })
            c.textAlign = "left"
            for (var d = 0; d >= -80; d -= 20) c.fillText(d, x + w + 24, y - d / 80 * h + 4)
            c.fillText("dB", x + w + 8, y - 4)
        }
    }
    Rectangle { anchors.fill: parent; color: "transparent"; border.color: Theme.accent; border.width: 2; visible: root.activeFocus }
}
