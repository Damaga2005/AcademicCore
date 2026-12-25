// SPDX-License-Identifier: MIT
// Elegir un cable de baja tensión: datos a la izquierda; sección, gráfica y secciones vecinas a la derecha.
import QtQuick
import QtQuick.Layouts

AcCard {
    id: root
    readonly property var v: cable.view
    readonly property real inside: width - 2 * Theme.card_x
    component Words: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.secondary }
    component Head: AcText { font.pixelSize: 13; font.weight: Font.DemiBold; color: Theme.secondary; Accessible.role: Accessible.Heading; Accessible.name: text }
    component Part: Column { width: parent.width; spacing: 6 }
    component Given: InputFlow { width: parent.width; onEdited: (name, text) => cable.put(name, text) }
    Component.onCompleted: cable.start()
    Component.onDestruction: cable.leave()
    Flow {
        width: parent.width
        spacing: 6
        AcText { text: "Ejemplos"; height: 28; verticalAlignment: Text.AlignVCenter; font.pixelSize: 12; color: Theme.secondary }
        Repeater {
            model: root.v.examples
            ToggleChip { required property var modelData; objectName: "cableExample:" + modelData.id; limit: root.inside; text: modelData.text; on: root.v.example === modelData.id; onClicked: cable.example(modelData.id) }
        }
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
            spacing: 14
            Given { objectName: "cableMain"; rows: root.v.main }
            Given { objectName: "cablePicks"; rows: root.v.picks }
            Given { objectName: "cableOwn"; visible: root.v.own.length > 0; rows: root.v.own }
            Part {
                visible: root.v.fixes.length > 0
                Head { text: "Condiciones del sitio" }
                Given { objectName: "cableFixes"; rows: root.v.fixes }
            }
            Part {
                Head { text: "Cortocircuito" }
                Given { objectName: "cableFault"; rows: root.v.fault }
            }
            Part {
                Head { text: "Datos del conductor" }
                Given { objectName: "cableLine"; rows: root.v.line }
            }
        }
        Column {
            Layout.alignment: Qt.AlignTop
            Layout.fillWidth: true
            spacing: 12
            opacity: cable.busy ? 0.6 : 1
            WarnNote { objectName: "cableError"; visible: root.v.error !== ""; text: root.v.error }
            AcText { objectName: "cableWait"; visible: !root.v.ready && root.v.error === ""; text: "Calculando…"; font.pixelSize: 13; color: Theme.secondary }
            Column {
                visible: root.v.ready
                width: parent.width
                spacing: 2
                AcText { objectName: "cableSection"; text: root.v.section; font.pixelSize: 26; font.weight: Font.DemiBold }
                Words { font.pixelSize: 13; text: root.v.why }
            }
            SimKpis { objectName: "cableKpis"; visible: root.v.ready; width: parent.width; most: 3; rows: root.v.kpi.slice(1) }
            Repeater { model: root.v.notes; WarnNote { required property string modelData; objectName: "cableNote"; text: modelData } }
            NoteButton { visible: root.v.ready && root.v.error === ""; source: "cable" }
            PickStrip { visible: root.v.ready; bar.small: true; bar.objectName: "cablePlots"; rows: root.v.plots; now: root.v.plot; onChosen: id => cable.show(id) }
            AcPlot { objectName: "cablePlot"; visible: !!cable.figure; width: parent.width; height: 300; figure: cable.figure }
            Words { visible: root.v.ready; text: root.v.about }
            Part {
                visible: root.v.ready
                Head { text: "Lo que pide cada condición" }
                SimKpis { objectName: "cableAsked"; width: parent.width; most: 3; rows: root.v.asked }
            }
            Part {
                visible: root.v.ready
                Head { text: "Las secciones de al lado" }
                SimGrid { objectName: "cableRows"; width: parent.width; heads: ["Sección", "Caída", "Admite", ""]; shares: [8, 7, 8, 26]; least: 84; rows: root.v.rows }
            }
        }
    }
    Column {
        visible: root.v.ready
        width: parent.width
        spacing: 18
        Part {
            Head { text: "Cómo se calcula" }
            Repeater {
                model: root.v.steps
                Column {
                    required property var modelData
                    objectName: "cableStep"
                    width: root.inside
                    AcText { font.pixelSize: 13; text: parent.modelData.title }
                    Words { font.family: "monospace"; text: parent.modelData.text }
                }
            }
        }
        Words { text: root.v.checked }
        Words { text: "Las corrientes admisibles bajo tierra y al aire, sus correcciones, el cortocircuito y los límites de caída son del Reglamento de baja tensión (texto del BOE descargado el 10/11/2026); las conductividades, de su guía técnica, anexo 2. Es para estudiar y para una primera cuenta: no sustituye al proyecto de quien firma la instalación." }
    }
}
