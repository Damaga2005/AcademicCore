// SPDX-License-Identifier: MIT
// UI-10, «Convolución y correlación»: dos señales escritas y su resultado, paso a paso.
import QtQuick

PageFlick {
    id: root
    objectName: "convolutionPage"
    spacing: 18
    readonly property real room: width - 14
    Component.onCompleted: conv.start()
    Component.onDestruction: conv.leave()
    Column {
        width: root.room
        spacing: 4
        AcText { width: parent.width; wrapMode: Text.WordWrap; text: "Convolución y correlación"; font.pixelSize: 26; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
        AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary; text: "Escribe las dos señales: se refleja una, se desplaza, se multiplican y se suma. El resultado sale por tramos, con su expresión." }
    }
    OverlapInput { width: root.room }
    OverlapMoment { visible: conv.view.ready; width: root.room }
    OverlapResult { visible: conv.view.ready; width: root.room }
    MoreTools { width: root.room; area: "engineering/convolution" }
}
