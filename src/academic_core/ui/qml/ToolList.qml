// SPDX-License-Identifier: MIT
// Las calculadoras de una pantalla por temas, con buscador.
import QtQuick
import QtQuick.Controls.Basic

AcCard {
    id: root
    property var source: kit  // el puente: kit o logickit
    property real most: 640  // alto máximo de la lista
    readonly property var groups: root.source.catalog.groups
    signal chosen()
    AcField { id: search; objectName: "toolSearch"; width: parent.width; placeholderText: "Buscar en " + root.source.catalog.title.toLowerCase() + "…"; onEdited: root.source.search(text); Accessible.name: placeholderText }
    AcText { objectName: "noTools"; visible: root.groups.length === 0; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary; text: "Ninguna calculadora encaja con «" + root.source.catalog.query + "»." }
    Flickable {
        id: view
        width: parent.width
        height: Math.min(rows.implicitHeight, root.most)
        contentHeight: rows.implicitHeight
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar {}
        property Item current: null
        function reveal(item) {
            if (!item) return
            var y = item.mapToItem(rows, 0, 0).y
            if (y < contentY) contentY = Math.max(0, y - 30)
            else if (y + item.height > contentY + height) contentY = Math.min(contentHeight - height, y + item.height - height + 8)
        }
        Timer { id: settle; interval: 30; onTriggered: view.reveal(view.current) }  // la lista ya está colocada
        Column {
            id: rows
            onImplicitHeightChanged: settle.restart()
            width: view.width - 10
            Repeater {
                model: root.groups
                Column {
                    id: group
                    required property var modelData
                    width: rows.width
                    bottomPadding: 8
                    AcText { height: 26; verticalAlignment: Text.AlignVCenter; text: group.modelData.title + "  " + group.modelData.tools.length; font.pixelSize: 11; font.weight: Font.DemiBold; color: Theme.tertiary; Accessible.role: Accessible.Heading; Accessible.name: group.modelData.title }
                    Repeater {
                        model: group.modelData.tools
                        AbstractButton {
                            id: row
                            required property var modelData
                            readonly property bool on: root.source.view.tool === modelData.id
                            objectName: "tool:" + modelData.id
                            width: group.width
                            text: modelData.title
                            leftPadding: 8; rightPadding: 6; topPadding: 6; bottomPadding: 6
                            Accessible.role: Accessible.ListItem
                            Accessible.selected: on
                            onClicked: { root.source.pick(modelData.id); root.chosen() }
                            Keys.onReturnPressed: clicked()
                            onVisualFocusChanged: if (visualFocus) view.reveal(row)
                            onOnChanged: if (on) { view.current = row; view.reveal(row) }
                            Component.onCompleted: if (on) { view.current = row; settle.restart() }
                            HoverHandler { cursorShape: Qt.PointingHandCursor }
                            contentItem: AcText { text: row.text; font.pixelSize: 13; font.weight: row.on ? Font.DemiBold : Font.Normal; wrapMode: Text.WordWrap; color: row.on ? Theme.accent_text : Theme.ink }
                            background: Rectangle { radius: 7; color: row.on ? Theme.accent_soft : row.hovered ? Theme.ground : "transparent"; border.width: row.visualFocus ? 2 : 0; border.color: Theme.accent }
                        }
                    }
                }
            }
        }
    }
}
