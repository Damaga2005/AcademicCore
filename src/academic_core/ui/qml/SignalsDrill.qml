// SPDX-License-Identifier: MIT
// Señales y sistemas, «Ejercicios de señales»: la misma hoja que en Matemáticas y Física.
import QtQuick

PageFlick {
    id: root
    objectName: "signalsDrillPage"
    spacing: 18
    readonly property real room: width - 14
    Column {
        width: root.room
        spacing: 4
        AcText { width: parent.width; wrapMode: Text.WordWrap; text: "Ejercicios de señales"; font.pixelSize: 26; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
        AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary; text: "Con datos distintos cada vez. Valen tres cifras, fracciones, √ y π; las listas, separadas por espacios." }
    }
    DrillSheet { ex: signalex; width: root.room }
}
