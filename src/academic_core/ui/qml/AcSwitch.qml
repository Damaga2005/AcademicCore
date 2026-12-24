// SPDX-License-Identifier: MIT
// Interruptor. No cambia solo: avisa con `clicked`. El texto es para el lector de pantalla.
import QtQuick
import QtQuick.Controls.Basic

AbstractButton {
    id: root
    property bool on: false
    padding: 0
    Accessible.role: Accessible.CheckBox
    Accessible.checked: on
    Accessible.name: text
    Keys.onReturnPressed: clicked()
    HoverHandler { cursorShape: Qt.PointingHandCursor }
    contentItem: Item { implicitWidth: 36; implicitHeight: 20 }
    background: Rectangle {
        radius: height / 2
        color: root.on ? Theme.accent : Theme.border_control
        border.width: root.visualFocus ? 2 : 0
        border.color: Theme.ink
        Rectangle {
            x: root.on ? 18 : 2; y: 2; width: 16; height: 16; radius: 8
            color: Theme.card
            Behavior on x { NumberAnimation { duration: Theme.motion_base } }
        }
    }
}
