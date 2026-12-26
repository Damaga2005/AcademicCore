// SPDX-License-Identifier: MIT
// Monte Carlo: tolerancias, histograma, lo que se sale y qué pieza manda.
import QtQuick

Column {
    id: root
    readonly property var d: sim.data
    readonly property bool ok: (d.bins ?? []).length > 0 && sim.view.error === ""
    spacing: 18
    AcCard {
        width: parent.width
        AcText { width: parent.width; elide: Text.ElideRight; text: "Monte Carlo · " + ((root.d.targets ?? []).find(t => t.id === root.d.target)?.text ?? ""); font.pixelSize: 15; font.weight: Font.DemiBold }
        Flow {
            width: parent.width
            spacing: 12
            SimPick { key: "target"; label: "qué se mide"; field: 230; rows: root.d.targets ?? []; current: root.d.target ?? ""; onPicked: id => sim.set("target", id) }
            Repeater { model: ["R", "C", "L"]; SimInput { required property string modelData; visible: (root.d.kinds ?? []).includes(modelData); key: "tol" + modelData; label: modelData + " ±"; unit: "%"; field: 50; value: sim.view.used["tol" + modelData] ?? sim.view.asked["tol" + modelData] ?? ""; onCommitted: text => sim.set("tol" + modelData, text) } }
            SimPick { key: "law"; label: "reparto"; field: 120; rows: [{"id": "uniform", "text": "Uniforme"}, {"id": "normal", "text": "Normal (3σ)"}]; current: root.d.law ?? ""; onPicked: id => sim.set("law", id) }
            SimInput { key: "n"; label: "muestras"; field: 60; value: sim.view.used.n ?? sim.view.asked.n ?? ""; onCommitted: text => sim.set("n", text) }
            AcButton { objectName: "another"; text: "↻ Otra semilla"; enabled: !sim.busy; onClicked: sim.another() }
        }
        SimBars { objectName: "histogram"; visible: root.ok; width: parent.width; bins: root.d.bins ?? []; nominal: root.d.nominal ?? 0; limits: root.d.limits ?? []; ends: root.d.ends ?? [] }
        SimKpis { width: parent.width; visible: root.ok; rows: root.d.kpi ?? [] }
    }
    AcCard {
        visible: root.ok
        width: parent.width
        AcCardHead { width: parent.width; title: "¿Cuántos cumplen?"; note: "Pon el margen que admites" }
        Flow {
            width: parent.width
            spacing: 12
            SimInput { key: "low"; label: "mínimo"; unit: root.d.unit ?? ""; value: sim.view.asked.low ?? ""; onCommitted: text => sim.set("low", text) }
            SimInput { key: "high"; label: "máximo"; unit: root.d.unit ?? ""; value: sim.view.asked.high ?? ""; onCommitted: text => sim.set("high", text) }
        }
    }
    AcCard {
        visible: root.ok && (root.d.share ?? []).length > 0
        width: parent.width
        AcCardHead { width: parent.width; title: "Qué pieza manda"; note: "Parte de la variación que pone cada una" }
        Repeater {
            model: root.d.share ?? []
            Item {
                id: row
                required property var modelData
                objectName: "share"
                width: parent.width
                height: 22
                AcText { width: 60; anchors.verticalCenter: parent.verticalCenter; text: row.modelData.name; font.pixelSize: 13; font.weight: Font.DemiBold; elide: Text.ElideRight }
                Rectangle { x: 68; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 134; height: 8; radius: 4; color: Theme.ground
                    Rectangle { width: Math.max(2, parent.width * row.modelData.part); height: 8; radius: 4; color: Theme.series[0] } }
                AcText { anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; text: row.modelData.text; font.pixelSize: 12; color: Theme.secondary }
            }
        }
        AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.tertiary; text: "Para mejorar el resultado, compra más precisa la primera de la lista." }
        SimPick { key: "versus"; visible: !!root.d.cloud; label: "cada muestra, según"; field: 80; rows: (root.d.cloud?.choices ?? []).map(c => ({"id": c, "text": c})); current: root.d.cloud?.ref ?? ""; onPicked: id => sim.set("versus", id) }
        AcPlot { objectName: "simPlot"; visible: !!root.d.cloud && !!sim.figure; width: parent.width; height: 300; figure: sim.figure }
        AcText { objectName: "cloudText"; visible: text !== ""; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.secondary; text: root.d.cloud?.text ?? "" }
    }
}
