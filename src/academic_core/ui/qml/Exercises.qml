// SPDX-License-Identifier: MIT
// UI-6: ejercicios de una asignatura. Datos de `drill` (qml_exercises.py); medidas de la maqueta (V.exercises).
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

PageFlick {
    id: root
    readonly property bool roomy: width >= 760

    Component.onCompleted: drill.refresh()

    AcToast { id: toast }
    Connections { target: drill; function onSaid(text) { toast.show(text) } }

    GridLayout {
        width: parent.width
        columns: root.width >= 560 ? 2 : 1
        rowSpacing: 10
        AcText { Layout.fillWidth: true; text: "Ejercicios"; font.pixelSize: 26; font.weight: Font.Bold; Accessible.role: Accessible.Heading; Accessible.name: text }
        Flow {
            Layout.preferredWidth: make.visible ? make.width + 8 + start.width : start.width
            Layout.maximumWidth: root.width
            spacing: 8
            AcButton { id: make; objectName: "make"; visible: drill.subject !== ""; text: "Generar ejercicio"; onClicked: maker.open() }
            AcButton { id: start; objectName: "start"; text: "▶ Empezar con estos"; kind: "primary"; enabled: drill.canStart; onClicked: drill.start() }
        }
    }
    Item { width: 1; height: 16 }
    AcText { visible: drill.errorMessage !== ""; width: parent.width; bottomPadding: 12; text: drill.errorMessage + " " + drill.errorAction; color: Theme.error_ink; wrapMode: Text.WordWrap }
    SubjectChips { width: parent.width; source: drill }
    Item { width: 1; height: 14 }

    AcCard {
        objectName: "noSubjects"
        visible: drill.subject === ""
        width: parent.width
        AcText { width: parent.width; text: "No tienes ninguna asignatura en curso."; font.pixelSize: 15; font.weight: Font.DemiBold; wrapMode: Text.WordWrap }
        AcText { width: parent.width; text: "Marca como «cursando» las de este cuatrimestre y sus ejercicios saldrán aquí."; color: Theme.secondary; wrapMode: Text.WordWrap }
        AcButton { text: "Ver asignaturas"; onClicked: nav.go("learn/subjects") }
    }
    AcCard {
        objectName: "noTopics"
        visible: drill.subject !== "" && !drill.hasTopics && drill.total === 0
        width: parent.width
        AcText { width: parent.width; text: drill.subjectName + " aún no tiene temas ni ejercicios"; font.pixelSize: 15; font.weight: Font.DemiBold; wrapMode: Text.WordWrap }
        AcText { width: parent.width; text: "Los temas salen de la guía docente o los escribes tú en la ficha. Los ejercicios salen de los exámenes de la Biblioteca (al ponerles sus apartados), de los bancos de preguntas y del generador."; color: Theme.secondary; wrapMode: Text.WordWrap }
        Flow {
            width: parent.width
            spacing: 8
            AcButton { objectName: "toSheet"; text: "Abrir la ficha de la asignatura"; kind: "primary"; onClicked: nav.go(drill.subject) }
            AcButton { text: "Abrir su Biblioteca"; onClicked: nav.go("library:" + drill.subject) }
        }
    }

    GridLayout {
        visible: drill.subject !== "" && (drill.hasTopics || drill.total > 0)
        width: parent.width
        columns: root.roomy ? 2 : 1
        columnSpacing: 20; rowSpacing: 16
        ExerciseTree {
            Layout.fillWidth: !root.roomy
            Layout.preferredWidth: root.roomy ? Math.min(330, root.width * 0.34) : -1
            Layout.alignment: Qt.AlignTop
        }
        ColumnLayout {
            Layout.fillWidth: true
            Layout.alignment: Qt.AlignTop
            spacing: 12
            Flow {
                Layout.fillWidth: true
                spacing: 8
                Repeater {
                    model: drill.filters.length
                    OptionBox {
                        required property int index
                        readonly property var filter: drill.filters[index]
                        objectName: "filter"
                        width: 166
                        name: filter.name
                        options: filter.options
                        value: filter.value
                        onChosen: id => drill.setFilter(filter.key, id)
                    }
                }
                ToggleChip { objectName: "onlyExam"; visible: drill.exam.text !== undefined; limit: parent.width; text: drill.exam.text ?? ""; on: drill.exam.on ?? false; onClicked: drill.toggleExam() }
            }
            RowLayout {
                Layout.fillWidth: true
                spacing: 10
                AcText { objectName: "heading"; Layout.fillWidth: true; Layout.maximumWidth: implicitWidth + 1; text: drill.heading; font.pixelSize: 15; font.weight: Font.DemiBold; elide: Text.ElideRight; Accessible.role: Accessible.Heading; Accessible.name: text }
                AcText { objectName: "line"; text: drill.line; font.pixelSize: 12; color: Theme.tertiary }
                Item { Layout.fillWidth: true }
            }
            Item {
                Layout.fillWidth: true
                implicitHeight: list.implicitHeight + 8
                CardBack { anchors.fill: parent }
                Column {
                    id: list
                    x: 1; y: 4
                    width: parent.width - 2
                    AcText {
                        objectName: "none"
                        visible: drill.rows.length === 0
                        width: parent.width
                        padding: 14
                        text: drill.total === 0 ? "Aún no hay ejercicios. Pon los apartados de un examen en la Biblioteca o genera uno." : "Ningún ejercicio con estos filtros."
                        color: Theme.tertiary
                        wrapMode: Text.WordWrap
                    }
                    Repeater { model: drill.rows.length; ExerciseRow { required property int index; width: list.width; exercise: drill.rows[index] ?? {}; last: index === drill.rows.length - 1 } }
                }
            }
            AcButton { objectName: "more"; visible: drill.more > 0; text: "Mostrar más (" + drill.more + ")"; onClicked: drill.showMore() }
        }
    }

    AcFormDialog {
        id: maker
        objectName: "maker"
        title: "Generar ejercicio"
        property int kind: 0
        property int level: 0
        property string topic: ""
        readonly property bool some: drill.makers.length > 0
        cancelable: some
        saveText: some ? "Generar" : "Cerrar"
        error: drill.formError
        save: () => !some || drill.generate(kind, level + 1, topic)
        onAboutToShow: { drill.clearFormError(); kind = 0; level = 0; topic = drill.topicChosen }
        AcText { objectName: "noMaker"; visible: !maker.some; width: parent.width; text: "La app sabe generar ejercicios de circuitos, lógica digital, señales, Matemáticas y Física, y " + drill.subjectName + " no tiene asignada ninguna de esas herramientas. Puedes asignarlas en Laboratorios."; color: Theme.secondary; wrapMode: Text.WordWrap }
        OptionBox { objectName: "makerKind"; visible: maker.some; width: parent.width; label: "De qué"; options: drill.makers; value: maker.kind; onChosen: id => { maker.kind = id; maker.level = Math.min(maker.level, drill.makers[id].levels - 1) } }
        Column {
            visible: maker.some
            spacing: 4
            AcText { text: "Nivel"; font.pixelSize: 12; color: Theme.tertiary }
            AcSegmented { objectName: "makerLevel"; controlled: true; model: maker.some ? Array.from({length: (drill.makers[maker.kind] ?? {levels: 1}).levels}, (_, i) => String(i + 1)) : []; currentIndex: maker.level; onPicked: index => maker.level = index }
        }
        OptionBox { objectName: "makerTopic"; visible: maker.some && drill.hasTopics; width: parent.width; label: "Tema donde guardarlo"; options: drill.topicOptions; value: maker.topic; onChosen: id => maker.topic = id }
    }
}
