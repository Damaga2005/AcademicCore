// SPDX-License-Identifier: MIT
// UI-23: curvas y mallas 3D. Arrastrar o flechas giran, rueda o + - acercan, 0 reinicia.
import QtQuick
import AcademicCore 1.0

Item {
    id: root
    property alias figure: model.figure
    implicitWidth: 560
    implicitHeight: 340
    activeFocusOnTab: true
    Accessible.role: Accessible.Chart
    Accessible.name: "Gráfica 3D"
    Accessible.description: model ? model.summary : ""

    Scene3DModel { id: model; objectName: "sceneModel"; onChanged: canvas.requestPaint() }
    Connections { target: Theme; function onValueChanged() { canvas.requestPaint() } }

    Canvas {
        id: canvas
        anchors.fill: parent
        onWidthChanged: model.resize(width, height)
        onHeightChanged: model.resize(width, height)
        Component.onCompleted: model.resize(width, height)
        onPaint: {
            var c = getContext("2d")
            c.reset()
            var s = model.scene
            if (!s || s.empty) return
            function path(points) {
                c.beginPath(); c.moveTo(points[0][0], points[0][1])
                for (var i = 1; i < points.length; i++) c.lineTo(points[i][0], points[i][1])
            }
            s.faces.forEach(function(f) { c.fillStyle = f.color; path(f.points); c.closePath(); c.fill() })
            c.lineWidth = 2
            s.curves.forEach(function(k) { c.strokeStyle = k.color; k.lines.forEach(function(l) { path(l); c.stroke() }) })
            c.lineWidth = 1
            c.strokeStyle = Theme.ink
            c.fillStyle = Theme.ink
            c.font = "11px '" + Theme.font + "'"
            c.textAlign = "center"
            s.axes.forEach(function(a) { path([[44, height - 30], [a[1], a[2]]]); c.stroke(); c.fillText(a[0], a[1], a[2] + 4) })
            c.textAlign = "right"
            s.legend.forEach(function(e, i) {
                c.fillStyle = e.color; c.fillRect(width - 22, 12 + 18 * i, 12, 3)
                c.fillStyle = Theme.ink; c.fillText(e.name, width - 28, 17 + 18 * i)
            })
        }
        MouseArea {
            anchors.fill: parent
            preventStealing: true
            property real lastX
            property real lastY
            onPressed: function(e) { root.forceActiveFocus(Qt.MouseFocusReason); lastX = e.x; lastY = e.y }
            onPositionChanged: function(e) { model.rotate(e.x - lastX, e.y - lastY); lastX = e.x; lastY = e.y }
            onDoubleClicked: model.resetView()
            onWheel: function(e) { model.zoomBy(e.angleDelta.y > 0 ? 1 : -1) }
        }
    }
    Keys.onPressed: function(e) {
        e.accepted = true
        if (e.key === Qt.Key_Left) model.rotate(-20, 0)
        else if (e.key === Qt.Key_Right) model.rotate(20, 0)
        else if (e.key === Qt.Key_Up) model.rotate(0, -20)
        else if (e.key === Qt.Key_Down) model.rotate(0, 20)
        else if (e.key === Qt.Key_Plus || e.key === Qt.Key_Equal) model.zoomBy(1)
        else if (e.key === Qt.Key_Minus) model.zoomBy(-1)
        else if (e.key === Qt.Key_0) model.resetView()
        else e.accepted = false
    }
    Rectangle { anchors.fill: parent; color: "transparent"; border.color: Theme.accent; border.width: 2; visible: root.activeFocus }
}
