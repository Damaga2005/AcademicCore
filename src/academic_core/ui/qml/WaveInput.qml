// SPDX-License-Identifier: MIT
// La señal, su periodo y cómo queda en el tiempo.
import QtQuick
import QtQuick.Layouts

Column {
    id: root
    readonly property var v: fou.view
    spacing: 18
    component Title: AcText { font.pixelSize: 15; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
    component Words: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.secondary }
    component Entry: Column {
        id: entry
        property alias label: tag.text
        property string key
        property string hint
        spacing: 3
        AcText { id: tag; font.pixelSize: 12; font.weight: Font.DemiBold }
        CommitField { objectName: "fou:" + entry.key; width: parent.width; height: 36; mono: true; name: entry.label; value: root.v[entry.key]; placeholderText: entry.hint; onCommitted: text => fou.put(entry.key, text) }
    }
    AcCard {
        id: card
        width: root.width
        Flow {
            width: parent.width
            spacing: 6
            AcText { text: "Ejemplos"; height: 28; verticalAlignment: Text.AlignVCenter; font.pixelSize: 12; color: Theme.secondary }
            Repeater {
                model: root.v.examples
                ToggleChip { required property var modelData; objectName: "fouExample:" + modelData.id; limit: card.width - 2 * Theme.card_x; text: modelData.text; on: root.v.example === modelData.id; onClicked: fou.example(modelData.id) }
            }
        }
        GridLayout {
            width: parent.width
            columns: width >= 620 ? 3 : 1
            columnSpacing: 14; rowSpacing: 10
            Entry { Layout.fillWidth: true; label: root.v.period === "" ? "Señal x(t)" : "Base x_b(t)"; key: "signal"; hint: "4Π((t + T/4)/(T/2))" }
            Entry { Layout.fillWidth: parent.columns === 1; Layout.preferredWidth: parent.columns === 1 ? -1 : 150; label: "Periodo T (" + root.v.unit + ")"; key: "period"; hint: "no se repite" }
            Column {
                Layout.alignment: Qt.AlignTop
                spacing: 6
                AcText { text: "Tiempo en"; font.pixelSize: 12; font.weight: Font.DemiBold }
                PickStrip { width: 176; bar.small: true; bar.objectName: "fouUnits"; rows: root.v.units; now: root.v.unit; onChosen: id => fou.setUnit(id) }
            }
        }
        Words { text: "Se entienden Π(t) (pulso de anchura 1), Λ(t) (triángulo de −1 a 1), u(t), δ(t), sinc(t) = sen(πt)/(πt), cos, sen, e^(−2t), |t|, potencias, T y π. Los números van en la unidad elegida." }
        WarnNote { objectName: "fouError"; visible: root.v.error !== ""; width: parent.width; text: root.v.error }
        AcText { visible: !root.v.ready && root.v.error === ""; text: "Calculando…"; font.pixelSize: 13; color: Theme.secondary }
        NoteButton { visible: root.v.ready && root.v.error === ""; source: "fou" }
        SimKpis { objectName: "fouKpis"; visible: root.v.ready; width: parent.width; rows: root.v.kpi; opacity: fou.busy ? 0.6 : 1 }
        Repeater { model: root.v.ready ? root.v.notes : []; WarnNote { required property string modelData; objectName: "fouNote"; width: card.width - 2 * Theme.card_x; text: modelData } }
    }
    AcCard {
        visible: root.v.ready
        width: root.width
        Title { text: "En el tiempo" }
        Column {
            visible: root.v.periodic && root.v.partial.length > 0
            width: parent.width
            spacing: 6
            Words { text: "Armónicos que se suman" }
            PickStrip { width: Math.min(parent.width, 320); bar.small: true; bar.objectName: "fouTerms"; rows: root.v.steps; now: root.v.terms; onChosen: id => fou.setTerms(id) }
        }
        AcPlot { objectName: "fouSignalPlot"; visible: !!fou.signal; width: parent.width; height: 270; figure: fou.signal; options: fou.marks.x }
        StepList { objectName: "fouPartial"; visible: rows.length > 0; width: parent.width; rows: root.v.partial }
        SimGrid { objectName: "fouPieces"; visible: root.v.pieces.length > 1; width: parent.width; heads: [root.v.periodic ? "Tramo de la base" : "Tramo", "x(t)"]; rows: root.v.pieces; shares: [1, 2]; least: 90 }
    }
}
