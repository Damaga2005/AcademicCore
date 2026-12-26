// SPDX-License-Identifier: MIT
// UI-10, «Diseñar un filtro»: de la plantilla al filtro digital más pequeño que la cumple.
import QtQuick

PageFlick {
    id: root
    objectName: "specPage"
    spacing: 18
    readonly property real room: width - 14
    Component.onCompleted: spec.start()
    Component.onDestruction: spec.leave()
    Column {
        width: root.room
        spacing: 4
        AcText { width: parent.width; wrapMode: Text.WordWrap; text: "Diseñar un filtro"; font.pixelSize: 26; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
        AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary; text: "Escribe la plantilla y sale el filtro digital más pequeño que la cumple, FIR o IIR, con los pasos, los coeficientes y el código." }
    }
    FilterSpec { width: root.room }
    FilterCompare { visible: spec.view.compare.length > 0; width: root.room }
    FilterResult { visible: spec.view.ready; width: root.room }
    MoreTools { width: root.room; area: "engineering/filter-design" }
}
