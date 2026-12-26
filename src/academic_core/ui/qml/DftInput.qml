// SPDX-License-Identifier: MIT
// Los datos: una señal para calcular su DFT, los picos y ceros de una gráfica, o los máximos y mínimos de un eco.
import QtQuick
import QtQuick.Layouts

AcCard {
    id: root
    readonly property var v: dft.view
    readonly property real inside: width - 2 * Theme.card_x
    component Entry: Column {
        id: entry
        property string label
        property string key
        property string hint
        spacing: 3
        AcText { width: parent.width; elide: Text.ElideRight; text: entry.label; font.pixelSize: 12; font.weight: Font.DemiBold }
        CommitField { objectName: "dft:" + entry.key; width: parent.width; height: 34; mono: true; name: entry.label; placeholderText: entry.hint; value: root.v.texts[entry.key] ?? ""; onCommitted: text => dft.put(entry.key, text) }
    }
    component Choice: Column {
        id: choice
        property string label
        property string key
        readonly property var options: root.v.choices[key]
        spacing: 3
        AcText { width: parent.width; elide: Text.ElideRight; text: choice.label; font.pixelSize: 12; font.weight: Font.DemiBold }
        AcComboBox {
            objectName: "dftPick:" + choice.key
            width: parent.width
            model: choice.options.map(o => o.text)
            currentIndex: choice.options.findIndex(o => o.id === (root.v.texts[choice.key] ?? ""))
            Accessible.name: choice.label
            onActivated: i => dft.put(choice.key, choice.options[i].id)
        }
    }
    component Fields: GridLayout {
        width: root.inside
        columns: root.inside >= 700 ? 4 : 2
        columnSpacing: 10; rowSpacing: 8
        uniformCellWidths: true
    }
    PickStrip { width: Math.min(parent.width, bar.implicitWidth); bar.objectName: "dftMode"; rows: root.v.modes; now: root.v.mode; onChosen: id => dft.setMode(id) }
    Flow {
        visible: root.v.examples.length > 0
        width: parent.width
        spacing: 6
        AcText { text: "Ejemplos"; height: 28; verticalAlignment: Text.AlignVCenter; font.pixelSize: 12; color: Theme.secondary }
        Repeater {
            model: root.v.examples
            ToggleChip { required property var modelData; objectName: "dftExample:" + modelData.id; limit: root.inside; text: modelData.text; on: root.v.example === modelData.id; onClicked: dft.example(modelData.id) }
        }
    }
    Loader {
        width: root.inside
        sourceComponent: ({ make: made, read: read, echo: echoed })[root.v.mode]
    }
    Component {
        id: made
        Column {
            spacing: 8
            Entry { width: parent.width; label: "x[n]"; key: "text"; hint: "3cos(2π·0,15n) + 5cos(2π·0,25n)" }
            Fields {
                Entry { Layout.fillWidth: true; label: "Muestras, L"; key: "L" }
                Entry { Layout.fillWidth: true; label: "N de la DFT"; key: "N"; hint: "L" }
                Choice { Layout.fillWidth: true; label: "Ventana"; key: "window" }
                Entry { Layout.fillWidth: true; label: "f_m (" + root.v.texts.unit + ")"; key: "fm"; hint: "sin ella, en F" }
                Choice { Layout.fillWidth: true; label: "Unidad"; key: "unit" }
            }
        }
    }
    Component {
        id: read
        Column {
            spacing: 8
            Entry { width: parent.width; label: "Picos: k y |Y|; k y |Y|…"; key: "peaks"; hint: "200 100; 240 50" }
            Fields {
                Entry { Layout.fillWidth: true; label: "N"; key: "N" }
                Entry { Layout.fillWidth: true; label: "Un cero, en k"; key: "zeros"; hint: "no se ve" }
                Entry { Layout.fillWidth: true; label: "Es el cero número"; key: "nth"; hint: "1" }
                Entry { Layout.fillWidth: true; label: "L, si se sabe"; key: "L"; hint: "se lee del cero" }
                Choice { Layout.fillWidth: true; label: "Ventana"; key: "window" }
                Entry { Layout.fillWidth: true; label: "f_m (" + root.v.texts.unit + ")"; key: "fm"; hint: "sin ella, en F" }
                Choice { Layout.fillWidth: true; label: "Unidad"; key: "unit" }
                Entry { Layout.fillWidth: true; visible: root.v.texts.model !== ""; label: root.v.texts.fm ? "Tono (" + root.v.texts.unit + ")" : "Tono, F"; key: "tone"; hint: "se busca" }
            }
            Choice { width: Math.min(parent.width, 360); label: "Qué hay delante"; key: "model" }
        }
    }
    Component {
        id: echoed
        Fields {
            Entry { Layout.fillWidth: true; label: "N"; key: "N" }
            Entry { Layout.fillWidth: true; label: "De un máximo a otro, Δk"; key: "dk" }
            Entry { Layout.fillWidth: true; label: "Máximo de |Y|"; key: "high" }
            Entry { Layout.fillWidth: true; label: "Mínimo de |Y|"; key: "low" }
            Choice { Layout.fillWidth: true; label: "En k = 0 hay un"; key: "start" }
            Choice { Layout.fillWidth: true; label: "Tipo"; key: "kind" }
            Entry { Layout.fillWidth: true; label: "f_m (" + root.v.texts.unit + ")"; key: "fm"; hint: "en muestras" }
            Choice { Layout.fillWidth: true; label: "Unidad"; key: "unit" }
        }
    }
    AcText {
        width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.secondary
        text: ({ make: "Se toman las muestras de 0 a L − 1. Con N mayor que L se añaden ceros detrás.",
                 read: "Copia los valores que marca la gráfica. L sale de la distancia de un pico a un cero; si no hay ninguno, escríbela. Con un multiplexor delante, el mismo tono entra por todas las señales.",
                 echo: "Una señal más su copia retrasada deja un espectro ondulado. Vale si la entrada tiene |X[k]| plano, como un δ; si no, se suma la forma de la señal." })[root.v.mode]
    }
    WarnNote { objectName: "dftError"; visible: root.v.error !== ""; width: parent.width; text: root.v.error }
    AcText { visible: !root.v.ready && root.v.error === ""; text: "Calculando…"; font.pixelSize: 13; color: Theme.secondary }
    NoteButton { visible: root.v.ready && root.v.error === ""; source: "dft" }
    SimKpis { objectName: "dftKpis"; visible: root.v.ready; width: parent.width; rows: root.v.kpi }
    Repeater { model: root.v.ready ? root.v.notes : []; WarnNote { required property string modelData; objectName: "dftNote"; width: root.inside; text: modelData } }
}
