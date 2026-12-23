// SPDX-License-Identifier: MIT
// «Tiempos»: con un solo reloj y biestables, con latches y varios relojes, o entre dos relojes que no van juntos.
import QtQuick

Column {
    id: root
    spacing: 14
    readonly property int kind: logiccross.on ? 2 : logicphases.on ? 1 : 0
    function pick(i) { logiccross.show(i === 2); if (i < 2) logicphases.show(i === 1) }
    AcSegmented { objectName: "paceKind"; visible: root.width >= 480; Accessible.name: "Qué relojes hay"; controlled: true; model: ["Un solo reloj", "Latches y varios relojes", "Entre dos relojes"]; currentIndex: root.kind; onPicked: i => root.pick(i) }
    SimPick { key: "paceKind"; visible: root.width < 480; label: "Relojes"; field: 190; rows: ["Un solo reloj", "Latches y varios", "Entre dos relojes"].map((t, i) => ({ id: "" + i, text: t })); current: "" + root.kind; onPicked: id => root.pick(Number(id)) }
    Loader { active: root.kind === 0; visible: active; width: root.width; sourceComponent: LogicTiming { width: root.width } }
    Loader { active: root.kind === 1; visible: active; width: root.width; sourceComponent: LogicPhases { width: root.width } }
    Loader { active: root.kind === 2; visible: active; width: root.width; sourceComponent: LogicCrossing { width: root.width } }
}
