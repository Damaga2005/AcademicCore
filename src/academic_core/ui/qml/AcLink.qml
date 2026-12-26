// SPDX-License-Identifier: MIT
import QtQuick
import QtQuick.Controls.Basic

AbstractButton {
    id: root
    property int size: 13
    property color color: Theme.accent_text
    contentItem: AcText { text: root.text; font.pixelSize: root.size; color: root.color; font.underline: root.hovered || root.visualFocus }
    Keys.onReturnPressed: clicked()
    HoverHandler { cursorShape: Qt.PointingHandCursor }
}
