// SPDX-License-Identifier: MIT
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

GridLayout {
    id: root
    readonly property bool wide: width >= 760
    readonly property int done: board.checks.filter(c => c.done).length
    columns: wide ? 5 : 1
    columnSpacing: 18; rowSpacing: 18

    AcCard {
        Layout.fillWidth: true; Layout.columnSpan: root.wide ? 3 : 1; Layout.preferredWidth: 3; Layout.alignment: Qt.AlignTop
        AcCardHead { width: parent.width; title: "Checklist"; AcText { objectName: "checkCount"; text: root.done + " de " + board.checks.length; font.pixelSize: 13; color: Theme.secondary } }
        AcProgressBar { visible: board.checks.length > 0; width: parent.width; implicitHeight: 6; tint: Theme.success_ink; value: root.done / Math.max(1, board.checks.length); Accessible.name: "Checklist" }
        AcText { visible: board.checks.length === 0; width: parent.width; text: "Vacía. Añade puntos o aplica la plantilla de entrega."; font.pixelSize: 12; color: Theme.tertiary; wrapMode: Text.WordWrap }
        Column {
            id: list
            visible: board.checks.length > 0
            width: parent.width
            property int over: -1  // dónde caería lo que se arrastra
            Repeater {
                model: board.checks.length
                Item {
                    id: line
                    required property int index
                    readonly property var item: board.checks[index] ?? ({})
                    objectName: "checkLine"
                    width: parent.width
                    height: Math.max(36, text.implicitHeight + 10)
                    z: grab.active ? 2 : 0
                    Rectangle { visible: line.index > 0 || list.over === 0; width: parent.width; height: list.over === line.index ? 2 : 1; color: list.over === line.index ? Theme.accent : Theme.hairline }
                    DropArea { anchors.fill: parent; onEntered: list.over = line.index; onDropped: event => { event.accept(); board.moveCheck(event.source.index, line.index) } }
                    Rectangle {
                        id: face
                        width: parent.width; height: parent.height - 2; y: 1
                        radius: 8
                        color: grab.active ? Theme.accent_soft : "transparent"
                        Drag.active: grab.active
                        Drag.source: line
                        Drag.hotSpot: Qt.point(20, height / 2)
                        RowLayout {
                            anchors.fill: parent
                            spacing: 10
                            AbstractButton {
                                id: grip
                                objectName: "grip"
                                implicitWidth: 18; implicitHeight: 24
                                Accessible.name: "Mover «" + line.item.text + "»: flechas arriba y abajo"
                                Keys.onUpPressed: { board.moveCheck(line.index, line.index - 1); list.focusGrip(line.index - 1) }
                                Keys.onDownPressed: { board.moveCheck(line.index, line.index + 1); list.focusGrip(line.index + 1) }
                                HoverHandler { cursorShape: Qt.OpenHandCursor }
                                contentItem: AcText { text: "⋮⋮"; font.pixelSize: 12; color: Theme.tertiary; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
                                background: Rectangle { radius: 4; color: "transparent"; border.width: grip.visualFocus ? 2 : 0; border.color: Theme.accent }
                                DragHandler {
                                    id: grab
                                    target: face
                                    xAxis.enabled: false
                                    dragThreshold: 5
                                    grabPermissions: PointerHandler.CanTakeOverFromItems
                                    onActiveChanged: if (!active) { face.Drag.drop(); face.y = 1; list.over = -1 }
                                }
                            }
                            AcCheckBox { objectName: "checkDone"; implicitWidth: 18; checked: line.item.done ?? false; Accessible.name: line.item.text ?? ""; onToggled: board.tickCheck(line.index, checked) }
                            InlineText { id: text; objectName: "checkText"; Layout.fillWidth: true; text: line.item.text ?? ""; struck: line.item.done ?? false; onCommitted: text => board.renameCheck(line.index, text) }
                            AcLink { text: "✕"; color: Theme.tertiary; Accessible.name: "Quitar " + line.item.text; onClicked: board.removeCheck(line.index) }
                        }
                    }
                    function takeFocus() { grip.forceActiveFocus(Qt.TabFocusReason) }
                }
            }
            function focusGrip(index) { if (index >= 0 && index < board.checks.length) children[index].takeFocus() }
        }
        RowLayout {
            width: parent.width
            spacing: 8
            AcField { id: point; objectName: "newCheck"; Layout.fillWidth: true; placeholderText: "Nuevo punto… (Intro)"; onAccepted: add.clicked() }
            AcButton { id: add; objectName: "addCheck"; text: "Añadir"; enabled: point.text.trim() !== ""; onClicked: if (board.addCheck(point.text)) { point.text = ""; point.focusInput() } }
        }
    }

    ColumnLayout {
        Layout.fillWidth: true; Layout.columnSpan: root.wide ? 2 : 1; Layout.preferredWidth: 2; Layout.alignment: Qt.AlignTop
        spacing: 18
        component Label: AcText { font.pixelSize: 13; font.weight: Font.DemiBold; color: Theme.secondary; Accessible.role: Accessible.Heading; Accessible.name: text }
        AcCard {
            Layout.fillWidth: true
            Label { text: "Plantilla de entrega" }
            AcText { width: parent.width; text: "La misma para todos los proyectos. Solo añade los puntos que falten."; font.pixelSize: 12; color: Theme.tertiary; wrapMode: Text.WordWrap }
            Flow {
                width: parent.width
                spacing: 8
                AcButton { objectName: "applyTemplate"; text: "Aplicar plantilla · " + board.template.split("\n").filter(x => x).length; onClicked: board.applyTemplate() }
                AcButton { objectName: "editTemplate"; kind: "ghost"; text: "Editar plantilla"; onClicked: { board.clearFormError(); lines.text = board.template; editor.open() } }
            }
        }
        AcCard {
            Layout.fillWidth: true
            Label { text: "Acciones" }
            Flow {
                width: parent.width
                spacing: 8
                AcButton { objectName: "uncheckAll"; small: true; text: "Desmarcar todo"; enabled: root.done > 0; onClicked: board.uncheckAll() }
                AcButton { objectName: "dropChecked"; small: true; text: "Quitar los hechos"; enabled: root.done > 0; onClicked: board.dropChecked() }
            }
        }
    }

    AcFormDialog {
        id: editor
        title: "Plantilla de entrega"
        error: board.formError
        save: function() { return board.setTemplate(lines.text) }
        NoteBox { id: lines; objectName: "templateLines"; width: parent.width; label: "Un punto por línea"; lines: 9 }
    }
}
