// SPDX-License-Identifier: MIT
// La lista de documentos propios, y de qué plantilla partir para uno nuevo.
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

PageFlick {
    id: root
    readonly property bool roomy: width >= 760
    function start(template) { fresh.template = template; fresh.open() }
    spacing: 16

    GridLayout {
        width: parent.width
        columns: root.roomy ? 2 : 1
        rowSpacing: 10; columnSpacing: 24
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 2
            AcText { Layout.fillWidth: true; text: "Documentos"; font.pixelSize: 26; font.weight: Font.Bold; Accessible.role: Accessible.Heading; Accessible.name: text }
            AcText { Layout.fillWidth: true; Layout.maximumWidth: 720; text: "Tus apuntes y memorias, con fórmulas y tablas. Se guardan por versiones y se exportan a PDF, Word, LaTeX, Markdown o página web."; color: Theme.secondary; wrapMode: Text.WordWrap }
        }
        Flow {
            Layout.alignment: root.roomy ? Qt.AlignRight | Qt.AlignBottom : Qt.AlignLeft
            Layout.fillWidth: !root.roomy
            Layout.preferredWidth: root.roomy ? bring.implicitWidth + make.implicitWidth + 8 : -1
            spacing: 8
            AcButton { id: bring; objectName: "bringFile"; text: "Traer un fichero"; onClicked: desk.bring() }
            AcButton { id: make; objectName: "newDocument"; text: "Nuevo documento"; kind: "primary"; onClicked: root.start("blank") }
        }
    }

    AcText { objectName: "deskError"; visible: text !== ""; width: parent.width; wrapMode: Text.WordWrap; color: Theme.error_ink; text: desk.errorMessage }

    Column {
        objectName: "noDocuments"
        visible: desk.total === 0
        width: parent.width
        spacing: 12
        AcText { width: parent.width; wrapMode: Text.WordWrap; color: Theme.secondary; text: "Aún no has escrito ninguno. Empieza con una plantilla:" }
        GridLayout {
            width: parent.width
            columns: Math.max(1, Math.floor(parent.width / 260))
            columnSpacing: 12; rowSpacing: 12
            Repeater {
                model: desk.total === 0 ? desk.templates : []
                AbstractButton {
                    id: card
                    required property var modelData
                    objectName: "templateCard"
                    Layout.fillWidth: true; Layout.preferredWidth: 1; Layout.fillHeight: true
                    padding: 16
                    Accessible.name: modelData.name + ". " + modelData.hint
                    onClicked: root.start(modelData.id)
                    Keys.onReturnPressed: clicked()
                    contentItem: Column {
                        spacing: 4
                        AcText { width: parent.width; wrapMode: Text.WordWrap; text: card.modelData.name; font.weight: Font.DemiBold }
                        AcText { width: parent.width; wrapMode: Text.WordWrap; text: card.modelData.hint; font.pixelSize: 12; color: Theme.secondary }
                    }
                    background: Rectangle { radius: 14; color: card.hovered ? Theme.ground : Theme.card; border.width: card.visualFocus ? 2 : 1; border.color: card.visualFocus ? Theme.accent : Theme.hairline }
                }
            }
        }
    }

    Flow {
        id: filters
        visible: desk.total > 0
        width: parent.width
        spacing: 10
        AcField { objectName: "findDocument"; width: Math.min(260, filters.width); placeholderText: "Buscar por título"; Accessible.name: placeholderText; onEdited: desk.search(text) ; Component.onDestruction: desk.search("") }
        OptionBox { objectName: "onlySubject"; width: Math.min(260, filters.width); name: "Asignatura"; options: desk.filters; value: desk.only; onChosen: id => desk.setOnly(id) }
    }

    AcText { objectName: "noneFound"; visible: desk.total > 0 && desk.rows.length === 0; text: "Ninguno con ese filtro."; color: Theme.secondary }

    Column {
        visible: desk.rows.length > 0
        width: parent.width
        spacing: 8
        Repeater {
            model: desk.rows
            Item {
                id: row
                required property var modelData
                width: parent.width
                height: Math.max(56, words.implicitHeight + 24)
                AbstractButton {
                    id: face
                    objectName: "documentRow"
                    anchors.fill: parent
                    Accessible.name: "Abrir " + row.modelData.title
                    onClicked: desk.openDocument(row.modelData.id)
                    Keys.onReturnPressed: clicked()
                    HoverHandler { cursorShape: Qt.PointingHandCursor }
                    background: Rectangle { radius: 12; color: face.hovered ? Theme.ground : Theme.card; border.width: face.visualFocus ? 2 : 1; border.color: face.visualFocus ? Theme.accent : Theme.hairline }
                }
                Column {
                    id: words
                    x: 16
                    anchors.verticalCenter: parent.verticalCenter
                    width: parent.width - drop.width - 36
                    spacing: 2
                    AcText { width: parent.width; text: row.modelData.title; font.weight: Font.DemiBold; wrapMode: Text.Wrap; maximumLineCount: 2; elide: Text.ElideRight }
                    AcText { width: parent.width; text: [row.modelData.subject, row.modelData.when, "versión " + row.modelData.version].filter(x => x).join(" · "); font.pixelSize: 12; color: Theme.tertiary; wrapMode: Text.Wrap }
                }
                AcButton { id: drop; objectName: "removeDocument"; anchors { right: parent.right; rightMargin: 12; verticalCenter: parent.verticalCenter } small: true; kind: "ghost"; text: "Quitar"; Accessible.name: "Quitar " + row.modelData.title; onClicked: { sure.target = row.modelData; sure.open() } }
            }
        }
    }

    AcConfirmDialog {
        id: sure
        objectName: "removeDialog"
        property var target: ({ id: "", title: "" })
        title: "¿Quitar el documento?"
        width: Math.min(400, parent ? parent.width - 40 : 400)
        message: "«" + target.title + "» deja de salir en Documentos y en el buscador, con todas sus versiones. Desde la app no se puede recuperar."
        acceptText: "Quitar"
        onAccepted: desk.remove(target.id)
    }

    AcFormDialog {
        id: fresh
        objectName: "newDialog"
        property string template: "blank"
        title: "Nuevo documento"
        saveText: "Crear"
        error: desk.formError
        save: () => desk.create(template, name.text, subject.value)
        onAboutToShow: { desk.clearFormError(); name.text = ""; subject.value = desk.only }
        onOpened: name.focusInput()
        AcField { id: name; objectName: "newTitle"; width: parent.width; label: "Título"; placeholderText: desk.templates.find(t => t.id === fresh.template).title }
        OptionBox { id: subject; width: parent.width; label: "Asignatura"; options: desk.subjects; onChosen: id => value = id }
        OptionBox { objectName: "newTemplate"; width: parent.width; label: "Plantilla"; options: desk.templates; value: fresh.template; onChosen: id => fresh.template = id }
        AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.tertiary; text: desk.templates.find(t => t.id === fresh.template).hint }
    }
}
