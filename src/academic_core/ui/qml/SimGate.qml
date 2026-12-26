// SPDX-License-Identifier: MIT
// Tabla de verdad: el circuito resuelto con cada combinación de entradas y qué puerta es.
import QtQuick

AcCard {
    id: root
    readonly property var d: sim.data
    readonly property var u: sim.view.used
    readonly property var a: sim.view.asked
    AcText { objectName: "gateName"; width: parent.width; wrapMode: Text.WordWrap; text: root.d.verdict ?? ""; font.pixelSize: 17; font.weight: Font.DemiBold }
    AcText { objectName: "gateFormula"; visible: text !== ""; width: parent.width; wrapMode: Text.WordWrap; text: root.d.formula ?? ""; font.pixelSize: 15; color: Theme.secondary }
    Flow {
        width: parent.width
        spacing: 12
        SimInput { key: "inputs"; field: 120; label: "entradas"; value: root.a.inputs ?? root.u.inputs ?? ""; onCommitted: text => sim.set("inputs", text) }
        SimPick { key: "out"; label: "salida"; field: 90; rows: (root.d.outs ?? []).map(n => ({"id": n, "text": n})); current: root.u.out ?? ""; onPicked: id => sim.set("out", id) }
        SimInput { key: "low"; label: "un 0 son"; unit: "V"; value: root.a.low ?? root.u.low ?? ""; onCommitted: text => sim.set("low", text) }
        SimInput { key: "high"; label: "un 1 son"; unit: "V"; value: root.a.high ?? root.u.high ?? ""; onCommitted: text => sim.set("high", text) }
        SimInput { key: "limit"; label: "sale un 1 desde"; unit: "V"; value: root.a.limit ?? ""; onCommitted: text => sim.set("limit", text) }
        Repeater { model: root.d.fields ?? []; SimInput { required property var modelData; label: modelData.name; unit: modelData.unit; key: modelData.id; value: root.a[modelData.id] ?? root.u[modelData.id] ?? ""; onCommitted: text => sim.set(key, text) } }
    }
    AcText { visible: text !== ""; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.secondary; text: root.d.beta ?? "" }
    SimGrid { objectName: "gateTable"; width: parent.width; least: 56; heads: root.d.heads ?? []; rows: root.d.rows ?? []; shares: heads.map(h => 10) }
    SimKpis { width: parent.width; rows: root.d.kpi ?? [] }
}
