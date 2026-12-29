// SPDX-License-Identifier: MIT
// UI-23: curvas y mallas 3D aceleradas por GPU con QtQuick3D (View3D + QQuick3DGeometry).
// Arrastrar o flechas giran, rueda o + - acercan, 0 o doble clic reinician.
import QtQuick
import QtQuick3D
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

    Scene3DModel { id: model; objectName: "sceneModel"; onChanged: if (model.softwareFallback) fallbackCanvas.requestPaint() }
    Connections { target: Theme; function onValueChanged() { if (model.softwareFallback) fallbackCanvas.requestPaint() } }
    onWidthChanged: model.resize(width, height)
    onHeightChanged: model.resize(width, height)
    Component.onCompleted: model.resize(width, height)

    View3D {
        id: view3d
        anchors.fill: parent
        visible: !model.empty && !model.softwareFallback
        environment: SceneEnvironment {
            backgroundMode: SceneEnvironment.Transparent
            antialiasingMode: SceneEnvironment.MSAA
            antialiasingQuality: SceneEnvironment.Medium
        }

        PerspectiveCamera {
            id: cam
            position: Qt.vector3d(0, 0, model.cameraZ)
            clipNear: 1.0
            clipFar: 5000.0
        }

        DirectionalLight {
            eulerRotation: Qt.vector3d(-25, 25, 0)
            brightness: 1.15
        }
        DirectionalLight {
            eulerRotation: Qt.vector3d(35, -145, 0)
            brightness: 0.45
        }

        Node {
            id: rig
            eulerRotation: Qt.vector3d(model.pitchDeg, model.yawDeg, 0)

            Model {
                visible: model.hasMesh
                geometry: model.meshGeometry
                materials: PrincipledMaterial {
                    vertexColorsEnabled: true
                    lighting: PrincipledMaterial.FragmentLighting
                    cullMode: Material.NoCulling
                    roughness: 0.45
                    metalness: 0.05
                }
            }

            Model {
                visible: model.hasCurves
                geometry: model.curveGeometry
                materials: PrincipledMaterial {
                    vertexColorsEnabled: true
                    lighting: PrincipledMaterial.NoLighting
                }
            }
        }
    }

    // Respaldo automático solo en plataformas sin GPU (offscreen / software)
    Canvas {
        id: fallbackCanvas
        anchors.fill: parent
        visible: !model.empty && model.softwareFallback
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
        }
    }

    // Leyenda declarativa QML (sin Canvas software)
    Column {
        anchors.top: parent.top
        anchors.right: parent.right
        anchors.margins: 10
        spacing: 4
        visible: !model.empty && model.legend.length > 0
        Repeater {
            model: model.legend
            Row {
                required property var modelData
                spacing: 6
                anchors.right: parent ? parent.right : undefined
                Text {
                    text: modelData.name
                    font.family: Theme.font
                    font.pixelSize: 11
                    color: Theme.ink
                }
                Rectangle {
                    width: 12
                    height: 3
                    anchors.verticalCenter: parent.verticalCenter
                    color: modelData.color
                }
            }
        }
    }

    // Indicador de ejes 3D (X rojo, Y verde, Z azul)
    Row {
        anchors.left: parent.left
        anchors.bottom: parent.bottom
        anchors.margins: 10
        spacing: 10
        visible: !model.empty
        Text { text: "X"; font.pixelSize: 11; font.bold: true; color: Theme.error_ink }
        Text { text: "Y"; font.pixelSize: 11; font.bold: true; color: Theme.success_ink }
        Text { text: "Z"; font.pixelSize: 11; font.bold: true; color: Theme.accent }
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
