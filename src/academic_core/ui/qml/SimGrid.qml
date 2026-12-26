// SPDX-License-Identifier: MIT
// Tabla de solo lectura: `heads` y filas de textos. La primera columna es el nombre.
import QtQuick
import QtQuick.Layouts

Flickable {
    id: root
    property var heads: []
    property var rows: []
    property var shares: heads.map((h, i) => i ? 10 : 12)
    property real least: 92  // ancho mínimo de columna: por debajo, la tabla se desplaza de lado
    property color ink: Theme.ink
    property color faint: Theme.secondary
    property color rule: Theme.hairline
    readonly property real broad: Math.max(width, heads.length * least)
    implicitHeight: body.implicitHeight
    contentWidth: broad
    contentHeight: height
    clip: true
    interactive: broad > width
    flickableDirection: Flickable.HorizontalFlick
    Rectangle {  // que se vea que sigue hacia el lado
        visible: root.interactive
        z: 1
        x: root.contentX + root.width * root.contentX / root.contentWidth
        y: root.height - 2
        width: root.width * root.width / root.contentWidth; height: 2; radius: 1
        color: root.faint
    }
    component Cell: AcText { Layout.fillWidth: true; font.pixelSize: 12; elide: Text.ElideRight }
    Column {
        id: body
        width: root.broad
        RowLayout {
            width: parent.width
            height: 28
            spacing: 8
            Repeater { model: root.heads; Cell { required property string modelData; required property int index; Layout.preferredWidth: root.shares[index] ?? 10; text: modelData; color: root.faint; horizontalAlignment: index ? Text.AlignRight : Text.AlignLeft } }
        }
        Repeater {
            model: root.rows
            Item {
                id: line
                required property var modelData
                objectName: "simRow"
                width: body.width
                height: 28
                Accessible.role: Accessible.Row
                Accessible.name: modelData.join(", ")
                Rectangle { width: parent.width; height: 1; color: root.rule }
                RowLayout {
                    anchors.fill: parent
                    spacing: 8
                    Repeater { model: line.modelData; Cell { required property string modelData; required property int index; Layout.preferredWidth: root.shares[index] ?? 10; text: modelData; color: root.ink; font.weight: index ? Font.Normal : Font.DemiBold; horizontalAlignment: index ? Text.AlignRight : Text.AlignLeft } }
                }
            }
        }
    }
}
