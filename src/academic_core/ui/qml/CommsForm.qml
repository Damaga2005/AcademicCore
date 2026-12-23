// SPDX-License-Identifier: MIT
// La herramienta, su tipo, los ejemplos y los datos; debajo, lo que sale.
import QtQuick
import QtQuick.Layouts

AcCard {
    id: root
    readonly property var v: comms.view
    readonly property real inside: width - 2 * Theme.card_x
    PickStrip { width: Math.min(parent.width, bar.implicitWidth); bar.objectName: "commsMode"; rows: root.v.modes; now: root.v.mode; onChosen: id => comms.choose(id) }
    Flow {
        width: parent.width
        spacing: 6
        AcText { text: "Ejemplos"; height: 28; verticalAlignment: Text.AlignVCenter; font.pixelSize: 12; color: Theme.secondary }
        Repeater {
            model: root.v.examples
            ToggleChip { required property var modelData; objectName: "commsExample:" + modelData.id; limit: root.inside; text: modelData.text; on: root.v.example === modelData.id; onClicked: comms.example(modelData.id) }
        }
    }
    GridLayout {
        width: root.inside
        columns: root.inside >= 700 ? 4 : root.inside >= 330 ? 2 : 1
        columnSpacing: 10; rowSpacing: 8
        uniformCellWidths: true
        Column {
            visible: root.v.picks.length > 0
            Layout.fillWidth: true
            spacing: 3
            AcText { width: parent.width; elide: Text.ElideRight; text: root.v.mode === "codes" ? "Código" : "Modulación"; font.pixelSize: 12; font.weight: Font.DemiBold }
            AcComboBox {
                objectName: "commsPick"
                width: parent.width
                model: root.v.picks.map(o => o.text)
                currentIndex: root.v.picks.findIndex(o => o.id === root.v.picked)
                Accessible.name: root.v.mode === "codes" ? "Código" : "Modulación"
                onActivated: i => comms.put(root.v.pick, root.v.picks[i].id)
            }
        }
        Repeater {
            model: root.v.fields
            Column {
                id: entry
                required property var modelData
                Layout.fillWidth: true
                Layout.columnSpan: modelData.wide ? Math.min(parent.columns, root.v.mode === "noise" ? 4 : 1) : 1
                spacing: 3
                AcText { width: parent.width; elide: Text.ElideRight; text: entry.modelData.label; font.pixelSize: 12; font.weight: Font.DemiBold }
                CommitField { objectName: "comms:" + entry.modelData.key; width: parent.width; height: 34; mono: true; name: entry.modelData.label; placeholderText: entry.modelData.hint; value: entry.modelData.value; onCommitted: text => comms.put(entry.modelData.key, text) }
            }
        }
    }
    WarnNote { objectName: "commsError"; visible: root.v.error !== ""; width: parent.width; text: root.v.error }
    AcText { visible: !root.v.ready && root.v.error === ""; text: "Calculando…"; font.pixelSize: 13; color: Theme.secondary }
    SimKpis { objectName: "commsKpis"; visible: root.v.ready; width: parent.width; rows: root.v.kpi }
    Repeater { model: root.v.ready ? root.v.notes : []; WarnNote { required property string modelData; objectName: "commsNote"; width: root.inside; text: modelData } }
}
