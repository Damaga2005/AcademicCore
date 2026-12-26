// SPDX-License-Identifier: MIT
// Lo último que se ha calculado, para volver a ello.
import QtQuick
import QtQuick.Controls.Basic

AcCard {
    id: root
    readonly property real inside: width - 2 * Theme.card_x
    AcCardHead { width: root.inside; title: "Lo último" }
    Column {
        width: root.inside
        Repeater {
            model: maths.recent
            AbstractButton {
                id: row
                required property var modelData
                objectName: "mathRecent:" + modelData.i
                width: root.inside
                padding: 8
                text: modelData.name
                Accessible.name: modelData.name + ", " + modelData.text + ", da " + modelData.result
                onClicked: maths.again(modelData.i)
                Keys.onReturnPressed: clicked()
                HoverHandler { cursorShape: Qt.PointingHandCursor }
                contentItem: Column {
                    spacing: 2
                    AcText { width: parent.width; elide: Text.ElideRight; text: row.modelData.name; font.pixelSize: 13; font.weight: Font.DemiBold }
                    AcText { width: parent.width; elide: Text.ElideRight; text: row.modelData.text; font.pixelSize: 12; color: Theme.secondary }
                    AcText { width: parent.width; elide: Text.ElideRight; text: row.modelData.result; font.pixelSize: 13 }
                }
                background: Rectangle { radius: 8; color: row.hovered ? Theme.ground : "transparent"; border.width: row.visualFocus ? 2 : 0; border.color: Theme.accent }
            }
        }
    }
}
