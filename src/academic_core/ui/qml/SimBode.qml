// SPDX-License-Identifier: MIT
// Respuesta en frecuencia: módulo, fase y cortes.
import QtQuick

AcCard {
    id: root
    readonly property var d: sim.data
    AcText { text: "Respuesta en frecuencia"; font.pixelSize: 15; font.weight: Font.DemiBold }
    Flow {
        width: parent.width
        spacing: 12
        SimPick { key: "entry"; label: "entrada"; field: 96; rows: (root.d.nodes ?? []).map(n => ({"id": n, "text": n})); current: sim.view.used.entry ?? ""; onPicked: id => sim.set("entry", id) }
        SimInput { key: "from"; label: "de"; unit: "Hz"; value: sim.view.used.from ?? sim.view.asked.from ?? ""; onCommitted: text => sim.set("from", text) }
        SimInput { key: "to"; label: "a"; unit: "Hz"; value: sim.view.used.to ?? sim.view.asked.to ?? ""; onCommitted: text => sim.set("to", text) }
        AcText { height: 32; verticalAlignment: Text.AlignVCenter; text: "salidas: las sondas"; font.pixelSize: 12; color: Theme.secondary }
    }
    AcText { visible: !!sim.figure; text: "Módulo |V(sonda) / V(" + (root.d.entry ?? "") + ")|"; font.pixelSize: 12; font.weight: Font.DemiBold; color: Theme.tertiary }
    AcPlot { objectName: "simPlot"; visible: !!sim.figure; width: parent.width; height: 280; figure: sim.figure }
    AcText { visible: !!sim.phase; text: "Fase"; font.pixelSize: 12; font.weight: Font.DemiBold; color: Theme.tertiary }
    AcPlot { objectName: "simPhase"; visible: !!sim.phase; width: parent.width; height: 220; figure: sim.phase }
    SimKpis { width: parent.width; rows: root.d.kpi ?? [] }
    SimReal { width: parent.width; said: "a partir de qué frecuencia deja de seguir al ideal" }
}
