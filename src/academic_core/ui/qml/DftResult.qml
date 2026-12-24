// SPDX-License-Identifier: MIT
// La DFT con lo que se lee de ella, paso a paso; con N pequeña, también X[k] uno a uno.
import QtQuick

Column {
    id: root
    readonly property var v: dft.view
    spacing: 18
    component Title: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 15; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
    component Words: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.secondary }
    AcCard {
        width: root.width
        Title { text: ({ make: "Módulo de la DFT", read: "Lo que has escrito", echo: "El espectro que saldría" })[root.v.mode] }
        AcPlot { objectName: "dftPlot"; visible: !!dft.spectrum; width: parent.width; height: 250; figure: dft.spectrum; options: dft.marks.dft }
        SimGrid { objectName: "dftTable"; visible: root.v.table.length > 0; width: parent.width; heads: root.v.heads; rows: root.v.table; least: 96 }
        AcButton { objectName: "dftRead"; visible: root.v.readable; small: true; text: "Leerla como en un examen"; onClicked: dft.readIt() }
    }
    AcCard {
        width: root.width
        Title { text: "Paso a paso" }
        StepList { objectName: "dftSteps"; width: parent.width; rows: root.v.steps }
    }
    AcCard {
        visible: !!dft.signal
        width: root.width
        Title { text: "Las muestras" }
        AcPlot { objectName: "dftSignal"; width: parent.width; height: 190; figure: dft.signal; options: dft.marks.signal }
    }
    AcCard {
        visible: root.v.values.length > 0
        width: root.width
        Title { text: "Todos los X[k]" }
        SimGrid { objectName: "dftValues"; width: parent.width; heads: ["k", "X[k]", "|X[k]|", "Fase"]; rows: root.v.values; shares: [3, 12, 7, 7]; least: 90 }
    }
    AcCard {
        visible: root.v.code !== ""
        width: root.width
        Title { text: "Para el ordenador" }
        MonoText { objectName: "dftCode"; width: parent.width; wrapMode: Text.WrapAnywhere; maximumLineCount: 18; elide: Text.ElideRight; text: root.v.code }
        AcButton { objectName: "dftCopy"; small: true; text: "Copiar"; onClicked: dft.copyCode() }
    }
    FoldCard {
        objectName: "dftChecks"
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
