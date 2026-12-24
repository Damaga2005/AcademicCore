// SPDX-License-Identifier: MIT
// La plantilla: tipo, bordes, decibelios y f_m; debajo, la técnica y lo que sale.
import QtQuick
import QtQuick.Layouts

AcCard {
    id: root
    readonly property var v: spec.view
    readonly property real inside: width - 2 * Theme.card_x
    readonly property string unit: v.texts.fm ? "Hz" : "F"
    component Entry: Column {
        id: entry
        property string label
        property string key
        property string hint
        Layout.fillWidth: true
        spacing: 3
        AcText { width: parent.width; elide: Text.ElideRight; text: entry.label; font.pixelSize: 12; font.weight: Font.DemiBold }
        CommitField { objectName: "spec:" + entry.key; width: parent.width; height: 34; mono: true; name: entry.label; placeholderText: entry.hint; value: root.v.texts[entry.key] ?? ""; onCommitted: text => spec.put(entry.key, text) }
    }
    component Choice: Column {
        id: choice
        property string label
        property string key
        readonly property var options: root.v.choices[key]
        Layout.fillWidth: true
        spacing: 3
        AcText { width: parent.width; elide: Text.ElideRight; text: choice.label; font.pixelSize: 12; font.weight: Font.DemiBold }
        AcComboBox {
            objectName: "specPick:" + choice.key
            width: parent.width
            model: choice.options.map(o => o.text)
            currentIndex: choice.options.findIndex(o => o.id === root.v.texts[choice.key])
            Accessible.name: choice.label
            onActivated: i => spec.put(choice.key, choice.options[i].id)
        }
    }
    component Fields: GridLayout {
        width: root.inside
        columns: root.inside >= 700 ? 4 : 2
        columnSpacing: 10; rowSpacing: 8
        uniformCellWidths: true
    }
    PickStrip { width: Math.min(parent.width, bar.implicitWidth); bar.objectName: "specKind"; rows: root.v.choices.kind; now: root.v.texts.kind; onChosen: id => spec.put("kind", id) }
    Flow {
        width: parent.width
        spacing: 6
        AcText { text: "Ejemplos"; height: 28; verticalAlignment: Text.AlignVCenter; font.pixelSize: 12; color: Theme.secondary }
        Repeater {
            model: root.v.examples
            ToggleChip { required property var modelData; objectName: "specExample:" + modelData.id; limit: root.inside; text: modelData.text; on: root.v.example === modelData.id; onClicked: spec.example(modelData.id) }
        }
    }
    Fields {
        Entry { label: (root.v.double ? "Bordes de paso (" : "Borde de paso (") + root.unit + ")"; key: "keep"; hint: root.v.double ? "300; 3400" : "" }
        Entry { label: (root.v.double ? "Bordes atenuados (" : "Borde atenuado (") + root.unit + ")"; key: "stop"; hint: root.v.double ? "150; 3800" : "" }
        Entry { label: "Rizado de paso (dB)"; key: "rp" }
        Entry { label: "Atenuación (dB)"; key: "rs" }
        Entry { label: "f_m (Hz)"; key: "fm"; hint: "sin ella, en F" }
        Choice { label: "Técnica"; key: "method" }
        Entry { label: root.v.iir ? "Orden" : "Longitud L"; key: "size"; hint: root.v.iir ? "el menor" : "la menor" }
        Choice { label: "Coeficientes"; key: "bits" }
    }
    Entry { width: Math.min(parent.width, 460); label: "Qué les hace a estos tonos (" + root.unit + ")"; key: "tones"; hint: "1000; 5000" }
    AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.secondary; text: "El rizado va del máximo al mínimo de la banda de paso, y la atenuación se cuenta desde ese máximo. Con dos bordes, sepáralos con punto y coma." }
    WarnNote { objectName: "specError"; visible: root.v.error !== ""; width: parent.width; text: root.v.error }
    AcText { visible: !root.v.ready && root.v.error === ""; text: "Calculando…"; font.pixelSize: 13; color: Theme.secondary }
    NoteButton { visible: root.v.ready && root.v.error === ""; source: "spec" }
    SimKpis { objectName: "specKpis"; visible: root.v.ready; width: parent.width; rows: root.v.kpi }
    Repeater { model: root.v.ready ? root.v.notes : []; WarnNote { required property string modelData; objectName: "specNote"; width: root.inside; text: modelData } }
}
