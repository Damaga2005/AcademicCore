// SPDX-License-Identifier: MIT
// Control en variables de estado: el sistema y lo que se le pide a la izquierda; gráficas y medidas a la derecha; debajo, el desarrollo.
import QtQuick
import QtQuick.Layouts

Column {
    id: root
    spacing: 18
    readonly property var v: statelab.view
    component Words: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.secondary }
    component Rows: Column {
        id: lines
        property var rows: []
        width: parent.width
        spacing: 14
        Repeater {
            model: lines.rows
            Column {
                id: line
                required property var modelData
                width: lines.width
                spacing: 6
                AcText { width: parent.width; wrapMode: Text.WordWrap; text: line.modelData.title; font.pixelSize: 13; font.weight: Font.DemiBold }
                Repeater { model: line.modelData.lines; MathText { required property string modelData; width: line.width; tex: modelData; size: 17 } }
                Words { visible: text !== ""; text: line.modelData.text }
            }
        }
    }
    Component.onCompleted: statelab.start()
    Component.onDestruction: statelab.leave()
    AcCard {
        id: bench
        width: root.width
        Flow {
            width: parent.width
            spacing: 6
            AcText { text: "Ejemplos"; height: 28; verticalAlignment: Text.AlignVCenter; font.pixelSize: 12; color: Theme.secondary }
            Repeater {
                model: root.v.examples
                ToggleChip { required property var modelData; objectName: "stateExample:" + modelData.id; limit: bench.width - 2 * Theme.card_x; text: modelData.text; on: root.v.example === modelData.id; onClicked: statelab.example(modelData.id) }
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
                PickStrip { bar.objectName: "stateModes"; bar.small: true; rows: statelab.modes; now: root.v.mode; onChosen: id => statelab.setMode(id) }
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
                            onCommitted: text => statelab.put(item.name, text)
                        }
                    }
                }
                Column {
                    width: parent.width
                    spacing: 3
                    AcText { text: "Realimentación"; font.pixelSize: 12; font.weight: Font.DemiBold }
                    SimPick { key: "stateWay"; field: parent.width; rows: statelab.ways; current: root.v.way; onPicked: id => statelab.put("way", id) }
                    Words { text: root.v.about }
                }
                NoteButton { visible: root.v.ready && root.v.error === ""; source: "statelab" }
                Words { text: root.v.mode === "tf" ? "Se pasa a la forma canónica controlable." : "Los números de una fila, separados por espacios; las filas, por punto y coma. Los polos: −3; −2±2j." }
            }
            Column {
                Layout.alignment: Qt.AlignTop
                Layout.fillWidth: true
                spacing: 10
                opacity: statelab.busy ? 0.6 : 1
                WarnNote { objectName: "stateError"; visible: root.v.error !== ""; text: root.v.error }
                Repeater { model: root.v.model; MathText { required property string modelData; objectName: "stateModel"; width: parent.width; tex: modelData; size: 17 } }
                SimKpis { objectName: "stateKpis"; visible: root.v.ready; width: parent.width; rows: root.v.kpi }
                Repeater { model: root.v.notes; WarnNote { required property string modelData; objectName: "stateNote"; text: modelData } }
                PickStrip { visible: root.v.ready; bar.small: true; bar.objectName: "statePlots"; rows: root.v.plots; now: root.v.plot; onChosen: id => statelab.show(id) }
                AcPlot { objectName: "statePlot"; visible: !!statelab.figure; width: parent.width; height: 320; figure: statelab.figure }
                Words { visible: root.v.ready; text: root.v.plotAbout }
            }
        }
    }
    Repeater {
        model: root.v.parts
        AcCard {
            id: part
            required property var modelData
            objectName: "statePart"
            width: root.width
            AcText { width: parent.width; text: part.modelData.title; font.pixelSize: 15; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
            Rows { rows: part.modelData.rows }
        }
    }
    FoldCard {
        id: forms
        objectName: "stateForms"
        visible: root.v.forms.length > 0
        width: root.width
        heading: "Otras formas de escribirlo" + (root.v.sampled ? ", y muestreado" : "")
        open: root.v.sampled
        Rows { rows: forms.open ? root.v.forms : [] }
    }
    AcCard {
        visible: root.v.checks.length > 0
        width: root.width
        Repeater {
            model: root.v.checks
            Words { required property var modelData; objectName: "stateCheck"; font.pixelSize: 13; color: modelData.ok ? Theme.success_ink : Theme.error_ink; text: (modelData.ok ? "✓ " : "✗ ") + modelData.text }
        }
    }
}
