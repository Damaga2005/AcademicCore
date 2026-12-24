// SPDX-License-Identifier: MIT
// Un dato de una calculadora: símbolo, qué es y su campo. La unidad del rótulo vale para un número solo.
import QtQuick

Column {
    id: root
    property var item: ({"name": "", "symbol": "", "unit": "", "note": "", "kind": "text", "value": "", "options": [], "usual": "", "needed": true})
    signal committed(string text)
    readonly property bool bare: entry.value === "" || /^[-+−]?[\d.,]+(e[-+]?\d+)?[fpnuµmkMG]?$/i.test(entry.value)
    spacing: 3
    Accessible.role: Accessible.Grouping
    Accessible.name: item.symbol
    Row {
        width: parent.width
        spacing: 6
        AcText { id: sign; text: root.item.symbol; font.pixelSize: 12; font.weight: Font.DemiBold }
        AcText { width: Math.max(0, parent.width - sign.width - 6); text: root.item.note; font.pixelSize: 11; color: Theme.tertiary; elide: Text.ElideRight; topPadding: 1 }
    }
    Item {
        visible: root.item.kind === "text"
        width: parent.width
        height: 34
        CommitField {
            id: entry
            objectName: "in:" + root.item.name
            readonly property real room: parent.width - (tag.visible ? tag.implicitWidth + 6 : 0)
            width: room
            height: 34
            name: (root.item.symbol + " " + root.item.note).trim()
            value: root.item.kind === "text" ? root.item.value : ""
            placeholderText: root.item.usual || (root.item.needed ? "" : "opcional")
            onCommitted: text => root.committed(text)
        }
        AcText { id: tag; visible: text !== "" && root.bare; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; text: root.item.unit; font.pixelSize: 12; color: Theme.secondary }
    }
    Loader {
        active: root.item.kind === "lines"
        visible: active
        width: parent.width
        sourceComponent: CodeArea { objectName: "in:" + root.item.name; name: root.item.symbol + " " + root.item.note; lines: 6; value: root.item.value; onEdited: text => root.committed(text) }
    }
    Loader {
        active: root.item.kind === "choice"
        visible: active
        width: parent.width
        sourceComponent: SimPick { key: root.item.name; field: root.width; rows: root.item.options; current: root.item.value; onPicked: id => root.committed(id) }
    }
    Loader {
        active: root.item.kind === "switch"
        visible: active
        sourceComponent: Item {
            implicitHeight: 34
            implicitWidth: 60
            AcSwitch { objectName: "in:" + root.item.name; anchors.verticalCenter: parent.verticalCenter; text: root.item.symbol + " " + root.item.note; on: root.item.value === "True"; onClicked: root.committed(on ? "False" : "True") }
        }
    }
}
