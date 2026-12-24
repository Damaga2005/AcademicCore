// SPDX-License-Identifier: MIT
// Qué se estudia y con qué datos: la tabla de señales, unos tonos, una banda o el reparto por turnos.
import QtQuick
import QtQuick.Layouts

AcCard {
    id: root
    readonly property var v: mux.view
    readonly property real inside: width - 2 * Theme.card_x
    component Entry: Column {
        id: entry
        property string label
        property string key
        property string hint
        property bool mono: true
        spacing: 3
        AcText { width: parent.width; elide: Text.ElideRight; text: entry.label; font.pixelSize: 12; font.weight: Font.DemiBold }
        CommitField { objectName: "mux:" + entry.key; width: parent.width; height: 34; mono: entry.mono; name: entry.label; placeholderText: entry.hint; value: root.v.texts[entry.key] ?? ""; onCommitted: text => mux.put(entry.key, text) }
    }
    component Pick: Column {
        id: choice
        property string label
        property string key
        property var options: []
        spacing: 3
        AcText { text: choice.label; font.pixelSize: 12; font.weight: Font.DemiBold }
        PickStrip { width: Math.min(root.inside, bar.implicitWidth); bar.objectName: "muxPick:" + choice.key; rows: choice.options; now: root.v.texts[choice.key] ?? ""; onChosen: id => mux.put(choice.key, id) }
    }
    PickStrip { width: Math.min(parent.width, bar.implicitWidth); bar.objectName: "muxMode"; rows: root.v.modes; now: root.v.mode; onChosen: id => mux.setMode(id) }
    Flow {
        visible: root.v.examples.length > 0
        width: parent.width
        spacing: 6
        AcText { text: "Ejemplos"; height: 28; verticalAlignment: Text.AlignVCenter; font.pixelSize: 12; color: Theme.secondary }
        Repeater {
            model: root.v.examples
            ToggleChip { required property var modelData; objectName: "muxExample:" + modelData.id; limit: root.inside; text: modelData.text; on: root.v.example === modelData.id; onClicked: mux.example(modelData.id) }
        }
    }
    Column {
        visible: root.v.mode === "many"
        width: parent.width
        spacing: 8
        RowLayout {  // las mismas anchuras que las filas
            visible: root.inside >= 700
            width: root.inside
            spacing: 8
            component Head: AcText { font.pixelSize: 12; font.weight: Font.DemiBold; elide: Text.ElideRight }
            Item { Layout.preferredWidth: 24 }
            Head { Layout.preferredWidth: 90; text: "B (" + root.v.texts.unit + ")" }
            Head { Layout.fillWidth: true; Layout.preferredWidth: 190; text: "Modulación" }
            Head { Layout.fillWidth: true; Layout.preferredWidth: 150; text: "Portadora" }
            Head { Layout.preferredWidth: 80; text: "Nivel" }
            Item { Layout.preferredWidth: 28 }
        }
        Repeater {
            model: root.v.rows.length  // solo el número: así, al cambiar un dato, el foco sigue donde estaba
            GridLayout {
                id: line
                required property int index
                readonly property var r: root.v.rows[index] ?? { name: "", width: "", kind: "base", carrier: "", level: "", moved: false }
                readonly property bool wide: root.inside >= 700
                width: root.inside
                columns: wide ? 6 : 3
                columnSpacing: 8; rowSpacing: 6
                AcText { text: line.r.name; font.pixelSize: 14; font.weight: Font.DemiBold; Layout.preferredWidth: 24 }
                CommitField { objectName: "muxWidth:" + line.index; Layout.preferredWidth: 90; Layout.fillWidth: !line.wide; Layout.preferredHeight: 34; mono: true; name: "Ancho de " + line.r.name + " en " + root.v.texts.unit; placeholderText: "B, " + root.v.texts.unit; value: line.r.width; onCommitted: text => mux.cell(line.index, 0, text) }
                AcComboBox {
                    objectName: "muxKind:" + line.index
                    Layout.fillWidth: true; Layout.preferredWidth: 190
                    model: root.v.kinds.map(k => k.text)
                    currentIndex: root.v.kinds.findIndex(k => k.id === line.r.kind)
                    Accessible.name: "Modulación de " + line.r.name
                    onActivated: i => mux.cell(line.index, 1, root.v.kinds[i].id)
                }
                AcButton { objectName: "muxDrop:" + line.index; visible: !line.wide; small: true; enabled: root.v.rows.length > 1; text: "✕"; Accessible.name: "Quitar " + line.r.name; onClicked: mux.drop(line.index) }
                CommitField { objectName: "muxCarrier:" + line.index; Layout.fillWidth: true; Layout.preferredWidth: 150; Layout.preferredHeight: 34; enabled: line.r.moved; opacity: enabled ? 1 : 0.45; mono: true; name: "Portadora de " + line.r.name; placeholderText: line.r.moved ? "portadora auto" : "sin portadora"; value: line.r.moved ? line.r.carrier : ""; onCommitted: text => mux.cell(line.index, 2, text) }
                CommitField { objectName: "muxLevel:" + line.index; Layout.preferredWidth: 80; Layout.fillWidth: !line.wide; Layout.preferredHeight: 34; mono: true; name: "Nivel de " + line.r.name; placeholderText: "nivel"; value: line.r.level; onCommitted: text => mux.cell(line.index, 3, text) }
                AcButton { objectName: "muxDropWide:" + line.index; visible: line.wide; small: true; enabled: root.v.rows.length > 1; text: "✕"; Accessible.name: "Quitar " + line.r.name; onClicked: mux.drop(line.index) }
            }
        }
        AcButton { objectName: "muxAdd"; small: true; enabled: !root.v.full; text: "Añadir señal"; onClicked: mux.add() }
        GridLayout {
            width: parent.width
            columns: width >= 700 ? 6 : width >= 420 ? 3 : 2
            columnSpacing: 10; rowSpacing: 8
            uniformCellWidths: true
            Entry { Layout.fillWidth: true; label: "f_m (" + root.v.texts.unit + ")"; key: "fm"; hint: "sin muestrear" }
            Entry { Layout.fillWidth: true; label: "Guarda"; key: "guard"; hint: "0" }
            Entry { Layout.fillWidth: true; label: "Filtro previo B'"; key: "cut"; hint: "ninguno" }
            Entry { Layout.fillWidth: true; label: "Tonos de prueba"; key: "tones"; hint: "4; 9" }
            Entry { Layout.fillWidth: true; label: "N de la DFT"; key: "N"; hint: "1024" }
            Entry { Layout.fillWidth: true; label: "Muestras, L"; key: "L"; hint: "N" }
        }
    }
    Column {
        visible: root.v.mode === "tones"
        width: parent.width
        spacing: 8
        Entry { width: parent.width; label: "x(t), con t en " + root.v.time; key: "text"; hint: "2cos(2π·2t) + cos(2π·6t)" }
        Entry { width: Math.min(parent.width, 180); label: "f_m (" + root.v.texts.unit + ")"; key: "fm" }
    }
    GridLayout {
        visible: root.v.mode === "band"
        width: parent.width
        columns: width >= 420 ? 3 : 1
        columnSpacing: 10; rowSpacing: 8
        uniformCellWidths: true
        Entry { Layout.fillWidth: true; label: "Desde (" + root.v.texts.unit + ")"; key: "lo"; hint: "0" }
        Entry { Layout.fillWidth: true; label: "Hasta"; key: "hi" }
        Entry { Layout.fillWidth: true; label: "f_m"; key: "fm"; hint: "solo las que valen" }
    }
    GridLayout {
        visible: root.v.mode === "turns"
        width: parent.width
        columns: width >= 700 ? 5 : 2
        columnSpacing: 10; rowSpacing: 8
        uniformCellWidths: true
        Entry { Layout.fillWidth: true; label: "Señales"; key: "count" }
        Entry { Layout.fillWidth: true; label: "B de cada una (" + root.v.texts.unit + ")"; key: "B" }
        Entry { Layout.fillWidth: true; label: "f_m de cada una"; key: "fm"; hint: "2B" }
        Entry { Layout.fillWidth: true; label: "Bits por muestra"; key: "bits"; hint: "sin cuantificar" }
        Entry { Layout.fillWidth: true; label: "Ranuras de más"; key: "extra"; hint: "0" }
    }
    Flow {
        width: parent.width
        spacing: 14
        Pick { label: "Unidad"; key: "unit"; options: root.v.units }
        Pick { visible: root.v.mode === "tones" || root.v.mode === "band"; label: "Para volver a t"; key: "dac"; options: root.v.dacs }
    }
    AcText {
        width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.secondary
        text: ({ many: "B es el ancho de cada señal en banda base. La portadora va en la unidad de arriba o como F = 1/4; vacía, se coloca sola. En AM, el nivel es el índice de modulación.",
                 tones: "Suma de cosenos y senos, también con productos y fase: cos(2π·3t + π/3). La unidad vale para f_m y para lo que va con t.",
                 band: "Una señal real con todo su espectro entre dos frecuencias. Desde 0, es el caso normal; desde más arriba, se puede plegar a propósito.",
                 turns: "En cada trama va una muestra de cada señal. Las ranuras de más sirven para sincronía o señalización." })[root.v.mode]
    }
    WarnNote { objectName: "muxError"; visible: root.v.error !== ""; width: parent.width; text: root.v.error }
    AcText { visible: !root.v.ready && root.v.error === ""; text: "Calculando…"; font.pixelSize: 13; color: Theme.secondary }
    NoteButton { visible: root.v.ready && root.v.error === ""; source: "mux" }
    SimKpis { objectName: "muxKpis"; visible: root.v.ready; width: parent.width; rows: root.v.kpi }
    Repeater { model: root.v.ready ? root.v.notes : []; WarnNote { required property string modelData; objectName: "muxNote"; width: root.inside; text: modelData } }
}
