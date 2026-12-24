// SPDX-License-Identifier: MIT
// El resultado: gráficas, tabla, el razonamiento, la recuperación, la DFT de los tonos de prueba y el sonido.
import QtQuick

Column {
    id: root
    readonly property var v: mux.view
    spacing: 18
    component Title: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 15; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
    component Words: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.secondary }
    AcCard {
        visible: root.v.mode !== "tones"
        width: root.width
        Title { text: ({ many: root.v.sampled ? "Espectro de la suma, Y(F)" : "Espectro de la suma, Y(f)", band: "Espectro al muestrear", turns: "La trama" })[root.v.mode] ?? "" }
        Words { visible: root.v.mode === "many"; text: "Cada señal se dibuja como un triángulo, o medio en BLU: interesa dónde cae, no su forma." }
        AcPlot { objectName: "muxBands"; visible: !!mux.bands; width: parent.width; height: 240; figure: mux.bands; options: mux.marks.bands }
        SimGrid { objectName: "muxTable"; visible: root.v.table.length > 0; width: parent.width; heads: root.v.heads; rows: root.v.table; shares: root.v.mode === "many" ? [5, 8, 6, 12, 10] : heads.map(h => 10); least: 104 }
    }
    AcCard {
        visible: root.v.mode === "tones"
        width: root.width
        Title { text: "Antes y después de muestrear" }
        AcPlot { objectName: "muxTime"; visible: !!mux.time; width: parent.width; height: 230; figure: mux.time; options: mux.marks.time }
        AcPlot { objectName: "muxLines"; visible: !!mux.lines; width: parent.width; height: 190; figure: mux.lines; options: mux.marks.lines }
        SimGrid { objectName: "muxFolds"; width: parent.width; heads: root.v.heads; rows: root.v.table; least: 104 }
    }
    AcCard {
        visible: root.v.sounds
        width: root.width
        Title { text: "Escucharlo" }
        Flow {
            width: parent.width
            spacing: 8
            AcButton { objectName: "muxPlay:before"; small: true; text: "▶ Original"; Accessible.name: "Escuchar la original"; onClicked: mux.play("before") }
            AcButton { objectName: "muxPlay:after"; small: true; text: "▶ Muestreada"; Accessible.name: "Escuchar la muestreada"; onClicked: mux.play("after") }
            AcButton { objectName: "muxSave"; small: true; text: "Guardar la muestreada…"; onClicked: mux.save("after") }
        }
        Words { text: root.v.sameSound ? "Con esa f_m suenan igual." : "Con el mismo volumen: lo que cambia es la frecuencia." }
        WarnNote { objectName: "muxHeard"; visible: root.v.heard !== ""; width: parent.width; text: root.v.heard }
    }
    AcCard {
        width: root.width
        Title { text: "Paso a paso" }
        StepList { objectName: "muxSteps"; width: parent.width; rows: root.v.steps }
    }
    AcCard {
        visible: root.v.back.length > 0
        width: root.width
        Title { text: ({ many: "Recuperar una señal", tones: "Volver a t", band: "Filtros", turns: "En el receptor" })[root.v.mode] }
        PickStrip { visible: root.v.mode === "many" && root.v.rows.length > 1; width: Math.min(parent.width, bar.implicitWidth); bar.objectName: "muxRecover"; rows: root.v.rows.map((r, i) => ({ id: String(i), text: r.name })); now: String(root.v.pick); onChosen: id => mux.recover(Number(id)) }
        StepList { objectName: "muxBack"; width: parent.width; rows: root.v.back }
    }
    AcCard {
        visible: root.v.lines.length > 0 || root.v.linesError !== ""
        width: root.width
        Title { text: "Los tonos de prueba en la DFT" }
        Words { text: "El mismo tono entra por todas las señales. Un coseno de amplitud A deja picos de A·L/2; pasando por otro coseno, de A·L/4." }
        WarnNote { objectName: "muxLinesError"; visible: root.v.linesError !== ""; width: parent.width; text: root.v.linesError }
        AcPlot { objectName: "muxDft"; visible: !!mux.dft; width: parent.width; height: 200; figure: mux.dft }
        SimGrid { objectName: "muxPeaks"; visible: rows.length > 0; width: parent.width; heads: ["Señal", "F", "k", "Teoría", "|Y[k]|"]; rows: root.v.lines; least: 78 }
    }
    AcCard {
        visible: root.v.code !== ""
        width: root.width
        Title { text: "Para el ordenador" }
        MonoText { objectName: "muxCode"; width: parent.width; wrapMode: Text.WrapAnywhere; maximumLineCount: 18; elide: Text.ElideRight; text: root.v.code }
        AcButton { objectName: "muxCopy"; small: true; text: "Copiar"; onClicked: mux.copyCode() }
    }
    FoldCard {
        objectName: "muxChecks"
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
