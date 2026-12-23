// SPDX-License-Identifier: MIT
// UI-10, «Comunicaciones»: modulación digital, AM y FM, códigos de línea y ruido por etapas.
import QtQuick

PageFlick {
    id: root
    objectName: "commsPage"
    spacing: 18
    readonly property real room: width - 14
    Component.onCompleted: comms.start()
    Component.onDestruction: comms.leave()
    Column {
        width: root.room
        spacing: 4
        AcText { width: parent.width; wrapMode: Text.WordWrap; text: "Comunicaciones"; font.pixelSize: 26; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
        AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary; text: comms.view.about }
    }
    CommsForm { width: root.room }
    CommsResult { visible: comms.view.ready; width: root.room }
}
