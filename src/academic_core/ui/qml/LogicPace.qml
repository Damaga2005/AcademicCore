// SPDX-License-Identifier: MIT
// «Tiempos»: con un solo reloj y biestables, o con latches y varios relojes.
import QtQuick

Column {
    id: root
    spacing: 14
    AcSegmented { objectName: "paceKind"; Accessible.name: "Qué relojes hay"; controlled: true; model: root.width < 480 ? ["Un reloj", "Latches y más"] : ["Un solo reloj", "Latches y varios relojes"]; currentIndex: logicphases.on ? 1 : 0; onPicked: i => logicphases.show(i === 1) }
    Loader { active: !logicphases.on; visible: active; width: root.width; sourceComponent: LogicTiming { width: root.width } }
    Loader { active: logicphases.on; visible: active; width: root.width; sourceComponent: LogicPhases { width: root.width } }
}
