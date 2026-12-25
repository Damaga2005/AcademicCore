// SPDX-License-Identifier: MIT
// UI-12, «Control»: el lazo, su controlador y lo que hace el conjunto.
import QtQuick

PageFlick {
    id: root
    objectName: "controlPage"
    spacing: 18
    readonly property real room: width - 14
    Column {
        width: root.room
        spacing: 4
        AcText { width: parent.width; wrapMode: Text.WordWrap; text: "Control"; font.pixelSize: 26; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
        AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary; text: loop.place === "loop" ? "Escribe la planta y elige el controlador: estabilidad, márgenes, lugar de las raíces, respuesta y cómo programarlo. Realimentación negativa, con L(s) = C(s)·G(s)·H(s)." : "Escribe el sistema: si se puede controlar y observar, la realimentación que lleva los polos a donde quieras, el observador y cómo responde." }
    }
    PickStrip { id: place; width: root.room; bar.objectName: "controlPlace"; now: loop.place; rows: [{ id: "loop", text: "El lazo" }, { id: "states", text: "Variables de estado" }]; onChosen: id => loop.go(id) }
    Loader { active: loop.place === "loop"; visible: active; width: root.room; sourceComponent: Column { spacing: 18; LoopBench { width: parent.width } LoopTables { visible: loop.view.ready; width: parent.width } } }
    Loader { active: loop.place === "states"; visible: active; width: root.room; sourceComponent: StateBench { width: root.room } }
    MoreTools { width: root.room; area: "engineering/control" }
}
