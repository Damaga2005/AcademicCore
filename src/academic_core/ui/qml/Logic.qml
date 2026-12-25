// SPDX-License-Identifier: MIT
// Lógica digital: sus partes, una cada vez.
import QtQuick

PageFlick {
    id: root
    objectName: "logicPage"
    spacing: 18
    readonly property real room: width - 14
    onRoomChanged: returnToBounds()
    Connections { target: nav; function onAsked(route, what) { if (route === "engineering/digital-logic") { logic.go("calcs"); logickit.pick(what) } } }
    AcText { width: root.room; wrapMode: Text.WordWrap; text: "Lógica digital"; font.pixelSize: 26; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
    PickStrip { width: root.room; bar.objectName: "logicScreen"; bar.small: root.room < 740; rows: root.room < 960 ? logic.places.map(p => ({ id: p.id, text: p.short })) : logic.places; now: logic.place; onChosen: id => { logic.go(id); root.contentY = 0 } }
    Loader { active: logic.place === "table"; visible: active; width: root.room; sourceComponent: LogicTable { width: root.room } }
    Loader { active: logic.place === "draw"; visible: active; width: root.room; sourceComponent: LogicDraw { width: root.room } }
    Loader { active: logic.place === "states"; visible: active; width: root.room; sourceComponent: LogicRecall { width: root.room } }
    Loader { active: logic.place === "times"; visible: active; width: root.room; sourceComponent: LogicPace { width: root.room } }
    Loader { active: logic.place === "async"; visible: active; width: root.room; sourceComponent: LogicNoClock { width: root.room } }
    Loader { active: logic.place === "photo"; visible: active; width: root.room; sourceComponent: LogicPhoto { width: root.room } }
    Loader { active: logic.place === "cmos"; visible: active; width: root.room; sourceComponent: LogicCmos { width: root.room } }
    Loader { active: logic.place === "waves"; visible: active; width: root.room; sourceComponent: LogicWaves { width: root.room } }
    Loader { active: logic.place === "calcs"; visible: active; width: root.room; sourceComponent: LogicCalcs { width: root.room; onReach: item => Qt.callLater(() => { root.contentY = Math.max(0, Math.min(root.contentHeight - root.height, item.mapToItem(root.contentItem, 0, 0).y - 12)) }) } }
    MoreTools { visible: logic.place === "more"; fixed: visible; onSummoned: logic.go("more"); width: root.room; area: "engineering/digital-logic" }
}
