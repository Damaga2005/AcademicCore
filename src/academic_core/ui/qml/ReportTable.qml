// SPDX-License-Identifier: MIT
// Tabla del informe: nombre y unidad de cada columna, y las celdas.
import QtQuick
import QtQuick.Controls.Basic

Column {
    id: root
    property string section
    property var part: ({})
    readonly property var head: part.head ?? []
    readonly property var rows: part.rows ?? []
    spacing: 6
    function type(row, column, text) { report.typeCell(section, part.id, row, column, text) }

    Flickable {
        width: parent.width
        height: grid.implicitHeight + (contentWidth > width ? 10 : 0)
        contentWidth: grid.implicitWidth
        contentHeight: grid.implicitHeight
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.horizontal: ScrollBar {}
        Column {
            id: grid
            spacing: 2
            Repeater {
                model: 2  // nombre y unidad
                Row {
                    id: band
                    required property int index
                    spacing: 2
                    Repeater {
                        model: root.head.length
                        LiveField { required property int index; objectName: "head"; width: 86; compact: true; bold: band.index === 0; name: (band.index ? "Unidad" : "Nombre") + " de la columna " + (index + 1); placeholderText: band.index ? "unidad" : "columna"; value: root.head[index] ? (band.index ? root.head[index].unit : root.head[index].name) : ""; onTyped: text => root.type(band.index - 2, index, text) }
                    }
                }
            }
            Repeater {
                model: root.rows.length
                Row {
                    id: line
                    required property int index
                    spacing: 2
                    Repeater {
                        model: root.head.length
                        LiveField { required property int index; objectName: "cell"; width: 86; compact: true; name: "Fila " + (line.index + 1) + ", columna " + (index + 1); value: index === 0 ? root.rows[line.index] ?? "" : root.part.cells[line.index + "," + index] ?? ""; onTyped: text => root.type(line.index, index, text) }
                    }
                }
            }
        }
    }
    Flow {
        width: parent.width
        spacing: 6
        AcButton { objectName: "addRow"; small: true; text: "+ Fila"; onClicked: report.growTable(root.section, root.part.id, true) }
        AcButton { objectName: "addColumn"; small: true; text: "+ Columna"; onClicked: report.growTable(root.section, root.part.id, false) }
        ReportCompare { objectName: "moreCompare"; visible: root.part.compare ?? false; text: "Traer más datos…"; section: root.section; part: root.part.id ?? "" }
        AcButton { objectName: "dropRow"; small: true; kind: "ghost"; text: "− Fila"; Accessible.name: "Quitar la última fila"; enabled: root.rows.length > 1; onClicked: report.shrinkTable(root.section, root.part.id, true) }
        AcButton { objectName: "dropColumn"; small: true; kind: "ghost"; text: "− Columna"; Accessible.name: "Quitar la última columna"; enabled: root.head.length > 2; onClicked: report.shrinkTable(root.section, root.part.id, false) }
    }
    AcText { visible: text !== ""; width: parent.width; text: root.part.reading ?? ""; font.pixelSize: 12; color: root.part.warn ? Theme.warning_ink : Theme.tertiary; wrapMode: Text.WordWrap }
}
