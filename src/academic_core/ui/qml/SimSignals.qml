// SPDX-License-Identifier: MIT
// Generador de señales: una línea por fuente con su forma, amplitud, nivel, frecuencia y ciclo.
import QtQuick

Column {
    id: root
    property var rows: []
    signal edited(string ref, string key, string value)
    spacing: 10
    Repeater {
        model: root.rows.length  // por posición: al escribir no se pierde el foco
        Flow {
            id: gen
            required property int index
            readonly property var s: root.rows[index] ?? {"ref": "", "shape": "", "unit": "", "text": "", "amplitude": "", "offset": "", "freq": "", "duty": ""}
            readonly property bool wavy: ["sine", "square", "triangle"].includes(s.shape)
            width: parent.width
            spacing: 12
            AcText { height: 34; width: 46; verticalAlignment: Text.AlignVCenter; text: gen.s.ref; font.pixelSize: 13; font.weight: Font.DemiBold; elide: Text.ElideRight }
            SimPick { key: "shape:" + gen.s.ref; field: 130; current: gen.s.shape
                rows: (gen.s.text.includes("(") ? [{"id": "written", "text": "La de la netlist"}] : []).concat([{"id": "dc", "text": "Continua"}, {"id": "sine", "text": "Senoidal"}, {"id": "square", "text": "Cuadrada"}, {"id": "triangle", "text": "Triangular"}])
                onPicked: id => root.edited(gen.s.ref, "shape", id === "written" ? "" : id) }
            SimInput { visible: gen.wavy; key: "amplitude:" + gen.s.ref; label: "amplitud"; unit: gen.s.unit; value: gen.s.amplitude; onCommitted: text => root.edited(gen.s.ref, "amplitude", text) }
            SimInput { visible: gen.s.shape !== "written"; key: "offset:" + gen.s.ref; label: gen.wavy ? "nivel medio" : "valor"; unit: gen.s.unit; value: gen.s.offset; onCommitted: text => root.edited(gen.s.ref, "offset", text) }
            SimInput { visible: gen.wavy; key: "freq:" + gen.s.ref; label: "frecuencia"; unit: "Hz"; value: gen.s.freq; onCommitted: text => root.edited(gen.s.ref, "freq", text) }
            SimInput { visible: gen.s.shape === "square"; key: "duty:" + gen.s.ref; label: "ciclo"; unit: "%"; field: 54; value: gen.s.duty; onCommitted: text => root.edited(gen.s.ref, "duty", text) }
            MonoText { visible: gen.s.shape === "written"; height: 34; verticalAlignment: Text.AlignVCenter; text: gen.s.text; elide: Text.ElideRight; width: Math.min(implicitWidth, gen.width - 200) }
        }
    }
}
