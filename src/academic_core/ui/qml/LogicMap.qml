// SPDX-License-Identifier: MIT
// Mapa de Karnaugh con sus grupos. Un grupo que da la vuelta se dibuja partido y abierto por ese lado.
import QtQuick
import QtQuick.Controls.Basic

Flow {
    id: root
    property var chart: ({})            // de `logic_table.chart`, con `values`
    property var outlines: []           // un grupo, varios rectángulos
    property var picked: []             // celdas marcadas a mano
    property bool active: true          // las celdas se pulsan
    property string word: "Fila"
    signal tapped(int cell)
    readonly property int cell: 46
    readonly property int edge: 40
    spacing: 18
    Repeater {
        model: root.chart.maps ?? []
        Column {
            id: one
            required property var modelData
            required property int index
            readonly property int rows: modelData.cells.length
            readonly property int cols: modelData.cells[0].length
            spacing: 4
            AcText { visible: one.modelData.title !== ""; text: one.modelData.title; font.pixelSize: 13; font.weight: Font.DemiBold }
            Item {
                width: root.edge + one.cols * root.cell + 4
                height: 44 + one.rows * root.cell + 4
                AcText { x: root.edge; width: one.cols * root.cell; horizontalAlignment: Text.AlignHCenter; text: root.chart.colVars; font.pixelSize: 12; font.weight: Font.DemiBold; color: Theme.secondary }
                AcText { y: 22; width: root.edge - 8; horizontalAlignment: Text.AlignRight; text: root.chart.rowVars; font.pixelSize: 12; font.weight: Font.DemiBold; color: Theme.secondary }
                Repeater { model: root.chart.cols; MonoText { required property string modelData; required property int index; x: root.edge + index * root.cell; y: 22; width: root.cell; horizontalAlignment: Text.AlignHCenter; text: modelData; color: Theme.secondary } }
                Repeater { model: root.chart.rows; MonoText { required property string modelData; required property int index; y: 44 + index * root.cell; width: root.edge - 8; height: root.cell; horizontalAlignment: Text.AlignRight; verticalAlignment: Text.AlignVCenter; text: modelData; color: Theme.secondary } }
                Repeater {
                    model: one.rows * one.cols
                    AbstractButton {
                        id: spot
                        required property int index
                        readonly property int m: one.modelData.cells[Math.floor(index / one.cols)][index % one.cols]
                        readonly property string v: root.chart.values[m] ?? ""
                        readonly property bool held: root.picked.includes(m)
                        objectName: "mapCell:" + m
                        x: root.edge + (index % one.cols) * root.cell; y: 44 + Math.floor(index / one.cols) * root.cell
                        width: root.cell; height: root.cell
                        enabled: root.active
                        Accessible.name: root.word + " " + m + ": " + (v || "sin rellenar") + (held ? ", marcada" : "")
                        onClicked: root.tapped(m)
                        Keys.onReturnPressed: clicked()
                        HoverHandler { enabled: root.active; cursorShape: Qt.PointingHandCursor }
                        background: Rectangle {
                            color: spot.held ? Theme.accent_soft : spot.hovered ? Theme.field : Theme.card
                            border.width: spot.visualFocus || spot.held ? 2 : 1
                            border.color: spot.visualFocus || spot.held ? Theme.accent : Theme.hairline
                        }
                        contentItem: Item {
                            AcText { anchors.centerIn: parent; text: spot.v || "·"; font.pixelSize: 16; font.weight: spot.v === "1" ? Font.DemiBold : Font.Normal; color: spot.v === "1" ? Theme.ink : spot.v === "X" ? Theme.warning_ink : Theme.tertiary }
                            AcText { anchors.right: parent.right; anchors.bottom: parent.bottom; anchors.rightMargin: 5; anchors.bottomMargin: 3; text: spot.m; font.pixelSize: 9; color: Theme.tertiary }
                        }
                    }
                }
                Repeater {
                    model: [].concat(...root.outlines.map((g, i) => g.filter(p => p.map === one.index).map(p => Object.assign({ i: i }, p))))
                    Item {
                        id: piece
                        required property var modelData
                        readonly property int gap: 3 + 3 * Math.min(4, modelData.depth)
                        readonly property color tone: Theme.series[modelData.i % Theme.series.length]
                        x: root.edge + modelData.col * root.cell; y: 44 + modelData.row * root.cell
                        width: modelData.cols * root.cell; height: modelData.rows * root.cell
                        clip: true
                        Rectangle {
                            readonly property int l: piece.modelData.left ? -30 : piece.gap
                            readonly property int t: piece.modelData.up ? -30 : piece.gap
                            x: l; y: t
                            width: parent.width - l + (piece.modelData.right ? 30 : -piece.gap); height: parent.height - t + (piece.modelData.down ? 30 : -piece.gap)
                            radius: 12
                            color: Qt.rgba(piece.tone.r, piece.tone.g, piece.tone.b, 0.09)
                            border.width: 2; border.color: piece.tone
                        }
                    }
                }
            }
        }
    }
}
