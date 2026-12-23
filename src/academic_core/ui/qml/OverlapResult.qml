// SPDX-License-Identifier: MIT
// El resultado: gráfica, tramos, la tabla de copias, la versión circular, el código y las comprobaciones.
import QtQuick

Column {
    id: root
    readonly property var v: conv.view
    spacing: 18
    component Title: AcText { font.pixelSize: 15; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
    component Words: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.secondary }
    AcCard {
        width: root.width
        Title { text: root.v.corr ? "La correlación" : "La salida" }
        AcPlot { objectName: "convResultPlot"; visible: !!conv.result; width: parent.width; height: 240; figure: conv.result; options: conv.marks.y }
        SimGrid { objectName: "convPieces"; visible: root.v.pieces.length > 0; width: parent.width; heads: root.v.overlap ? ["Tramo", "Solape", "Expresión"] : ["Tramo", "Expresión"]; rows: root.v.pieces; shares: root.v.overlap ? [3, 3, 6] : [1, 2]; least: 120 }
        StepList { objectName: "convSamples"; visible: rows.length > 0; width: parent.width; rows: root.v.samples }
        StepList { objectName: "convFacts"; visible: rows.length > 0; width: parent.width; rows: root.v.facts }
    }
    AcCard {
        visible: root.v.copies.length > 0
        width: root.width
        Title { text: "Sumando copias desplazadas" }
        Words { text: "Cada muestra de x aporta una copia de la otra señal, desplazada y multiplicada por su valor. La última fila es la suma de cada columna." }
        SimGrid { objectName: "convCopies"; width: parent.width; heads: root.v.copies.length > 0 ? root.v.copies[0] : []; rows: root.v.copies.slice(1); shares: heads.map((h, i) => i ? 4 : 11); least: 50 }
    }
    AcCard {
        visible: root.v.finite
        width: root.width
        Title { text: root.v.corr ? "Correlación circular, con la DFT" : "Convolución circular, con la DFT" }
        Words { text: "Multiplicar DFT de N puntos da el resultado plegado cada N muestras. Si N es corta, unas muestras pisan a otras." }
        Row {
            spacing: 10
            AcText { text: "N ="; height: 32; verticalAlignment: Text.AlignVCenter; font.pixelSize: 13 }
            CommitField { objectName: "conv:points"; width: 90; height: 32; mono: true; name: "Puntos de la DFT"; value: root.v.points; placeholderText: "2ᵏ"; onCommitted: text => conv.put("points", text) }
        }
        WarnNote { objectName: "convCircularError"; visible: root.v.circularError !== ""; width: parent.width; text: root.v.circularError }
        StepList { objectName: "convCircular"; width: parent.width; rows: root.v.circular }
        AcPlot { objectName: "convCircularPlot"; visible: !!conv.circular; width: parent.width; height: 210; figure: conv.circular; options: conv.marks.circular }
    }
    AcCard {
        visible: root.v.code !== ""
        width: root.width
        Title { text: "Para el ordenador" }
        MonoText { objectName: "convCode"; width: parent.width; wrapMode: Text.WrapAnywhere; maximumLineCount: 18; elide: Text.ElideRight; text: root.v.code }
        AcButton { objectName: "convCopy"; small: true; text: "Copiar"; onClicked: conv.copyCode() }
    }
    FoldCard {
        objectName: "convChecks"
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
