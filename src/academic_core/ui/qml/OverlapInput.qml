// SPDX-License-Identifier: MIT
// Las dos señales, en n o en t, y si se convolucionan o se correlacionan.
import QtQuick
import QtQuick.Layouts

AcCard {
    id: root
    readonly property var v: conv.view
    component Entry: Column {
        id: entry
        property alias label: tag.text
        property string key
        spacing: 3
        AcText { id: tag; font.pixelSize: 12; font.weight: Font.DemiBold }
        CommitField { objectName: "conv:" + entry.key; width: parent.width; height: 36; mono: true; name: entry.label; value: root.v[entry.key]; onCommitted: text => conv.put(entry.key, text) }
    }
    Flow {
        width: parent.width
        spacing: 10
        PickStrip { width: Math.min(parent.width, bar.implicitWidth); bar.objectName: "convMode"; rows: [{ id: "conv", text: "Convolución" }, { id: "corr", text: "Correlación" }]; now: root.v.mode; onChosen: id => conv.setMode(id) }
        PickStrip { width: Math.min(parent.width, bar.implicitWidth); bar.objectName: "convKind"; rows: [{ id: "n", text: "Muestras, n" }, { id: "t", text: "Continuas, t" }]; now: root.v.kind; onChosen: id => conv.setKind(id) }
    }
    Flow {
        width: parent.width
        spacing: 6
        AcText { text: "Ejemplos"; height: 28; verticalAlignment: Text.AlignVCenter; font.pixelSize: 12; color: Theme.secondary }
        Repeater {
            model: root.v.examples
            ToggleChip { required property var modelData; objectName: "convExample:" + modelData.id; limit: root.width - 2 * Theme.card_x; text: modelData.text; on: root.v.example === modelData.id; onClicked: conv.example(modelData.id) }
        }
    }
    GridLayout {
        width: parent.width
        columns: width >= 620 ? 2 : 1
        columnSpacing: 14; rowSpacing: 10
        uniformCellWidths: true
        Entry { Layout.fillWidth: true; label: root.v.names[0]; key: "first" }
        Entry { Layout.fillWidth: true; label: root.v.names[1]; key: "second" }
    }
    AcText {
        width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.secondary
        text: root.v.kind === "n" ? "Se entienden δ[n−2], u[n], p5[n] (cinco unos desde n = 0), 0,8^n, n, cos, sen, |n| y listas: {1, 2, ↑3}, con la flecha en n = 0. Sin flecha, la lista empieza en 0."
                                  : "Se entienden Π(t) (pulso de anchura 1), Λ(t) (triángulo de −1 a 1), u(t), δ(t), e^(−2t), cos, sen, t, |t| y potencias."
    }
    WarnNote { objectName: "convError"; visible: root.v.error !== ""; width: parent.width; text: root.v.error }
    AcText { visible: !root.v.ready && root.v.error === ""; text: "Calculando…"; font.pixelSize: 13; color: Theme.secondary }
    NoteButton { visible: root.v.ready && root.v.error === ""; source: "conv" }
    SimKpis { objectName: "convKpis"; visible: root.v.ready; width: parent.width; rows: root.v.kpi }
    Repeater { model: root.v.ready ? root.v.notes : []; WarnNote { required property string modelData; objectName: "convNote"; width: root.width - 2 * Theme.card_x; text: modelData } }
}
