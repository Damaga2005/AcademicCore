// SPDX-License-Identifier: MIT
// H(F), la salida para la entrada escrita, el inverso, el código y las comprobaciones.
import QtQuick

Column {
    id: root
    readonly property var v: dsys.view
    spacing: 18
    component Title: AcText { font.pixelSize: 15; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
    component Words: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.secondary }
    AcCard {
        width: root.width
        Title { text: "Respuesta en frecuencia" }
        PickStrip { bar.small: true; bar.objectName: "sysViews"; rows: root.v.views; now: root.v.view; onChosen: id => dsys.showView(id) }
        AcPlot { objectName: "sysResponsePlot"; visible: !!dsys.response; width: parent.width; height: 280; figure: dsys.response }
        StepList { width: parent.width; rows: root.v.frequency }
    }
    AcCard {
        objectName: "sysOutput"
        width: root.width
        Title { text: "Salida y[n]" }
        Words { visible: root.v.entry === ""; text: "Escribe una entrada arriba y sale la salida." }
        WarnNote { objectName: "sysOutputError"; visible: root.v.outputError !== ""; width: parent.width; text: root.v.outputError }
        StepList { objectName: "sysOutputSteps"; visible: root.v.output.length > 0; width: parent.width; rows: root.v.output }
        AcPlot { objectName: "sysOutputPlot"; visible: !!dsys.output; width: parent.width; height: 260; figure: dsys.output; options: dsys.marks.out }
    }
    AcCard {
        width: root.width
        Title { text: "Sistema inverso" }
        StepList { objectName: "sysInverse"; width: parent.width; rows: root.v.inverse }
    }
    AcCard {
        width: root.width
        Title { text: "Para el ordenador" }
        MonoText { objectName: "sysCode"; width: parent.width; wrapMode: Text.WrapAnywhere; maximumLineCount: 14; elide: Text.ElideRight; text: root.v.code }
        AcButton { objectName: "sysCopy"; small: true; text: "Copiar"; onClicked: dsys.copyCode() }
    }
    FoldCard {
        objectName: "sysChecks"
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
