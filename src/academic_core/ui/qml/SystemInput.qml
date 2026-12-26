// SPDX-License-Identifier: MIT
// El sistema, la entrada y cómo se han entendido.
import QtQuick
import QtQuick.Layouts

AcCard {
    id: root
    readonly property var v: dsys.view
    component Words: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.secondary }
    component Entry: Column {
        id: entry
        property alias label: tag.text
        property string key
        property string hint
        spacing: 3
        AcText { id: tag; font.pixelSize: 12; font.weight: Font.DemiBold }
        CommitField { objectName: "sys:" + entry.key; width: parent.width; height: 36; mono: entry.key !== "rate"; name: entry.label; value: root.v[entry.key]; placeholderText: entry.hint; onCommitted: text => dsys.put(entry.key, text) }
    }
    Flow {
        width: parent.width
        spacing: 6
        AcText { text: "Ejemplos"; height: 28; verticalAlignment: Text.AlignVCenter; font.pixelSize: 12; color: Theme.secondary }
        Repeater {
            model: root.v.examples
            ToggleChip { required property var modelData; objectName: "sysExample:" + modelData.id; limit: root.width - 2 * Theme.card_x; text: modelData.text; on: root.v.example === modelData.id; onClicked: dsys.example(modelData.id) }
        }
    }
    Entry { width: parent.width; label: "Sistema"; key: "system"; hint: "y[n] = x[n] + 0.8·y[n−50]" }
    GridLayout {
        width: parent.width
        columns: width >= 560 ? 2 : 1
        columnSpacing: 14; rowSpacing: 10
        Entry { Layout.fillWidth: true; label: "Entrada x[n]"; key: "entry"; hint: "3 + 2cos(2πn/4), u[n], 0.5^n u[n], p5[n+2]" }
        Entry { Layout.fillWidth: parent.columns === 1; Layout.preferredWidth: parent.columns === 1 ? -1 : 210; label: "Frecuencia de muestreo (Hz)"; key: "rate"; hint: "opcional" }
    }
    Words { text: "Se entienden y[n] − 0.5·y[n−1] = x[n] + x[n+1]; h[n] = δ[n] − 0.5δ[n−10]; h[n] = 0.9^n·u[n−2]; H(z) = z/((z−0.5)(z+0.2)). p5[n] vale 1 en las 5 muestras de n = 0 a 4. La entrada puede ser una suma de cosenos que duran siempre o una señal que empieza en algún n." }
    WarnNote { objectName: "sysError"; visible: root.v.error !== ""; width: parent.width; text: root.v.error }
    AcText { visible: !root.v.ready && root.v.error === ""; text: "Calculando…"; font.pixelSize: 13; color: Theme.secondary }
    Column {
        visible: root.v.ready
        width: parent.width
        spacing: 10
        opacity: dsys.busy ? 0.6 : 1
        AcText { objectName: "sysForm"; width: parent.width; text: "Entendido como: " + root.v.form.toLowerCase(); font.pixelSize: 12; color: Theme.secondary; wrapMode: Text.WordWrap }
        Repeater { model: root.v.formulas; MonoText { required property var modelData; objectName: "sysFormula"; width: parent.width; wrapMode: Text.Wrap; text: modelData.text; Accessible.name: modelData.name + ": " + text } }
        NoteButton { visible: root.v.ready && root.v.error === ""; source: "dsys" }
        SimKpis { objectName: "sysKpis"; width: parent.width; rows: root.v.kpi }
        Repeater { model: root.v.notes; WarnNote { required property string modelData; objectName: "sysNote"; width: parent.width; text: modelData } }
    }
}
