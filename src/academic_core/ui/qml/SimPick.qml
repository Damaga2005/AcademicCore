// SPDX-License-Identifier: MIT
// Rótulo y desplegable; avisa con `picked(id)`. `rows`: [{id, text}].
import QtQuick

Row {
    id: root
    property string label
    property string key
    property var rows: []
    property string current
    property real field: 150
    property color tint: Theme.secondary
    signal picked(string id)
    spacing: 6
    AcText { id: tag; anchors.verticalCenter: parent.verticalCenter; visible: text !== ""; text: root.label; font.pixelSize: 12; color: root.tint }
    AcComboBox {
        id: box
        objectName: "sim:" + root.key
        width: Math.max(80, Math.min(root.field, (root.parent?.width ?? 9999) - (root.label ? tag.implicitWidth + 6 : 0)))
        model: root.rows.map(r => r.text)
        readonly property int now: root.rows.findIndex(r => r.id === root.current)
        onNowChanged: currentIndex = now
        onModelChanged: currentIndex = now
        Component.onCompleted: currentIndex = now
        Accessible.name: root.label || root.key
        onActivated: index => root.picked(root.rows[index].id)
    }
}
