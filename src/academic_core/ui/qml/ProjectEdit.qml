// SPDX-License-Identifier: MIT
// Personalizar: los datos se guardan con su botón; el aspecto, al pulsarlo.
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

GridLayout {
    id: root
    readonly property bool wide: width >= 760
    columns: wide ? 5 : 1
    columnSpacing: 18; rowSpacing: 18

    component Label: AcText { font.pixelSize: 13; font.weight: Font.DemiBold; color: Theme.secondary; Accessible.role: Accessible.Heading; Accessible.name: text }
    component Hint: AcText { width: parent.width; font.pixelSize: 12; color: Theme.tertiary; wrapMode: Text.WordWrap }

    function load() {
        var p = board.info
        title.text = p.title; short.text = p.short; description.value = p.description; description.text = p.description; subject.value = p.subjectId
        state.value = p.state; due.text = p.due; weight.text = p.weight; score.text = p.score
        board.clearFormError()
    }
    function save() {
        return board.save({title: title.text, short: short.text, description: description.text, subject: subject.value,
                           state: state.value, due: due.text, weight: weight.text, score: score.text})
    }
    Component.onCompleted: load()
    readonly property string opened: board.info.id ?? ""
    onOpenedChanged: if (opened) load()
    readonly property string savedState: board.info.state ?? ""
    onSavedStateChanged: if (savedState) state.value = savedState  // «Archivar»

    ColumnLayout {
        Layout.fillWidth: true; Layout.columnSpan: root.wide ? 3 : 1; Layout.preferredWidth: 3; Layout.alignment: Qt.AlignTop
        spacing: 18
        AcCard {
            Layout.fillWidth: true
            Label { text: "Datos" }
            AcField { id: title; objectName: "editTitle"; width: parent.width; label: "Título" }
            AcField { id: short; objectName: "editShort"; width: parent.width; label: "Nombre corto · columna de la izquierda" }
            NoteBox { id: description; objectName: "editDescription"; width: parent.width; label: "Descripción" }
            Flow {
                id: cells
                width: parent.width
                spacing: 12
                readonly property int half: width >= 420 ? (width - 12) / 2 : width
                readonly property int third: width >= 420 ? Math.floor((width - 24) / 3) : width
                OptionBox { id: subject; width: cells.half; label: "Asignatura"; options: board.subjects; onChosen: id => value = id }
                OptionBox { id: state; width: cells.half; label: "Estado"; options: board.states; onChosen: id => value = id }
                AcDateField { id: due; objectName: "editDue"; width: cells.third; label: "Entrega" }
                AcField { id: weight; objectName: "editWeight"; width: cells.third; label: "Peso (%)" }
                AcField { id: score; objectName: "editScore"; width: cells.third; label: "Nota (0–10)" }
            }
            AcText { objectName: "editError"; visible: text !== ""; width: parent.width; text: board.formError; color: Theme.error_ink; wrapMode: Text.WordWrap; Accessible.role: Accessible.AlertMessage; Accessible.name: text }
            AcButton { objectName: "saveProject"; text: "Guardar cambios"; kind: "primary"; onClicked: root.save() }
        }
        AcCard {
            Layout.fillWidth: true
            Label { text: "Miembros" }
            Flow {
                width: parent.width
                spacing: 6
                Repeater { model: board.info.members ?? []; AcButton { required property string modelData; objectName: "member"; small: true; cut: Text.ElideMiddle; width: Math.min(implicitWidth, parent.width); text: modelData + "  ✕"; Accessible.name: "Quitar a " + modelData; onClicked: board.removeMember(modelData) } }
                AcField { id: member; objectName: "newMember"; width: 200; placeholderText: "+ nombre (Intro)"; onAccepted: if (text.trim() && board.addMember(text)) { text = ""; focusInput() } }
            }
            Hint { text: "Sirven para repartir las tareas." }
        }
        AcCard {
            Layout.fillWidth: true
            Label { text: "Pestañas visibles" }
            Column {
                width: parent.width
                spacing: 10
                Repeater {
                    model: board.allTabs.length
                    RowLayout {
                        id: tab
                        required property int index
                        readonly property var item: board.allTabs[index]
                        width: parent.width
                        AcCheckBox { objectName: "tabCheck"; Layout.fillWidth: true; text: tab.item.name; checked: tab.item.on; onToggled: board.showTab(tab.item.id, checked) }
                        AcText { text: tab.item.count; font.pixelSize: 12; color: Theme.tertiary }
                    }
                }
            }
        }
    }

    ColumnLayout {
        Layout.fillWidth: true; Layout.columnSpan: root.wide ? 2 : 1; Layout.preferredWidth: 2; Layout.alignment: Qt.AlignTop
        spacing: 18
        component Choice: AbstractButton {
            id: choice
            property bool on: false
            property color fill: Theme.ground
            width: 36; height: 36
            Accessible.checked: on
            Keys.onReturnPressed: clicked()
            HoverHandler { cursorShape: Qt.PointingHandCursor }
            contentItem: AcText { text: choice.text; font.pixelSize: 18; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
            background: Rectangle { radius: 9; color: choice.fill; border.width: choice.on ? 2 : choice.visualFocus ? 2 : 0; border.color: choice.visualFocus ? Theme.accent : Theme.ink }
        }
        AcCard {
            Layout.fillWidth: true
            Label { text: "Icono" }
            Flow {
                width: parent.width
                spacing: 6
                Repeater { model: board.icons; Choice { required property string modelData; objectName: "icon"; text: modelData || "—"; on: board.info.icon === modelData; Accessible.name: modelData ? "Icono " + modelData : "Sin icono"; onClicked: board.setIcon(modelData) } }
            }
            Label { text: "Color" }
            Flow {
                width: parent.width
                spacing: 6
                Repeater { model: Theme.series.length; Choice { required property int index; objectName: "color"; fill: Theme.series[index]; on: board.info.color === index; Accessible.name: "Color " + (index + 1); onClicked: board.setColor(index) } }
            }
        }
        AcCard {
            Layout.fillWidth: true
            Label { text: "Portada" }
            Hint { text: board.pictures.length ? "Elige una imagen; vuelve a pulsarla para quitarla." : "Añade una imagen en Archivos para usarla de portada." }
            Flow {
                visible: board.pictures.length > 0
                width: parent.width
                spacing: 8
                Repeater {
                    model: board.pictures
                    AbstractButton {
                        id: shot
                        required property var modelData
                        width: 84; height: 64
                        padding: 4
                        Accessible.name: modelData.name
                        Accessible.checked: modelData.cover
                        onClicked: board.setCover(modelData.cover ? 0 : modelData.id)
                        Keys.onReturnPressed: clicked()
                        contentItem: Image { source: shot.modelData.picture; sourceSize: Qt.size(336, 256); fillMode: Image.PreserveAspectFit }
                        background: Rectangle { radius: 8; color: Theme.ground; border.width: shot.modelData.cover || shot.visualFocus ? 2 : 0; border.color: Theme.accent }
                    }
                }
            }
        }
        AcCard {
            Layout.fillWidth: true
            Label { text: "Archivar o borrar" }
            Flow {
                width: parent.width
                spacing: 8
                AcButton { objectName: "archiveProject"; visible: board.info.state !== "archived"; text: "Archivar"; onClicked: board.archive() }
                AcButton { objectName: "removeProject"; kind: "ghost"; text: "Borrar proyecto…"; onClicked: remove.open() }
            }
        }
    }

    AcConfirmDialog {
        id: remove
        objectName: "removeDialog"
        title: "¿Borrar el proyecto?"
        message: "Se borran sus tareas, su checklist y sus archivos. Los circuitos y los adjuntos siguen en su laboratorio. No se puede deshacer."
        acceptText: "Borrar"
        onAccepted: board.remove()
    }
}
