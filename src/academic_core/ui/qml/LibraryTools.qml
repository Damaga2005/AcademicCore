// SPDX-License-Identifier: MIT
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Column {
    id: root
    property var tools: []
    Repeater {
        model: root.tools
        AbstractButton {
            id: tool
            required property var modelData
            objectName: "tool"
            width: root.width
            padding: 6
            text: modelData.name
            Accessible.name: "Abrir " + modelData.name
            onClicked: { shelf.close(); nav.go(modelData.route) }
            Keys.onReturnPressed: clicked()
            HoverHandler { cursorShape: Qt.PointingHandCursor }
            contentItem: RowLayout {
                spacing: 8
                AcIcon { size: 15; path: tool.modelData.icon; color: Theme.accent_text }
                AcText { Layout.fillWidth: true; text: tool.text; font.pixelSize: 13; font.weight: Font.Medium; elide: Text.ElideRight }
                AcText { text: tool.modelData.where; font.pixelSize: 11; color: Theme.tertiary }
            }
            background: Rectangle { radius: 8; color: tool.hovered ? Theme.card : "transparent"; border.width: tool.visualFocus ? 2 : 0; border.color: Theme.accent }
        }
    }
}
