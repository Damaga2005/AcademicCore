// SPDX-License-Identifier: MIT
// Fondo de tarjeta con sombra, hover y foco.
import QtQuick

Item {
    property bool hot: false
    property bool focused: false
    property int radius: 14
    Rectangle { anchors.fill: parent; anchors.topMargin: 2; anchors.bottomMargin: -2; radius: parent.radius; color: Theme.shadow; visible: Theme.contrast !== "high" }
    Rectangle {
        anchors.fill: parent
        radius: parent.radius
        color: Theme.card
        border.width: parent.focused ? 2 : parent.hot ? 1.5 : 1
        border.color: parent.hot || parent.focused ? Theme.accent : Theme.hairline
    }
}
