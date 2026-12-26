// SPDX-License-Identifier: MIT
// Osciloscopio de dos canales, con los mandos del de verdad.
import QtQuick
import QtQuick.Layouts

Rectangle {
    id: root
    readonly property var s: lab.scope
    readonly property var nodes: lab.view.nodes.filter(n => n !== "0").map(n => ({"id": n, "text": n}))
    implicitHeight: inside.implicitHeight + 36
    radius: 14
    color: Theme.scope_card
    border.color: Theme.scope_hairline
    component Label: AcText { font.pixelSize: 12; font.weight: Font.DemiBold; color: Theme.scope_secondary }
    // mando con − y +: `value` es lo que se lee; al escribir se manda tal cual
    component Knob: Row {
        id: knob
        property string key
        property string label
        property string value
        property bool nudge: false  // la posición va a medias divisiones, no de 1-2-5
        spacing: 4
        function move(way) { if (nudge) lab.shift(key, way); else lab.turnKnob(key, way) }
        AcText { anchors.verticalCenter: parent.verticalCenter; rightPadding: 2; text: knob.label; font.pixelSize: 12; color: Theme.scope_secondary }
        AcButton { objectName: "less:" + knob.key; small: true; anchors.verticalCenter: parent.verticalCenter; text: "−"; Accessible.name: knob.label + ": menos"; onClicked: knob.move(-1) }
        CommitField { objectName: "sim:" + knob.key; anchors.verticalCenter: parent.verticalCenter; width: knob.nudge ? 44 : 70; height: 34; horizontalAlignment: Text.AlignHCenter; name: knob.label; value: knob.value; onCommitted: text => lab.setKnob(knob.key, text) }
        AcButton { objectName: "more:" + knob.key; small: true; anchors.verticalCenter: parent.verticalCenter; text: "+"; Accessible.name: knob.label + ": más"; onClicked: knob.move(1) }
    }
    Column {
        id: inside
        x: 20; y: 18
        width: parent.width - 40
        spacing: 12
        GridLayout {
            width: parent.width
            columns: width >= 560 ? 2 : 1
            rowSpacing: 6
            AcText { objectName: "scopeTitle"; Layout.fillWidth: true; wrapMode: Text.WordWrap; font.pixelSize: 15; font.weight: Font.DemiBold; color: Theme.scope_ink; text: "Osciloscopio" + (root.s.time ? " · " + root.s.time : "") }
            Row {
                spacing: 6
                AcButton { objectName: "autoset"; small: true; text: "Autoajuste"; Accessible.description: "Pone los mandos para que se vea bien la señal"; onClicked: lab.autoset() }
                AcButton { objectName: "recordScope"; small: true; text: "Anotar"; Accessible.name: "Anotar lo que se ve en el osciloscopio"; enabled: root.s.traces.length > 0; onClicked: lab.recordScope() }
            }
        }
        LabScreen { objectName: "labScreen"; width: parent.width; height: Math.max(200, Math.min(380, width * 0.56)); shot: root.s }
        Flow {
            width: parent.width
            spacing: 14
            Repeater { model: root.s.traces; AcText { required property var modelData; text: modelData.name + "   " + modelData.scale; font.pixelSize: 12; font.weight: Font.DemiBold; color: Theme.scope_series[({"1": 4, "2": 0, "m": 1})[modelData.id]] } }
            AcText { objectName: "phase"; visible: root.s.phase !== ""; text: root.s.phase; font.pixelSize: 12; color: Theme.scope_ink }
        }
        Repeater { model: root.s.notes; AcText { required property string modelData; objectName: "scopeNote"; width: inside.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.scope_secondary; text: modelData } }
        Flow {
            width: parent.width
            spacing: 12
            Knob { key: "tdiv"; label: "Tiempo/div"; value: root.s.tdivText }
            SimPick { key: "probe"; label: "sonda"; field: 90; tint: Theme.scope_secondary; current: root.s.probe; rows: [{"id": "x1", "text": "×1"}, {"id": "x10", "text": "×10"}]; onPicked: id => lab.setScope("probe", id) }
            SimPick { key: "math"; label: "cálculo"; field: 120; tint: Theme.scope_secondary; enabled: root.s.two !== ""; current: root.s.math; rows: [{"id": "", "text": "Ninguno"}, {"id": "-", "text": "CH1 − CH2"}, {"id": "+", "text": "CH1 + CH2"}]; onPicked: id => lab.setKnob("math", id) }
        }
        Repeater {
            model: ["1", "2"]
            Flow {
                id: channel
                required property string modelData
                readonly property bool on: modelData === "1" || root.s.two !== ""
                width: inside.width
                spacing: 12
                SimPick { key: channel.modelData === "1" ? "one" : "two"; label: "CH" + channel.modelData + " en"; field: 84; tint: Theme.scope_series[channel.modelData === "1" ? 4 : 0]; current: channel.modelData === "1" ? root.s.one : root.s.two || "-"
                    rows: root.nodes.concat(channel.modelData === "2" ? [{"id": "-", "text": "Apagado"}] : []); onPicked: id => lab.setScope(key, id) }
                Knob { visible: channel.on; key: "vdiv" + channel.modelData; label: "V/div"; value: channel.modelData === "1" ? root.s.vdiv1Text : root.s.vdiv2Text }
                Knob { visible: channel.on; nudge: true; key: "pos" + channel.modelData; label: "posición"; value: root.s.used["pos" + channel.modelData] ?? "" }
                SimPick { visible: channel.on; key: "coupling" + channel.modelData; label: "acoplo"; field: 80; tint: Theme.scope_secondary; current: channel.modelData === "1" ? root.s.coupling1 : root.s.coupling2; rows: [{"id": "dc", "text": "DC"}, {"id": "ac", "text": "AC"}]; onPicked: id => lab.setKnob(key, id) }
            }
        }
        Flow {
            objectName: "trigger"
            visible: root.s.repeats
            width: parent.width
            spacing: 12
            SimPick { key: "source"; label: "disparo"; field: 90; tint: Theme.scope_secondary; current: root.s.used.source ?? "1"; rows: root.s.traces.map(t => ({"id": t.id, "text": t.id === "m" ? "Cálculo" : "CH" + t.id})); onPicked: id => lab.setKnob("source", id) }
            SimPick { key: "slope"; label: "flanco"; field: 110; tint: Theme.scope_secondary; current: root.s.used.slope ?? "up"; rows: [{"id": "up", "text": "Subida ↗"}, {"id": "down", "text": "Bajada ↘"}]; onPicked: id => lab.setKnob("slope", id) }
            SimInput { key: "level"; label: "nivel"; tint: Theme.scope_secondary; value: root.s.levelText; onCommitted: text => lab.setKnob("level", text) }
        }
        Column {
            visible: !!root.s.cursors
            width: parent.width
            spacing: 6
            Flow {
                width: parent.width
                spacing: 12
                SimInput { key: "a"; label: "Cursor A"; unit: "s"; tint: Theme.scope_secondary; value: root.s.cursors?.textA ?? ""; onCommitted: text => lab.setKnob("a", text) }
                SimInput { key: "b"; label: "B"; unit: "s"; tint: Theme.scope_secondary; value: root.s.cursors?.textB ?? ""; onCommitted: text => lab.setKnob("b", text) }
                AcText { objectName: "between"; height: 32; verticalAlignment: Text.AlignVCenter; font.pixelSize: 13; color: Theme.scope_ink; text: root.s.cursors ? "Δt = " + root.s.cursors.dt + "   ·   1/Δt = " + root.s.cursors.f : "" }
            }
            SimGrid { objectName: "labCursors"; width: parent.width; ink: Theme.scope_ink; faint: Theme.scope_secondary; rule: Theme.scope_hairline; least: 66; heads: ["", "en A", "en B", "B − A"]; rows: (root.s.cursors?.rows ?? []).map(r => [r.name, r.a, r.b, r.delta]) }
        }
        SimGrid {
            objectName: "labMeasures"
            visible: rows.length > 0
            width: parent.width
            ink: Theme.scope_ink; faint: Theme.scope_secondary; rule: Theme.scope_hairline
            heads: ["Medidas"].concat((root.s.measures[0]?.cells ?? []).map(c => c.label))
            rows: root.s.measures.map(m => [m.name].concat(m.cells.map(c => c.value)))
            least: 86
        }
        AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 11; color: Theme.scope_secondary; text: "La pinza de masa va siempre a la masa del circuito. Para ver la tensión entre dos nodos, pon un canal en cada uno y usa CH1 − CH2." }
    }
}
