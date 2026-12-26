// SPDX-License-Identifier: MIT
// Barrido en continua de una fuente o una resistencia.
import QtQuick

AcCard {
    id: root
    readonly property var d: sim.data
    AcText { text: "Barrido de " + (root.d.ref ?? ""); font.pixelSize: 15; font.weight: Font.DemiBold }
    Flow {
        width: parent.width
        spacing: 12
        SimPick { key: "what"; label: "qué se barre"; field: 96; rows: (root.d.choices ?? []).map(c => ({"id": c, "text": c})); current: sim.view.used.what ?? ""; onPicked: id => sim.set("what", id) }
        SimInput { key: "from"; label: "de"; unit: root.d.unit ?? ""; value: sim.view.used.from ?? sim.view.asked.from ?? ""; onCommitted: text => sim.set("from", text) }
        SimInput { key: "to"; label: "a"; unit: root.d.unit ?? ""; value: sim.view.used.to ?? sim.view.asked.to ?? ""; onCommitted: text => sim.set("to", text) }
    }
    AcPlot { objectName: "simPlot"; visible: !!sim.figure; width: parent.width; height: 320; figure: sim.figure }
    SimKpis { width: parent.width; rows: root.d.kpi ?? [] }
}
