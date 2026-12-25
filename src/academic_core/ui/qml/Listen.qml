// SPDX-License-Identifier: MIT
// UI-10, «Escuchar»: qué se oye al muestrear, y verlo en tiempo y frecuencia.
import QtQuick

PageFlick {
    id: root
    objectName: "listenPage"
    spacing: 18
    readonly property real room: width - 14
    Component.onCompleted: ear.start()
    Component.onDestruction: ear.leave()
    Column {
        width: root.room
        spacing: 4
        AcText { width: parent.width; wrapMode: Text.WordWrap; text: "Escuchar: aliasing y espectrograma"; font.pixelSize: 26; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
        AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary; text: "Oye lo que pasa al muestrear y míralo en tiempo y frecuencia. También con tus grabaciones." }
    }
    ListenInput { width: root.room }
    ListenResult { visible: ear.view.ready; width: root.room }
    MoreTools { width: root.room; area: "engineering/listen" }
}
