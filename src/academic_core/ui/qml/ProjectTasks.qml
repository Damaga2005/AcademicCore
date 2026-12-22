// SPDX-License-Identifier: MIT
// Tareas del proyecto en tres columnas (se arrastran) o en lista.
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Column {
    id: root
    readonly property bool wide: width >= 760
    readonly property var priorities: [{id: "alta", name: "Alta"}, {id: "media", name: "Media"}, {id: "baja", name: "Baja"}]
    readonly property var people: [{id: "", name: "Sin asignar"}].concat((board.info.members ?? []).map(m => ({id: m, name: m})))
    readonly property var order: ["todo", "doing", "done"]
    readonly property var names: ["Por hacer", "En curso", "Hecho"]
    spacing: 16

    function add() {
        if (!board.addTask(title.text, priority.value, day.text, who.value)) return
        title.text = ""
        day.text = ""
        title.focusInput()
    }

    component Priority: AbstractButton {
        id: level
        required property var task
        text: task.priority
        Accessible.name: "Prioridad " + text + ". Cambiar"
        onClicked: board.nextPriority(task.id, task.priority)
        Keys.onReturnPressed: clicked()
        HoverHandler { cursorShape: Qt.PointingHandCursor }
        contentItem: AcTag { text: level.text; tone: level.task.tone; border.width: level.visualFocus ? 2 : Theme.contrast === "high" ? 1 : 0 }
    }
    component Icon: AcButton { small: true; kind: "ghost"; leftPadding: 4; rightPadding: 4 }

    AcCard {
        width: parent.width
        Flow {
            id: form
            width: parent.width
            spacing: 8
            AcField { id: title; objectName: "taskTitle"; width: form.width >= 860 ? form.width - 416 - add.width - view.width : form.width; placeholderText: "Nueva tarea… (Intro)"; onAccepted: root.add() }
            OptionBox { id: priority; width: 96; name: "Prioridad"; options: root.priorities; value: "media"; onChosen: id => value = id }
            AcDateField { id: day; objectName: "taskDay"; width: 140 }
            OptionBox { id: who; width: 140; name: "Quién"; options: root.people; onChosen: id => value = id }
            AcButton { id: add; objectName: "addTask"; text: "Añadir"; kind: "primary"; onClicked: root.add() }
            AcSegmented { id: view; objectName: "taskView"; height: 33; controlled: true; small: true; model: ["Tablero", "Lista"]; currentIndex: board.asList ? 1 : 0; onPicked: index => board.setAsList(index === 1) }
        }
    }

    GridLayout {
        visible: !board.asList
        width: parent.width
        columns: root.width >= 650 ? 3 : 1
        columnSpacing: 16; rowSpacing: 16
        Repeater {
            model: 3
            Rectangle {
                id: lane
                required property int index
                readonly property var column: board.columns[index]
                objectName: "lane"
                Layout.fillWidth: true; Layout.preferredWidth: 1; Layout.alignment: Qt.AlignTop
                implicitHeight: Math.max(root.width >= 650 ? 220 : 0, cards.implicitHeight + 20)
                radius: 12
                color: drop.containsDrag ? Theme.accent_soft : Theme.idle_bg
                border.width: Theme.contrast === "high" ? 1 : 0
                border.color: Theme.hairline
                z: cards.dragging ? 2 : 0
                DropArea { id: drop; anchors.fill: parent; onDropped: event => { event.accept(); if (event.source.task.stateIndex !== lane.index) board.moveTask(event.source.task.id, root.order[lane.index]) } }
                Column {
                    id: cards
                    property bool dragging: false
                    x: 10; y: 10
                    width: parent.width - 20
                    spacing: 8
                    RowLayout {
                        width: parent.width
                        spacing: 8
                        Rectangle { implicitWidth: 9; implicitHeight: 9; radius: 4.5; color: [Theme.border_control, Theme.accent, Theme.success_ink][lane.index] }
                        AcText { Layout.fillWidth: true; text: lane.column.name; font.pixelSize: 12; font.weight: Font.DemiBold; color: Theme.secondary; Accessible.role: Accessible.Heading; Accessible.name: text }
                        AcText { text: lane.column.tasks.length; font.pixelSize: 12; color: Theme.tertiary }
                    }
                    Rectangle {
                        visible: lane.column.tasks.length === 0
                        width: parent.width; height: 52; radius: 10
                        color: "transparent"
                        border.color: Theme.border_control
                        AcText { anchors.centerIn: parent; text: root.width >= 650 ? "Arrastra aquí" : "Vacío"; font.pixelSize: 12; color: Theme.tertiary }
                    }
                    Repeater {
                        model: lane.column.tasks
                        Item {
                            id: card
                            required property var modelData
                            readonly property var task: modelData
                            objectName: "taskCard"
                            width: cards.width
                            height: face.height
                            z: grab.active ? 5 : 0
                            Item {
                                id: face
                                width: parent.width
                                height: body.implicitHeight + 20
                                Drag.active: grab.active
                                Drag.source: card
                                Drag.hotSpot: Qt.point(width / 2, 20)
                                DragHandler {
                                    id: grab
                                    target: face
                                    dragThreshold: 5  // antes de que la página empiece a desplazarse
                                    grabPermissions: PointerHandler.CanTakeOverFromItems
                                    onActiveChanged: {
                                        cards.dragging = active
                                        if (!active) { face.Drag.drop(); face.x = 0; face.y = 0 }
                                    }
                                }
                                HoverHandler { cursorShape: grab.active ? Qt.ClosedHandCursor : Qt.OpenHandCursor }
                                CardBack { anchors.fill: parent; radius: 10; hot: grab.active }
                                Column {
                                    id: body
                                    x: 12; y: 10
                                    width: parent.width - 24
                                    spacing: 8
                                    InlineText { objectName: "taskText"; width: parent.width; text: card.task.title; struck: card.task.state === "done"; onCommitted: text => board.renameTask(card.task.id, text) }
                                    RowLayout {
                                        width: parent.width
                                        spacing: 8
                                        Priority { task: card.task }
                                        AcText { visible: text !== ""; text: card.task.day; font.pixelSize: 12; color: card.task.late ? Theme.error_ink : Theme.tertiary }
                                        Rectangle {
                                            visible: card.task.who !== ""
                                            implicitWidth: 20; implicitHeight: 20; radius: 10
                                            color: Theme.accent_soft
                                            AcText { anchors.centerIn: parent; text: card.task.initial; font.pixelSize: 11; font.weight: Font.Bold; color: Theme.accent_text; Accessible.name: card.task.who }
                                            HoverHandler { id: over }
                                            ToolTip.visible: over.hovered
                                            ToolTip.text: card.task.who
                                        }
                                        Item { Layout.fillWidth: true }
                                        Row {
                                            Icon { objectName: "taskBack"; visible: lane.index > 0; text: "‹"; Accessible.name: "Pasar a " + root.names[lane.index - 1]; onClicked: board.moveTask(card.task.id, root.order[lane.index - 1]) }
                                            Icon { objectName: "taskForward"; visible: lane.index < 2; text: "›"; Accessible.name: "Pasar a " + root.names[lane.index + 1]; onClicked: board.moveTask(card.task.id, root.order[lane.index + 1]) }
                                            Icon { objectName: "taskRemove"; text: "✕"; Accessible.name: "Borrar " + card.task.title; onClicked: remove.ask(card.task) }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }

    Item {
        visible: board.asList
        width: parent.width
        height: visible ? table.implicitHeight + 2 : 0
        CardBack { anchors.fill: parent }
        Column {
            id: table
            x: 1; y: 1
            width: parent.width - 2
            component Head: AcText { font.pixelSize: 11; font.weight: Font.DemiBold; color: Theme.tertiary }
            Rectangle {
                width: parent.width; height: 34
                topLeftRadius: 13; topRightRadius: 13
                color: Theme.card_header
                RowLayout {
                    anchors.fill: parent; anchors.leftMargin: 16; anchors.rightMargin: 10
                    spacing: 12
                    Item { implicitWidth: 18 }
                    Head { Layout.fillWidth: true; text: "TAREA" }
                    Head { Layout.preferredWidth: 116; text: "ESTADO" }
                    Head { visible: root.wide; Layout.preferredWidth: 70; text: "PRIORIDAD" }
                    Head { visible: root.wide; Layout.preferredWidth: 70; text: "FECHA" }
                    Head { visible: root.wide; Layout.preferredWidth: 90; text: "QUIÉN" }
                    Item { implicitWidth: 26 }
                }
            }
            AcText { visible: board.tasks.length === 0; padding: 16; text: "Sin tareas."; color: Theme.tertiary }
            Repeater {
                model: board.tasks.length
                Item {
                    id: line
                    required property int index
                    readonly property var task: board.tasks[index] ?? ({})
                    objectName: "taskLine"
                    width: table.width
                    height: Math.max(46 - 2 * Theme.row_cut, text.implicitHeight + 12)
                    Rectangle { width: parent.width; height: 1; color: Theme.hairline }
                    RowLayout {
                        anchors.fill: parent; anchors.leftMargin: 16; anchors.rightMargin: 10
                        spacing: 12
                        AcCheckBox { objectName: "taskDone"; implicitWidth: 18; checked: line.task.state === "done"; Accessible.name: "Hecha: " + line.task.title; onToggled: board.moveTask(line.task.id, checked ? "done" : "todo") }
                        InlineText { id: text; Layout.fillWidth: true; Layout.minimumWidth: 60; text: line.task.title ?? ""; struck: line.task.state === "done"; onCommitted: text => board.renameTask(line.task.id, text) }
                        OptionBox { Layout.preferredWidth: 116; name: "Estado de " + line.task.title; options: root.order.map((id, n) => ({id: id, name: root.names[n]})); value: line.task.state ?? ""; onChosen: id => board.moveTask(line.task.id, id) }
                        Item { visible: root.wide; Layout.preferredWidth: 70; implicitHeight: 22; Priority { anchors.verticalCenter: parent.verticalCenter; task: line.task } }
                        AcText { visible: root.wide; Layout.preferredWidth: 70; text: line.task.day || "—"; font.pixelSize: 13; color: line.task.late ? Theme.error_ink : Theme.secondary }
                        AcText { visible: root.wide; Layout.preferredWidth: 90; text: line.task.who || "—"; font.pixelSize: 13; color: Theme.secondary; elide: Text.ElideRight }
                        Icon { implicitWidth: 26; text: "✕"; Accessible.name: "Borrar " + line.task.title; onClicked: remove.ask(line.task) }
                    }
                }
            }
        }
    }

    AcText { width: parent.width; text: "Las tareas con fecha salen también en el calendario y en las actividades de la asignatura. Pulsa la prioridad para cambiarla y el texto para editarlo."; font.pixelSize: 12; color: Theme.tertiary; wrapMode: Text.WordWrap }

    AcConfirmDialog {
        id: remove
        objectName: "removeTask"
        property var target: ({})
        function ask(task) { target = task; open() }
        title: "¿Borrar la tarea?"
        message: target.title ?? ""
        acceptText: "Borrar"
        onAccepted: board.removeTask(target.id)
    }
}
