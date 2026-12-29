// SPDX-License-Identifier: MIT
// De la tabla de verdad o la expresión a la función mínima y su circuito, o hacerlo a mano y que se corrija.
import QtQuick

Column {
    id: root
    objectName: "logicTable"
    spacing: 18
    readonly property var t: logictable.table
    Component.onCompleted: logictable.start()
    Component.onDestruction: logictable.leave()
    Column {
        width: root.width
        spacing: 4
        AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary; text: "Da la tabla o una expresión y sale qué función es, su mapa de Karnaugh, las formas mínimas y el circuito. O hazla tú a mano y se corrige. En «Averías» se ve qué pasa si un cable del circuito se queda fijo." }
    }
    PickStrip { width: root.width; bar.objectName: "logicPlace"; rows: [{ id: "study", text: "Analizar" }, { id: "hand", text: "Hacerla a mano" }, { id: "faults", text: "Averías" }]; now: root.t.place; onChosen: id => logictable.go(id) }
    SecondNote { width: root.width; second: logictable.second }
    Loader { active: root.t.place === "study"; visible: active; width: root.width; sourceComponent: LogicStudy { width: root.width } }
    Loader { active: root.t.place === "hand"; visible: active; width: root.width; sourceComponent: LogicHand { width: root.width } }
    Loader { active: root.t.place === "faults"; visible: active; width: root.width; sourceComponent: LogicFaults { width: root.width } }
}
