// SPDX-License-Identifier: MIT
// Las páginas tal como salen en el PDF.
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Item {
    id: root
    readonly property var zooms: [0.45, 0.62, 0.8, 1]
    property int zoom: 1
    readonly property real shown: Math.min(794 * zooms[zoom], sheets.width - 28)
    GridLayout {
        id: bar
        width: parent.width
        columns: width >= 520 ? 3 : 2
        columnSpacing: 12
        AcText { text: "Vista previa · " + (report.design.name ?? "") + (report.design.changed ? " (modificado)" : ""); Layout.fillWidth: bar.columns === 2; Layout.maximumWidth: bar.width - 90; font.pixelSize: 13; font.weight: Font.DemiBold; color: Theme.secondary; elide: Text.ElideRight }
        AcText { objectName: "pageCount"; Layout.fillWidth: bar.columns === 3; text: report.pageCount + (report.pageCount === 1 ? " página" : " páginas"); font.pixelSize: 12; color: Theme.tertiary }
        AcSegmented { objectName: "zoom"; Layout.columnSpan: bar.columns === 2 ? 2 : 1; small: true; model: root.zooms.map(z => Math.round(z * 100) + " %"); currentIndex: root.zoom; onPicked: index => root.zoom = index }
    }
    Rectangle {
        anchors { left: parent.left; right: parent.right; top: bar.bottom; bottom: parent.bottom; topMargin: 10 }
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
            Accessible.name: "Páginas del informe"
            model: report.pageCount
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
                        source: "image://report/page/" + sheet.index + "/" + report.rev
                        sourceSize.width: Math.round(width * Screen.devicePixelRatio)
                        cache: false
                        Accessible.role: Accessible.Graphic
                        Accessible.name: "Página " + (sheet.index + 1) + " de " + report.pageCount
                    }
                }
            }
        }
        Rectangle { anchors.fill: parent; radius: 12; color: "transparent"; border.width: sheets.activeFocus ? 2 : 0; border.color: Theme.accent }
    }
}
