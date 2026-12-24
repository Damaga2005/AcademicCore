// SPDX-License-Identifier: MIT
// Una tabla que compara y deja elegir: pulsar una fila la escoge. `rows` son listas de textos; `now`, la elegida.
import QtQuick
import QtQuick.Layouts

Flickable {
    id: root
    property var heads: []
    property var rows: []
    property var shares: heads.map((h, i) => i ? 10 : 12)
    property real least: 92
    property int now: -1
    property bool choosable: true
    signal chosen(int row)
    contentWidth: Math.max(width, heads.length * least)
    implicitHeight: body.implicitHeight
    clip: true
    interactive: contentWidth > width
    flickableDirection: Flickable.HorizontalFlick
    component Cell: AcText { Layout.fillWidth: true; font.pixelSize: 12; elide: Text.ElideRight }
    Column {
        id: body
        width: root.contentWidth
        RowLayout {
            x: 8; width: parent.width - 16; height: 28; spacing: 8
            Repeater { model: root.heads; Cell { required property string modelData; required property int index; Layout.preferredWidth: root.shares[index] ?? 10; text: modelData; color: Theme.secondary; horizontalAlignment: index ? Text.AlignRight : Text.AlignLeft } }
        }
        Repeater {
            model: root.rows
            Rectangle {
                id: line
                required property var modelData
                required property int index
                readonly property bool here: index === root.now
                objectName: root.objectName + ":" + index
                width: body.width
                height: 32
                radius: 8
                color: here ? Theme.accent_soft : root.choosable && hover.hovered ? Theme.field : "transparent"
                border.width: activeFocus ? 2 : 0
                border.color: Theme.accent
                activeFocusOnTab: root.choosable
                Accessible.role: root.choosable ? Accessible.RadioButton : Accessible.Row
                Accessible.name: modelData.join(", ")
                Accessible.checked: here
                Accessible.onPressAction: if (root.choosable) root.chosen(index)
                Keys.onSpacePressed: if (root.choosable) root.chosen(index)
                Keys.onReturnPressed: if (root.choosable) root.chosen(index)
                HoverHandler { id: hover; enabled: root.choosable; cursorShape: Qt.PointingHandCursor }
                TapHandler { enabled: root.choosable; onTapped: root.chosen(line.index) }
                RowLayout {
                    x: 8; width: parent.width - 16; height: parent.height; spacing: 8
                    Repeater { model: line.modelData; Cell { required property string modelData; required property int index; Layout.preferredWidth: root.shares[index] ?? 10; text: modelData; color: line.here ? Theme.accent_text : Theme.ink; font.weight: index ? Font.Normal : Font.DemiBold; horizontalAlignment: index ? Text.AlignRight : Text.AlignLeft } }
                }
            }
        }
    }
}
