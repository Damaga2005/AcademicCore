// SPDX-License-Identifier: MIT
// Algo que se le puede preguntar al circuito, como se escribe: V(b), Thevenin(b,0). No cambia solo: avisa con `clicked`.
import QtQuick
import QtQuick.Controls.Basic

AbstractButton {
    id: root
    property bool on: false
    property string note
    leftPadding: 9; rightPadding: 9; topPadding: 5; bottomPadding: 5
    Accessible.name: note !== "" ? text + ": " + note : text
    Accessible.checkable: true
    Accessible.checked: on
    Keys.onReturnPressed: clicked()
    HoverHandler { cursorShape: Qt.PointingHandCursor }
    ToolTip.visible: hovered && note !== ""
    ToolTip.text: note
    ToolTip.delay: 500
    contentItem: MonoText { text: root.text; color: root.on ? Theme.accent_text : Theme.secondary; font.weight: root.on ? Font.DemiBold : Font.Normal }
    background: Rectangle {
        radius: 7
        color: root.on ? Theme.accent_soft : root.hovered ? Theme.ground : Theme.card
        border.width: root.visualFocus ? 2 : 1
        border.color: root.visualFocus || root.on ? Theme.accent : Theme.hairline
    }
}
