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
        AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary; text: "Escribe la planta y elige el controlador: estabilidad, márgenes, lugar de las raíces, respuesta y cómo programarlo. Realimentación negativa, con L(s) = C(s)·G(s)·H(s)." }
    }
    LoopBench { width: root.room }
    LoopTables { visible: loop.view.ready; width: root.room }
    MoreTools { width: root.room; area: "engineering/control" }
}
