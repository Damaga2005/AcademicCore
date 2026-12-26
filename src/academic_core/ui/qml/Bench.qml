// SPDX-License-Identifier: MIT
// UI-12, «Resolver»: dibujar, subir o escribir un circuito y calcular con pasos en cualquier punto.
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

PageFlick {
    id: root
    objectName: "bench"
    spacing: 16
    readonly property real room: width - 14
    Component.onCompleted: bench.start()
    Connections { target: nav; function onAsked(route, what) { if (route === "engineering/circuits") bench.do(what) } }
    Connections { target: bench; function onSaid(text) { nav.message(text) } }

    GridLayout {
        width: root.room
        columns: width >= 860 ? 2 : 1
        columnSpacing: 16; rowSpacing: 10
        Column {
            Layout.fillWidth: true
            spacing: 4
            AcText { text: "Circuitos"; font.pixelSize: 26; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
            AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary; text: "Dibuja, sube o escribe el circuito; pulsa cualquier nodo o componente para ver y calcular lo que pasa ahí, con el método y los pasos." }
        }
        Flow {
            Layout.alignment: Qt.AlignTop
            Layout.fillWidth: parent.columns === 1
            Layout.preferredWidth: parent.columns === 1 ? -1 : 400
            Layout.maximumWidth: parent.columns === 1 ? Number.POSITIVE_INFINITY : 400
            layoutDirection: parent.columns === 1 ? Qt.LeftToRight : Qt.RightToLeft
            spacing: 8
            AcButton { objectName: "transform"; text: "Transformar ›"; onClicked: nav.go("engineering/transform") }
            AcButton { objectName: "simulate"; text: "Simular y medir ›"; onClicked: nav.go("engineering/analysis") }
            AcButton { objectName: "laboratory"; text: "Laboratorio ›"; Accessible.name: "Laboratorio virtual"; onClicked: nav.go("engineering/lab") }
        }
    }
    Flow {
        width: root.room
        spacing: 6
        Repeater {
            model: bench.groups  // en una sola fila que se parte donde haga falta
            Item {
                required property var modelData
                width: modelData.key ? chip.width : title.width
                height: 30
                AcText { id: title; visible: !parent.modelData.key; height: 30; leftPadding: parent.modelData.first ? 0 : 12; rightPadding: 2; verticalAlignment: Text.AlignVCenter; text: parent.modelData.text; font.pixelSize: 12; color: Theme.tertiary }
                ToggleChip { id: chip; visible: parent.modelData.key !== ""; objectName: "example:" + parent.modelData.key; text: parent.modelData.text; on: bench.circuit.example === parent.modelData.key; onClicked: bench.example(parent.modelData.key) }
            }
        }
    }
    AcText { objectName: "benchError"; visible: text !== ""; width: root.room; wrapMode: Text.WordWrap; color: Theme.error_ink; text: (bench.errorMessage + " " + bench.errorAction).trim() }
    GridLayout {
        width: root.room
        columns: width >= 860 ? 2 : 1
        columnSpacing: 18; rowSpacing: 18
        BenchCircuit { objectName: "circuitCard"; Layout.fillWidth: true; Layout.alignment: Qt.AlignTop; onSaving: keep.start() }
        Column {
            Layout.alignment: Qt.AlignTop
            Layout.fillWidth: parent.columns === 1
            Layout.preferredWidth: parent.columns === 1 ? -1 : 340
            spacing: 18
            BenchHere { objectName: "hereCard"; width: parent.width }
            AcCard {
                width: parent.width
                AcText { text: "Qué es"; font.pixelSize: 12; font.weight: Font.DemiBold; color: Theme.tertiary }
                AcText { objectName: "kind"; width: parent.width; wrapMode: Text.WordWrap; text: bench.about.kind; font.pixelSize: 16; font.weight: Font.DemiBold }
                AcText { objectName: "kindNote"; width: parent.width; wrapMode: Text.WordWrap; text: bench.about.note; font.pixelSize: 12; color: Theme.secondary; lineHeight: 1.2 }
            }
            BenchTable { objectName: "tableCard"; width: parent.width }
        }
    }
    BenchAsk { objectName: "askCard"; width: root.room }
    BenchAnswers { objectName: "answersCard"; visible: bench.answers.length > 0; width: root.room }

    AcFormDialog {
        id: keep
        objectName: "saveDialog"
        title: "Guardar en un proyecto"
        property var where: []
        readonly property string target: pick.currentIndex < where.length ? where[pick.currentIndex] : fresh.text
        readonly property bool replaces: opened && bench.exists(target, named.text)
        saveText: replaces ? "Reemplazar" : "Guardar"
        error: bench.formError
        function start() {
            var s = bench.store
            bench.clearFormError()
            where = s.projects
            pick.currentIndex = Math.max(0, where.indexOf(s.project))
            named.text = s.name; tag.text = ""; fresh.text = ""
            open()
            named.focusInput()
        }
        save: function() { return bench.save(target, named.text, tag.text) }
        AcField { id: named; objectName: "saveName"; width: parent.width; label: "Nombre del circuito"; placeholderText: "p. ej. Filtro de entrada" }
        AcText { text: "Proyecto de Circuitos"; font.pixelSize: 12; color: Theme.tertiary }
        AcComboBox { id: pick; objectName: "saveWhere"; width: parent.width; model: keep.where.concat(["Proyecto nuevo…"]); Accessible.name: "Proyecto de Circuitos" }
        AcField { id: fresh; objectName: "saveNew"; visible: pick.currentIndex >= keep.where.length; width: parent.width; label: "Nombre del proyecto nuevo" }
        AcField { id: tag; objectName: "saveLabel"; width: parent.width; label: "Guardar también una versión con este nombre (opcional)"; placeholderText: "p. ej. antes de cambiar R2" }
        AcText { objectName: "saveReplaces"; visible: keep.replaces; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.warning_ink; text: "Ahí ya hay un circuito con ese nombre: se reemplazará." }
    }
    MoreTools { width: root.room; area: "engineering/circuits" }
}
