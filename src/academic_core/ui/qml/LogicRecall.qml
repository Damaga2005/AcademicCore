// SPDX-License-Identifier: MIT
// Circuitos que recuerdan: máquinas de estados, registros, memorias, un algoritmo con registros varias máquinas a la vez, un procesador o una caché.
import QtQuick

Column {
    id: root
    readonly property var parts: ["states", "registers", "memory", "asmd", "group", "cpu", "pipe", "cache", "irq"]
    readonly property var names: ["Máquinas de estados", "Registros", "Memorias", "Control y datos", "Varias a la vez", "Procesador", "Segmentación", "Caché y páginas", "Interrupciones"]
    spacing: 14
    SimPick { visible: root.width < 1066; key: "recallKind"; label: "Circuito"; field: 180; rows: root.parts.map((p, i) => ({ id: p, text: root.names[i] })); current: logicregisters.part; onPicked: id => logicregisters.show(id) }
    AcSegmented { objectName: "recallKind"; visible: root.width >= 1066; Accessible.name: "Qué circuito"; controlled: true; model: root.names; currentIndex: root.parts.indexOf(logicregisters.part); onPicked: i => logicregisters.show(root.parts[i]) }
    Loader { active: logicregisters.part === "states"; visible: active; width: root.width; sourceComponent: LogicStates { width: root.width } }
    Loader { active: logicregisters.part === "registers"; visible: active; width: root.width; sourceComponent: LogicRegisters { width: root.width } }
    Loader { active: logicregisters.part === "asmd"; visible: active; width: root.width; sourceComponent: LogicAsmd { width: root.width } }
    Loader { active: logicregisters.part === "group"; visible: active; width: root.width; sourceComponent: LogicGroup { width: root.width } }
    Loader { active: logicregisters.part === "cpu"; visible: active; width: root.width; sourceComponent: LogicCpu { width: root.width } }
    Loader { active: logicregisters.part === "pipe"; visible: active; width: root.width; sourceComponent: LogicPipeline { width: root.width } }
    Loader { active: logicregisters.part === "irq"; visible: active; width: root.width; sourceComponent: LogicInterrupts { width: root.width } }
    Loader { active: logicregisters.part === "cache"; visible: active; width: root.width; sourceComponent: LogicCache { width: root.width } }
    Loader { active: logicregisters.part === "memory"; visible: active; width: root.width; sourceComponent: LogicMemory { width: root.width } }
}
