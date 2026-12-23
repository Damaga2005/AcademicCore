// SPDX-License-Identifier: MIT
// Circuitos que recuerdan: máquinas de estados, registros o memorias.
import QtQuick

Column {
    id: root
    readonly property var parts: ["states", "registers", "memory"]
    readonly property var names: ["Máquinas de estados", "Registros", "Memorias"]
    spacing: 14
    SimPick { visible: root.width < 440; key: "recallKind"; label: "Circuito"; field: 180; rows: root.parts.map((p, i) => ({ id: p, text: root.names[i] })); current: logicregisters.part; onPicked: id => logicregisters.show(id) }
    AcSegmented { objectName: "recallKind"; visible: root.width >= 440; Accessible.name: "Qué circuito"; controlled: true; model: root.names; currentIndex: root.parts.indexOf(logicregisters.part); onPicked: i => logicregisters.show(root.parts[i]) }
    Loader { active: logicregisters.part === "states"; visible: active; width: root.width; sourceComponent: LogicStates { width: root.width } }
    Loader { active: logicregisters.part === "registers"; visible: active; width: root.width; sourceComponent: LogicRegisters { width: root.width } }
    Loader { active: logicregisters.part === "memory"; visible: active; width: root.width; sourceComponent: LogicMemory { width: root.width } }
}
