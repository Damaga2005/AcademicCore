// SPDX-License-Identifier: MIT
// UI-12, «Dispositivos»: el banco de curvas y las calculadoras de semiconductores, diodos y transistores.
import QtQuick

PageFlick {
    id: root
    objectName: "devicesPage"
    spacing: 18
    readonly property real room: width - 14
    Column {
        width: root.room
        spacing: 4
        AcText { width: parent.width; wrapMode: Text.WordWrap; text: "Dispositivos"; font.pixelSize: 26; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
        AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary; text: "Curvas, punto de trabajo y modelos de diodo, BJT y transistores de efecto de campo; física de la unión. Cambia un valor y la curva se mueve." }
    }
    DeviceBench { width: root.room }
    ToolDesk { id: desk; width: root.room; area: "devices"; onReach: item => Qt.callLater(() => { root.contentY = Math.max(0, Math.min(root.contentHeight - root.height, desk.y + item.mapToItem(desk, 0, 0).y - 8)) }) }
    MoreTools { width: root.room; area: "engineering/devices" }
}
