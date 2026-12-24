// SPDX-License-Identifier: MIT
// Potencia o energía, autocorrelación, un filtro a la salida, el código y las comprobaciones.
import QtQuick
import QtQuick.Layouts

Column {
    id: root
    readonly property var v: fou.view
    spacing: 18
    component Title: AcText { font.pixelSize: 15; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
    component Words: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.secondary }
    component Entry: Column {
        id: entry
        property alias label: tag.text
        property string key
        spacing: 3
        AcText { id: tag; font.pixelSize: 12; font.weight: Font.DemiBold }
        CommitField { objectName: "fou:" + entry.key; width: parent.width; height: 34; mono: true; name: entry.label; value: root.v[entry.key]; onCommitted: text => fou.put(entry.key, text) }
    }
    AcCard {
        visible: root.v.power.length > 0
        width: root.width
        Title { text: root.v.power.length > 0 && root.v.power[0].title !== "Potencia" && !root.v.periodic ? "Energía" : "Potencia" }
        StepList { objectName: "fouPower"; width: parent.width; rows: root.v.power }
    }
    AcCard {
        visible: root.v.correlation.length > 0
        width: root.width
        Title { text: "Autocorrelación" }
        AcPlot { objectName: "fouCorrPlot"; visible: !!fou.correlation; width: parent.width; height: 230; figure: fou.correlation }
        StepList { objectName: "fouCorrelation"; width: parent.width; rows: root.v.correlation }
    }
    AcCard {
        visible: root.v.periodic
        width: root.width
        Title { text: "A la salida de un filtro" }
        AcComboBox {
            objectName: "fouFilter"
            width: Math.min(parent.width, 260)
            model: root.v.filters.map(f => f.text)
            currentIndex: root.v.filters.findIndex(f => f.id === root.v.filter)
            Accessible.name: "Filtro"
            onActivated: index => fou.setFilter(root.v.filters[index].id)
        }
        RowLayout {
            visible: root.v.filter !== "none"
            width: Math.min(parent.width, 420)
            spacing: 14
            Entry { Layout.fillWidth: true; label: root.v.two ? "Desde (" + root.v.frequency + ")" : "Corte (" + root.v.frequency + ")"; key: "low" }
            Entry { visible: root.v.two; Layout.fillWidth: true; label: "Hasta (" + root.v.frequency + ")"; key: "high" }
        }
        WarnNote { objectName: "fouFilterError"; visible: root.v.filterError !== ""; width: parent.width; text: root.v.filterError }
        StepList { objectName: "fouFiltered"; visible: rows.length > 0; width: parent.width; rows: root.v.filtered }
        AcPlot { objectName: "fouOutputPlot"; visible: !!fou.output; width: parent.width; height: 250; figure: fou.output }
    }
    AcCard {
        visible: root.v.code !== ""
        width: root.width
        Title { text: "Para el ordenador" }
        MonoText { objectName: "fouCode"; width: parent.width; wrapMode: Text.WrapAnywhere; maximumLineCount: 18; elide: Text.ElideRight; text: root.v.code }
        AcButton { objectName: "fouCopy"; small: true; text: "Copiar"; onClicked: fou.copyCode() }
    }
    FoldCard {
        objectName: "fouChecks"
        visible: root.v.checks.length > 0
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
