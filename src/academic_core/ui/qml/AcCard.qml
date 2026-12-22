// SPDX-License-Identifier: MIT
import QtQuick
import QtQuick.Controls.Basic

Item {
    id: root
    property string title
    default property alias content: body.data
    implicitWidth: body.implicitWidth + 40
    implicitHeight: body.implicitHeight + 36
    Rectangle { anchors.fill: parent; anchors.topMargin: 2; anchors.bottomMargin: -2; radius: 14; color: Theme.shadow; visible: Theme.contrast !== "high" }
    Rectangle { anchors.fill: parent; radius: 14; color: Theme.card; border.color: Theme.hairline }
    Column {
        id: body
        x: 20; y: 18
        width: root.width - 40
        spacing: 12
        AcText { visible: root.title; text: root.title; font.pixelSize: 15; font.weight: Font.DemiBold }
    }
}
