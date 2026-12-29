// SPDX-License-Identifier: MIT
// UI-10, «Sistemas discretos»: el sistema escrito como en clase y todo lo que se pregunta de él.
import QtQuick

PageFlick {
    id: root
    objectName: "signalsPage"
    spacing: 18
    readonly property real room: width - 14
    Component.onCompleted: dsys.start()
    Component.onDestruction: dsys.leave()
    Column {
        width: root.room
        spacing: 4
        AcText { width: parent.width; wrapMode: Text.WordWrap; text: "Sistemas discretos"; font.pixelSize: 26; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
        AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary; text: "Escribe el sistema como te lo den: ecuación en diferencias, h[n] o H(z). Sale todo lo que se suele preguntar, con los pasos." }
    }
    SystemInput { width: root.room }
    SecondNote { width: root.room; second: dsys.second }
    SystemFacts { visible: dsys.view.ready; width: root.room }
    SystemResponse { visible: dsys.view.ready; width: root.room }
    MoreTools { width: root.room; area: "engineering/signals" }
}
