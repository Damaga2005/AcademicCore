// SPDX-License-Identifier: MIT
// La misma plantilla con cada técnica, en su tamaño mínimo. Pulsar una la elige.
import QtQuick
import QtQuick.Layouts

AcCard {
    id: root
    readonly property var v: spec.view
    readonly property var heads: ["Técnica", "Tamaño", "Rizado", "Atenúa", "Productos", "Retardo (muestras)"]
    readonly property var shares: [17, 8, 9, 9, 8, 14]
    component Cell: AcText { Layout.fillWidth: true; font.pixelSize: 12; elide: Text.ElideRight }
    AcText { text: "Con cada técnica"; font.pixelSize: 15; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
    AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.secondary; text: "El tamaño mínimo que cumple la plantilla. Productos son las multiplicaciones por muestra; el retardo, el mayor en la banda de paso. Pulsa una para verla." }
    Flickable {
        id: slide
        width: parent.width
        height: table.implicitHeight
        contentWidth: Math.max(width, 570)
        clip: true
        interactive: contentWidth > width
        flickableDirection: Flickable.HorizontalFlick
        Column {
            id: table
            width: slide.contentWidth
            RowLayout {
                x: 8; width: parent.width - 16; height: 28; spacing: 8
                Repeater { model: root.heads; Cell { required property string modelData; required property int index; Layout.preferredWidth: root.shares[index]; text: modelData; color: Theme.secondary; horizontalAlignment: index ? Text.AlignRight : Text.AlignLeft } }
            }
            Repeater {
                model: root.v.compare
                Rectangle {
                    id: line
                    required property var modelData
                    readonly property bool now: modelData.id === root.v.texts.method
                    objectName: "specMethod:" + modelData.id
                    width: table.width
                    height: 32
                    radius: 8
                    color: now ? Theme.accent_soft : hover.hovered ? Theme.field : "transparent"
                    border.width: activeFocus ? 2 : 0
                    border.color: Theme.accent
                    activeFocusOnTab: true
                    Accessible.role: Accessible.RadioButton
                    Accessible.name: modelData.cells.filter(c => c !== "").join(", ")
                    Accessible.checked: now
                    Accessible.onPressAction: spec.put("method", modelData.id)
                    Keys.onSpacePressed: spec.put("method", modelData.id)
                    Keys.onReturnPressed: spec.put("method", modelData.id)
                    HoverHandler { id: hover; cursorShape: Qt.PointingHandCursor }
                    TapHandler { onTapped: spec.put("method", line.modelData.id) }
                    RowLayout {
                        x: 8; width: parent.width - 16; height: parent.height; spacing: 8
                        Repeater { model: line.modelData.cells; Cell { required property string modelData; required property int index; Layout.preferredWidth: root.shares[index]; text: modelData; color: line.now ? Theme.accent_text : line.modelData.ok ? Theme.ink : Theme.secondary; font.weight: index ? Font.Normal : Font.DemiBold; horizontalAlignment: index ? Text.AlignRight : Text.AlignLeft } }
                    }
                }
            }
        }
    }
}
