// SPDX-License-Identifier: MIT
// Matemáticas: escribir o pegar un problema, elegir la operación, y verla resuelta con sus pasos y su gráfica.
import QtQuick

PageFlick {
    id: root
    objectName: "mathPage"
    spacing: 18
    readonly property real room: width - 14
    readonly property bool listing: maths.view.place === "all"
    onListingChanged: contentY = 0
    Component.onCompleted: maths.start()
    Component.onDestruction: maths.leave()
    Column {
        width: root.room
        spacing: 4
        AcText { width: parent.width; wrapMode: Text.WordWrap; text: "Matemáticas"; font.pixelSize: 26; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
        AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary; text: root.listing ? "Todo lo que se puede calcular, por bloques." : "Del enunciado al resultado, con cada paso explicado y comprobado." }
    }
    MathAll { visible: root.listing; width: root.room }
    MathAsk { visible: !root.listing; width: root.room }
    MathForm { visible: !root.listing; width: root.room }
    MathResult { visible: !root.listing && maths.view.ready; width: root.room }
    MathSteps { visible: !root.listing && maths.view.ready && maths.steps.total > 0; width: root.room }
    MathPlot { visible: !root.listing && maths.view.ready && (maths.view.plot || maths.view.space); width: root.room }
    MathRecent { visible: !root.listing && maths.recent.length > 0; width: root.room }
}
