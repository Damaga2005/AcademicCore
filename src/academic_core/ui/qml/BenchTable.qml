// SPDX-License-Identifier: MIT
// Todos los valores en continua, con el balance de potencias. Pulsar una fila elige esa pieza o ese nodo.
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

FoldCard {
    id: root
    readonly property var t: bench.table
    heading: "Todos los valores en continua"
    component Cell: AcText { Layout.fillWidth: true; Layout.preferredWidth: 10; font.pixelSize: 12; elide: Text.ElideRight }
    component Entry: AbstractButton {
        id: entry
        property var cells: []
        width: parent.width
        padding: 5; leftPadding: 6; rightPadding: 6
        Accessible.name: cells.join(", ")
        Keys.onReturnPressed: clicked()
        HoverHandler { cursorShape: Qt.PointingHandCursor }
        contentItem: RowLayout {
            spacing: 8
            Repeater { model: entry.cells; Cell { required property var modelData; required property int index; text: modelData; Layout.preferredWidth: [9, 12, 13, 13, 14][index]; font.weight: index === 0 ? Font.DemiBold : Font.Normal } }
        }
        background: Rectangle { radius: 6; color: entry.hovered ? Theme.ground : "transparent"; border.width: entry.visualFocus ? 2 : 0; border.color: Theme.accent }
    }
    AcText { objectName: "tableError"; visible: root.t.nodes.length === 0; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.secondary; text: root.t.error !== "" ? "No hay valores en continua: " + root.t.error : "Aún no hay valores." }
    Flow {
        width: parent.width
        spacing: 6
        Repeater { model: root.t.nodes; AcButton { required property var modelData; objectName: "tableNode"; small: true; text: "V(" + modelData.name + ") = " + modelData.v; onClicked: bench.pick("", modelData.name) } }
    }
    Column {
        visible: root.t.parts.length > 0
        width: parent.width
        RowLayout { x: 6; width: parent.width - 12; spacing: 8; Repeater { model: ["Pieza", "Nodos", "Tensión", "Corriente", "Potencia"]; Cell { required property string modelData; required property int index; text: modelData; color: Theme.tertiary; Layout.preferredWidth: [9, 12, 13, 13, 14][index] } } }
        Repeater { model: root.t.parts; Entry { required property var modelData; objectName: "tablePart"; cells: [modelData.ref, modelData.nodes, modelData.v, modelData.i, modelData.p]; onClicked: bench.pick(modelData.ref, "") } }
    }
    AcText { objectName: "balance"; visible: text !== ""; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.secondary; text: root.t.balance }
    AcText { visible: root.t.parts.length > 0; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.tertiary; text: "Corriente del primer nodo al segundo por dentro de la pieza; potencia positiva, la absorbe; negativa, la entrega." }
}
