// SPDX-License-Identifier: MIT
// El lazo: planta, controlador y ajuste a la izquierda; gráficas y medidas a la derecha.
import QtQuick
import QtQuick.Layouts

AcCard {
    id: root
    readonly property var v: loop.view
    component Words: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.secondary }
    component Head: AcText { font.pixelSize: 12; font.weight: Font.DemiBold }
    Component.onCompleted: loop.start()
    Component.onDestruction: loop.leave()
    Flow {
        width: parent.width
        spacing: 6
        AcText { text: "Ejemplos"; height: 28; verticalAlignment: Text.AlignVCenter; font.pixelSize: 12; color: Theme.secondary }
        Repeater {
            model: root.v.examples
            ToggleChip { required property var modelData; objectName: "loopExample:" + modelData.id; limit: root.width - 2 * Theme.card_x; text: modelData.text; on: root.v.example === modelData.id; onClicked: loop.example(modelData.id) }
        }
    }
    GridLayout {
        width: parent.width
        readonly property bool wide: width >= 760
        columns: wide ? 2 : 1
        columnSpacing: 22; rowSpacing: 14
        Column {
            Layout.alignment: Qt.AlignTop
            Layout.fillWidth: !parent.wide
            Layout.preferredWidth: parent.wide ? 290 : -1
            spacing: 12
            PickStrip { bar.objectName: "loopModes"; bar.small: true; rows: loop.modes; now: root.v.mode; onChosen: id => loop.setMode(id) }
            Column {
                width: parent.width
                spacing: 3
                Head { text: "Controlador" }
                SimPick { key: "loopKind"; field: parent.width; rows: root.v.kinds; current: root.v.choice.kind; onPicked: id => loop.put("kind", id) }
                Words { text: root.v.choice.about }
            }
            Column {
                visible: root.v.choice.ways.length > 1
                width: parent.width
                spacing: 3
                Head { text: "Cómo se ajusta" }
                SimPick { key: "loopTune"; field: parent.width; rows: root.v.choice.ways; current: root.v.choice.tune; onPicked: id => loop.put("tune", id) }
            }
            Flow {
                id: entries
                width: parent.width
                spacing: 12
                readonly property real half: Math.floor((width - 12) / 2)
                Repeater {
                    model: root.v.fields.length
                    ToolInput {
                        required property int index
                        readonly property var row: root.v.fields[index] ?? ({"name": "", "symbol": "", "unit": "", "note": "", "kind": "text", "value": "", "options": [], "usual": "", "needed": true, "wide": false})
                        width: row.wide ? entries.width : entries.half
                        item: row
                        onCommitted: text => loop.put(item.name, text)
                    }
                }
            }
            Words { text: root.v.mode === "tf" ? "Se escribe con s, números y + − · / ^ y paréntesis: 10(s+2)/(s(s^2+3s+9)). También vale 5k o 2u." : "Cada polo es un factor 1 + s/ω_p. Un 0 es un integrador; una frecuencia negativa, el semiplano derecho. Los complejos se ponen en «G(s) escrita»." }
        }
        Column {
            Layout.alignment: Qt.AlignTop
            Layout.fillWidth: true
            spacing: 10
            opacity: loop.busy ? 0.6 : 1
            WarnNote { objectName: "loopError"; visible: root.v.error !== ""; text: root.v.error }
            AcText { objectName: "loopWait"; visible: !root.v.ready && root.v.error === ""; text: "Estudiando el lazo…"; font.pixelSize: 13; color: Theme.secondary }
            Repeater { model: root.v.formulas; MonoText { required property var modelData; objectName: "loopFormula"; width: parent.width; wrapMode: Text.Wrap; text: modelData.name + " = " + modelData.text } }
            NoteButton { visible: root.v.ready && root.v.error === ""; source: "loop" }
            SimKpis { objectName: "loopKpis"; visible: root.v.ready; width: parent.width; rows: root.v.kpi }
            Repeater { model: root.v.notes; WarnNote { required property string modelData; objectName: "loopNote"; text: modelData } }
            PickStrip { visible: root.v.ready; bar.small: true; bar.objectName: "loopPlots"; rows: root.v.plots; now: root.v.plot; onChosen: id => loop.show(id) }
            AcPlot { objectName: "loopPlot"; visible: !!loop.figure; width: parent.width; height: loop.second ? 260 : 360; figure: loop.figure }
            AcPlot { objectName: "loopPhase"; visible: !!loop.second; width: parent.width; height: 240; figure: loop.second }
            Words { visible: root.v.ready; text: root.v.about }
            Column {
                objectName: "loopTuned"
                visible: root.v.tuned.length > 0
                width: parent.width
                spacing: 6
                Head { text: "Lo que pone el ajuste"; color: Theme.secondary }
                SimKpis { width: parent.width; rows: root.v.tuned }
                Repeater { model: root.v.steps; Words { required property var modelData; text: modelData.title + ": " + modelData.text } }
                AcButton { objectName: "loopKeep"; small: true; text: "Pasar a mano y retocar"; onClicked: loop.keep() }
            }
        }
    }
}
