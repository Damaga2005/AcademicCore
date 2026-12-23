// SPDX-License-Identifier: MIT
// La gráfica, la tabla, los pasos y las comprobaciones de «Comunicaciones».
import QtQuick

Column {
    id: root
    readonly property var v: comms.view
    spacing: 18
    component Title: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 15; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
    component Words: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.secondary }
    AcCard {
        width: root.width
        Title { visible: root.v.views.length === 1; text: root.v.views.length ? root.v.views[0].text : "" }
        PickStrip { visible: root.v.views.length > 1; bar.small: true; bar.objectName: "commsViews"; rows: root.v.views; now: root.v.shown; onChosen: id => comms.show(id) }
        AcPlot { objectName: "commsPlot"; visible: !!comms.plot; width: root.v.square ? Math.min(parent.width, 356) : parent.width; height: root.v.square ? 400 : 300; figure: comms.plot; options: comms.marks }
        Words { visible: root.v.note !== ""; text: root.v.note }
    }
    AcCard {
        width: root.width
        Title { text: root.v.tableTitle }
        Words { visible: root.v.choosable; text: "Pulsa una fila para verla." }
        PickTable { objectName: "commsTable"; width: parent.width; heads: root.v.heads; rows: root.v.table; now: root.v.now; choosable: root.v.choosable; least: root.v.mode === "noise" ? 88 : 104; shares: ({"codes": [14, 7, 7, 8, 16, 11], "digital": [8, 9, 15, 7, 7, 10, 12]})[root.v.mode] ?? heads.map((h, i) => i ? 10 : 12); onChosen: row => comms.pickRow(row) }
    }
    AcCard {
        width: root.width
        Title { text: "Paso a paso" }
        StepList { objectName: "commsSteps"; width: parent.width; rows: root.v.steps }
    }
    FoldCard {
        objectName: "commsChecks"
        width: root.width
        heading: "Comprobaciones · " + root.v.passed + " de " + root.v.checks.length
        Repeater {
            model: root.v.checks
            Column {
                id: check
                required property var modelData
                width: root.width - 2 * Theme.card_x
                spacing: 2
                AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; text: (check.modelData.ok ? "✓ " : "✗ ") + check.modelData.text; color: check.modelData.ok ? Theme.ink : Theme.warning_ink }
                Words { text: check.modelData.detail }
            }
        }
    }
}
