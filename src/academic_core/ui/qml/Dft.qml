// SPDX-License-Identifier: MIT
// UI-10, «Leer una DFT»: de la gráfica |Y[k]| a las frecuencias, la longitud de la ventana y las amplitudes.
import QtQuick

PageFlick {
    id: root
    objectName: "dftPage"
    spacing: 18
    readonly property real room: width - 14
    Component.onCompleted: dft.start()
    Component.onDestruction: dft.leave()
    Column {
        width: root.room
        spacing: 4
        AcText { width: parent.width; wrapMode: Text.WordWrap; text: "Leer una DFT"; font.pixelSize: 26; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
        AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary; text: "De lo que marca la gráfica |Y[k]| a las frecuencias, la longitud de la ventana y las amplitudes. Genera la señal o copia los valores del enunciado." }
    }
    DftInput { width: root.room }
    DftResult { visible: dft.view.ready; width: root.room }
    MoreTools { width: root.room; area: "engineering/dft" }
}
