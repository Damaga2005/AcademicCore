// SPDX-License-Identifier: MIT
// El filtro elegido: respuesta con la plantilla, pasos, polos y ceros, coeficientes, tonos, redondeo y código.
import QtQuick

Column {
    id: root
    readonly property var v: spec.view
    spacing: 18
    component Title: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 15; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
    component Words: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.secondary }
    AcCard {
        width: root.width
        Title { text: "Respuesta" }
        PickStrip { bar.small: true; bar.objectName: "specViews"; rows: root.v.views; now: root.v.view; onChosen: id => spec.showView(id) }
        AcPlot { objectName: "specPlot"; visible: !!spec.shown; width: parent.width; height: 300; figure: spec.shown; options: spec.marks.shown }
        Words { visible: root.v.view === "db" || root.v.view === "pass"; text: root.v.view === "db" ? "Desde el máximo de la banda de paso. La línea discontinua es la plantilla: por encima donde pasa y por debajo donde atenúa." : "La banda de paso tiene que quedar entre las dos líneas." }
    }
    AcCard {
        visible: root.v.tones.length > 0
        width: root.width
        Title { text: "Lo que les hace a los tonos" }
        SimGrid { objectName: "specTones"; width: parent.width; heads: ["Tono", "|H|", "En dB", "Fase", "Retardo"]; rows: root.v.tones; shares: [9, 9, 9, 8, 17] }
    }
    AcCard {
        width: root.width
        Title { text: "Paso a paso" }
        StepList { objectName: "specSteps"; width: parent.width; rows: root.v.steps }
    }
    AcCard {
        visible: !!spec.roots
        width: root.width
        Title { text: "Polos y ceros" }
        AcPlot { objectName: "specRoots"; width: Math.min(parent.width, 380); height: 380; figure: spec.roots; options: spec.marks.roots }
    }
    FoldCard {
        objectName: "specCoefficients"
        width: root.width
        heading: root.v.iir ? "Coeficientes, en secciones de segundo orden" : "Coeficientes h[n]"
        Words { width: root.width - 2 * Theme.card_x; visible: root.v.iir; text: "H(z) es el producto de (b₀ + b₁z⁻¹ + b₂z⁻²)/(1 + a₁z⁻¹ + a₂z⁻²). En secciones se pierden menos cifras que con un solo cociente." }
        SimGrid { width: root.width - 2 * Theme.card_x; heads: root.v.heads; rows: root.v.coefficients; least: 84 }
    }
    AcCard {
        width: root.width
        Title { text: "Con coeficientes redondeados" }
        SimGrid { objectName: "specBits"; width: parent.width; heads: ["Bits", "Rizado", "Atenúa", "¿Cumple?"]; rows: root.v.bits; shares: [5, 9, 9, 12]; least: 74 }
        Words { text: "Coma fija en complemento a dos" + (root.v.iir ? ", con cada sección a su escala. Aquí solo se redondean los coeficientes, no las cuentas." : ". Aquí solo se redondean los coeficientes, no las cuentas.") + " «Por 0,3 dB» es lo que falta para cumplir." }
    }
    AcCard {
        width: root.width
        Title { text: "Para el ordenador" }
        PickStrip { bar.small: true; bar.objectName: "specLanguages"; rows: root.v.languages; now: root.v.language; onChosen: id => spec.showCode(id) }
        MonoText { objectName: "specCode"; width: parent.width; wrapMode: Text.WrapAnywhere; maximumLineCount: 16; elide: Text.ElideRight; text: root.v.code }
        AcButton { objectName: "specCopy"; small: true; text: "Copiar todo"; onClicked: spec.copyCode() }
    }
    FoldCard {
        objectName: "specChecks"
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
