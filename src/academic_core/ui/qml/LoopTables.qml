// SPDX-License-Identifier: MIT
// Las cuentas del lazo: polos, Routh, errores, la versión para un micro y las comprobaciones.
import QtQuick

Column {
    id: root
    readonly property var v: loop.view
    spacing: 18
    component Words: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.secondary }
    component Title: AcText { font.pixelSize: 15; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
    AcCard {
        width: root.width
        Title { text: "Polos del lazo cerrado" }
        SimGrid { objectName: "loopPoles"; width: parent.width; heads: ["Polo (rad/s)", "ω_n", "ζ", "τ"]; rows: root.v.poles; shares: [16, 11, 8, 10] }
        Title { text: "Tabla de Routh de 1 + L(s)" }
        SimGrid { objectName: "loopRouth"; width: parent.width; heads: ["Potencia"].concat(root.v.routh.length ? root.v.routh[0].slice(1).map(() => "") : []); rows: root.v.routh; shares: heads.map(() => 10) }
        Words { text: "Polinomio mónico, con s en rad/s. Cada cambio de signo en la primera columna de números es un polo a la derecha. Una potencia con ′ es la fila que sustituye a otra de ceros." }
    }
    AcCard {
        visible: root.v.errors.length > 0
        width: root.width
        Title { text: "En régimen permanente" }
        SimGrid { objectName: "loopErrors"; width: parent.width; heads: ["Entrada de valor 1", "Constante", "Queda"]; rows: root.v.errors; shares: [16, 10, 11] }
        Words { text: "Ante una entrada, referencia menos salida. Ante una perturbación, lo que se mueve la salida." }
    }
    AcCard {
        objectName: "loopDigital"
        width: root.width
        Title { text: "En un micro" }
        Words { visible: root.v.digital.kpi.length === 0 && root.v.digital.error === ""; text: "Pon el periodo de muestreo T_s y sale la ecuación que hay que programar y si el lazo la aguanta." }
        WarnNote { visible: root.v.digital.error !== ""; text: root.v.digital.error }
        SimKpis { visible: root.v.digital.kpi.length > 0; width: parent.width; rows: root.v.digital.kpi }
        MonoText { objectName: "loopRecursion"; visible: root.v.digital.recursion !== ""; width: parent.width; wrapMode: Text.Wrap; text: root.v.digital.recursion }
        AcButton { objectName: "loopCopy"; visible: root.v.digital.recursion !== ""; small: true; text: "Copiar la ecuación"; onClicked: loop.copyRecursion() }
        Words { visible: root.v.digital.note !== ""; text: root.v.digital.note }
    }
    FoldCard {
        objectName: "loopChecks"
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
