// SPDX-License-Identifier: MIT
import QtQuick

ScreenForm {
    bridge: maneuver
    source: "maneuver"
    intro: "Transferencia de Hohmann entre dos órbitas circulares, cambio de plano y ecuación del cohete."
    fields: ({ h1: h1, h2: h2, di: di, isp: isp, m0: m0, mf: mf, rb: rb })
    initial: "LEO → GEO"
    inputs: [
        AcField { id: h1; width: 150; label: "Altitud inicial (km)" },
        AcField { id: h2; width: 150; label: "Altitud final (km)" },
        AcField { id: di; width: 150; label: "Cambio de plano Δi (°)" },
        AcField { id: rb; width: 200; label: "Bielíptica: apogeo intermedio (km)" },
        AcField { id: isp; width: 150; label: "Impulso específico (s)"; text: "320" },
        AcField { id: m0; width: 150; label: "Masa inicial m₀ (kg)"; text: "2000" },
        AcField { id: mf; width: 150; label: "Masa final (kg, opcional)" }
    ]
    AcCard {
        width: parent.width
        title: "Dibujo"
        AcPlot { width: parent.width; height: 340; figure: maneuver.figure; options: ({ equal: true, axes: false, fill: [0] }) }
    }
}
