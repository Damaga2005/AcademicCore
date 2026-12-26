// SPDX-License-Identifier: MIT
// Lo que se puede elegir en el modo de «Transformar» que se ve. Vacío: lo que propone el programa.
import QtQuick

AcCard {
    id: root
    objectName: "turnChoices"
    readonly property var c: turn.view.choices
    readonly property var a: turn.view.asked
    readonly property bool any: Object.keys(c).some(k => c[k] === true || (c[k]?.length ?? 0) > 0)
    readonly property var nodes: (c.nodes ?? []).map(n => ({"id": n, "text": n === "0" ? "masa (0)" : n}))
    visible: any
    component Label: AcText { font.pixelSize: 12; font.weight: Font.DemiBold; color: Theme.tertiary }
    component Hint: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.tertiary }
    component Node: SimPick { rows: root.nodes; field: 96; current: root.a[key] ?? ""; onPicked: id => turn.set(key, id) }

    Label { text: "Datos" }
    Flow {
        visible: root.c.port === true
        width: parent.width
        spacing: 10
        Node { label: "Bornes"; key: "a" }
        Node { label: "y"; key: "b" }
    }
    Column {
        visible: root.c.ports === true
        width: parent.width
        spacing: 8
        Flow { width: parent.width; spacing: 10; Node { label: "Entrada"; key: "a1" } Node { label: "y"; key: "b1" } }
        Flow { width: parent.width; spacing: 10; Node { label: "Salida"; key: "a2" } Node { label: "y"; key: "b2" } }
        SimPick { label: "Parámetros"; key: "family"; field: 190; rows: root.c.families ?? []; current: root.a.family ?? ""; onPicked: id => turn.set("family", id) }
    }
    SimInput { visible: root.c.f === true; label: "Frecuencia"; unit: "Hz"; key: "f"; value: root.a.f ?? ""; onCommitted: text => turn.set("f", text) }
    Hint { visible: root.c.dc === true; text: "Sin frecuencia, el equivalente es el de continua." }
    SimInput { visible: root.c.load === true; label: "Carga de prueba"; unit: "Ω"; key: "load"; value: root.a.load ?? ""; onCommitted: text => turn.set("load", text) }
    Column {
        visible: (root.c.initial ?? []).length > 0
        width: parent.width
        spacing: 8
        AcText { font.pixelSize: 12; color: Theme.secondary; text: "Justo antes de t = 0" }
        Repeater { model: root.c.initial ?? []; SimInput { required property var modelData; label: modelData.ref; unit: modelData.unit; key: "initial:" + modelData.ref; value: root.a.initial?.[modelData.ref] ?? ""; onCommitted: text => turn.set(key, text) } }
    }
    Column {
        visible: root.c.bjt === true
        width: parent.width
        spacing: 8
        SimPick { label: "Modelo del BJT"; key: "model"; field: 150; rows: [{"id": "pi", "text": "Híbrido-π"}, {"id": "T", "text": "En T"}]; current: root.a.model ?? ""; onPicked: id => turn.set("model", id) }
        SimInput { label: "Tensión de Early VA"; unit: "V"; key: "early"; value: root.a.early ?? ""; onCommitted: text => turn.set("early", text) }
        Hint { text: "Sin VA, el transistor no tiene ro." }
    }
    Column {
        visible: (root.c.caps ?? []).length > 0
        width: parent.width
        spacing: 6
        AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.secondary; text: "Condensadores pequeños, que a media banda quedan abiertos" }
        Flow { width: parent.width; spacing: 6; Repeater { model: root.c.caps ?? []; ToggleChip { required property string modelData; objectName: "open:" + modelData; text: modelData; on: (root.a.open ?? []).includes(modelData); onClicked: turn.toggleOpen(modelData) } } }
    }
    ToggleChip { objectName: "join"; visible: root.c.join === true; text: "Juntar resistencias"; on: root.a.join === "1"; onClicked: turn.set("join", on ? "" : "1") }
    Column {
        visible: (root.c.states ?? []).length > 0
        width: parent.width
        spacing: 8
        SimPick { label: "Al conducir"; key: "ideal"; field: 170; rows: [{"id": "1", "text": "Ideal (0 V)"}, {"id": "0", "text": "Caída de 0,7 V"}]; current: root.a.ideal ?? "1"; onPicked: id => turn.set("ideal", id) }
        Repeater {
            model: root.c.states ?? []
            SimPick {
                required property string modelData
                label: modelData
                key: "states:" + modelData
                field: 190
                rows: [{"id": "", "text": "Que lo busque"}, {"id": root.a.ideal === "0" ? "Vγ" : "ON", "text": "Conduce"}, {"id": "OFF", "text": "Cortado"}]
                current: root.a.chosen?.[modelData] ?? ""
                onPicked: id => turn.set(key, id)
            }
        }
    }
    Column {
        visible: (root.c.pieces ?? []).length > 0
        width: parent.width
        spacing: 8
        Repeater { model: root.c.numbers ?? []; SimInput { required property var modelData; label: modelData.name; unit: modelData.unit; key: modelData.id; value: root.a[modelData.id] ?? ""; onCommitted: text => turn.set(key, text) } }
        Hint { visible: text !== ""; text: root.c.beta ?? "" }
        AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.secondary; text: "Supón tú el estado y mira si se cumple" }
        Repeater {
            model: root.c.pieces ?? []
            SimPick { required property var modelData; label: modelData.ref; key: "states:" + modelData.ref; field: 190; rows: modelData.rows; current: root.a.chosen?.[modelData.ref] ?? ""; onPicked: id => turn.set(key, id) }
        }
    }
    AcButton { objectName: "turnUsual"; visible: turn.view.touched; small: true; text: "Valores propuestos"; onClicked: turn.usual() }
}
