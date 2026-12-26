// SPDX-License-Identifier: MIT
// UI-12, «Analógico y filtros»: el diseñador de filtros y las calculadoras analógicas.
import QtQuick

PageFlick {
    id: root
    objectName: "analogPage"
    spacing: 18
    readonly property real room: width - 14
    Column {
        width: root.room
        spacing: 4
        AcText { width: parent.width; wrapMode: Text.WordWrap; text: "Analógico y filtros"; font.pixelSize: 26; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
        AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary; text: "Op-amp, etapas, realimentación, filtros, osciladores y conversión A/D. Arriba, un diseñador de filtros; abajo, las calculadoras analógicas con sus pasos." }
    }
    FilterBench { width: root.room }
    ToolDesk { width: root.room; area: "analog" }
    MoreTools { width: root.room; area: "engineering/analog" }
}
