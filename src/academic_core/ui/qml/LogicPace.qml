// SPDX-License-Identifier: MIT
// «Tiempos»: con un solo reloj y biestables, con latches y varios relojes, entre dos relojes que no van juntos, y lo que consume.
import QtQuick

Column {
    id: root
    spacing: 14
    readonly property int kind: logicpower.on ? 3 : logiccross.on ? 2 : logicphases.on ? 1 : 0
    function pick(i) { logicpower.show(i === 3); logiccross.show(i === 2); if (i < 2) logicphases.show(i === 1) }
    AcSegmented { objectName: "paceKind"; visible: root.width >= 600; Accessible.name: "Qué relojes hay"; controlled: true; model: ["Un solo reloj", "Latches y varios relojes", "Entre dos relojes", "Consumo"]; currentIndex: root.kind; onPicked: i => root.pick(i) }
    SimPick { key: "paceKind"; visible: root.width < 600; label: "Relojes"; field: 190; rows: ["Un solo reloj", "Latches y varios", "Entre dos relojes", "Consumo"].map((t, i) => ({ id: "" + i, text: t })); current: "" + root.kind; onPicked: id => root.pick(Number(id)) }
    Loader { active: root.kind === 0; visible: active; width: root.width; sourceComponent: LogicTiming { width: root.width } }
    Loader { active: root.kind === 1; visible: active; width: root.width; sourceComponent: LogicPhases { width: root.width } }
    Loader { active: root.kind === 2; visible: active; width: root.width; sourceComponent: LogicCrossing { width: root.width } }
    Loader { active: root.kind === 3; visible: active; width: root.width; sourceComponent: LogicPower { width: root.width } }
}
