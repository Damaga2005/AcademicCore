// SPDX-License-Identifier: MIT
// La herramienta, su tipo, los ejemplos y los datos; debajo, lo que sale.
import QtQuick
import QtQuick.Layouts

AcCard {
    id: root
    required property var panel
    required property string tag
    readonly property var v: root.panel.view
    readonly property real inside: width - 2 * Theme.card_x
    PickStrip { width: Math.min(parent.width, bar.implicitWidth); bar.objectName: root.tag + "Mode"; rows: root.v.modes; now: root.v.mode; onChosen: id => root.panel.choose(id) }
    Flow {
        width: parent.width
        spacing: 6
        AcText { text: "Ejemplos"; height: 28; verticalAlignment: Text.AlignVCenter; font.pixelSize: 12; color: Theme.secondary }
        Repeater {
            model: root.v.examples
            ToggleChip { required property var modelData; objectName: root.tag + "Example:" + modelData.id; limit: root.inside; text: modelData.text; on: root.v.example === modelData.id; onClicked: root.panel.example(modelData.id) }
        }
    }
    GridLayout {
        width: root.inside
        columns: root.inside >= 700 ? 4 : root.inside >= 330 ? 2 : 1
        columnSpacing: 10; rowSpacing: 8
        uniformCellWidths: true
        Repeater {
            model: root.v.fields
            Column {
                id: entry
                required property var modelData
                readonly property bool choice: modelData.options.length > 0
                Layout.fillWidth: true
                Layout.columnSpan: modelData.wide ? parent.columns : 1
                spacing: 3
                AcText { width: parent.width; elide: Text.ElideRight; text: entry.modelData.label; font.pixelSize: 12; font.weight: Font.DemiBold }
                CommitField { visible: !entry.choice; objectName: root.tag + ":" + entry.modelData.key; width: parent.width; height: 34; mono: true; name: entry.modelData.label; placeholderText: entry.modelData.hint; value: entry.modelData.value; onCommitted: text => root.panel.put(entry.modelData.key, text) }
                AcComboBox {
                    visible: entry.choice
                    objectName: root.tag + "Pick:" + entry.modelData.key
                    width: parent.width
                    model: entry.modelData.options.map(o => o.text)
                    currentIndex: entry.modelData.options.findIndex(o => o.id === entry.modelData.value)
                    Accessible.name: entry.modelData.label
                    onActivated: i => root.panel.put(entry.modelData.key, entry.modelData.options[i].id)
                }
            }
        }
    }
    WarnNote { objectName: root.tag + "Error"; visible: root.v.error !== ""; width: parent.width; text: root.v.error }
    AcText { visible: !root.v.ready && root.v.error === ""; text: "Calculando…"; font.pixelSize: 13; color: Theme.secondary }
    NoteButton { visible: root.v.ready; source: root.panel === comms ? "comms" : "samples" }
    SimKpis { objectName: root.tag + "Kpis"; visible: root.v.ready; width: parent.width; rows: root.v.kpi }
    Repeater { model: root.v.ready ? root.v.notes : []; WarnNote { required property string modelData; objectName: root.tag + "Note"; width: root.inside; text: modelData } }
}
