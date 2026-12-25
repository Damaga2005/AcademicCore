// SPDX-License-Identifier: MIT
import QtQuick
import QtQuick.Controls.Basic

CheckBox {
    id: root
    spacing: 8
    padding: 0
    indicator: Rectangle {
        width: 18; height: 18
        anchors.verticalCenter: parent.verticalCenter
        radius: 5
        color: root.checked ? Theme.success_ink : Theme.card
        border.width: root.visualFocus ? 2 : 1.5
        border.color: root.visualFocus ? Theme.accent : root.checked ? Theme.success_ink : Theme.border_control
        AcText { anchors.centerIn: parent; visible: root.checked; text: "✓"; color: Theme.card; font.pixelSize: 12 }
    }
    contentItem: AcText { leftPadding: 26; text: root.text; verticalAlignment: Text.AlignVCenter; wrapMode: Text.WordWrap }
}
