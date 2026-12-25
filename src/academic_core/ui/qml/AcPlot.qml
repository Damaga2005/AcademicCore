// SPDX-License-Identifier: MIT
// UI-23: gráfica 2D. `figure` llega del puente. Con el foco: + - (Ctrl: vertical), flechas y 0.
// T enseña la tabla de datos. Ratón: rueda, arrastrar, Mayús+arrastrar para encuadrar, doble clic reinicia, derecho exporta.
import QtQuick
import AcademicCore 1.0

Item {
    id: root
    property alias figure: plotData.figure
    property alias options: plotData.options
    property bool showTable: false
    property bool scope: false  // pantalla oscura de osciloscopio
    readonly property var tone: scope ? ({"card": Theme.scope_card, "hairline": Theme.scope_hairline, "tertiary": Theme.scope_secondary, "secondary": Theme.scope_secondary, "ink": Theme.scope_ink, "cursor": Theme.scope_ink, "mark": Theme.scope_ink})
                                    : ({"card": Theme.card, "hairline": Theme.hairline, "tertiary": Theme.tertiary, "secondary": Theme.secondary, "ink": Theme.ink, "cursor": Theme.warning_ink, "mark": Theme.error_ink})
    implicitWidth: 560
    implicitHeight: 300
    activeFocusOnTab: true
    Accessible.role: Accessible.Chart
    Accessible.name: "Gráfica"
    Accessible.description: plotData ? plotData.summary : ""

    PlotModel { id: plotData; objectName: "plotModel"; onChanged: canvas.requestPaint() }
    Connections { target: Theme; function onValueChanged() { canvas.requestPaint() } }

    Canvas {
        id: canvas
        width: root.width
        height: root.height - 18  // hueco fijo de la lectura: si dependiera de ella habría un bucle
        onWidthChanged: plotData.resize(width, height)
        onHeightChanged: plotData.resize(width, height)
        Component.onCompleted: plotData.resize(width, height)

        function colorOf(name) {
            var set = root.scope ? Theme.scope_series : Theme.series
            if (name.indexOf("series") === 0) return set[Number(name.slice(6)) % set.length]
            return Theme[name] !== undefined ? Theme[name] : name
        }
        function line(c, x0, y0, x1, y1) { c.beginPath(); c.moveTo(x0, y0); c.lineTo(x1, y1); c.stroke() }
        // Context2D de QML no garantiza setLineDash: los guiones se trazan a mano
        function polyline(c, points, dash) {
            c.beginPath()
            c.moveTo(points[0][0], points[0][1])
            var used = 0, on = true
            for (var i = 1; i < points.length; i++) {
                var x = points[i - 1][0], y = points[i - 1][1]
                var dx = points[i][0] - x, dy = points[i][1] - y
                var length = Math.sqrt(dx * dx + dy * dy), at = 0
                while (dash && length - at > (on ? dash[0] : dash[1]) - used) {
                    at += (on ? dash[0] : dash[1]) - used
                    var px = x + dx * at / length, py = y + dy * at / length
                    if (on) c.lineTo(px, py); else c.moveTo(px, py)
                    on = !on
                    used = 0
                }
                if (dash) used += length - at
                if (on) c.lineTo(points[i][0], points[i][1]); else c.moveTo(points[i][0], points[i][1])
            }
            c.stroke()
        }
        function vertical(c, text, x, y, angle) {
            c.save(); c.translate(x, y); c.rotate(angle); c.textAlign = "center"; c.fillText(text, 0, 0); c.restore()
        }

        onPaint: {
            var c = getContext("2d")
            c.reset()
            var s = plotData.scene
            if (!s || s.empty) return
            var x0 = s.rect[0], y0 = s.rect[1], x1 = s.rect[2], y1 = s.rect[3]
            c.font = "11px '" + Theme.font + "'"
            c.fillStyle = root.tone.card
            c.fillRect(0, 0, width, height)
            c.translate(s.pad, 0)
            // como la maqueta: rejilla horizontal, sin marco; ejes en el cero con escala igual
            c.lineWidth = 1
            c.strokeStyle = root.tone.hairline
            s.ticksLeft.forEach(function(t) { line(c, x0, t[0], x1, t[0]) })
            c.strokeStyle = root.tone.tertiary
            if (s.zeroLineY >= 0) line(c, x0, s.zeroLineY, x1, s.zeroLineY)
            if (s.zeroLineX >= 0) line(c, s.zeroLineX, y0, s.zeroLineX, y1)
            c.fillStyle = root.tone.secondary
            s.ticksX.forEach(function(t) {
                c.textAlign = t[0] + c.measureText(t[1]).width / 2 > width - s.pad ? "right" : "center"
                c.fillText(t[1], c.textAlign === "right" ? width - s.pad - 1 : t[0], y1 + 16)
            })
            c.textAlign = "right"
            s.ticksLeft.forEach(function(t) { c.fillText(t[1], x0 - 6, t[0] + 4) })
            c.textAlign = "left"
            s.ticksRight.forEach(function(t) { c.fillText(t[1], x1 + 6, t[0] + 4) })
            c.textAlign = "center"
            if (s.labelX) c.fillText(s.labelX, (x0 + x1) / 2, y1 + 32)
            if (s.labelLeft) vertical(c, s.labelLeft, 12, (y0 + y1) / 2, -Math.PI / 2)
            if (s.labelRight) vertical(c, s.labelRight, width - s.pad - 8, (y0 + y1) / 2, Math.PI / 2)

            c.save()
            c.beginPath(); c.rect(x0, y0, x1 - x0, y1 - y0); c.clip()
            s.curves.forEach(function(curve) {
                var color = colorOf(curve.color)
                c.strokeStyle = color
                c.fillStyle = color
                c.lineWidth = curve.width
                var dash = curve.style === "discontinua" ? [8, 4] : curve.style === "punteada" ? [2, 4] : null
                curve.lines.forEach(function(points) { if (points.length > 1 && !curve.bare) polyline(c, points, dash) })
                if (curve.fill) curve.lines.forEach(function(points) {
                    c.beginPath(); c.moveTo(points[0][0], points[0][1])
                    points.forEach(function(p) { c.lineTo(p[0], p[1]) })
                    c.closePath(); c.globalAlpha = 0.2; c.fill(); c.globalAlpha = 1
                })
                curve.points.forEach(function(p) {
                    if (curve.mark === "cross") { line(c, p[0] - 4, p[1] - 4, p[0] + 4, p[1] + 4); line(c, p[0] - 4, p[1] + 4, p[0] + 4, p[1] - 4); return }
                    if (curve.mark === "stem") line(c, p[0], s.zero, p[0], p[1])
                    c.beginPath(); c.arc(p[0], p[1], curve.mark === "circle" ? 5 : 2.5, 0, 2 * Math.PI)
                    if (curve.mark === "stem") c.fill(); else c.stroke()
                })
                curve.columns.forEach(function(r) { c.fillRect(r[0], Math.floor(r[1]), 1, Math.floor(r[2]) - Math.floor(r[1]) + 1) })
            })
            if (s.texts.length) {  // rótulos del fondo, con el color de la tarjeta detrás para que la línea no los tache
                c.textAlign = "center"
                s.texts.forEach(function(t) {
                    var wide = c.measureText(t[2]).width + 4
                    c.fillStyle = root.tone.card; c.fillRect(t[0] - wide / 2, t[1] - 7, wide, 13)
                    c.fillStyle = root.tone.secondary; c.fillText(t[2], t[0], t[1] + 4)
                })
            }
            c.restore()

            c.textAlign = "left"
            // leyenda: la muestra repite el trazo o la marca, no solo el color
            s.legend.forEach(function(e) {
                c.strokeStyle = colorOf(e.color); c.fillStyle = c.strokeStyle; c.lineWidth = 2
                if (e.style === "puntos") {
                    if (e.mark === "cross") { line(c, e.x + 6, e.y - 4, e.x + 14, e.y + 4); line(c, e.x + 6, e.y + 4, e.x + 14, e.y - 4) }
                    else { c.beginPath(); c.arc(e.x + 10, e.y, e.mark === "circle" ? 5 : 3, 0, 2 * Math.PI); if (e.mark === "circle") c.stroke(); else c.fill() }
                } else polyline(c, [[e.x, e.y], [e.x + 22, e.y]], e.style === "discontinua" ? [8, 4] : e.style === "punteada" ? [2, 4] : null)
                c.fillStyle = root.tone.secondary
                c.fillText(e.text, e.x + 28, e.y + 4)
            })
            c.lineWidth = 1
            c.strokeStyle = root.tone.cursor
            c.fillStyle = root.tone.cursor
            s.cursors.forEach(function(k) {
                polyline(c, [[k[0], y0], [k[0], y1]], [8, 4])
                if (k[1]) c.fillText(k[1], k[0] + 4, y0 + 14)
            })
            c.fillStyle = root.tone.ink
            s.arrows.forEach(function(a) {
                c.save(); c.translate(a[0], a[1]); c.rotate(a[2])
                c.beginPath(); c.moveTo(7, 0); c.lineTo(-5, 4); c.lineTo(-5, -4); c.closePath(); c.fill()
                c.restore()
            })
            c.lineWidth = 2
            c.strokeStyle = root.tone.mark
            c.fillStyle = root.tone.mark
            s.markers.forEach(function(m) {
                line(c, m[0] - 5, m[1], m[0] + 5, m[1]); line(c, m[0], m[1] - 5, m[0], m[1] + 5)
                if (m[2]) c.fillText(m[2], m[0] + 8, m[1] - 6)
            })
            if (s.zoomRect.length) {
                var z = s.zoomRect
                c.lineWidth = 1
                c.strokeStyle = root.tone.secondary
                polyline(c, [[z[0], z[1]], [z[2], z[1]], [z[2], z[3]], [z[0], z[3]], [z[0], z[1]]], [8, 4])
            }
        }

        MouseArea {
            anchors.fill: parent
            acceptedButtons: Qt.LeftButton | Qt.RightButton
            preventStealing: true
            onPressed: function(e) {
                root.forceActiveFocus(Qt.MouseFocusReason)
                if (e.button === Qt.RightButton) plotData.exportMenu()
                else plotData.mouse("press", e.x, e.y, e.modifiers)
            }
            onPositionChanged: function(e) { if (e.buttons & Qt.LeftButton) plotData.mouse("move", e.x, e.y, e.modifiers) }
            onReleased: function(e) { if (e.button === Qt.LeftButton) plotData.mouse("release", e.x, e.y, e.modifiers) }
            onDoubleClicked: function(e) { if (e.button === Qt.LeftButton) plotData.mouse("double", e.x, e.y, e.modifiers) }
            onWheel: function(e) { plotData.wheel(e.angleDelta.y, e.modifiers) }
        }
    }
    AcText { id: readout; anchors.bottom: parent.bottom; visible: text !== ""; text: plotData ? plotData.readout : ""; font.pixelSize: 12; color: root.tone.secondary }
    Loader {
        anchors.fill: parent
        active: root.showTable
        sourceComponent: Rectangle {
            objectName: "dataTable"
            color: Theme.card
            border.color: Theme.hairline
            property alias rows: view.rows
            Row {
                id: header
                x: 8; y: 6
                Repeater { model: ["x", "curva", "y"]; AcText { width: 160; text: modelData; font.weight: Font.DemiBold; font.pixelSize: 12 } }
            }
            TableView {
                id: view
                x: 8; y: 28
                width: parent.width - 16; height: parent.height - 36
                clip: true
                model: plotData.table()
                delegate: AcText { required property var display; width: 160; height: 22; text: display !== undefined ? display : ""; font.pixelSize: 12 }
            }
        }
    }
    Keys.onPressed: function(e) {
        if (e.key === Qt.Key_T) { root.showTable = !root.showTable; e.accepted = true }
        else e.accepted = plotData.key(e.key, e.modifiers)
    }
    Rectangle { anchors.fill: parent; color: "transparent"; border.color: Theme.accent; border.width: 2; visible: root.activeFocus }
}
