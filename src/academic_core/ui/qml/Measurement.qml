// SPDX-License-Identifier: MIT
// UI-12, «Medida e incertidumbre»: el presupuesto de una medida y las calculadoras de medida.
import QtQuick

PageFlick {
    id: root
    objectName: "measurementPage"
    spacing: 18
    readonly property real room: width - 14
    Column {
        width: root.room
        spacing: 4
        AcText { width: parent.width; wrapMode: Text.WordWrap; text: "Medida e incertidumbre"; font.pixelSize: 26; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
        AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary; text: "Arriba, el presupuesto de incertidumbre (GUM) de una medida con las lecturas y la hoja del instrumento; abajo, sensores, instrumentos, ruido e interferencias." }
    }
    BudgetBench { width: root.room }
    ToolDesk { width: root.room; area: "measurement" }
    MoreTools { width: root.room; area: "engineering/measurement" }
}
