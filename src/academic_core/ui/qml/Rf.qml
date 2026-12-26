// SPDX-License-Identifier: MIT
// UI-12, «Alta frecuencia»: la carta de Smith con las redes que adaptan y las calculadoras de RF.
import QtQuick

PageFlick {
    id: root
    objectName: "rfPage"
    spacing: 18
    readonly property real room: width - 14
    Column {
        width: root.room
        spacing: 4
        AcText { width: parent.width; wrapMode: Text.WordWrap; text: "Alta frecuencia"; font.pixelSize: 26; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
        AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary; text: "Arriba, una carga en la carta de Smith, la línea que llega a ella y las redes que la adaptan; abajo, líneas, microstrip, amplificadores, receptores, guías y ondas." }
    }
    SmithBench { width: root.room }
    ToolDesk { width: root.room; area: "rf" }
    MoreTools { width: root.room; area: "engineering/rf" }
}
