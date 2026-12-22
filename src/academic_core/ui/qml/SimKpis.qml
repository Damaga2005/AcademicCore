// SPDX-License-Identifier: MIT
// Fichas de resultado: nombre, valor y una nota. Con `probe`, el punto del color de su curva.
import QtQuick

Flow {
    id: root
    property var rows: []
    property int most: 9
    readonly property int across: Math.max(1, Math.min(rows.length, most, Math.floor((width + 10) / 190)))
    spacing: 10
    Repeater {
        model: root.rows
        Rectangle {
            id: tile
            required property var modelData
            objectName: "simKpi"
            width: Math.floor((root.width - 10 * (root.across - 1)) / root.across)
            height: inner.implicitHeight + 20
            radius: 10
            color: Theme.ground
            Accessible.role: Accessible.StaticText
            Accessible.name: modelData.name + ": " + modelData.value + ". " + modelData.note
            Column {
                id: inner
                x: 12; y: 10
                width: parent.width - 24
                spacing: 3
                Row {
                    width: parent.width
                    spacing: 6
                    Rectangle { visible: tile.modelData.probe !== undefined; anchors.verticalCenter: parent.verticalCenter; width: 8; height: 8; radius: 4; color: visible ? Theme.series[tile.modelData.probe % Theme.series.length] : "transparent" }
                    AcText { width: parent.width - 16; text: tile.modelData.name; font.pixelSize: 11; color: Theme.secondary; elide: Text.ElideRight }
                }
                AcText { width: parent.width; text: tile.modelData.value; font.pixelSize: 16; font.weight: Font.DemiBold; wrapMode: Text.WordWrap }
                AcText { visible: root.rows.some(r => r.note !== ""); width: parent.width; text: tile.modelData.note || " "; font.pixelSize: 11; color: Theme.secondary; wrapMode: Text.WordWrap }
            }
        }
    }
}
