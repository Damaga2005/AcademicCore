// SPDX-License-Identifier: MIT
// Paramétrico: el mismo análisis con varios valores de una pieza, y buscar el valor que hace falta.
import QtQuick

Column {
    id: root
    readonly property var d: sim.data
    readonly property bool ready: d.kind === "par" && d.ref !== undefined
    readonly property bool ok: ready && sim.view.error === "" && (d.rows ?? []).length > 0
    spacing: 18
    AcCard {
        width: parent.width
        AcText { text: "Paramétrico (.step)"; font.pixelSize: 15; font.weight: Font.DemiBold }
        Flow {
            width: parent.width
            spacing: 12
            SimPick { key: "what"; label: "pieza"; field: 130; rows: (root.d.choices ?? []).map(c => ({"id": c, "text": c === "TEMP" ? "Temperatura" : c})); current: sim.view.used.what ?? root.d.ref ?? ""; onPicked: id => sim.set("what", id) }
            SimInput { key: "values"; label: "valores"; unit: root.d.unit ?? ""; field: Math.min(190, root.width - 130); value: sim.view.used.values ?? sim.view.asked.values ?? ""; onCommitted: text => sim.set("values", text) }
            SimInput { objectName: "ppm"; key: "ppm"; visible: root.d.ref === "TEMP"; label: "resistencias"; unit: "ppm/°C"; field: 80; value: sim.view.used.ppm ?? sim.view.asked.ppm ?? ""; onCommitted: text => sim.set("ppm", text) }
            SimPick { key: "view"; label: "ver"; field: 160; rows: root.d.views ?? []; current: root.d.view ?? ""; onPicked: id => sim.set("view", id) }
        }
        AcText { visible: text !== "" && !!sim.figure; width: parent.width; elide: Text.ElideRight; text: root.d.title ?? ""; font.pixelSize: 12; font.weight: Font.DemiBold; color: Theme.tertiary }
        AcPlot { objectName: "simPlot"; visible: !!sim.figure; width: parent.width; height: 320; figure: sim.figure }
        SimGrid { objectName: "familyTable"; visible: root.ok; width: parent.width; heads: [""].concat((root.d.columns ?? []).map(c => c.name)); rows: (root.d.rows ?? []).map(r => [r.name].concat(r.cells)) }
    }
    AcCard {
        id: seek
        objectName: "seekCard"
        visible: root.ok && root.d.ref !== "TEMP"
        width: parent.width
        property string target: ""
        property string wish: ""
        function look() { if (wish.trim() !== "" && !sim.busy) sim.find(root.d.ref, aim, wish, "", "") }
        readonly property var goals: root.d.targets ?? []
        readonly property string aim: goals.some(t => t.id === target) ? target : root.d.goal ?? ""
        AcCardHead { width: parent.width; title: "¿Qué valor necesito?"; note: "Busca el valor de " + (root.d.ref ?? "") + " que da el resultado que quieres" }
        Flow {
            width: parent.width
            spacing: 12
            SimPick { key: "goalOf"; label: "quiero que"; field: 230; rows: seek.goals; current: seek.aim; onPicked: id => seek.target = id }
            SimInput { key: "goal"; label: "valga"; unit: seek.goals.find(t => t.id === seek.aim)?.unit ?? ""; field: 90; value: seek.wish; onCommitted: text => { seek.wish = text; seek.look() } }
            AcButton { objectName: "seek"; text: "Buscar"; enabled: !sim.busy && seek.wish.trim() !== ""; onClicked: seek.look() }
        }
        AcText { objectName: "seekError"; visible: text !== ""; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.error_ink; text: sim.found.error; Accessible.role: Accessible.AlertMessage; Accessible.name: text }
        AcText { objectName: "seekValue"; visible: sim.found.value !== ""; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 16; font.weight: Font.DemiBold; text: sim.found.ref + " = " + sim.found.value }
        Repeater {
            model: sim.found.near
            Flow {
                id: near
                required property var modelData
                width: parent.width
                spacing: 10
                AcText { height: 30; verticalAlignment: Text.AlignVCenter; font.pixelSize: 13; text: near.modelData.series + ": " + near.modelData.value + " → " + near.modelData.result }
                AcButton { objectName: "put:" + near.modelData.series; small: true; text: "Ponerlo en el circuito"; onClicked: sim.putValue(sim.found.ref, near.modelData.write) }
            }
        }
    }
}
