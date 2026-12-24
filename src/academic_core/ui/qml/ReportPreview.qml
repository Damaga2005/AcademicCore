// SPDX-License-Identifier: MIT
// Las páginas tal como salen en el PDF.
import QtQuick
import QtQuick.Layouts

Item {
    id: root
    readonly property var zooms: [0.45, 0.62, 0.8, 1]
    property int zoom: 1
    GridLayout {
        id: bar
        width: parent.width
        columns: width >= 520 ? 3 : 2
        columnSpacing: 12
        AcText { text: "Vista previa · " + (report.design.name ?? "") + (report.design.changed ? " (modificado)" : ""); Layout.fillWidth: bar.columns === 2; Layout.maximumWidth: bar.width - 90; font.pixelSize: 13; font.weight: Font.DemiBold; color: Theme.secondary; elide: Text.ElideRight }
        AcText { objectName: "pageCount"; Layout.fillWidth: bar.columns === 3; text: report.pageCount + (report.pageCount === 1 ? " página" : " páginas"); font.pixelSize: 12; color: Theme.tertiary }
        AcSegmented { objectName: "zoom"; Layout.columnSpan: bar.columns === 2 ? 2 : 1; small: true; model: root.zooms.map(z => Math.round(z * 100) + " %"); currentIndex: root.zoom; onPicked: index => root.zoom = index }
    }
    PageSheets {
        id: sheets
        anchors { left: parent.left; right: parent.right; top: bar.bottom; bottom: parent.bottom; topMargin: 10 }
        zoom: root.zooms[root.zoom]
        pages: report.pageCount
        rev: report.rev
        address: "image://report/page/"
        name: "Páginas del informe"
    }
}
