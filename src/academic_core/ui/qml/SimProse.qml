// SPDX-License-Identifier: MIT
// Una tabla cuyas celdas son frases: cada fila es un bloque, con el nombre arriba y lo demás debajo, sin cortar nada.
import QtQuick

Column {
    id: root
    property var heads: []
    property var rows: []
    Repeater {
        model: root.rows
        Item {
            id: line
            required property var modelData
            objectName: "simRow"
            width: root.width
            height: block.implicitHeight + 16
            Accessible.role: Accessible.Row
            Accessible.name: modelData.join(", ")
            Rectangle { width: parent.width; height: 1; color: Theme.hairline }
            Column {
                id: block
                y: 8; width: parent.width
                spacing: 2
                FactRow { size: 13; fact: [line.modelData[0], line.modelData[1]] }
                Repeater {
                    model: line.modelData.slice(2)
                    AcText { required property string modelData; required property int index; visible: modelData !== ""; width: block.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.secondary; text: root.heads[index + 2] + ": " + modelData }
                }
            }
        }
    }
}
