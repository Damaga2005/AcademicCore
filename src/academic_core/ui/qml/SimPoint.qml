// SPDX-License-Identifier: MIT
// Punto de trabajo: tensiones sobre el esquema y la tabla de elementos.
import QtQuick

Column {
    id: root
    readonly property var d: sim.data
    spacing: 18
    AcCard {
        width: parent.width
        AcCardHead { width: parent.width; title: "Tensiones sobre el esquema" }
        Flow {
            width: parent.width
            spacing: 6
            Repeater { model: root.d.checks ?? []; AcPill { required property var modelData; objectName: "simCheck"; tone: modelData.ok ? "ok" : "bad"; text: (modelData.ok ? "✓ " : "✗ ") + modelData.text; Accessible.role: Accessible.StaticText; Accessible.name: text + ". " + modelData.tip } }
        }
        SimSheet { objectName: "simSheet"; visible: sim.sheet.drawn; width: parent.width; box: sim.sheet }
        Flow { visible: !sim.sheet.drawn; width: parent.width; spacing: 12; Repeater { model: Object.keys(root.d.volts ?? {}); AcText { required property string modelData; text: "V(" + modelData + ") = " + root.d.volts[modelData]; font.pixelSize: 13 } } }
    }
    AcCard {
        width: parent.width
        SimGrid {
            objectName: "simTable"
            width: parent.width
            heads: ["Elemento", "Entre", "V", "I", "P absorbida", ""]
            shares: [9, 13, 10, 10, 11, 9]
            rows: (root.d.rows ?? []).map(r => [r.ref, r.nodes, r.v, r.i, r.p, r.gives ? "entrega" : r.region])
        }
        AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.tertiary; text: "V e I van del primer nodo al segundo. Una potencia negativa la entrega el elemento." }
    }
    AcCard {
        visible: root.d.amps ?? false
        width: parent.width
        SimReal { width: parent.width; said: "hasta dónde llega la salida y cuánto se equivoca" }
    }
}
