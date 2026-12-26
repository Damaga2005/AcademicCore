// SPDX-License-Identifier: MIT
// Pasos de una cuenta: título y texto.
import QtQuick

Column {
    id: root
    property var rows: []
    spacing: 8
    Repeater {
        model: root.rows
        Column {
            id: line
            required property var modelData
            objectName: "stepRow"
            width: root.width
            spacing: 2
            AcText { width: parent.width; text: line.modelData.title; font.pixelSize: 12; font.weight: Font.DemiBold; color: Theme.secondary; wrapMode: Text.WordWrap }
            AcText { width: parent.width; text: line.modelData.text; font.pixelSize: 13; wrapMode: Text.Wrap }
        }
    }
}
