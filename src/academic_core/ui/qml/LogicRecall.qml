// SPDX-License-Identifier: MIT
// Circuitos que recuerdan: máquinas de estados, registros, memorias o un algoritmo con registros.
import QtQuick

Column {
    id: root
    readonly property var parts: ["states", "registers", "memory", "asmd"]
    readonly property var names: ["Máquinas de estados", "Registros", "Memorias", "Control y datos"]
    spacing: 14
    SimPick { visible: root.width < 500; key: "recallKind"; label: "Circuito"; field: 180; rows: root.parts.map((p, i) => ({ id: p, text: root.names[i] })); current: logicregisters.part; onPicked: id => logicregisters.show(id) }
    AcSegmented { objectName: "recallKind"; visible: root.width >= 500; Accessible.name: "Qué circuito"; controlled: true; model: root.names; currentIndex: root.parts.indexOf(logicregisters.part); onPicked: i => logicregisters.show(root.parts[i]) }
    Loader { active: logicregisters.part === "states"; visible: active; width: root.width; sourceComponent: LogicStates { width: root.width } }
    Loader { active: logicregisters.part === "registers"; visible: active; width: root.width; sourceComponent: LogicRegisters { width: root.width } }
    Loader { active: logicregisters.part === "asmd"; visible: active; width: root.width; sourceComponent: LogicAsmd { width: root.width } }
    Loader { active: logicregisters.part === "memory"; visible: active; width: root.width; sourceComponent: LogicMemory { width: root.width } }
}
