// SPDX-License-Identifier: MIT
// Adjuntos: copias con huella de cuadernos, ejercicios, informes y sesiones de medida.
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

GridLayout {
    id: root
    readonly property bool wide: width >= 900
    readonly property bool roomy: list.width >= 620
    columns: wide ? 2 : 1
    columnSpacing: 18; rowSpacing: 18

    Item {
        id: list
        Layout.fillWidth: true; Layout.alignment: Qt.AlignTop
        implicitHeight: table.implicitHeight + 2
        CardBack { anchors.fill: parent }
        Column {
            id: table
            x: 1; y: 1
            width: parent.width - 2
            Flow {
                width: parent.width
                padding: 12
                spacing: 6
                Repeater {
                    model: board.itemKinds
                    AbstractButton {
                        id: chip
                        required property var modelData
                        readonly property bool on: modelData.id === board.itemKind
                        objectName: "itemChip"
                        text: modelData.name
                        leftPadding: 11; rightPadding: 11; topPadding: 4; bottomPadding: 4
                        Accessible.checked: on
                        onClicked: board.filterItems(modelData.id)
                        Keys.onReturnPressed: clicked()
                        contentItem: AcText { text: chip.text; font.pixelSize: 12; color: chip.on ? Theme.accent_text : Theme.secondary; font.weight: chip.on ? Font.DemiBold : Font.Normal }
                        background: Rectangle { radius: height / 2; color: chip.on ? Theme.accent_soft : Theme.card; border.width: chip.visualFocus ? 2 : 1; border.color: chip.visualFocus || chip.on ? Theme.accent : Theme.hairline }
                    }
                }
            }
            AcText { objectName: "noItems"; visible: board.items.length === 0; padding: 16; topPadding: 4; text: board.itemKind === "" ? "Sin adjuntos todavía." : "Ningún adjunto de esa clase."; color: Theme.tertiary }
            Repeater {
                model: board.items
                Item {
                    id: line
                    required property var modelData
                    objectName: "itemLine"
                    width: table.width
                    height: row.implicitHeight + 20 - 2 * Theme.row_cut
                    Rectangle { width: parent.width; height: 1; color: Theme.hairline }
                    RowLayout {
                        id: row
                        anchors { left: parent.left; right: parent.right; margins: 14; verticalCenter: parent.verticalCenter }
                        spacing: 12
                        Item { visible: root.roomy; Layout.preferredWidth: 150; implicitHeight: kind.implicitHeight; AcPill { id: kind; text: line.modelData.kind; tone: line.modelData.tone } }
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 2
                            AcText { Layout.fillWidth: true; text: line.modelData.title; font.pixelSize: 13; font.weight: Font.Medium; wrapMode: Text.WordWrap }
                            AcText { visible: text !== ""; Layout.fillWidth: true; text: line.modelData.note; font.pixelSize: 12; color: Theme.error_ink; wrapMode: Text.WordWrap }
                            AcLink { objectName: "toNotebook"; visible: line.modelData.mistakes; text: "Cuaderno de errores"; Accessible.name: "Ver " + line.modelData.title + " en el cuaderno de errores"; onClicked: { notebook.showExercise(line.modelData.index); nav.go("errors") } }
                            AcText { Layout.fillWidth: true; text: (root.roomy ? "" : line.modelData.kind + " · ") + (root.width >= 340 ? "" : line.modelData.day + " · ") + "ref. " + line.modelData.ref + " · sha256 " + line.modelData.sha; font.pixelSize: 12; color: Theme.tertiary; elide: Text.ElideRight }
                        }
                        AcText { visible: root.width >= 340; text: line.modelData.day; font.pixelSize: 13; color: Theme.secondary }
                        AcButton { objectName: "openItem"; small: true; text: "Ver"; Accessible.name: "Ver " + line.modelData.title; onClicked: { viewer.title = line.modelData.title; body.text = board.itemText(line.modelData.index); viewer.open() } }
                        AcLink { objectName: "removeItem"; text: "×"; color: Theme.tertiary; Accessible.name: "Quitar " + line.modelData.title; onClicked: { remove.target = line.modelData; remove.open() } }
                    }
                }
            }
        }
    }

    ColumnLayout {
        Layout.preferredWidth: root.wide ? 320 : -1; Layout.maximumWidth: root.wide ? 320 : Number.POSITIVE_INFINITY
        Layout.fillWidth: true; Layout.alignment: Qt.AlignTop
        spacing: 18
        component Label: AcText { font.pixelSize: 13; font.weight: Font.DemiBold; color: Theme.secondary; Accessible.role: Accessible.Heading; Accessible.name: text }
        AcCard {
            Layout.fillWidth: true
            Label { text: "Cómo se guardan" }
            AcText { width: parent.width; text: "Cada adjunto es una copia que no cambia de algo que ya existe: un cuaderno del tutor, un ejercicio corregido, un informe o una sesión de medida. Se comprueba al añadirlo, se guarda con su huella (sha256) y nada se ejecuta."; font.pixelSize: 13; lineHeight: 1.3; color: Theme.secondary; wrapMode: Text.WordWrap }
        }
        AcCard {
            Layout.fillWidth: true
            Label { text: "Añadir" }
            AcButton { objectName: "attachFile"; text: "Adjuntar fichero…"; onClicked: attach.start() }
        }
    }

    AcFormDialog {
        id: attach
        objectName: "attachDialog"
        property string path
        title: "Adjuntar fichero"
        saveText: "Adjuntar"
        error: board.formError
        save: function() { return board.attach(kind2.value, path, name.text) }
        function start() { board.clearFormError(); path = ""; name.text = ""; kind2.value = "informe"; open() }
        OptionBox { id: kind2; width: parent.width; label: "Clase"; options: board.attachKinds; onChosen: id => value = id }
        RowLayout {
            width: parent.width
            spacing: 10
            AcButton { objectName: "chooseItem"; text: "Elegir fichero…"; onClicked: { var p = board.chooseItem(); if (p) { attach.path = p; board.clearFormError() } } }
            AcText { Layout.fillWidth: true; text: attach.path ? attach.path.split(/[\\/]/).pop() : "Texto, Markdown, HTML o JSON"; font.pixelSize: 12; color: Theme.tertiary; elide: Text.ElideMiddle }
        }
        AcField { id: name; objectName: "attachTitle"; width: parent.width; label: "Título (opcional)" }
    }
    AcFormDialog {
        id: viewer
        objectName: "itemViewer"
        width: Math.min(820, parent ? parent.width - 40 : 820)
        cancelable: false
        saveText: "Cerrar"
        Rectangle {
            width: parent.width; height: 420; radius: 8
            color: Theme.ground
            ScrollView {
                anchors.fill: parent; anchors.margins: 4
                TextArea { id: body; objectName: "itemBody"; readOnly: true; textFormat: TextEdit.PlainText; wrapMode: TextEdit.Wrap; font.family: "monospace"; font.pixelSize: 12; color: Theme.ink; selectionColor: Theme.accent_soft; selectedTextColor: Theme.ink; Accessible.name: "Contenido"; background: null }
            }
        }
    }
    AcConfirmDialog {
        id: remove
        property var target: ({})
        title: "¿Quitar el adjunto?"
        message: (target.title ?? "") + "\nSe borra esta copia; el original no cambia."
        acceptText: "Quitar"
        onAccepted: board.removeItem(target.index)
    }
}
