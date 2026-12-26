// SPDX-License-Identifier: MIT
// UI-14: portada de proyectos. Datos de `board` (qml_projects.py); medidas de la maqueta (V.projects).
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

PageFlick {
    id: root
    readonly property int wide: width >= 760 ? 1 : 0
    property bool adding: false

    Component.onCompleted: board.load()

    AcToast { id: toast }
    Connections { target: nav; function onAsked(where, what) { if (where === "projects" && board.subjects.length > 0) root.start() } }
    Connections { target: board; function onSaid(text) { toast.show(text) } }

    function start() {
        board.clearFormError()
        title.text = ""
        subject.value = board.subjects.length ? board.subjects[0].id : ""
        state.value = "planned"
        adding = true
        title.focusInput()
    }
    function create() { if (board.create(title.text, subject.value, state.value)) adding = false }

    GridLayout {
        width: parent.width
        columns: root.wide ? 2 : 1
        rowSpacing: 10; columnSpacing: 24
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 2
            AcText { Layout.fillWidth: true; text: "Proyectos"; font.pixelSize: 26; font.weight: Font.Bold; Accessible.role: Accessible.Heading; Accessible.name: text }
            AcText { Layout.fillWidth: true; Layout.maximumWidth: 720; text: "Lo que haces en los laboratorios, junto: circuitos con su historial de versiones, sesiones de medida, cuadernos del tutor, ejercicios corregidos e informes."; color: Theme.secondary; wrapMode: Text.WordWrap }
        }
        Flow {
            Layout.preferredWidth: toReports.width + 8 + toNew.width
            Layout.maximumWidth: root.width
            Layout.alignment: root.wide ? Qt.AlignRight | Qt.AlignBottom : Qt.AlignLeft
            spacing: 8
            AcButton { id: toReports; objectName: "reports"; text: "Informes y exportación"; onClicked: nav.go("reports") }
            AcButton { id: toNew; objectName: "newProject"; text: "+ Nuevo proyecto"; kind: "primary"; enabled: board.subjects.length > 0; onClicked: root.start() }
        }
    }
    Item { width: 1; height: 18 }

    AcCard {
        objectName: "newForm"
        visible: root.adding
        width: parent.width
        AcCardHead { width: parent.width; title: "Nuevo proyecto"; AcLink { text: "Cancelar"; color: Theme.secondary; onClicked: root.adding = false } }
        Flow {
            id: fields
            width: parent.width
            spacing: 14
            readonly property real cell: width >= 700 ? (width - 28) / 3 : width >= 460 ? (width - 14) / 2 : width
            AcField { id: title; objectName: "newTitle"; width: fields.cell; label: "Título"; placeholderText: "p. ej. Práctica 3 · Oscilador"; onAccepted: root.create(); onEdited: board.clearFormError(); Keys.onEscapePressed: root.adding = false }
            OptionBox { id: subject; width: fields.cell; label: "Asignatura"; options: board.subjects; onChosen: id => value = id }
            OptionBox { id: state; width: fields.cell; label: "Estado"; options: board.states.slice(0, 2); onChosen: id => value = id }
        }
        AcText { objectName: "newError"; visible: text !== ""; width: parent.width; text: root.adding ? board.formError : ""; color: Theme.error_ink; wrapMode: Text.WordWrap; Accessible.role: Accessible.AlertMessage; Accessible.name: text }
        RowLayout {
            width: parent.width
            spacing: 12
            AcText { Layout.fillWidth: true; text: "Un proyecto pertenece a una asignatura; después le añades circuitos, adjuntos y archivos."; font.pixelSize: 12; color: Theme.tertiary; wrapMode: Text.WordWrap }
            AcButton { objectName: "createProject"; text: "Crear proyecto"; kind: "primary"; onClicked: root.create() }
        }
    }
    Item { visible: root.adding; width: 1; height: 18 }

    GridLayout {
        visible: board.total > 0
        width: parent.width
        columns: root.width >= 760 ? 4 : 2
        columnSpacing: 14; rowSpacing: 14
        Repeater {
            model: board.figures
            Item {
                id: figure
                required property var modelData
                objectName: "figure"
                Layout.fillWidth: true; Layout.preferredWidth: 1; Layout.fillHeight: true
                implicitHeight: values.implicitHeight + 36
                CardBack { anchors.fill: parent }
                Column {
                    id: values
                    x: 20; y: 18
                    width: parent.width - 40
                    AcText { width: parent.width; text: figure.modelData.label; font.pixelSize: 13; font.weight: Font.DemiBold; color: Theme.secondary; elide: Text.ElideRight }
                    AcText { text: figure.modelData.value; font.pixelSize: 28; font.weight: Font.DemiBold; topPadding: 4 }
                    AcText { width: parent.width; text: figure.modelData.note; font.pixelSize: 12; color: Theme.tertiary; elide: Text.ElideRight }
                }
            }
        }
    }
    Item { visible: board.total > 0; width: 1; height: 18 }

    AcSegmented { objectName: "stateFilter"; room: root.width; visible: board.total > 0; controlled: true; small: root.width < 460; model: ["Todos", "En curso", "Planificados", "Calificados"]; currentIndex: board.filter; onPicked: index => board.setFilter(index) }
    Item { visible: board.total > 0; width: 1; height: 14 }

    AcCard {
        objectName: "noProjects"
        visible: board.cards.length === 0
        width: parent.width
        AcText {
            width: parent.width; wrapMode: Text.WordWrap; color: Theme.secondary
            text: board.errorMessage !== "" ? board.errorMessage : board.total > 0 ? "Ningún proyecto con ese estado."
                : board.subjects.length === 0 ? "Un proyecto pertenece a una asignatura. Añade antes una en Asignaturas."
                : "Todavía no hay proyectos. Crea uno para juntar los circuitos, las medidas y los archivos de una práctica."
        }
        AcButton { visible: board.subjects.length === 0; text: "Ir a Asignaturas"; onClicked: nav.go("learn/subjects") }
    }

    GridLayout {
        width: parent.width
        columns: root.wide ? 2 : 1
        columnSpacing: 18; rowSpacing: 18
        Repeater {
            model: board.cards
            AbstractButton {
                id: card
                required property var modelData
                objectName: "projectCard"
                Layout.fillWidth: true; Layout.preferredWidth: 1; Layout.maximumWidth: root.wide ? (root.width - 18) / 2 : root.width; Layout.fillHeight: true
                leftPadding: 20; rightPadding: 20; topPadding: 20; bottomPadding: 18
                text: modelData.title
                Accessible.name: modelData.title + ", " + modelData.stateLabel + ", " + modelData.subject + ", " + modelData.side
                onClicked: nav.openProject(modelData.id)
                Keys.onReturnPressed: clicked()
                HoverHandler { cursorShape: Qt.PointingHandCursor }
                contentItem: ColumnLayout {
                    spacing: 0
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 10
                        AcPill { text: card.modelData.stateLabel; tone: card.modelData.tone }
                        AcText { Layout.fillWidth: true; text: card.modelData.subject; font.pixelSize: 12; color: Theme.secondary; elide: Text.ElideRight }
                        AcText { text: card.modelData.side; font.pixelSize: 12; color: Theme.tertiary }
                    }
                    AcText { Layout.fillWidth: true; Layout.topMargin: 10; text: (card.modelData.icon ? card.modelData.icon + " " : "") + card.text; font.pixelSize: 16; font.weight: Font.DemiBold; wrapMode: Text.WordWrap }
                    AcText { visible: text !== ""; Layout.fillWidth: true; Layout.topMargin: 6; text: card.modelData.description; font.pixelSize: 13; lineHeight: 1.3; color: Theme.secondary; wrapMode: Text.WordWrap; maximumLineCount: 3; elide: Text.ElideRight }
                    Item { Layout.fillHeight: true }
                    RowLayout {
                        Layout.fillWidth: true; Layout.topMargin: 12
                        spacing: 10
                        AcText { Layout.preferredWidth: Math.max(72, implicitWidth); text: card.modelData.milestones; font.pixelSize: 12; color: Theme.secondary }
                        AcProgressBar { Layout.fillWidth: true; implicitHeight: 6; value: card.modelData.progress; tint: card.modelData.state === "graded" ? Theme.success_ink : Theme.accent }
                    }
                    Flow {
                        Layout.fillWidth: true; Layout.topMargin: 8
                        spacing: 14
                        Repeater { model: card.modelData.contents.length ? card.modelData.contents : ["vacío"]; AcText { required property string modelData; text: modelData; font.pixelSize: 12; color: Theme.tertiary } }
                    }
                }
                background: Item {
                    Rectangle { anchors.fill: parent; anchors.topMargin: 2; anchors.bottomMargin: -2; radius: 14; color: Theme.shadow; visible: Theme.contrast !== "high" }
                    Rectangle { objectName: "colorBand"; anchors.fill: parent; radius: 14; color: Theme.series[card.modelData.color] }
                    Rectangle { anchors.fill: parent; anchors.topMargin: 4; radius: 14; color: Theme.card }
                    Rectangle { anchors.fill: parent; radius: 14; color: "transparent"; border.width: card.visualFocus ? 2 : card.hovered ? 1.5 : 1; border.color: card.visualFocus || card.hovered ? Theme.accent : Theme.hairline }
                }
            }
        }
    }
}
