// SPDX-License-Identifier: MIT
// La gráfica, la tabla, los pasos y las comprobaciones de un estudio.
import QtQuick

Column {
    id: root
    required property var panel
    required property string tag
    readonly property var v: root.panel.view
    spacing: 18
    component Title: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 15; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
    component Words: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.secondary }
    AcCard {
        width: root.width
        Title { visible: root.v.views.length === 1; text: root.v.views.length ? root.v.views[0].text : "" }
        PickStrip { visible: root.v.views.length > 1; bar.small: true; bar.objectName: root.tag + "Views"; rows: root.v.views; now: root.v.shown; onChosen: id => root.panel.show(id) }
        AcPlot { objectName: root.tag + "Plot"; visible: !!root.panel.plot; width: root.v.square ? Math.min(parent.width, 356) : parent.width; height: root.v.square ? 400 : 300; figure: root.panel.plot; options: root.panel.marks }
        Words { visible: root.v.note !== ""; text: root.v.note }
    }
    AcCard {
        width: root.width
        Title { text: root.v.tableTitle }
        Words { visible: root.v.choosable; text: "Pulsa una fila para verla." }
        PickTable { objectName: root.tag + "Table"; width: parent.width; heads: root.v.heads; rows: root.v.table; now: root.v.now; choosable: root.v.choosable; least: 96; shares: root.v.shares.length ? root.v.shares : root.v.heads.map((h, i) => i ? 10 : 12); onChosen: row => root.panel.pickRow(row) }
    }
    AcCard {
        width: root.width
        Title { text: "Paso a paso" }
        StepList { objectName: root.tag + "Steps"; width: parent.width; rows: root.v.steps }
    }
    FoldCard {
        objectName: root.tag + "Checks"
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
