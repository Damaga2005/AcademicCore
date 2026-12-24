// SPDX-License-Identifier: MIT
// Tarjeta que se pliega (`<details>` de la maqueta).
import QtQuick
import QtQuick.Controls.Basic

AcCard {
    id: root
    property string heading
    property bool open: false
    default property alias inside: inner.data
    AbstractButton {
        id: head
        width: parent.width
        text: root.heading
        Accessible.name: text
        Accessible.checkable: true
        Accessible.checked: root.open
        onClicked: root.open = !root.open
        Keys.onReturnPressed: clicked()
        contentItem: Item {
            implicitHeight: title.implicitHeight
            AcText { id: title; width: parent.width - 20; text: head.text; font.pixelSize: 13; font.weight: Font.DemiBold; color: Theme.secondary; elide: Text.ElideRight }
            AcText { anchors.right: parent.right; text: root.open ? "▴" : "▾"; color: Theme.tertiary }
        }
        background: Rectangle { anchors.fill: parent; anchors.margins: -4; radius: 6; color: "transparent"; border.width: head.visualFocus ? 2 : 0; border.color: Theme.accent }
    }
    Column { id: inner; visible: root.open; width: parent.width; spacing: 10 }
}
