// SPDX-License-Identifier: MIT
// UI-4: ficha de la asignatura abierta. Datos de `sheet` (qml_subjects.py).
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

PageFlick {
    id: root
    readonly property var tabs: [["summary", "Resumen"], ["activities", "Actividades"], ["grades", "Notas"], ["planning", "Planificación"], ["guide", "Guía docente"]]
    readonly property int tab: tabs.findIndex(t => nav.current === "learn/subject/" + t[0])
    onTabChanged: contentY = 0

    Component.onCompleted: sheet.refresh()

    AcToast { id: toast }
    Connections { target: sheet; function onSaid(text) { toast.show(text) } }

    AcLink { text: "‹ Asignaturas"; onClicked: nav.go("learn/subjects") }

    Item {
        objectName: "noSubject"
        visible: !sheet.ready
        width: parent.width
        height: visible ? 200 : 0
        Column {
            anchors.centerIn: parent
            spacing: 12
            AcText { anchors.horizontalCenter: parent.horizontalCenter; text: sheet.errorMessage !== "" ? sheet.errorMessage : "No hay ninguna asignatura abierta"; font.weight: Font.DemiBold }
            AcButton { anchors.horizontalCenter: parent.horizontalCenter; text: "Elegir una asignatura"; kind: "primary"; onClicked: nav.go("learn/subjects") }
        }
    }

    GridLayout {
        visible: sheet.ready
        width: parent.width
        columns: root.width >= 860 ? 2 : 1
        rowSpacing: 10
        ColumnLayout {
            spacing: 2
            AcText { objectName: "subjectTitle"; Layout.fillWidth: true; text: sheet.info.name ?? ""; font.pixelSize: 26; font.weight: Font.Bold; wrapMode: Text.WordWrap; Accessible.role: Accessible.Heading; Accessible.name: text }
            AcText { Layout.fillWidth: true; text: sheet.info.line ?? ""; font.pixelSize: 12; color: Theme.tertiary; elide: Text.ElideRight }
        }
        Flow {
            Layout.alignment: root.width >= 860 ? Qt.AlignRight | Qt.AlignBottom : Qt.AlignLeft
            Layout.preferredWidth: root.width >= 860 ? implicitWidth : root.width
            spacing: 8
            AbstractButton {
                id: state
                objectName: "stateButton"
                height: 34
                text: sheet.info.stateLabel ?? ""
                Accessible.name: "Estado: " + text + ". Cambiar"
                onClicked: states.popup(state, 0, state.height + 4)
                Keys.onReturnPressed: clicked()
                HoverHandler { cursorShape: Qt.PointingHandCursor }
                contentItem: Item {
                    implicitWidth: pill.implicitWidth
                    AcPill { id: pill; anchors.verticalCenter: parent.verticalCenter; text: state.text + " ▾"; tone: sheet.info.tone ?? "mute"; border.width: state.visualFocus ? 2 : Theme.contrast === "high" ? 1 : 0 }
                }
                AcMenu {
                    id: states
                    objectName: "stateMenu"
                    Instantiator {
                        model: sheet.states
                        delegate: MenuItem {
                            id: option
                            required property var modelData
                            text: modelData.name
                            onTriggered: sheet.setState(modelData.id)
                            contentItem: AcText { text: option.text; font.pixelSize: 13; font.weight: option.modelData.id === sheet.info.state ? Font.DemiBold : Font.Normal }
                            background: Rectangle { implicitHeight: 30; radius: 6; color: option.highlighted ? Theme.accent_soft : "transparent" }
                        }
                        onObjectAdded: (index, object) => states.insertItem(index, object)
                        onObjectRemoved: (index, object) => states.removeItem(object)
                    }
                }
            }
            AcButton { text: "Biblioteca · " + (sheet.info.docs ?? 0); onClicked: nav.go("learn/library") }
            AcButton { objectName: "editSubject"; text: "Editar"; onClicked: form.start(sheet.info) }
            AcButton { objectName: "newActivity"; text: "Nueva actividad"; onClicked: activity.start() }
            AcButton { objectName: "recordGrade"; text: "Registrar nota"; kind: "primary"; onClicked: { nav.go("learn/subject/grades"); Qt.callLater(() => pages.item.focusFirst()) } }
        }
    }
    Item { width: 1; height: 12 }

    // pestañas: cada una es una ruta (atrás y adelante las recorren)
    Flickable {
        visible: sheet.ready
        width: parent.width
        height: bar.implicitHeight
        contentWidth: Math.max(width, bar.implicitWidth)
        contentX: root.tab > 2 ? contentWidth - width : 0  // en estrecho, la elegida siempre se ve
        boundsBehavior: Flickable.StopAtBounds
        clip: true
        AcTabs {
            id: bar
            objectName: "subjectTabs"
            width: parent.width
            model: root.tabs.map(t => t[1])
            controlled: true
            currentIndex: root.tab
            onPicked: index => nav.go("learn/subject/" + root.tabs[index][0])
        }
    }
    Item { width: 1; height: 18 }

    Loader {
        id: pages
        objectName: "subjectPage"
        width: parent.width
        active: sheet.ready && root.tab >= 0
        source: ["SubjectSummary.qml", "SubjectActivities.qml", "SubjectGrades.qml", "SubjectPlanning.qml", "SubjectGuide.qml"][Math.max(0, root.tab)]
        Connections {
            target: pages.item
            ignoreUnknownSignals: true
            function onNewActivity() { activity.start() }
        }
    }

    SubjectForm {
        id: form
        source: sheet
        editing: true
        save: function() { return sheet.saveSubject(values()) }
        extra: AcLink { text: "Eliminar"; color: Theme.error_ink; onClicked: { form.close(); remove.open() } }
    }
    AcConfirmDialog {
        id: remove
        title: "¿Eliminar la asignatura?"
        message: "Solo se puede si está vacía. No se puede deshacer."
        acceptText: "Eliminar"
        onAccepted: sheet.removeSubject()
    }

    AcFormDialog {
        id: activity
        objectName: "activityDialog"
        function start() {
            sheet.clearFormError()
            for (var field of [name, start_, end, room, when]) field.text = ""
            open()
            name.focusInput()
        }
        title: "Nueva actividad"
        saveText: "Añadir"
        error: sheet.formError
        save: function() { return sheet.addActivity({kind: kind.currentIndex, title: name.text, day: when.text, start: start_.text, end: end.text, room: room.text}) }
        AcSegmented { id: kind; objectName: "activityKind"; model: ["Entrega", "Tarea", "Parcial", "Examen final"] }
        AcField { id: name; objectName: "activityTitle"; width: parent.width; label: "Título" }
        AcDateField { id: when; objectName: "activityDay"; width: parent.width; label: "Fecha" }
        RowLayout {
            width: parent.width
            spacing: 12
            AcField { id: start_; Layout.fillWidth: true; Layout.preferredWidth: 1; label: "Hora (opcional)"; placeholderText: "15:00" }
            AcField { id: end; Layout.fillWidth: true; Layout.preferredWidth: 1; label: "Hasta (opcional)"; placeholderText: "17:00" }
            AcField { id: room; Layout.fillWidth: true; Layout.preferredWidth: 1; label: "Aula (opcional)" }
        }
    }
}
