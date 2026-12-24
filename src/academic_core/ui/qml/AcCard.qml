// SPDX-License-Identifier: MIT
import QtQuick
import QtQuick.Controls.Basic

Item {
    id: root
    property string title
    default property alias content: body.data
    implicitWidth: body.implicitWidth + 2 * Theme.card_x
    implicitHeight: body.implicitHeight + 2 * Theme.card_y
    Rectangle { anchors.fill: parent; anchors.topMargin: 2; anchors.bottomMargin: -2; radius: 14; color: Theme.shadow; visible: Theme.contrast !== "high" }
    Rectangle { anchors.fill: parent; radius: 14; color: Theme.card; border.color: Theme.hairline }
    Column {
        id: body
        x: Theme.card_x; y: Theme.card_y
        width: root.width - 2 * Theme.card_x
        spacing: 12
        AcText { visible: root.title; width: Math.min(implicitWidth, parent.width); wrapMode: Text.WordWrap; text: root.title; font.pixelSize: 15; font.weight: Font.DemiBold }
    }
}
