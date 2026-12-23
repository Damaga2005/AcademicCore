// SPDX-License-Identifier: MIT
// Tabla de un circuito asíncrono: las casillas quietas van rodeadas. `board` es {corner, heads, rows: [{name, cells: [{text, stable, tone}], note}], last}.
import QtQuick

Flickable {
    id: root
    property var board: ({})
    property int row: -1
    property int col: -1
    property bool choosable: false
    property real least: 58
    signal chosen(int row, int col)
    readonly property int across: board?.heads?.length ?? 0
    readonly property real first: Math.max(64, Math.min(130, 12 + 8 * Math.max((board?.corner ?? "").length, ...(board?.rows ?? []).map(r => r.name.length))))
    readonly property real cell: Math.max(least, Math.min(96, (width - first - (last ? 60 : 0)) / Math.max(1, across) - 4))
    readonly property bool last: (board?.last ?? "") !== ""
    contentWidth: body.implicitWidth
    implicitHeight: body.implicitHeight
    interactive: contentWidth > width
    flickableDirection: Flickable.HorizontalFlick
    clip: true
    component Label: AcText { height: 30; verticalAlignment: Text.AlignVCenter; font.pixelSize: 12; color: Theme.secondary; elide: Text.ElideRight }
    Column {
        id: body
        spacing: 4
        Row {
            spacing: 4
            Label { width: root.first; text: root.board?.corner ?? "" }
            Repeater { model: root.board?.heads ?? []; Label { required property string modelData; width: root.cell; horizontalAlignment: Text.AlignHCenter; text: modelData } }
            Label { visible: root.last; width: 56; horizontalAlignment: Text.AlignHCenter; text: root.board?.last ?? "" }
        }
        Repeater {
            model: root.board?.rows ?? []
            Row {
                id: line
                required property var modelData
                required property int index
                spacing: 4
                MonoText { width: root.first; height: 30; verticalAlignment: Text.AlignVCenter; font.pixelSize: 13; elide: Text.ElideRight; text: line.modelData.name }
                Repeater {
                    model: line.modelData.cells
                    Rectangle {
                        id: box
                        required property var modelData
                        required property int index
                        readonly property bool here: line.index === root.row && index === root.col
                        readonly property bool active: root.choosable && modelData.stable
                        objectName: root.objectName + ":" + line.index + ":" + index
                        width: root.cell; height: 30
                        radius: modelData.stable ? 15 : 6
                        color: here ? Theme.accent_soft : modelData.tone === "bad" ? Theme.error_bg : hover.hovered && active ? Theme.field : "transparent"
                        border.width: activeFocus || here ? 2 : 1
                        border.color: activeFocus || here ? Theme.accent : modelData.stable ? Theme.ink : Theme.hairline
                        activeFocusOnTab: active
                        Accessible.role: active ? Accessible.RadioButton : Accessible.Cell
                        Accessible.checked: here
                        Accessible.name: line.modelData.name + ", " + (root.board.heads[index] ?? "") + ": " + modelData.text + (modelData.stable ? ", quieto" : "") + (root.choosable && modelData.tone === "bad" ? ", con problemas" : modelData.tone === "race" ? ", con carrera sin peligro" : "")
                        Accessible.onPressAction: if (active) root.chosen(line.index, index)
                        Keys.onSpacePressed: if (active) root.chosen(line.index, index)
                        Keys.onReturnPressed: if (active) root.chosen(line.index, index)
                        HoverHandler { id: hover; enabled: box.active; cursorShape: Qt.PointingHandCursor }
                        TapHandler { enabled: root.choosable; onTapped: root.chosen(line.index, box.index) }
                        MonoText { anchors.centerIn: parent; width: Math.min(implicitWidth, parent.width - 6); elide: Text.ElideRight; font.pixelSize: 13; color: box.here ? Theme.accent_text : box.modelData.tone === "bad" ? Theme.error_ink : box.modelData.tone === "race" ? Theme.warning_ink : box.modelData.tone === "good" ? Theme.success_ink : Theme.ink; text: box.modelData.text + (root.choosable && box.modelData.tone === "bad" ? " !" : box.modelData.tone === "race" ? " *" : "") }
                    }
                }
                MonoText { visible: root.last; width: 56; height: 30; verticalAlignment: Text.AlignVCenter; horizontalAlignment: Text.AlignHCenter; font.pixelSize: 13; text: line.modelData.note }
            }
        }
    }
}
