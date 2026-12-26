// SPDX-License-Identifier: MIT
// Una carta ASM: un dibujo por estado, con el camino del ciclo marcado (`at`, el estado; `comb`, la entrada).
import QtQuick
import AcademicCore 1.0

Flickable {
    id: charts
    property var plots: []
    property string part: "statesAsm:"
    property string at: ""
    property int comb: -1
    height: flow.implicitHeight
    contentWidth: flow.width
    interactive: contentWidth > width
    flickableDirection: Flickable.HorizontalFlick
    clip: true
    Flow {
        id: flow
        width: Math.max(charts.width, ...charts.plots.map(p => 106 * p.wide + 8))
        spacing: 14
        Repeater {
            model: charts.plots
            AsmItem {
                required property var modelData
                objectName: charts.part + modelData.name
                width: implicitWidth; height: implicitHeight
                plot: modelData
                comb: modelData.name === charts.at ? charts.comb : -1
                family: Theme.font
                colors: ({ "ink": Theme.ink, "line": Theme.secondary, "card": Theme.card, "soft": Theme.accent_soft, "hot": Theme.accent_text })
                Accessible.role: Accessible.Graphic
                Accessible.name: modelData.said
            }
        }
    }
}
