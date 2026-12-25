// SPDX-License-Identifier: MIT
// UI-12, «Energía y tecnología»: un convertidor DC-DC y las calculadoras de potencia, magnéticos, EMC y baterías.
import QtQuick

PageFlick {
    id: root
    objectName: "powerPage"
    spacing: 18
    readonly property real room: width - 14
    Column {
        width: root.room
        spacing: 4
        AcText { width: parent.width; wrapMode: Text.WordWrap; text: "Energía y tecnología"; font.pixelSize: 26; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
        AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary; text: "Arriba, un convertidor DC-DC con sus ondas, lo que aguanta cada pieza, sus pérdidas y su lazo; abajo, rectificadores, inversores, magnéticos, calor, EMC y baterías." }
    }
    ConverterBench { width: root.room }
    ToolDesk { id: desk; width: root.room; area: "power"; onReach: item => Qt.callLater(() => { root.contentY = Math.max(0, Math.min(root.contentHeight - root.height, desk.y + item.mapToItem(desk, 0, 0).y - 8)) }) }
    MoreTools { width: root.room; area: "engineering/power" }
}
