// SPDX-License-Identifier: MIT
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

GridLayout {
    id: root
    readonly property bool wide: width >= 760
    columns: wide ? 5 : 1  // 1,5 : 1, como la maqueta
    columnSpacing: 18; rowSpacing: 18

    component Label: AcText { font.pixelSize: 13; font.weight: Font.DemiBold; color: Theme.secondary; Accessible.role: Accessible.Heading; Accessible.name: text }
    component Hint: AcText { width: parent.width; font.pixelSize: 12; color: Theme.tertiary; wrapMode: Text.WordWrap }
    component Rule: Rectangle { width: parent.width; height: 1; color: Theme.hairline }

    ColumnLayout {
        Layout.fillWidth: true; Layout.columnSpan: root.wide ? 3 : 1; Layout.preferredWidth: 3; Layout.alignment: Qt.AlignTop
        spacing: 18
        AcCard {
            Layout.fillWidth: true
            Label { text: "Descripción" }
            AcText { visible: text !== ""; width: parent.width; text: board.info.description ?? ""; lineHeight: 1.4; wrapMode: Text.WordWrap }
            AcLink { visible: !board.info.description; text: "Escribir una descripción"; onClicked: nav.go("projects/edit") }
        }
        AcCard {
            Layout.fillWidth: true
            AcCardHead { width: parent.width; title: "Hitos"; AcText { text: board.milestones.filter(m => m.done).length + " de " + board.milestones.length; font.pixelSize: 13; color: Theme.secondary } }
            Hint { visible: board.milestones.length === 0; text: "Sin hitos todavía." }
            Column {
                visible: board.milestones.length > 0
                width: parent.width
                Repeater {
                    model: board.milestones.length  // por número: marcar uno no quita el foco
                    Item {
                        id: step
                        required property int index
                        readonly property var item: board.milestones[index] ?? ({})
                        objectName: "milestone"
                        width: parent.width
                        height: 36
                        Rule { visible: step.index > 0 }
                        AcCheckBox {
                            id: done
                            anchors.verticalCenter: parent.verticalCenter
                            width: parent.width - 30
                            text: step.item.title ?? ""
                            checked: step.item.done ?? false
                            onToggled: board.finishMilestone(step.index, checked)
                            contentItem: AcText { leftPadding: 26; text: done.text; font.pixelSize: 13; font.strikeout: done.checked; color: done.checked ? Theme.tertiary : Theme.ink; verticalAlignment: Text.AlignVCenter; elide: Text.ElideRight }
                        }
                        AcLink { anchors { right: parent.right; verticalCenter: parent.verticalCenter }
                            text: "×"; color: Theme.tertiary; Accessible.name: "Quitar el hito " + done.text; onClicked: board.removeMilestone(step.index) }
                    }
                }
            }
            RowLayout {
                width: parent.width
                spacing: 8
                AcField { id: milestone; objectName: "newMilestone"; Layout.fillWidth: true; placeholderText: "Nuevo hito"; onAccepted: add.clicked() }
                AcButton { id: add; objectName: "addMilestone"; text: "Añadir"; enabled: milestone.text.trim() !== ""; onClicked: if (board.addMilestone(milestone.text)) { milestone.text = ""; milestone.focusInput() } }
            }
        }
        AcCard {
            Layout.fillWidth: true
            Label { text: "Notas" }
            NoteBox { objectName: "notes"; width: parent.width; name: "Notas"; placeholderText: "Notas del proyecto…"; value: board.info.notes ?? ""; onCommitted: text => board.setNotes(text) }
        }
    }

    ColumnLayout {
        Layout.fillWidth: true; Layout.columnSpan: root.wide ? 2 : 1; Layout.preferredWidth: 2; Layout.alignment: Qt.AlignTop
        spacing: 18
        AcCard {
            Layout.fillWidth: true
            AcCardHead { width: parent.width; title: "Por hacer"; AcLink { text: "Tablero"; onClicked: nav.go("projects/tasks") } }
            Hint { visible: board.pending.length === 0; text: "Nada pendiente." }
            Column {
                visible: board.pending.length > 0
                width: parent.width
                Repeater {
                    model: board.pending
                    Item {
                        id: todo
                        required property var modelData
                        required property int index
                        objectName: "pendingTask"
                        width: parent.width
                        height: 36
                        Rule { visible: todo.index > 0 }
                        RowLayout {
                            anchors.fill: parent
                            spacing: 8
                            AcCheckBox { id: finish; Accessible.name: "Hecha: " + todo.modelData.title; implicitWidth: 18; onToggled: board.moveTask(todo.modelData.id, "done") }
                            AcText { Layout.fillWidth: true; text: todo.modelData.title; font.pixelSize: 13; elide: Text.ElideRight }
                            AcTag { text: todo.modelData.priority; tone: todo.modelData.tone }
                            AcText { visible: text !== ""; text: todo.modelData.day; font.pixelSize: 12; color: todo.modelData.late ? Theme.error_ink : Theme.tertiary }
                        }
                    }
                }
            }
            Hint { visible: board.more > 0; text: "y " + board.more + " más" }
        }
        AcCard {
            visible: board.checks.length > 0
            Layout.fillWidth: true
            readonly property int done: board.checks.filter(c => c.done).length
            id: checks
            AcCardHead { width: parent.width; title: "Checklist de entrega"; AcText { text: checks.done + " de " + board.checks.length; font.pixelSize: 13; color: Theme.secondary } }
            AcProgressBar { width: parent.width; implicitHeight: 6; tint: Theme.success_ink; value: checks.done / Math.max(1, board.checks.length); Accessible.name: "Checklist" }
            AcLink { text: "Abrir"; onClicked: nav.go("projects/check") }
        }
        AcCard {
            visible: board.pictures.length > 0
            Layout.fillWidth: true
            AcCardHead { width: parent.width; title: "Archivos"; AcLink { text: "Banco · " + board.fileCount; onClicked: nav.go("projects/files") } }
            Row {
                spacing: 8
                Repeater {
                    model: board.pictures.slice(0, 4)
                    AbstractButton {
                        id: shot
                        required property var modelData
                        width: 72; height: 54
                        Accessible.name: modelData.name
                        onClicked: nav.go("projects/files")
                        Keys.onReturnPressed: clicked()
                        contentItem: Image { source: shot.modelData.picture; sourceSize: Qt.size(288, 216); fillMode: Image.PreserveAspectFit }
                        background: Rectangle { radius: 6; color: Theme.ground; border.width: shot.visualFocus ? 2 : 0; border.color: Theme.accent }
                    }
                }
            }
        }
        AcCard {
            Layout.fillWidth: true
            Label { text: "Contenido" }
            Hint { visible: board.circuits.length === 0 && board.itemCounts.length === 0; text: "Vacío. En Circuitos eliges qué proyectos de los laboratorios son de este." }
            Column {
                visible: board.circuits.length + board.itemCounts.length > 0
                width: parent.width
                Repeater {
                    model: board.circuits
                    AbstractButton {
                        id: made
                        required property var modelData
                        width: parent.width
                        topPadding: 6; bottomPadding: 6
                        text: modelData.name
                        onClicked: nav.go("projects/circuits")
                        Keys.onReturnPressed: clicked()
                        HoverHandler { cursorShape: Qt.PointingHandCursor }
                        contentItem: Column {
                            AcText { width: parent.width; text: made.text; font.pixelSize: 13; font.weight: Font.Medium; elide: Text.ElideRight; font.underline: made.hovered || made.visualFocus }
                            AcText { width: parent.width; text: made.modelData.lab + " · " + made.modelData.badge + " · " + made.modelData.note; font.pixelSize: 12; color: Theme.tertiary; elide: Text.ElideRight }
                        }
                    }
                }
                Repeater {
                    model: board.itemCounts
                    AbstractButton {
                        id: kind
                        required property var modelData
                        width: parent.width
                        topPadding: 6; bottomPadding: 6
                        Accessible.name: modelData.name + ": " + modelData.count
                        onClicked: { board.filterItems(modelData.id); nav.go("projects/items") }
                        Keys.onReturnPressed: clicked()
                        HoverHandler { cursorShape: Qt.PointingHandCursor }
                        contentItem: RowLayout {
                            AcPill { text: kind.modelData.name; tone: kind.modelData.tone }
                            AcText { Layout.fillWidth: true; horizontalAlignment: Text.AlignRight; text: kind.modelData.count; font.pixelSize: 13; font.underline: kind.hovered || kind.visualFocus }
                        }
                    }
                }
            }
        }
        AcCard {
            Layout.fillWidth: true
            AcCardHead { width: parent.width; title: "Enlaces"; size: 13; AcLink { objectName: "addProjectLink"; text: "+ Añadir"; onClicked: link.start() } }
            Hint { visible: board.links.length === 0; text: "Sin enlaces." }
            Repeater {
                model: board.links
                RowLayout {
                    id: ref
                    required property var modelData
                    width: parent.width
                    AcLink { visible: ref.modelData.web; Layout.fillWidth: true; Layout.minimumWidth: 40; text: ref.modelData.text; contentItem: AcText { text: ref.modelData.text; font.pixelSize: 13; color: Theme.accent_text; elide: Text.ElideMiddle } onClicked: board.openLink(ref.modelData.ref) }
                    AcText { visible: !ref.modelData.web; Layout.fillWidth: true; text: ref.modelData.text; font.pixelSize: 13; elide: Text.ElideMiddle }
                    AcLink { text: "×"; color: Theme.tertiary; Accessible.name: "Quitar el enlace " + ref.modelData.text; onClicked: board.removeLink(ref.modelData.ref) }
                }
            }
        }
        AcCard {
            Layout.fillWidth: true
            Label { text: "Actividad reciente" }
            Hint { visible: board.recent.length === 0; text: "Nada todavía." }
            Repeater {
                model: board.recent
                RowLayout {
                    required property var modelData
                    width: parent.width
                    spacing: 10
                    AcText { Layout.preferredWidth: Math.max(48, implicitWidth); Layout.alignment: Qt.AlignTop; text: modelData.day; font.pixelSize: 12; color: Theme.tertiary }
                    AcText { Layout.fillWidth: true; text: modelData.text; font.pixelSize: 13; wrapMode: Text.WordWrap }
                }
            }
        }
    }

    AcFormDialog {
        id: link
        title: "Añadir un enlace"
        saveText: "Añadir"
        error: board.formError
        save: function() { return board.addLink(url.text) }
        function start() { board.clearFormError(); url.text = ""; open(); url.focusInput() }
        AcField { id: url; objectName: "projectLinkUrl"; width: parent.width; label: "Enlace"; placeholderText: "https://…" }
    }
}
