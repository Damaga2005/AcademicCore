// SPDX-License-Identifier: MIT
// De una medida: la tabla del ensayo a la izquierda; el modelo que la sigue, a la derecha.
import QtQuick
import QtQuick.Layouts

AcCard {
    id: root
    readonly property var v: identify.view
    component Words: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.secondary }
    component Head: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; font.weight: Font.DemiBold }
    Component.onCompleted: identify.start()
    Component.onDestruction: identify.leave()
    Flow {
        width: parent.width
        spacing: 6
        AcText { text: "Ejemplos"; height: 28; verticalAlignment: Text.AlignVCenter; font.pixelSize: 12; color: Theme.secondary }
        Repeater { model: root.v.examples; ToggleChip { required property var modelData; objectName: "measured:" + modelData.id; limit: root.width - 2 * Theme.card_x; text: modelData.text; on: root.v.example === modelData.id; onClicked: identify.example(modelData.id) } }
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
            spacing: 10
            Head { text: "Lo que has medido" }
            Words { text: "Una fila por medida: el tiempo y la salida. La primera fila, los nombres con su unidad: «t (ms), v (V)». Si añades una columna «u» con la entrada, el escalón se lee de ahí." }
            CodeArea { objectName: "measuredText"; width: parent.width; lines: 10; height: Math.min(implicitHeight, 300); clip: true; name: "Medidas, una por línea"; value: root.v.text; onEdited: text => identify.write(text) }
            Flow {
                width: parent.width
                spacing: 8
                AcButton { objectName: "measuredImport"; small: true; text: "Importar CSV"; onClicked: identify.browse() }
                AcButton { objectName: "measuredBlank"; small: true; kind: "ghost"; visible: root.v.text !== ""; text: "Vaciar"; onClicked: identify.blank() }
            }
            Words { objectName: "measuredTruth"; visible: root.v.truth !== ""; color: Theme.warning_ink; text: "Datos simulados, no medidos: " + root.v.truth + "." }
            Flow {
                width: parent.width
                spacing: 12
                SimInput { key: "measuredAmp"; label: "la entrada salta"; value: root.v.amp; onCommitted: text => identify.put("amp", text) }
                SimInput { key: "measuredAt"; label: "en t ="; unit: "s"; value: root.v.at; onCommitted: text => identify.put("at", text) }
            }
            Head { text: "Forma del modelo" }
            SimPick { key: "measuredShape"; field: parent.width; rows: root.v.shapes; current: root.v.asked; onPicked: id => identify.put("shape", id) }
        }
        Column {
            Layout.alignment: Qt.AlignTop
            Layout.fillWidth: true
            spacing: 10
            opacity: identify.busy ? 0.6 : 1
            WarnNote { objectName: "measuredError"; visible: root.v.error !== ""; text: root.v.error }
            AcText { visible: !root.v.ready && root.v.error === ""; width: parent.width; wrapMode: Text.WordWrap; text: identify.busy ? "Buscando el modelo…" : "Pega tus medidas o elige un ejemplo."; font.pixelSize: 13; color: Theme.secondary }
            Column {
                visible: root.v.ready
                width: parent.width
                spacing: 10
                AcText { objectName: "measuredName"; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 17; font.weight: Font.DemiBold; text: root.v.shapes.find(s => s.id === root.v.shape)?.text ?? "" }
                MonoText { objectName: "measuredFormula"; width: parent.width; wrapMode: Text.Wrap; text: root.v.formula }
                Words { text: root.v.read + "." }
                Flow {
                    width: parent.width
                    spacing: 8
                    AcButton { objectName: "measuredToLoop"; small: true; text: "Llevar a «El lazo»"; onClicked: identify.toLoop() }
                    NoteButton { source: "identify" }
                }
                Words { visible: root.v.padded; text: "«El lazo» no admite e^(−L·s): allí el retardo va como (1 − L·s/2)/(1 + L·s/2), que se le parece mientras ω no pase de 1/L." }
                SimKpis { objectName: "measuredKpis"; width: parent.width; rows: root.v.kpi }
                Repeater { model: root.v.notes; WarnNote { required property string modelData; objectName: "measuredNote"; text: modelData } }
                PickStrip { bar.small: true; bar.objectName: "measuredPlots"; rows: root.v.plots; now: root.v.plot; onChosen: id => identify.show(id) }
                AcPlot { objectName: "measuredPlot"; width: parent.width; height: 340; figure: identify.figure }
                Words { text: root.v.about }
                Head { text: "Las formas, comparadas" }
                SimGrid { objectName: "measuredFits"; width: parent.width; heads: ["Forma", "Se separa", "R²", "ΔAICc"]; shares: [24, 10, 10, 8]; rows: root.v.fits.map(f => f.cells) }
                Words { text: "ΔAICc castiga las letras de más: 0 es la que mejor sale. Con menos de 6 de diferencia los datos no deciden, y se toma la más sencilla." }
                Head { visible: root.v.classic.length > 0; text: "Con las fórmulas de clase" }
                SimGrid { objectName: "measuredClassic"; visible: root.v.classic.length > 0; width: parent.width; least: 64; heads: ["", "Fórmulas", "Este ajuste"]; rows: root.v.classic }
                Words { visible: root.v.classic.length > 0; text: root.v.shape.startsWith("first") ? "La recta del logaritmo de lo que falta para llegar al final." : "El primer pico: su altura da ζ y su instante, ω_n. Solo mira una medida, así que es menos fino." }
                Head { visible: root.v.tuning.length > 0; text: "Primer ajuste del controlador (Ziegler-Nichols)" }
                SimGrid { objectName: "measuredTuning"; visible: root.v.tuning.length > 0; width: parent.width; least: 48; heads: ["", "K_p", "T_i", "T_d"]; rows: root.v.tuning }
                Words { visible: root.v.tuning.length > 0; text: "Es un punto de partida: suele dejar bastante oscilación. Compruébalo en «El lazo»." }
            }
        }
    }
}
