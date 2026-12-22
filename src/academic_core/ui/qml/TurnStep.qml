// SPDX-License-Identifier: MIT
// Un cambio de la lista de «Transformar»: número, qué cambia y su regla.
import QtQuick
import QtQuick.Controls.Basic

AbstractButton {
    id: root
    property int place: 0
    property var row: ({"title": "", "rule": "", "hidden": false, "here": false})
    objectName: "turnStep:" + place
    text: place + ". " + row.title
    padding: 8
    Accessible.checked: row.here
    Keys.onReturnPressed: clicked()
    HoverHandler { cursorShape: Qt.PointingHandCursor }
    contentItem: Row {
        spacing: 8
        AcText { width: 18; text: root.place; font.pixelSize: 12; color: root.row.here ? Theme.accent : Theme.tertiary; font.weight: Font.DemiBold }
        Column {
            width: parent.width - 26
            AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; text: root.row.title; color: root.row.hidden ? Theme.secondary : Theme.ink; font.weight: root.row.here ? Font.DemiBold : Font.Normal }
            AcText { visible: root.row.rule !== ""; text: root.row.rule; font.pixelSize: 11; color: Theme.tertiary }
        }
    }
    background: Rectangle {
        radius: 8
        color: root.row.here ? Theme.accent_soft : root.hovered ? Theme.ground : "transparent"
        border.width: root.visualFocus ? 2 : 0
        border.color: Theme.accent
    }
}
