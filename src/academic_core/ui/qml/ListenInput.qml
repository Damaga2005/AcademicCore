// SPDX-License-Identifier: MIT
// Qué suena: un barrido, un tono, unas teclas de teléfono o un archivo; y los botones para oírlo.
import QtQuick
import QtQuick.Layouts

AcCard {
    id: root
    readonly property var v: ear.view
    readonly property real inside: width - 2 * Theme.card_x
    component Entry: Column {
        id: entry
        property string label
        property string key
        property string hint
        Layout.fillWidth: true
        spacing: 3
        AcText { width: parent.width; elide: Text.ElideRight; text: entry.label; font.pixelSize: 12; font.weight: Font.DemiBold }
        CommitField { objectName: "ear:" + entry.key; width: parent.width; height: 34; mono: true; name: entry.label; placeholderText: entry.hint; value: root.v.texts[entry.key] ?? ""; onCommitted: text => ear.put(entry.key, text) }
    }
    component Fields: GridLayout {
        width: root.inside
        columns: root.inside >= 700 ? 4 : 2
        columnSpacing: 10; rowSpacing: 8
        uniformCellWidths: true
    }
    PickStrip { width: Math.min(parent.width, bar.implicitWidth); bar.objectName: "earMode"; rows: root.v.modes; now: root.v.mode; onChosen: id => ear.setMode(id) }
    Flow {
        visible: root.v.examples.length > 0
        width: parent.width
        spacing: 6
        AcText { text: "Ejemplos"; height: 28; verticalAlignment: Text.AlignVCenter; font.pixelSize: 12; color: Theme.secondary }
        Repeater {
            model: root.v.examples
            ToggleChip { required property var modelData; objectName: "earExample:" + modelData.id; limit: root.inside; text: modelData.text; on: root.v.example === modelData.id; onClicked: ear.example(modelData.id) }
        }
    }
    Loader {
        width: root.inside
        sourceComponent: ({ sweep: sweeping, tone: toned, keys: dialed, file: filed })[root.v.mode]
    }
    Component {
        id: sweeping
        Fields {
            Entry { label: "Desde (Hz)"; key: "lo" }
            Entry { label: "Hasta (Hz)"; key: "hi" }
            Entry { label: "Dura (s)"; key: "seconds" }
            Entry { label: "f_m (Hz)"; key: "fm" }
        }
    }
    Component {
        id: toned
        Fields {
            Entry { label: "Frecuencia (Hz)"; key: "freq" }
            Entry { label: "f_m (Hz)"; key: "fm" }
        }
    }
    Component {
        id: dialed
        Column {
            spacing: 10
            Fields {
                Entry { label: "Teclas"; key: "text"; hint: "934 012 345" }
                Entry { label: "Cada una (ms)"; key: "each" }
                Entry { label: "Pausa (ms)"; key: "gap"; hint: "0" }
                Entry { label: "Señal a ruido (dB)"; key: "snr"; hint: "sin ruido" }
                Entry { label: "f_m (Hz)"; key: "fm" }
            }
            Grid {
                columns: 5
                spacing: 6
                Repeater {
                    model: ["1", "2", "3", "A", "<", "4", "5", "6", "B", "", "7", "8", "9", "C", "", "*", "0", "#", "D"]
                    Item {
                        id: cell
                        required property string modelData
                        width: 40; height: 32
                        AcButton { objectName: "earKey:" + cell.modelData; visible: cell.modelData !== ""; anchors.fill: parent; small: true; text: cell.modelData === "<" ? "⌫" : cell.modelData; Accessible.name: cell.modelData === "<" ? "Borrar la última" : "Tecla " + cell.modelData; onClicked: ear.press(cell.modelData) }
                    }
                }
            }
        }
    }
    Component {
        id: filed
        Column {
            spacing: 8
            Row {
                spacing: 10
                AcButton { id: open; objectName: "earOpen"; text: "Abrir WAV…"; onClicked: ear.pickFile() }
                AcText { objectName: "earFile"; anchors.verticalCenter: parent.verticalCenter; width: Math.min(implicitWidth, root.inside - open.width - 10); elide: Text.ElideMiddle; text: root.v.file || "Ningún archivo"; font.pixelSize: 13; color: Theme.secondary }
            }
            Fields { Entry { label: "Bajar f_m a (Hz)"; key: "fm"; hint: "la del archivo" } }
        }
    }
    AcText {
        width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.secondary
        text: ({ sweep: "Un tono que cambia de frecuencia a ritmo constante.",
                 tone: "Prueba con una frecuencia por encima de f_m/2.",
                 keys: "Cada tecla son dos tonos a la vez. El ruido es siempre el mismo, para poder comparar.",
                 file: "WAV sin comprimir, los primeros 30 s; si es estéreo, la media de los canales. Al bajar f_m se cogen menos muestras sin filtrar antes, para oír lo que se pliega." })[root.v.mode]
    }
    Flow {
        visible: root.v.ready
        width: parent.width
        spacing: 8
        AcButton { objectName: "earPlay"; small: true; text: root.v.before ? "▶ Muestreado" : "▶ Escuchar"; Accessible.name: "Escuchar el sonido muestreado"; onClicked: ear.play(false) }
        AcButton { objectName: "earPlayBefore"; visible: root.v.before; small: true; text: "▶ Original"; Accessible.name: "Escuchar el original"; onClicked: ear.play(true) }
        AcButton { objectName: "earStop"; small: true; text: "Parar"; onClicked: ear.stop() }
        AcButton { objectName: "earSave"; small: true; text: "Guardar WAV…"; onClicked: ear.save() }
    }
    WarnNote { objectName: "earHeard"; visible: root.v.heard !== ""; width: parent.width; text: root.v.heard }
    WarnNote { objectName: "earError"; visible: root.v.error !== ""; width: parent.width; text: root.v.error }
    AcText { visible: !root.v.ready && root.v.error === "" && !root.v.empty; text: "Calculando…"; font.pixelSize: 13; color: Theme.secondary }
    SimKpis { objectName: "earKpis"; visible: root.v.ready; width: parent.width; rows: root.v.kpi }
    Repeater { model: root.v.ready ? root.v.notes : []; WarnNote { required property string modelData; objectName: "earNote"; width: root.inside; text: modelData } }
}
