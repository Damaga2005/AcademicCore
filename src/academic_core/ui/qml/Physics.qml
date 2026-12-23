// SPDX-License-Identifier: MIT
// Física: contar un problema o elegirlo, poner los datos con sus unidades y ver el resultado con su desarrollo.
import QtQuick

PageFlick {
    id: root
    objectName: "physicsPage"
    spacing: 18
    readonly property real room: width - 14
    readonly property bool listing: physics.view.place === "all"
    onListingChanged: contentY = 0
    Component.onCompleted: physics.start()
    Component.onDestruction: { physics.leave(); physplay.open(false) }
    Connections { target: nav; function onAsked(route, what) { if (route === "learn/physics") physics.do(what) } }
    Column {
        width: root.room
        spacing: 4
        AcText { width: parent.width; wrapMode: Text.WordWrap; text: "Física"; font.pixelSize: 26; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
        AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary; text: root.listing ? "Todo lo que se puede calcular, por temas." : "Cuenta el problema o elígelo, pon los datos con sus unidades y mira cómo se resuelve." }
    }
    PhysAll { visible: root.listing; width: root.room }
    PhysAsk { visible: !root.listing; width: root.room }
    PhysForm { visible: !root.listing; width: root.room }
    PhysResult { visible: !root.listing && physics.view.ready; width: root.room }
    PhysPlay { visible: !root.listing && physics.view.ready && physplay.view.ready; width: root.room }
    PhysRecent { visible: !root.listing && physics.recent.length > 0; width: root.room }
}
