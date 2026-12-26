// SPDX-License-Identifier: MIT
import QtQuick
import QtQuick.Controls.Basic

// ponytail: Repeater, todas las filas a la vez; con cientos de filas, pasar a TableView.
Column {
    id: root
    property var headers: []
    property var rows: []
    readonly property real cell: width / Math.max(1, headers.length)
    Rectangle {
        width: root.width; height: 34
        color: Theme.card_header
        Row {
            Repeater {
                model: root.headers
                AcText {
                    required property string modelData
                    width: root.cell; height: 34; leftPadding: 16
                    verticalAlignment: Text.AlignVCenter
                    text: modelData.toUpperCase()
                    color: Theme.tertiary
                    font.pixelSize: 12
                    font.weight: Font.DemiBold
                }
            }
        }
    }
    Repeater {
        model: root.rows
        Column {
            id: line
            required property var modelData
            Rectangle { width: root.width; height: 1; color: Theme.hairline }
            Row {
                Repeater {
                    model: line.modelData
                    AcText {
                        required property var modelData
                        width: root.cell; leftPadding: 16
                        topPadding: 11 - Theme.row_cut; bottomPadding: topPadding
                        elide: Text.ElideRight
                        text: modelData
                    }
                }
            }
        }
    }
}
