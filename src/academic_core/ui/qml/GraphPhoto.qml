// SPDX-License-Identifier: MIT
// Una foto o captura: se marcan dos valores en cada eje y luego la curva, siguiéndola o punto a punto. Con el foco: flechas, Intro.
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Column {
    id: root
    readonly property var p: mathgraph.photo
    readonly property bool has: p.image !== ""
    spacing: 10
    AbstractButton {
        id: zone
        objectName: "photoDrop"
        visible: !root.has
        width: parent.width
        padding: 26
        Accessible.name: "Elegir una foto o captura"
        onClicked: mathgraph.browsePhoto()
        Keys.onReturnPressed: clicked()
        HoverHandler { cursorShape: Qt.PointingHandCursor }
        contentItem: Column {
            spacing: 3
            AcText { width: parent.width; horizontalAlignment: Text.AlignHCenter; text: "<b>Arrastra una foto o captura</b> o pulsa para elegirla"; textFormat: Text.StyledText; color: Theme.secondary; wrapMode: Text.WordWrap }
            AcText { width: parent.width; horizontalAlignment: Text.AlignHCenter; text: "PNG, JPG y otras. No se guarda al cerrar el programa."; font.pixelSize: 12; color: Theme.secondary; wrapMode: Text.WordWrap }
        }
        background: Rectangle { radius: 12; color: drop.containsDrag || zone.hovered ? Theme.accent_soft : Theme.card; border.width: zone.visualFocus || drop.containsDrag ? 2 : 1; border.color: zone.visualFocus || drop.containsDrag || zone.hovered ? Theme.accent : Theme.border_control }
    }
    AcText { objectName: "photoStep"; visible: root.has && text !== ""; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 14; font.weight: Font.DemiBold; text: root.p.step; Accessible.role: Accessible.StatusBar; Accessible.name: text }
    Item {
        id: sheet
        objectName: "photoSheet"
        visible: root.has
        width: Math.min(parent.width, 560 / root.p.ratio)
        height: width * root.p.ratio
        property real u: 0.5
        property real v: 0.5
        property bool aim: false
        activeFocusOnTab: true
        Accessible.role: Accessible.Graphic
        Accessible.name: "Imagen de la gráfica"
        Accessible.description: root.p.step + " Con las flechas se mueve la mira y con Intro se marca."
        Keys.onPressed: event => {
            const step = event.modifiers & Qt.ShiftModifier ? 0.02 : 0.002
            const way = ({ [Qt.Key_Left]: [-1, 0], [Qt.Key_Right]: [1, 0], [Qt.Key_Up]: [0, -1], [Qt.Key_Down]: [0, 1] })[event.key]
            if (way) { aim = true; u = Math.min(1, Math.max(0, u + way[0] * step)); v = Math.min(1, Math.max(0, v + way[1] * step / root.p.ratio)); event.accepted = true }
            else if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter || event.key === Qt.Key_Space) { mathgraph.tap(u, v); event.accepted = true }
        }
        Image { id: picture; anchors.fill: parent; source: root.p.image; cache: false; smooth: true }
        Canvas {
            id: over
            anchors.fill: parent
            property var curve: root.p.curve
            property color ink: Theme.series[1]
            onCurveChanged: requestPaint()
            onInkChanged: requestPaint()
            onPaint: {
                const c = getContext("2d")
                c.reset()
                c.strokeStyle = ink
                c.lineWidth = 2
                for (const run of curve) { c.beginPath(); run.forEach((q, i) => i ? c.lineTo(q[0] * width, q[1] * height) : c.moveTo(q[0] * width, q[1] * height)); c.stroke() }
            }
        }
        Repeater { model: root.p.spots; Rectangle { required property var modelData; x: modelData[0] * sheet.width - 4; y: modelData[1] * sheet.height - 4; width: 8; height: 8; radius: 4; color: Theme.series[0]; border.width: 1; border.color: Theme.card } }
        Repeater {
            model: root.p.corners
            Item {
                id: corner
                required property var modelData
                x: modelData.u * sheet.width; y: modelData.v * sheet.height
                Rectangle { x: -9; y: -1; width: 18; height: 2; color: Theme.accent }
                Rectangle { x: -1; y: -9; width: 2; height: 18; color: Theme.accent }
                Rectangle { x: 5; y: 5; width: label.width + 8; height: 18; radius: 5; color: Theme.accent; AcText { id: label; anchors.centerIn: parent; text: corner.modelData.text; font.pixelSize: 12; font.weight: Font.DemiBold; color: Theme.card } }
            }
        }
        Item {
            visible: sheet.activeFocus && sheet.aim
            x: sheet.u * sheet.width; y: sheet.v * sheet.height
            Rectangle { x: -12; y: -0.5; width: 24; height: 1; color: Theme.error_ink }
            Rectangle { x: -0.5; y: -12; width: 1; height: 24; color: Theme.error_ink }
        }
        Rectangle { anchors.fill: parent; color: "transparent"; border.width: sheet.activeFocus ? 2 : 1; border.color: sheet.activeFocus ? Theme.accent : Theme.hairline }
        MouseArea {
            id: touch
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.CrossCursor
            onPositionChanged: mouse => { sheet.u = Math.min(1, Math.max(0, mouse.x / width)); sheet.v = Math.min(1, Math.max(0, mouse.y / height)) }
            onClicked: mouse => { sheet.forceActiveFocus(); sheet.aim = false; mathgraph.tap(mouse.x / width, mouse.y / height) }
        }
        Rectangle {  // lupa: la zona de la mira, ampliada, en la esquina contraria
            id: lens
            objectName: "photoLens"
            readonly property real zoom: 4
            visible: touch.containsMouse || (sheet.activeFocus && sheet.aim)
            width: 120; height: 120
            x: sheet.u < 0.5 ? sheet.width - width - 8 : 8
            y: 8
            color: Theme.card
            border.width: 1
            border.color: Theme.border_control
            clip: true
            Image { source: root.p.image; cache: false; smooth: false; width: sheet.width * lens.zoom; height: sheet.height * lens.zoom; x: 60 - sheet.u * width; y: 60 - sheet.v * height }
            Rectangle { x: 40; y: 59.5; width: 40; height: 1; color: Theme.error_ink }
            Rectangle { x: 59.5; y: 40; width: 1; height: 40; color: Theme.error_ink }
        }
    }
    DropArea { id: drop; objectName: "photoArea"; parent: root.has ? sheet : zone; anchors.fill: parent; onEntered: drag => drag.accepted = drag.hasUrls; onDropped: event => mathgraph.openPhoto(event.urls[0].toString()) }
    WarnNote { objectName: "photoError"; visible: root.p.error !== ""; width: parent.width; text: root.p.error }
    GridLayout {
        id: scales
        visible: root.has
        width: parent.width
        columns: width < 420 ? 2 : 5
        columnSpacing: 8
        rowSpacing: 8
        Repeater {
            model: 6
            Loader {
                id: slot
                required property int index
                readonly property int axis: index < 3 ? 0 : 1
                readonly property int field: index % 3
                Layout.fillWidth: field < 2
                Layout.columnSpan: field === 2 && scales.columns === 2 ? 2 : field === 2 ? 3 : 1
                sourceComponent: field < 2 ? number : logs
                Component {
                    id: number
                    RowLayout {
                        readonly property int at: slot.axis * 2 + slot.field
                        spacing: 6
                        AcText { text: root.p.names[parent.at] + " ="; font.pixelSize: 13; color: Theme.secondary }
                        CommitField { objectName: "photoValue:" + parent.at; Layout.fillWidth: true; Layout.minimumWidth: 50; name: "Valor de " + root.p.names[parent.at]; value: root.p.values[parent.at]; onCommitted: text => mathgraph.value(parent.at, text) }
                    }
                }
                Component { id: logs; ToggleChip { objectName: "photoLog:" + slot.axis; text: slot.axis ? "Eje y logarítmico" : "Eje x logarítmico"; on: root.p.logs[slot.axis]; onClicked: mathgraph.logarithmic(slot.axis, !on) } }
            }
        }
    }
    Flow {
        visible: root.has
        width: parent.width
        spacing: 8
        AcButton { objectName: "photoTrace"; text: root.p.tracing ? "Cancelar" : "Seguir la curva"; kind: root.p.tracing ? "plain" : "primary"; enabled: root.p.calibrated; onClicked: mathgraph.trace(!root.p.tracing) }
        AcButton { objectName: "photoUndo"; text: "Deshacer"; enabled: root.p.undo; onClicked: mathgraph.undo() }
        AcButton { objectName: "photoClear"; visible: root.p.spots.length > 0; text: "Quitar los puntos"; onClicked: mathgraph.clear(false) }
        AcButton { objectName: "photoAgain"; visible: root.p.corners.length > 0; text: "Calibrar otra vez"; kind: "ghost"; onClicked: mathgraph.clear(true) }
        AcButton { objectName: "photoToTable"; visible: mathgraph.view.count > 0; text: "Pasar a la tabla"; kind: "ghost"; onClicked: mathgraph.toTable() }
    }
    Flow {
        width: parent.width
        spacing: 8
        AcButton { objectName: "photoPaste"; text: "Pegar una captura"; kind: "ghost"; onClicked: mathgraph.paste() }
        AcButton { visible: root.has; text: "Otra imagen"; kind: "ghost"; onClicked: mathgraph.browsePhoto() }
        AcButton { objectName: "photoDropIt"; visible: root.has; text: "Quitar la imagen"; kind: "ghost"; onClicked: mathgraph.dropPhoto() }
    }
    AcText { visible: root.has; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.secondary; text: "«Seguir la curva» se guía por el color. Mira que la línea de encima coincida con la tuya: la rejilla o los ejes del mismo color pueden desviarla." }
}
