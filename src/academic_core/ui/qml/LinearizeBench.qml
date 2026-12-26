// SPDX-License-Identifier: MIT
// Linealizar: las ecuaciones y el punto de trabajo a la izquierda; el modelo lineal y su comparación, a la derecha; debajo, las cuentas.
import QtQuick
import QtQuick.Layouts

Column {
    id: root
    spacing: 18
    readonly property var v: linearize.view
    component Words: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.secondary }
    component Head: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; font.weight: Font.DemiBold }
    component Formula: MathText { width: parent.width; size: 17 }
    Component.onCompleted: linearize.start()
    Component.onDestruction: linearize.leave()
    AcCard {
        id: bench
        width: root.width
        Flow {
            width: parent.width
            spacing: 6
            AcText { text: "Ejemplos"; height: 28; verticalAlignment: Text.AlignVCenter; font.pixelSize: 12; color: Theme.secondary }
            Repeater { model: root.v.examples; ToggleChip { required property var modelData; objectName: "aroundExample:" + modelData.id; limit: bench.width - 2 * Theme.card_x; text: modelData.text; on: root.v.example === modelData.id; onClicked: linearize.example(modelData.id) } }
        }
        GridLayout {
            width: parent.width
            readonly property bool wide: width >= 760
            columns: wide ? 2 : 1
            columnSpacing: 22; rowSpacing: 14
            Column {
                Layout.alignment: Qt.AlignTop
                Layout.fillWidth: !parent.wide
                Layout.preferredWidth: parent.wide ? 330 : -1
                spacing: 10
                Head { text: "El sistema" }
                Words { text: "Una ecuación o un dato por línea. Las derivadas, con comillas: h' y θ''. La letra que quede sin valor es la entrada, y «y = …» es la salida." }
                CodeArea { objectName: "aroundText"; width: parent.width; lines: 7; height: Math.min(implicitHeight, 260); clip: true; name: "Ecuaciones, una por línea"; value: root.v.text; onEdited: text => linearize.put("text", text) }
                AcButton { objectName: "aroundBlank"; small: true; kind: "ghost"; visible: root.v.text !== ""; text: "Vaciar"; onClicked: linearize.blank() }
                Head { text: "El punto de trabajo" }
                Words { text: "Con saber una cosa basta" + (root.v.known ? ": el valor de " + root.v.known : "") + ". Lo demás sale de que nada cambie." }
                SimInput { key: "aroundPoint"; field: 180; value: root.v.point; onCommitted: text => linearize.put("point", text) }
                SimInput { key: "aroundJump"; label: root.v.drive ? root.v.drive + " salta" : "se suelta a"; value: root.v.jump || root.v.usual; onCommitted: text => linearize.put("jump", text) }
            }
            Column {
                Layout.alignment: Qt.AlignTop
                Layout.fillWidth: true
                spacing: 10
                opacity: linearize.busy ? 0.6 : 1
                Repeater { model: root.v.system; Formula { required property string modelData; objectName: "aroundSystem"; tex: modelData } }
                WarnNote { objectName: "aroundError"; visible: root.v.error !== ""; text: root.v.error }
                AcText { visible: !root.v.ready && root.v.error === ""; width: parent.width; wrapMode: Text.WordWrap; text: linearize.busy ? "Buscando el equilibrio…" : "Escribe las ecuaciones o elige un ejemplo."; font.pixelSize: 13; color: Theme.secondary }
                Flow {
                    visible: root.v.rests.length > 0
                    width: parent.width
                    spacing: 6
                    AcText { text: "Equilibrio"; height: 28; verticalAlignment: Text.AlignVCenter; font.pixelSize: 12; color: Theme.secondary }
                    Repeater { model: root.v.rests; ToggleChip { required property var modelData; objectName: "aroundRest:" + modelData.id; limit: bench.width - 2 * Theme.card_x; text: modelData.text; on: root.v.pick === modelData.id; onClicked: linearize.put("pick", modelData.id) } }
                }
                Column {
                    visible: root.v.ready
                    width: parent.width
                    spacing: 10
                    Head { text: "El modelo lineal" }
                    Repeater { model: root.v.model; Formula { required property string modelData; objectName: "aroundModel"; tex: modelData } }
                    Words { text: "δ es lo que cada cosa se aparta de su valor en el equilibrio." }
                    Flow {
                        width: parent.width
                        spacing: 8
                        AcButton { objectName: "aroundToStates"; small: true; text: "Llevar a «Variables de estado»"; width: Math.min(implicitWidth, parent.width); onClicked: linearize.toStates() }
                        AcButton { objectName: "aroundToLoop"; visible: root.v.toLoop; small: true; text: "Llevar a «El lazo»"; onClicked: linearize.toLoop() }
                        NoteButton { source: "linearize" }
                    }
                    SimKpis { objectName: "aroundKpis"; width: parent.width; rows: root.v.kpi }
                    Repeater { model: root.v.notes; WarnNote { required property string modelData; objectName: "aroundNote"; text: modelData } }
                    PickStrip { bar.small: true; bar.objectName: "aroundPlots"; rows: root.v.plots; now: root.v.plot; onChosen: id => linearize.show(id) }
                    AcPlot { objectName: "aroundPlot"; width: parent.width; height: 320; figure: linearize.figure }
                    Words { text: root.v.about }
                }
            }
        }
    }
    AcCard {
        visible: root.v.ready
        objectName: "aroundSteps"
        width: root.width
        AcText { width: parent.width; text: "Cómo se hace"; font.pixelSize: 15; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
        Repeater {
            model: root.v.steps
            Column {
                id: line
                required property var modelData
                width: parent.width
                spacing: 6
                Head { text: line.modelData.title }
                Repeater { model: line.modelData.lines; Formula { required property string modelData; tex: modelData } }
                Words { visible: text !== ""; text: line.modelData.text }
            }
        }
        Repeater {
            model: root.v.checks
            Words { required property var modelData; objectName: "aroundCheck"; font.pixelSize: 13; color: modelData.ok ? Theme.success_ink : Theme.error_ink; text: (modelData.ok ? "✓ " : "✗ ") + modelData.text }
        }
    }
}
