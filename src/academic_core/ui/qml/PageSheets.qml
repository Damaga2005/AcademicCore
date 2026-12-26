// SPDX-License-Identifier: MIT
// Páginas A4 una debajo de otra, tal como salen en el PDF. La imagen de cada una, en `address` + número + «/» + `rev`.
import QtQuick
import QtQuick.Controls.Basic

Rectangle {
    id: root
    property real zoom: 1
    property int pages: 0
    property int rev: 0
    property string address
    property string name: "Páginas"
    readonly property real shown: Math.min(794 * zoom, sheets.width - 28)
    function place() {   // al cambiar el número de páginas, sigue donde se estaba
        var y = sheets.contentY
        sheets.model = pages
        if (sheets.placed) Qt.callLater(() => sheets.contentY = Math.max(-sheets.topMargin, Math.min(y, sheets.contentHeight - sheets.height + sheets.bottomMargin)))
    }
    onPagesChanged: place()
    Component.onCompleted: place()
    radius: 12
    color: Theme.idle_bg
    ListView {
        id: sheets
        objectName: "sheets"
        anchors.fill: parent; anchors.margins: 6
        clip: true
        spacing: 16
        topMargin: 14; bottomMargin: 14
        boundsBehavior: Flickable.StopAtBounds
        activeFocusOnTab: true
        keyNavigationEnabled: false
        Keys.onDownPressed: flick(0, -900)
        Keys.onUpPressed: flick(0, 900)
        Keys.onPressed: event => {
            var step = event.key === Qt.Key_PageDown ? 1 : event.key === Qt.Key_PageUp ? -1 : 0
            if (!step) return
            contentY = Math.max(-topMargin, Math.min(contentY + step * height * 0.9, Math.max(-topMargin, contentHeight - height + bottomMargin)))
            event.accepted = true
        }
        ScrollBar.vertical: ScrollBar {}
        Accessible.role: Accessible.List
        Accessible.name: root.name
        model: 0
        property bool placed: false  // al abrir, por la primera página
        onHeightChanged: if (!placed && height > 0) Qt.callLater(() => { positionViewAtBeginning(); contentY = -topMargin; placed = true })
        delegate: Item {
            id: sheet
            required property int index
            objectName: "sheet"
            width: ListView.view.width
            height: Math.round(root.shown * 1123 / 794)
            Rectangle {
                anchors.horizontalCenter: parent.horizontalCenter
                width: root.shown; height: parent.height
                color: Theme.card
                border.color: Theme.hairline
                Image {
                    anchors.fill: parent; anchors.margins: 1
                    source: root.address + sheet.index + "/" + root.rev
                    sourceSize.width: Math.round(width * Screen.devicePixelRatio)
                    cache: false
                    Accessible.role: Accessible.Graphic
                    Accessible.name: "Página " + (sheet.index + 1) + " de " + root.pages
                }
            }
        }
    }
    Rectangle { anchors.fill: parent; radius: 12; color: "transparent"; border.width: sheets.activeFocus ? 2 : 0; border.color: Theme.accent }
}
