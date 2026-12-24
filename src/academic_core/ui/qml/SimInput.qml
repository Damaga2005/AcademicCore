// SPDX-License-Identifier: MIT
// Dato corto de un análisis: rótulo, campo y unidad. Vacío: el valor que propone el programa.
import QtQuick

Row {
    id: root
    property string label
    property string unit
    property string key
    property string value
    property real field: 74
    property color tint: Theme.secondary
    signal committed(string text)
    spacing: 6
    AcText { anchors.verticalCenter: parent.verticalCenter; visible: text !== ""; text: root.label; font.pixelSize: 12; color: root.tint }
    CommitField { objectName: "sim:" + root.key; height: 34; width: root.field; name: (root.label + " " + root.unit).trim() || root.key; value: root.value; onCommitted: text => root.committed(text) }
    AcText { anchors.verticalCenter: parent.verticalCenter; visible: text !== ""; text: root.unit; font.pixelSize: 12; color: root.tint }
}
