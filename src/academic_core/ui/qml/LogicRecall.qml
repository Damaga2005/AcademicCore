// SPDX-License-Identifier: MIT
// Circuitos que recuerdan: máquinas de estados o registros.
import QtQuick

Column {
    id: root
    spacing: 14
    AcSegmented { objectName: "recallKind"; Accessible.name: "Qué circuito"; controlled: true; model: root.width < 480 ? ["Máquinas", "Registros"] : ["Máquinas de estados", "Registros"]; currentIndex: logicregisters.on ? 1 : 0; onPicked: i => logicregisters.show(i === 1) }
    Loader { active: !logicregisters.on; visible: active; width: root.width; sourceComponent: LogicStates { width: root.width } }
    Loader { active: logicregisters.on; visible: active; width: root.width; sourceComponent: LogicRegisters { width: root.width } }
}
