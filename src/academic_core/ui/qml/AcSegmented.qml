// SPDX-License-Identifier: MIT
import QtQuick
import QtQuick.Controls.Basic

Rectangle {
    id: root
    property var model: []
    property int currentIndex: 0
    implicitWidth: row.implicitWidth + 6
    implicitHeight: row.implicitHeight + 6
    radius: 10
    color: Theme.ground
    border.color: Theme.hairline
    Row {
        id: row
        anchors.centerIn: parent
        spacing: 3
        Repeater {
            model: root.model
            AbstractButton {
                id: seg
                required property int index
                required property string modelData
                text: modelData
                padding: 6
                leftPadding: 13; rightPadding: 13
                onClicked: root.currentIndex = index
                Keys.onReturnPressed: clicked()
                contentItem: AcText {
                    text: seg.text
                    font.pixelSize: 13
                    font.weight: root.currentIndex === seg.index ? Font.DemiBold : Font.Normal
                    color: root.currentIndex === seg.index ? Theme.ink : Theme.secondary
                }
                background: Rectangle {
                    radius: 8
                    color: root.currentIndex === seg.index ? Theme.card : "transparent"
                    border.width: seg.visualFocus ? 2 : Theme.contrast === "high" && root.currentIndex === seg.index ? 1 : 0
                    border.color: seg.visualFocus ? Theme.accent : Theme.ink
                }
            }
        }
    }
}
