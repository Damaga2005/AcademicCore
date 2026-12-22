// SPDX-License-Identifier: MIT
// El archivo elegido: abrir, favorito, renombrar, mover.
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

AcCard {
    id: root
    objectName: "libraryPanel"
    readonly property var file: shelf.detail
    readonly property bool some: file.id !== undefined
    property bool renaming: false
    onFileChanged: if (!some || file.id !== last) { renaming = false; last = file.id ?? "" }
    property string last: ""

    Column {
        visible: !root.some
        width: parent.width
        spacing: 6
        topPadding: 24; bottomPadding: 24
        AcText { width: parent.width; horizontalAlignment: Text.AlignHCenter; text: "Elige un archivo para verlo aquí"; color: Theme.secondary; wrapMode: Text.WordWrap }
        AcText { width: parent.width; horizontalAlignment: Text.AlignHCenter; text: "o suelta PDF y fotos en la lista"; font.pixelSize: 12; color: Theme.tertiary; wrapMode: Text.WordWrap }
    }
    Rectangle {
        visible: root.some
        width: parent.width; height: 110; radius: 10
        color: Theme.ground
        AcIcon { anchors.centerIn: parent; size: 36; path: root.file.icon ?? ""; color: Theme.series[root.file.series ?? 0] }
    }
    Column {
        visible: root.some
        width: parent.width
        spacing: 3
        AcText { objectName: "panelTitle"; visible: !root.renaming; width: parent.width; text: root.file.title ?? ""; textFormat: Text.PlainText; font.pixelSize: 15; font.weight: Font.DemiBold; wrapMode: Text.Wrap }
        AcField { id: name; objectName: "newName"; visible: root.renaming; width: parent.width; label: "Nombre"; onAccepted: if (shelf.rename(text)) root.renaming = false; Keys.onEscapePressed: root.renaming = false }
        AcText { visible: text !== ""; width: parent.width; text: root.file.note ?? ""; font.pixelSize: 12; color: Theme.tertiary; wrapMode: Text.WordWrap }
        Flow { width: parent.width; topPadding: 4; spacing: 6; Repeater { model: root.file.tags ?? []; AcTag { required property var modelData; text: modelData.text; tone: modelData.tone } } }
    }
    Flow {
        visible: root.some
        width: parent.width
        spacing: 6
        AcButton { objectName: "openFile"; kind: "primary"; text: "Abrir"; onClicked: shelf.open(root.file.subject, root.file.id) }
        AcButton { objectName: "favourite"; text: root.file.favourite ? "★ Favorito" : "☆ Favorito"; onClicked: shelf.favourite(root.file.subject, root.file.id) }
        AcButton { objectName: "rename"; text: "Renombrar"; onClicked: { name.text = root.file.name; root.renaming = true; name.focusInput() } }
        AcButton { objectName: "move"; text: "Mover"; onClicked: form.start() }
    }
    Rectangle {
        visible: (root.file.tools ?? []).length > 0
        width: parent.width
        height: tools.implicitHeight + 20
        radius: 10
        color: Theme.ground
        Column {
            id: tools
            x: 10; y: 10
            width: parent.width - 20
            spacing: 2
            AcText { width: parent.width; bottomPadding: 4; text: root.file.tab === "ej" ? "Resolver un ejercicio en" : "Herramientas para este examen"; font.pixelSize: 12; color: Theme.tertiary; wrapMode: Text.WordWrap }
            LibraryTools { width: parent.width; tools: root.file.tools ?? [] }
        }
    }
    Column {
        visible: root.some
        width: parent.width
        spacing: 7
        Repeater {
            model: root.file.facts ?? []
            RowLayout {
                required property var modelData
                width: parent.width
                spacing: 12
                AcText { Layout.alignment: Qt.AlignTop; text: parent.modelData.name; font.pixelSize: 12; color: Theme.tertiary }
                AcText { Layout.fillWidth: true; horizontalAlignment: Text.AlignRight; text: parent.modelData.value; textFormat: Text.PlainText; font.pixelSize: 12; wrapMode: Text.Wrap }
            }
        }
    }
    Flow {
        visible: root.some
        width: parent.width
        spacing: 14
        AcLink { objectName: "saveCopy"; size: 12; text: "Guardar una copia…"; onClicked: shelf.saveCopy(root.file.subject, root.file.id) }
        AcLink { objectName: "removeFile"; size: 12; text: "Quitar…"; color: Theme.secondary; onClicked: remove.open() }
    }

    AcConfirmDialog {
        id: remove
        title: "¿Quitar el archivo?"
        message: (root.file.title ?? "") + "\nSale de la asignatura, con sus apartados e intentos. El original de tu disco no se toca."
        acceptText: "Quitar"
        onAccepted: shelf.remove()
    }
    AcFormDialog {
        id: form
        objectName: "moveForm"
        title: "Mover y clasificar"
        property var v: ({category: "otros", exam: "", year: "", term: "", topic: "", practice: "", source: "", old: false, answers: false, subject: ""})
        readonly property bool exam: v.category === "examenes"
        readonly property bool same: v.subject === (root.file.subject ?? "")
        error: opened ? shelf.formError : ""
        function put(name, value) { v = Object.assign({}, v, {[name]: value}) }
        function start() { shelf.clearFormError(); v = Object.assign({}, root.file.form); year.text = v.year; practice.text = v.practice; source.text = v.source; open() }
        save: () => shelf.edit(Object.assign({}, v, {year: year.text, practice: practice.text, source: source.text}))
        OptionBox { width: parent.width; label: "Asignatura"; options: shelf.subjects; value: form.v.subject; onChosen: id => form.put("subject", id) }
        OptionBox { objectName: "category"; width: parent.width; label: "Qué es"; options: shelf.categories; value: form.v.category; onChosen: id => form.put("category", id) }
        Flow {
            visible: form.exam
            width: parent.width
            spacing: 12
            OptionBox { width: 150; label: "Examen"; options: [{id: "", name: "Sin indicar"}, {id: "final", name: "Final"}, {id: "parcial", name: "Parcial"}, {id: "reav", name: "Reevaluación"}]; value: form.v.exam; onChosen: id => form.put("exam", id) }
            AcField { id: year; objectName: "year"; width: 130; label: "Curso"; placeholderText: "2024-25" }
            OptionBox { width: 150; label: "Cuatrimestre"; options: [{id: "", name: "Sin indicar"}, {id: "T", name: "Otoño"}, {id: "P", name: "Primavera"}]; value: form.v.term; onChosen: id => form.put("term", id) }
        }
        OptionBox { visible: form.same && ["apuntes", "teoria", "problemas"].includes(form.v.category); width: parent.width; label: "Tema"; options: shelf.topics; value: form.v.topic; onChosen: id => form.put("topic", id) }
        AcField { id: practice; visible: form.v.category === "laboratorios"; width: 150; label: "Práctica n.º" }
        AcField { id: source; width: parent.width; label: "Fuente"; placeholderText: "Atenea, Wuolah, un compañero…" }
        AcCheckBox { objectName: "answers"; text: "Es la solución, o la lleva dentro"; checked: form.v.answers; onToggled: form.put("answers", checked) }
        AcCheckBox { objectName: "old"; visible: form.exam; text: "Formato antiguo (no cuenta en «Preparar examen»)"; checked: form.v.old; onToggled: form.put("old", checked) }
    }
}
