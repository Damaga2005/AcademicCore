// SPDX-License-Identifier: MIT
import QtQuick
import QtQuick.Controls.Basic

Popup {
    id: root
    property string title
    default property alias content: holder.data
    parent: Overlay.overlay
    width: parent ? parent.width : 0
    height: parent ? parent.height : 0
    modal: true
    focus: true
    padding: 20
    closePolicy: Popup.CloseOnEscape
    background: Rectangle { color: Theme.ground }
    contentItem: Item {
        AcText { text: root.title; font.pixelSize: 16; font.weight: Font.DemiBold }
        AcButton { anchors.right: parent.right; text: "Cerrar"; onClicked: root.close() }
        Item { id: holder; anchors.fill: parent; anchors.topMargin: 48 }
    }
}
