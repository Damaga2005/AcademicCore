// SPDX-License-Identifier: MIT
// UI-10, «Señales y Fourier»: una señal escrita, o la base de una periódica, y su espectro.
import QtQuick

PageFlick {
    id: root
    objectName: "fourierPage"
    spacing: 18
    readonly property real room: width - 14
    Component.onCompleted: fou.start()
    Component.onDestruction: fou.leave()
    Column {
        width: root.room
        spacing: 4
        AcText { width: parent.width; wrapMode: Text.WordWrap; text: "Señales y Fourier"; font.pixelSize: 26; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
        AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary; text: "Con periodo, lo escrito es la base x_b(t) y se repite cada T: coeficientes a_k, espectro, potencia y autocorrelación. Sin periodo, la señal sola: X(f) y energía." }
    }
    WaveInput { width: root.room }
    WaveSpectrum { visible: fou.view.ready; width: root.room }
    WavePower { visible: fou.view.ready; width: root.room }
    MoreTools { width: root.room; area: "engineering/fourier" }
}
