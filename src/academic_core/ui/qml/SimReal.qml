// SPDX-License-Identifier: MIT
// Un op-amp de verdad en lugar del ideal: cuál es, sus datos y lo que cambia. `said`: qué se gana con ponerlo.
import QtQuick

Column {
    id: root
    readonly property var d: sim.data
    readonly property var r: d.real
    property string said
    visible: d.amps ?? false
    spacing: 10
    Row {
        width: parent.width
        spacing: 8
        AcSwitch { objectName: "simReal"; anchors.verticalCenter: parent.verticalCenter; text: "Con un op-amp de verdad"; on: !!root.r; onClicked: sim.set("real", root.r ? "" : "1") }
        AcText { width: parent.width - 44; wrapMode: Text.WordWrap; anchors.verticalCenter: parent.verticalCenter; font.pixelSize: 12; color: Theme.secondary; text: "Con un op-amp de verdad: " + root.said }
    }
    Column {
        visible: !!root.r
        width: parent.width
        spacing: 10
        Flow {
            width: parent.width
            spacing: 12
            SimPick { key: "amp"; label: "op-amp"; field: 110; rows: root.r?.choices ?? []; current: root.r?.amp ?? ""; onPicked: id => sim.set("amp", id) }
            Repeater { model: root.r?.fields ?? []; SimInput { required property var modelData; label: modelData.name; unit: modelData.unit; key: modelData.id; value: sim.view.used[modelData.id] ?? sim.view.asked[modelData.id] ?? ""; onCommitted: text => sim.set(modelData.id, text) } }
        }
        SimGrid { objectName: "realTable"; visible: rows.length > 0; width: parent.width; least: 92; heads: root.r?.table?.heads ?? []; rows: root.r?.table?.rows ?? []; shares: heads.map(() => 10) }
        SimKpis { objectName: "realLimits"; visible: rows.length > 0; width: parent.width; rows: root.r?.limits ?? [] }
        SimKpis { visible: rows.length > 0; width: parent.width; rows: root.r?.kpi ?? [] }
        Repeater { model: root.r?.notes ?? []; AcText { required property string modelData; objectName: "realNote"; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.secondary; text: modelData } }
    }
}
