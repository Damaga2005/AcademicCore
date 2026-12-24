// SPDX-License-Identifier: MIT
// Los puntos escritos, pegados o de un archivo; con más de dos columnas se elige cuáles.
import QtQuick
import QtQuick.Layouts

Column {
    id: root
    readonly property var v: mathgraph.view
    spacing: 10
    AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary; text: "Una fila por punto: x, y. La primera puede llevar los nombres y las unidades, como «t (ms), V (V)»." }
    CodeArea { objectName: "graphText"; width: parent.width; lines: 11; height: Math.min(implicitHeight, 420); clip: true; name: "Puntos, uno por línea"; value: root.v.text; onEdited: text => mathgraph.write(text) }
    Flow {
        width: parent.width
        spacing: 8
        visible: root.v.columns.length > 2
        Repeater {
            model: [["Eje x", root.v.x], ["Eje y", root.v.y]]
            Row {
                id: pick
                required property var modelData
                required property int index
                spacing: 6
                AcText { height: 34; verticalAlignment: Text.AlignVCenter; text: pick.modelData[0]; font.pixelSize: 12; color: Theme.secondary }
                AcComboBox { objectName: "graphColumn:" + pick.index; width: 150; model: root.v.columns; currentIndex: pick.modelData[1]; Accessible.name: pick.modelData[0]; onModelChanged: currentIndex = Qt.binding(() => pick.modelData[1]); onActivated: i => pick.index ? mathgraph.columns(root.v.x, i) : mathgraph.columns(i, root.v.y) }
            }
        }
    }
    Flow {
        width: parent.width
        spacing: 8
        AcButton { objectName: "graphImport"; text: "Importar CSV"; onClicked: mathgraph.browseTable() }
        AcButton { objectName: "graphExample"; visible: root.v.text.trim() === ""; text: "Poner un ejemplo"; kind: "ghost"; onClicked: mathgraph.example() }
    }
    AcText { objectName: "graphRead"; visible: root.v.read !== ""; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.secondary; text: root.v.read + "." }
    WarnNote { visible: root.v.error !== ""; width: parent.width; text: root.v.error }
}
