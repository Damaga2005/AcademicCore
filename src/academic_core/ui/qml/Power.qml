// SPDX-License-Identifier: MIT
// UI-12, «Energía y tecnología»: un convertidor DC-DC, la sección de un cable y las calculadoras de potencia, magnéticos, EMC y baterías.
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
        AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary; text: cable.place === "cable" ? "Qué sección necesita una línea de baja tensión para que no se caliente, no pierda demasiada tensión y aguante un cortocircuito." : "Un convertidor DC-DC con sus ondas, lo que aguanta cada pieza, sus pérdidas y su lazo. Debajo, rectificadores, inversores, magnéticos, calor, EMC y baterías." }
    }
    PickStrip { width: root.room; bar.objectName: "powerPlace"; now: cable.place; rows: [{ id: "converter", text: "Convertidor DC-DC" }, { id: "cable", text: "Elegir un cable" }]; onChosen: id => cable.go(id) }
    Loader { active: cable.place === "converter"; visible: active; width: root.room; sourceComponent: ConverterBench { width: root.room } }
    Loader { active: cable.place === "cable"; visible: active; width: root.room; sourceComponent: CableBench { width: root.room } }
    ToolDesk { id: desk; width: root.room; area: "power"; onReach: item => Qt.callLater(() => { root.contentY = Math.max(0, Math.min(root.contentHeight - root.height, desk.y + item.mapToItem(desk, 0, 0).y - 8)) }) }
    MoreTools { width: root.room; area: "engineering/power" }
}
