// SPDX-License-Identifier: MIT
// La transformada, los coeficientes y su gráfica.
import QtQuick

Column {
    id: root
    readonly property var v: fou.view
    spacing: 18
    component Title: AcText { font.pixelSize: 15; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
    AcCard {
        width: root.width
        Title { text: root.v.periodic ? "Coeficientes a_k" : "Transformada X(f)" }
        StepList { objectName: "fouTransform"; width: parent.width; rows: root.v.transform }
        StepList { objectName: "fouSeries"; visible: rows.length > 0; width: parent.width; rows: root.v.series }
        SimGrid { objectName: "fouTable"; visible: root.v.table.length > 0; width: parent.width; heads: ["k", "f (" + root.v.frequency + ")", "|a_k|", "Fase", "a_k", "Potencia hasta k"]; rows: root.v.table; shares: [2, 3, 4, 4, 6, 5]; least: 62 }
    }
    AcCard {
        width: root.width
        Title { text: "Espectro" }
        PickStrip { width: Math.min(parent.width, 420); bar.small: true; bar.objectName: "fouViews"; rows: root.v.views; now: root.v.view; onChosen: id => fou.showView(id) }
        AcPlot { objectName: "fouSpectrumPlot"; visible: !!fou.spectrum; width: parent.width; height: 280; figure: fou.spectrum; options: fou.marks.spectrum }
    }
}
