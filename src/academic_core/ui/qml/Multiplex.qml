// SPDX-License-Identifier: MIT
// UI-10, «Muestreo, modulación y FDM»: varias señales en un canal, y qué pasa al tomar muestras.
import QtQuick

PageFlick {
    id: root
    objectName: "multiplexPage"
    spacing: 18
    readonly property real room: width - 14
    Component.onCompleted: mux.start()
    Component.onDestruction: mux.leave()
    Column {
        width: root.room
        spacing: 4
        AcText { width: parent.width; wrapMode: Text.WordWrap; text: "Muestreo, modulación y FDM"; font.pixelSize: 26; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
        AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary; text: "Reparte varias señales en un mismo canal, o mira qué queda de una al tomar muestras: f_m mínima, solapes y cómo se recupera." }
    }
    ChannelInput { width: root.room }
    ChannelResult { visible: mux.view.ready; width: root.room }
    MoreTools { width: root.room; area: "engineering/multiplex" }
}
