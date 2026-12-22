// SPDX-License-Identifier: MIT
// Multímetro: qué se mide, dónde van las puntas y lo que marca, con lo del papel al lado.
import QtQuick
import QtQuick.Layouts

AcCard {
    id: root
    readonly property var m: lab.meter
    readonly property var nodes: lab.view.nodes.map(n => ({"id": n, "text": n === "0" ? "masa" : n}))
    AcCardHead { width: parent.width; title: "Multímetro"; note: root.m.long }
    Flow {
        width: parent.width
        spacing: 6
        Repeater { model: lab.modes; ToggleChip { required property var modelData; objectName: "mode:" + modelData.id; text: modelData.text; Accessible.name: modelData.long; on: root.m.mode === modelData.id; onClicked: lab.setMeter("mode", modelData.id) } }
    }
    Rectangle {
        width: parent.width
        height: face.implicitHeight + 28
        radius: 12
        color: Theme.scope_card
        Column {
            id: face
            x: 16; y: 14
            width: parent.width - 32
            spacing: 4
            AcText { width: parent.width; elide: Text.ElideRight; font.pixelSize: 12; color: Theme.scope_secondary; text: root.m.title || " " }
            MonoText { objectName: "reading"; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: root.m.error ? 14 : 32; font.weight: Font.DemiBold; color: Theme.scope_ink; text: root.m.error || root.m.shown || (root.m.ready ? "—" : "Midiendo…"); Accessible.role: Accessible.StaticText; Accessible.name: root.m.title + ": " + text }
            AcText { objectName: "bound"; visible: root.m.bound !== ""; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.scope_secondary; text: "Precisión del aparato: " + root.m.bound }
        }
    }
    Flow {
        width: parent.width
        spacing: 12
        SimPick { visible: root.m.current; key: "part"; label: "en serie con"; field: 110; current: root.m.part; rows: root.m.parts.map(p => ({"id": p, "text": p})); onPicked: id => lab.setMeter("part", id) }
        SimPick { visible: root.m.passive; key: "loose"; label: "medir"; field: 190; current: root.m.part; rows: [{"id": "", "text": "Entre las dos puntas"}].concat(root.m.parts.map(p => ({"id": p, "text": p + ", suelta"}))); onPicked: id => lab.setMeter("loose", id) }
        SimPick { visible: root.m.part === ""; key: "red"; label: "roja"; field: 100; tint: Theme.error_ink; current: root.m.red; rows: root.nodes; onPicked: id => lab.setMeter("red", id) }
        SimPick { visible: root.m.part === ""; key: "black"; label: "negra"; field: 100; current: root.m.black; rows: root.nodes; onPicked: id => lab.setMeter("black", id) }
        AcButton { objectName: "swap"; visible: root.m.part === ""; small: true; text: "⇄"; Accessible.name: "Cambiar las puntas"; onClicked: lab.swapTips() }
    }
    SimKpis {
        objectName: "paper"
        visible: root.m.expected !== "" && !root.m.error
        width: parent.width
        rows: [{"name": "En el papel", "value": root.m.expected, "note": ""}].concat(root.m.off ? [{"name": "Diferencia", "value": root.m.off, "note": ""}] : [])
    }
    AcText { objectName: "meterNote"; visible: root.m.note !== "" && !root.m.error; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.secondary; text: root.m.note }
    AcText { visible: root.m.passive && root.m.part === ""; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.secondary; text: "Se mide con las fuentes apagadas y lo que haya en paralelo también cuenta. Para el valor de una sola pieza, mídela suelta." }
    Flow {
        width: parent.width
        spacing: 8
        AcButton { objectName: "explain"; small: true; text: "¿De dónde sale la diferencia?"; enabled: root.m.ready && !root.m.error; onClicked: lab.explain(0) }
        AcButton { objectName: "solve"; visible: root.m.ask !== ""; small: true; text: "Resolverlo paso a paso ›"; onClicked: lab.solve() }
    }
}
