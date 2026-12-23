// SPDX-License-Identifier: MIT
// La calculadora elegida: sus datos, lo que da el motor y cómo se llega.
import QtQuick
import QtQuick.Layouts

AcCard {
    id: root
    readonly property var v: kit.view
    readonly property var r: kit.result
    readonly property bool good: v.ready && r.error === ""
    component Label: AcText { font.pixelSize: 12; font.weight: Font.DemiBold; color: Theme.tertiary }
    component Words: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.secondary }
    GridLayout {
        width: parent.width
        columns: width >= 520 ? 2 : 1
        Column {
            Layout.fillWidth: true
            spacing: 3
            Label { text: root.v.group }
            AcText { objectName: "toolTitle"; width: parent.width; wrapMode: Text.WordWrap; text: root.v.title; font.pixelSize: 17; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
            Words { visible: text !== ""; text: root.v.about }
        }
        Row {
            Layout.alignment: Qt.AlignTop
            spacing: 6
            AcButton { objectName: "toolScreen"; visible: root.v.screen !== ""; small: true; text: "Ir a «" + root.v.screen + "»"; onClicked: nav.go("calculator:" + root.v.tool) }
            AcButton { objectName: "toolExample"; visible: root.v.touched; small: true; text: "↺ Ejemplo"; onClicked: kit.example() }
            AcButton { objectName: "toolCopy"; small: true; text: "Copiar"; enabled: root.good; onClicked: kit.copy() }
        }
    }
    Flow {
        id: inputs
        width: parent.width
        spacing: 14
        readonly property int across: Math.max(1, Math.floor((width + 14) / 194))
        readonly property real cell: Math.floor((width - 14 * (across - 1)) / across)
        Repeater {
            model: root.v.fields.length  // por posición: al escribir no se pierde el foco
            ToolInput {
                required property int index
                width: root.v.fields[index]?.wide ? inputs.width : inputs.cell
                item: root.v.fields[index] ?? ({"name": "", "symbol": "", "unit": "", "note": "", "kind": "text", "value": "", "options": [], "usual": "", "needed": true})
                onCommitted: text => kit.put(item.name, text)
            }
        }
    }
    Rectangle {
        objectName: "toolError"
        visible: root.v.ready && root.r.error !== ""
        width: parent.width
        height: wrong.implicitHeight + 20
        radius: 8
        color: Theme.warning_bg
        AcText { id: wrong; x: 12; y: 10; width: parent.width - 24; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.warning_ink; text: root.r.error; Accessible.role: Accessible.AlertMessage; Accessible.name: text }
    }
    AcText { objectName: "toolWait"; visible: !root.v.ready; text: "Calculando…"; font.pixelSize: 13; color: Theme.secondary }
    Column {
        objectName: "toolResult"
        visible: root.good
        opacity: kit.busy ? 0.6 : 1
        width: parent.width
        spacing: 12
        AcTag { objectName: "toolSeal"; limit: parent.width; tone: root.r.checked ? "ok" : "warn"; text: (root.r.checked ? "✓ Comprobado · " : "Sin comprobar · ") + root.r.verdict }
        AcText { objectName: "toolUnused"; visible: root.r.unused !== ""; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.warning_ink; text: "No se usa con los demás datos: " + root.r.unused + ". El resultado es el mismo sin ello." }
        SimKpis { width: parent.width; rows: root.r.values }
        AcPlot { objectName: "toolPlot"; visible: !!kit.figure; width: parent.width; height: 240; figure: kit.figure }
        Repeater {
            model: root.r.tables
            Column {
                id: table
                required property var modelData
                width: root.width - 2 * Theme.card_x
                spacing: 4
                Label { text: table.modelData.title + (table.modelData.note ? " · " + table.modelData.note : "") }
                SimGrid { width: parent.width; heads: table.modelData.heads; rows: table.modelData.rows; shares: heads.map((h, i) => Math.max(8, h.length, ...rows.map(r => r[i].length))); least: Math.max(70, 7 * shares.reduce((a, b) => a + b, 0) / heads.length) }
            }
        }
        Words { objectName: "toolMissing"; visible: root.r.missing !== ""; text: "Sin valor con estos datos: " + root.r.missing + "." }
        Rectangle {
            visible: root.r.formula !== ""
            width: parent.width
            height: formula.implicitHeight + 14
            radius: 8
            color: Theme.ground
            border.color: Theme.hairline
            MonoText { id: formula; objectName: "toolFormula"; x: 10; y: 7; width: parent.width - 20; wrapMode: Text.Wrap; text: root.r.formula }
        }
        Label { visible: root.r.steps.length > 0; text: "Cómo se calcula" }
        Repeater {
            model: root.r.steps
            RowLayout {
                id: step
                required property var modelData
                required property int index
                objectName: "toolStep"
                width: root.width - 2 * Theme.card_x
                spacing: 10
                Rectangle { Layout.alignment: Qt.AlignTop; width: 22; height: 22; radius: 11; color: Theme.accent_soft; AcText { anchors.centerIn: parent; text: step.index + 1; font.pixelSize: 11; font.weight: Font.Bold; color: Theme.accent_text } }
                Column {
                    Layout.fillWidth: true
                    spacing: 3
                    AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; font.weight: Font.DemiBold; text: step.modelData.title }
                    MonoText { visible: text !== ""; width: parent.width; wrapMode: Text.Wrap; text: step.modelData.before }
                    MonoText { visible: text !== ""; width: parent.width; wrapMode: Text.Wrap; text: step.modelData.after }
                    AcText { visible: text !== ""; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; font.italic: true; color: Theme.tertiary; text: step.modelData.why }
                }
            }
        }
        Words { visible: root.r.assumptions.length > 0; text: "Hipótesis: " + root.r.assumptions.join(" · ") }
    }
    Rectangle { width: parent.width; height: 1; color: Theme.hairline }
    Words { visible: root.r.convention !== ""; text: "Convención. " + root.r.convention }
    Words { visible: root.r.validity !== ""; text: "Vale para. " + root.r.validity }
}
