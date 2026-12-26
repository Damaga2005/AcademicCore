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
    Row {
        visible: root.d.classy ?? false
        width: parent.width
        spacing: 8
        AcSwitch { objectName: "simModel"; anchors.verticalCenter: parent.verticalCenter; text: "Comparar con el modelo de clase"; on: !!root.d.model; onClicked: sim.set("model", root.d.model ? "" : "1") }
        AcText { width: parent.width - 44; wrapMode: Text.WordWrap; anchors.verticalCenter: parent.verticalCenter; font.pixelSize: 12; color: Theme.secondary; text: "Comparar con el modelo de clase (V_BE = 0,7 V y β): la salida por tramos y los niveles lógicos" }
    }
    Row {
        visible: root.d.zoned ?? false
        width: parent.width
        spacing: 8
        AcSwitch { objectName: "simZones"; anchors.verticalCenter: parent.verticalCenter; text: "En qué zona está cada pieza"; on: !!root.d.zones; onClicked: sim.set("zones", root.d.zones ? "" : "1") }
        AcText { width: parent.width - 44; wrapMode: Text.WordWrap; anchors.verticalCenter: parent.verticalCenter; font.pixelSize: 12; color: Theme.secondary; text: "En qué zona está cada diodo y transistor según lo que vale la fuente" }
    }
    Column {
        visible: !!root.d.zones
        width: parent.width
        spacing: 8
        Flow {
            visible: !root.d.model
            width: parent.width
            spacing: 12
            Repeater { model: root.d.zones?.fields ?? []; SimInput { required property var modelData; label: modelData.name; unit: modelData.unit; key: modelData.id; value: sim.view.used[modelData.id] ?? sim.view.asked[modelData.id] ?? ""; onCommitted: text => sim.set(key, text) } }
        }
        AcText { visible: text !== "" && !root.d.model; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.secondary; text: root.d.zones?.beta ?? "" }
        SimGrid { objectName: "zoneTable"; width: parent.width; least: 84; heads: root.d.zones?.heads ?? []; rows: root.d.zones?.rows ?? []; shares: heads.map((h, i) => i ? 10 : 16) }
        AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.secondary; text: root.d.zones?.note ?? "" }
    }
    Column {
        visible: !!root.d.model
        width: parent.width
        spacing: 10
        Flow {
            width: parent.width
            spacing: 12
            Repeater { model: root.d.model?.fields ?? []; SimInput { required property var modelData; label: modelData.name; unit: modelData.unit; key: modelData.id; value: sim.view.used[modelData.id] ?? sim.view.asked[modelData.id] ?? ""; onCommitted: text => sim.set(key, text) } }
        }
        AcText { visible: text !== ""; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.secondary; text: root.d.model?.beta ?? "" }
        SimKpis { width: parent.width; rows: root.d.model?.kpi ?? [] }
        AcButton { objectName: "simFan"; visible: (root.d.model?.gate ?? false) && !sim.view.asked.fan; small: true; text: "¿A cuántas puertas iguales puede alimentar?"; width: Math.min(implicitWidth, parent.width); onClicked: sim.set("fan", "1") }
        Repeater {
            model: root.d.model?.tables ?? []
            Column {
                required property var modelData
                width: parent.width
                spacing: 4
                AcText { width: parent.width; font.pixelSize: 12; color: Theme.secondary; text: modelData.title }
                SimGrid { width: parent.width; least: 170; heads: modelData.heads; rows: modelData.rows; shares: [10, 16, 12] }
            }
        }
    }
}
