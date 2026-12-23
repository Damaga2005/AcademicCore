// SPDX-License-Identifier: MIT
// Lógica digital: de la tabla de verdad o la expresión a la función mínima y su circuito, o hacerlo a mano y que se corrija.
import QtQuick

PageFlick {
    id: root
    objectName: "logicPage"
    spacing: 18
    readonly property real room: width - 14
    readonly property var t: logictable.table
    onRoomChanged: returnToBounds()
    Component.onCompleted: logictable.start()
    Component.onDestruction: logictable.leave()
    Column {
        width: root.room
        spacing: 4
        AcText { width: parent.width; wrapMode: Text.WordWrap; text: "Tabla de verdad → circuito"; font.pixelSize: 26; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
        AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary; text: "Da la tabla o una expresión y sale qué función es, su mapa de Karnaugh, las formas mínimas y el circuito. O hazla tú a mano y se corrige." }
    }
    PickStrip { width: root.room; bar.objectName: "logicPlace"; rows: [{ id: "study", text: "Analizar" }, { id: "hand", text: "Hacerla a mano" }]; now: root.t.place; onChosen: id => logictable.go(id) }
    Loader { active: root.t.place === "study"; visible: active; width: root.room; sourceComponent: LogicStudy { width: root.room } }
    Loader { active: root.t.place === "hand"; visible: active; width: root.room; sourceComponent: LogicHand { width: root.room } }
}
