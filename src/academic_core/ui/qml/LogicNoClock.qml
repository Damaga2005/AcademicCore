// SPDX-License-Identifier: MIT
// «Asíncronos»: circuitos que se realimentan sin reloj, o contadores en los que un biestable mueve al siguiente.
import QtQuick

Column {
    id: root
    readonly property var kinds: [{ id: "loops", text: root.width < 480 ? "Con lazos" : "Circuitos con lazos" }, { id: "ripple", text: root.width < 480 ? "De rizado" : "Contadores de rizado" }]
    spacing: 14
    AcSegmented { objectName: "noClock"; Accessible.name: "Tipo de circuito asíncrono"; controlled: true; model: root.kinds.map(k => k.text); currentIndex: logicripple.on ? 1 : 0; onPicked: i => logicripple.show(i === 1) }
    Loader { active: !logicripple.on; visible: active; width: root.width; sourceComponent: LogicAsync { width: root.width } }
    Loader { active: logicripple.on; visible: active; width: root.width; sourceComponent: LogicRipple { width: root.width } }
}
