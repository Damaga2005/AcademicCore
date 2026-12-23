// SPDX-License-Identifier: MIT
// La tabla de verdad que se edita. El modelo es el número de filas: al cambiar un valor no se pierde el sitio.
import QtQuick
import QtQuick.Controls.Basic

Column {
    id: root
    readonly property var t: logictable.table
    readonly property int inputs: Math.max(20, Math.min(34, (width - 40 - 40 * t.outs.length) / Math.max(1, t.names.length)))
    readonly property int outs: Math.max(34, Math.min(56, (width - 40 - inputs * t.names.length) / t.outs.length))
    Row {
        height: 28
        MonoText { width: 34; text: "fila"; color: Theme.tertiary; font.pixelSize: 11 }
        Repeater { model: root.t.names; MonoText { required property string modelData; width: root.inputs; horizontalAlignment: Text.AlignHCenter; elide: Text.ElideRight; text: modelData; font.pixelSize: 13; font.bold: true } }
        Repeater { model: root.t.outs; MonoText { required property string modelData; required property int index; width: root.outs; horizontalAlignment: Text.AlignHCenter; elide: Text.ElideRight; text: modelData; font.pixelSize: 13; font.bold: true; color: index === root.t.out ? Theme.accent_text : Theme.ink } }
    }
    ListView {
        id: list
        width: Math.min(root.width, 34 + root.inputs * root.t.names.length + root.outs * root.t.outs.length + 14)
        height: Math.min(contentHeight, 32 * 27)
        model: root.t.rows.length
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar { policy: list.contentHeight > list.height ? ScrollBar.AlwaysOn : ScrollBar.AlwaysOff }
        delegate: Rectangle {
            id: line
            required property int index
            readonly property var r: root.t.rows[index] ?? ({ m: 0, bits: "", values: [] })
            readonly property bool here: root.t.row === index
            width: list.width - 14; height: 27
            color: here ? Theme.accent_soft : hover.hovered ? Theme.field : "transparent"
            HoverHandler { id: hover }
            Rectangle { width: parent.width; height: 1; anchors.bottom: parent.bottom; color: Theme.hairline }
            Row {
                height: parent.height
                AbstractButton {
                    id: pick
                    objectName: "logicLook:" + line.index
                    width: 34 + root.inputs * root.t.names.length; height: parent.height
                    Accessible.name: "Fila " + line.index + ", entradas " + line.r.bits
                    Accessible.checkable: true; Accessible.checked: line.here
                    onClicked: logictable.look(line.index)
                    Keys.onReturnPressed: clicked()
                    background: Rectangle { color: "transparent"; border.width: pick.visualFocus ? 2 : 0; border.color: Theme.accent }
                    contentItem: Row {
                        MonoText { width: 34; height: parent.height; verticalAlignment: Text.AlignVCenter; text: line.index; color: Theme.tertiary; font.pixelSize: 11 }
                        Repeater { model: line.r.bits.split(""); MonoText { required property string modelData; width: root.inputs; height: parent.height; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter; text: modelData; font.pixelSize: 13; color: modelData === "1" ? Theme.ink : Theme.tertiary } }
                    }
                }
                Repeater {
                    model: root.t.outs.length
                    AbstractButton {
                        id: bit
                        required property int index
                        readonly property string v: line.r.values[index] ?? ""
                        objectName: "logicBit:" + line.index + ":" + index
                        width: root.outs; height: line.height
                        Accessible.name: root.t.outs[index] + " en la fila " + line.index + ": " + (v === "X" ? "da igual" : v)
                        onClicked: logictable.flip(line.index, index)
                        Keys.onReturnPressed: clicked()
                        HoverHandler { cursorShape: Qt.PointingHandCursor }
                        background: Rectangle { color: bit.hovered ? Theme.accent_soft : Theme.ground; border.width: bit.visualFocus ? 2 : 0; border.color: Theme.accent }
                        contentItem: MonoText { horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter; text: bit.v; font.pixelSize: 14; font.bold: bit.v === "1"; color: bit.v === "1" ? Theme.ink : bit.v === "X" ? Theme.warning_ink : Theme.tertiary }
                    }
                }
            }
        }
    }
}
