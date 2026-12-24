// SPDX-License-Identifier: MIT
// El presupuesto de incertidumbre: modelo y magnitudes a la izquierda; resultado, tabla y sorteo a la derecha.
import QtQuick
import QtQuick.Layouts

AcCard {
    id: root
    readonly property var v: gum.view
    component Words: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.secondary }
    component Head: AcText { font.pixelSize: 13; font.weight: Font.DemiBold }
    Component.onCompleted: gum.start()
    Component.onDestruction: gum.leave()
    Flow {
        width: parent.width
        spacing: 6
        AcText { text: "Ejemplos"; height: 28; verticalAlignment: Text.AlignVCenter; font.pixelSize: 12; color: Theme.secondary }
        Repeater {
            model: root.v.examples
            ToggleChip { required property var modelData; objectName: "gumExample:" + modelData.id; limit: root.width - 2 * Theme.card_x; text: modelData.text; on: root.v.example === modelData.id; onClicked: gum.example(modelData.id) }
        }
    }
    GridLayout {
        width: parent.width
        readonly property bool wide: width >= 820
        columns: wide ? 2 : 1
        columnSpacing: 22; rowSpacing: 16
        Column {
            Layout.row: parent.wide ? 0 : 1; Layout.column: 0
            Layout.alignment: Qt.AlignTop
            Layout.fillWidth: !parent.wide
            Layout.preferredWidth: parent.wide ? 330 : -1
            spacing: 12
            InputFlow { width: parent.width; rows: root.v.model; onEdited: (name, text) => gum.putTop(name, text) }
            Repeater {
                model: root.v.rows.length
                Rectangle {
                    id: box
                    required property int index
                    readonly property var row: root.v.rows[index] ?? ({"title": "", "first": [], "rest": [], "extra": false})
                    property bool open: row.extra
                    objectName: "gumRow"
                    width: parent.width
                    height: inside.implicitHeight + 24
                    radius: 10
                    color: Theme.ground
                    Accessible.role: Accessible.Grouping
                    Accessible.name: "Magnitud " + row.title
                    Column {
                        id: inside
                        x: 12; y: 12
                        width: parent.width - 24
                        spacing: 10
                        InputFlow { width: parent.width; rows: box.row.first; onEdited: (name, text) => gum.put(box.index, name, text) }
                        InputFlow { visible: box.open; width: parent.width; rows: box.open ? box.row.rest : []; onEdited: (name, text) => gum.put(box.index, name, text) }
                        Item {
                            width: parent.width
                            height: 24
                            AcLink { objectName: "gumMore"; text: box.open ? "Menos datos" : "Certificado, fondo de escala…"; onClicked: box.open = !box.open }
                            AcLink { objectName: "gumRemove"; visible: root.v.rows.length > 1; anchors.right: parent.right; text: "Quitar"; Accessible.name: "Quitar " + box.row.title; onClicked: gum.remove(box.index) }
                        }
                    }
                }
            }
            AcButton { objectName: "gumAdd"; visible: !root.v.full; small: true; text: "Añadir magnitud"; onClicked: gum.add() }
            Head { text: "Cobertura, límites y correlación" }
            InputFlow { width: parent.width; rows: root.v.more; onEdited: (name, text) => gum.putTop(name, text) }
            Words { text: "«Lecturas a la vez»: si la lectura 1 de cada magnitud es del mismo instante, la 2 también…, la correlación sale de los datos." }
        }
        Column {  // en estrecho va arriba: con tres magnitudes quedaría muy abajo
            Layout.row: 0; Layout.column: parent.wide ? 1 : 0
            Layout.alignment: Qt.AlignTop
            Layout.fillWidth: true
            spacing: 12
            opacity: gum.busy ? 0.6 : 1
            WarnNote { objectName: "gumError"; visible: root.v.error !== ""; text: root.v.error }
            AcText { objectName: "gumWait"; visible: !root.v.ready && root.v.error === ""; text: "Calculando…"; font.pixelSize: 13; color: Theme.secondary }
            Column {
                visible: root.v.ready
                width: parent.width
                spacing: 12
                AcText { objectName: "gumSaid"; width: parent.width; wrapMode: Text.WordWrap; text: root.v.said; font.pixelSize: 22; font.weight: Font.DemiBold }
                Words { visible: root.v.verdict.text !== ""; objectName: "gumVerdict"; color: root.v.verdict.ok ? Theme.ink : Theme.warning_ink; text: root.v.verdict.text + ". " + root.v.verdict.note + "." }
                NoteButton { visible: root.v.ready && root.v.error === ""; source: "gum" }
                SimKpis { objectName: "gumKpis"; width: parent.width; rows: root.v.kpi }
                Repeater { model: root.v.notes; WarnNote { required property string modelData; objectName: "gumNote"; text: modelData } }
                Head { text: "Quién pone la incertidumbre" }
                Repeater {
                    model: root.v.bars
                    Item {
                        id: bar
                        required property var modelData
                        objectName: "gumBar"
                        width: parent.width
                        height: 20
                        Accessible.role: Accessible.StaticText
                        Accessible.name: modelData.text + ": " + Math.round(modelData.part * 100) + " %"
                        AcText { id: who; width: Math.min(170, parent.width * 0.4); anchors.verticalCenter: parent.verticalCenter; elide: Text.ElideRight; font.pixelSize: 12; text: bar.modelData.text; Accessible.ignored: true }
                        Rectangle { x: who.width + 8; anchors.verticalCenter: parent.verticalCenter; width: Math.max(2, (parent.width - who.width - 8) * bar.modelData.part); height: 10; radius: 3; color: Theme.accent }
                    }
                }
                SimGrid { objectName: "gumTable"; width: parent.width; heads: ["Magnitud", "Causa", "Tipo", "u", "ν", "Sensibilidad", "|c·u|", "Varianza"]; rows: root.v.table; shares: [9, 11, 5, 12, 6, 14, 12, 8]; least: 84 }
                AcButton { objectName: "gumCopy"; small: true; text: "Copiar el presupuesto"; onClicked: gum.copy() }
                Head { text: "Comprobación por sorteo (Monte Carlo)" }
                SimKpis { objectName: "gumSimulated"; most: 2; width: parent.width; rows: root.v.simulated }
                AcPlot { objectName: "gumPlot"; visible: !!gum.figure; width: parent.width; height: 300; figure: gum.figure }
                Words { text: "Cada magnitud se sortea con su reparto y se pasa por el modelo. Si el sorteo y y ± U no coinciden, vale el sorteo (suplemento 1 de la GUM)." }
                FoldCard {
                    objectName: "gumSteps"
                    width: parent.width
                    heading: "Paso a paso"
                    Repeater {
                        model: root.v.steps
                        Column {
                            id: step
                            required property var modelData
                            width: parent.width
                            spacing: 2
                            Words { text: step.modelData.title }
                            MonoText { width: parent.width; wrapMode: Text.Wrap; text: step.modelData.text }
                        }
                    }
                }
            }
        }
    }
}
