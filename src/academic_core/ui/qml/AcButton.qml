// SPDX-License-Identifier: MIT
import QtQuick
import QtQuick.Controls.Basic

Button {
    id: root
    property string kind: "normal"  // normal | primary | ghost
    property bool small: false
    property int cut: Text.ElideRight      // si no se le deja su ancho, puntos suspensivos y no texto por fuera
    leftPadding: small ? 9 : 14
    rightPadding: leftPadding
    topPadding: small ? 4 : 8
    bottomPadding: topPadding
    opacity: enabled ? 1 : 0.45
    font.family: Theme.font
    font.pixelSize: small ? 12 : 13
    font.weight: kind === "primary" ? Font.DemiBold : Font.Medium
    Keys.onReturnPressed: clicked()
    contentItem: Text {
        text: root.text
        font: root.font
        color: root.kind === "primary" ? Theme.accent_ink : root.kind === "ghost" ? Theme.secondary : Theme.ink
        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter
        elide: root.cut
    }
    background: Rectangle {
        radius: 10
        color: root.kind === "primary" ? (root.hovered ? Theme.accent_hover : Theme.accent)
             : root.hovered ? Theme.ground : root.kind === "ghost" ? "transparent" : Theme.card
        border.width: root.visualFocus ? 2 : root.kind === "normal" ? 1 : 0
        border.color: root.visualFocus ? Theme.accent : Theme.hairline
        Behavior on color { ColorAnimation { duration: Theme.motion_fast } }
    }
}
