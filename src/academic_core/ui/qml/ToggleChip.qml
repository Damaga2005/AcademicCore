// SPDX-License-Identifier: MIT
// Filtro que se enciende y se apaga. No cambia solo: avisa con `clicked`.
import QtQuick
import QtQuick.Controls.Basic

AbstractButton {
    id: root
    property bool on: false
    property real limit: 0  // ancho máximo; 0: el que haga falta
    leftPadding: 12; rightPadding: 12; topPadding: 6; bottomPadding: 6
    Accessible.checkable: true
    Accessible.checked: on
    Keys.onReturnPressed: clicked()
    HoverHandler { cursorShape: Qt.PointingHandCursor }
    contentItem: AcText { width: root.limit > 0 ? Math.min(implicitWidth, root.limit - 24) : implicitWidth; text: root.text; font.pixelSize: 13; color: root.on ? Theme.card : Theme.ink; elide: Text.ElideRight }
    implicitWidth: contentItem.width + 24
    background: Rectangle {
        radius: height / 2
        color: root.on ? Theme.ink : root.hovered ? Theme.ground : Theme.card
        border.width: root.visualFocus ? 2 : 1
        border.color: root.visualFocus ? Theme.accent : root.on ? Theme.ink : Theme.hairline
    }
}
