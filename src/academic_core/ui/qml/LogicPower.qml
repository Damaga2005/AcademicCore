// SPDX-License-Identifier: MIT
// Consumo: los bloques de un circuito y qué hacen cuando no trabajan, una tarea con plazo, el reloj parado y la práctica.
import QtQuick
import QtQuick.Layouts
import AcademicCore 1.0

Column {
    id: root
    objectName: "logicPower"
    readonly property var a: logicpower.ask
    readonly property var v: logicpower.view
    readonly property var j: logicpower.job
    readonly property var c: logicpower.clock
    readonly property var h: logicpower.hand
    readonly property bool wide: width >= 940
    readonly property var inks: ({ "ink": Theme.ink, "dim": Theme.secondary, "line": Theme.ink, "card": Theme.card, "soft": Theme.accent_soft, "hot": Theme.accent, "grid": Theme.hairline, "input": Theme.series[0], "output": Theme.series[1], "wrong": Theme.error_bg, "bad": Theme.error_ink, "mark": Theme.accent })
    spacing: 18
    component Words: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary }
    component Small: Words { font.pixelSize: 12 }
    component Head: AcText { wrapMode: Text.WordWrap; font.pixelSize: 15; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
    component Field: Column { id: field; property string label: ""; property string key: ""; property string value: ""; property string about: ""; property real wide: 110; signal put(string text); spacing: 4; width: wide; Small { text: field.label } CommitField { objectName: field.key; width: parent.width; name: field.about !== "" ? field.about : field.label; value: field.value; onCommitted: text => field.put(text) } }
    Words { width: root.width; text: "Gasta lo que conmuta (α·C·V²·f), el reloj, que conmuta siempre, y las fugas, que no paran aunque no trabaje." }
    AcCard {
        id: from
        width: root.width
        readonly property real inside: width - 2 * Theme.card_x
        readonly property real part: inside < 420 ? (inside - 10) / 2 : 100
        Head { width: from.inside; text: "El circuito" }
        Flow { width: from.inside; spacing: 6; Repeater { model: root.a.examples; AcButton { required property string modelData; required property int index; objectName: "powerTry:" + index; width: Math.min(implicitWidth, from.inside); small: true; kind: index === root.a.example ? "primary" : "normal"; text: modelData; onClicked: logicpower.example(index) } } }
        Repeater {
            model: root.a.rows.length
            Column {
                id: one
                required property int index
                readonly property var row: root.a.rows[index] ?? ({ name: "", size: "", act: "", clock: "", leak: "", busy: "", idle: "run" })
                width: from.inside
                spacing: 6
                Rectangle { visible: one.index > 0; width: parent.width; height: 1; color: Theme.hairline }
                Flow {
                    width: parent.width
                    spacing: 10
                    Field { key: "power:name:" + one.index; label: "Bloque"; wide: from.inside < 420 ? from.inside : 130; value: one.row.name; onPut: text => logicpower.write(one.index, "name", text) }
                    Field { key: "power:size:" + one.index; label: "Capacidad"; about: "Capacidad de " + one.row.name; wide: from.part + 14; value: one.row.size; onPut: text => logicpower.write(one.index, "size", text) }
                    Field { key: "power:act:" + one.index; label: "Actividad"; about: "Actividad de " + one.row.name; wide: from.part - 24; value: one.row.act; onPut: text => logicpower.write(one.index, "act", text) }
                    Field { key: "power:clock:" + one.index; label: "Su reloj"; about: "Capacidad del reloj de " + one.row.name; wide: from.part - 10; value: one.row.clock; onPut: text => logicpower.write(one.index, "clock", text) }
                    Field { key: "power:leak:" + one.index; label: "Fugas"; about: "Fugas de " + one.row.name; wide: from.part - 10; value: one.row.leak; onPut: text => logicpower.write(one.index, "leak", text) }
                    Field { key: "power:busy:" + one.index; label: "Trabaja (%)"; about: "Tiempo que trabaja " + one.row.name; wide: from.part - 10; value: one.row.busy; onPut: text => logicpower.write(one.index, "busy", text) }
                    Column { spacing: 4; Small { width: 130; text: "Cuando no trabaja" } SimPick { key: "power:idle:" + one.index; field: 130; rows: root.a.idles; current: one.row.idle; onPicked: id => logicpower.write(one.index, "idle", id) } }
                    AcButton { objectName: "powerLess:" + one.index; visible: root.a.rows.length > 1; small: true; kind: "ghost"; text: "✕"; Accessible.name: "Quitar " + one.row.name; onClicked: logicpower.less(one.index) }
                }
            }
        }
        AcButton { objectName: "powerMore"; small: true; enabled: !root.a.full; text: "+ Bloque"; onClicked: logicpower.more() }
        Rectangle { width: from.inside; height: 1; color: Theme.hairline }
        Flow {
            width: from.inside
            spacing: 10
            Field { key: "power:volts"; label: "Tensión (V)"; wide: from.part; value: root.a.volts; onPut: text => logicpower.put("volts", text) }
            Field { key: "power:freq"; label: "Reloj"; wide: from.part; value: root.a.freq; onPut: text => logicpower.put("freq", text) }
            Field { visible: root.a.gated; key: "power:cell"; label: "Célula de parar"; wide: from.part; value: root.a.cell; onPut: text => logicpower.put("cell", text) }
            Field { visible: root.a.sized; key: "power:lam"; label: "λ (µm)"; wide: from.part; value: root.a.lam; onPut: text => logicpower.put("lam", text) }
            Field { visible: root.a.sized; key: "power:per"; label: "fF por µm"; wide: from.part; value: root.a.per; onPut: text => logicpower.put("per", text) }
        }
        WarnNote { objectName: "powerWrong"; visible: root.a.wrong !== ""; width: from.inside; text: root.a.wrong }
        Small { width: from.inside; text: "La capacidad se escribe como «150 pF», o con los transistores y su anchura media: «50M × 12 λ». Un bloque que sigue en marcha sin trabajar gasta lo mismo que trabajando." }
    }
    GridLayout {
        visible: root.v.ready
        width: root.width
        columns: root.wide ? 2 : 1
        columnSpacing: 18; rowSpacing: 18
        AcCard {
            id: bill
            Layout.fillWidth: true; Layout.preferredWidth: 5; Layout.alignment: Qt.AlignTop
            readonly property real inside: width - 2 * Theme.card_x
            readonly property bool slim: inside < 420
            Head { width: bill.inside; text: "En qué se va" }
            SimKpis { width: bill.inside; most: 2; rows: root.v.kpis ?? [] }
            NoteButton { visible: root.v.ready && root.a.wrong === ""; source: "logicpower" }
            Repeater {
                model: root.v.bars ?? []
                Column {
                    id: bar
                    required property var modelData
                    width: bill.inside
                    spacing: 3
                    Accessible.role: Accessible.StaticText
                    Accessible.name: modelData.name + ": " + modelData.text
                    Small { text: bar.modelData.name + " · " + bar.modelData.text }
                    Row { height: 12; Repeater { model: bar.modelData.parts; Rectangle { required property real modelData; required property int index; width: modelData * bill.inside; height: 12; color: Theme.series[index] } } }
                }
            }
            Flow { width: bill.inside; spacing: 12; Repeater { model: ["Lógica", "Reloj", "Fugas"]; Row { required property string modelData; required property int index; spacing: 5; Rectangle { anchors.verticalCenter: parent.verticalCenter; width: 10; height: 10; radius: 2; color: Theme.series[parent.index] } AcText { font.pixelSize: 12; color: Theme.secondary; text: parent.modelData } } } }
            PickTable { objectName: "powerTable"; visible: !bill.slim; width: bill.inside; choosable: false; least: 60; heads: ["", "Lógica", "Reloj", "Fugas", "Total"]; shares: [12, 9, 9, 9, 9]; rows: root.v.rows ?? [] }
            Repeater { model: bill.slim ? (root.v.rows ?? []) : []; Small { required property var modelData; width: bill.inside; text: modelData[0] + ": lógica " + modelData[1] + ", reloj " + modelData[2] + ", fugas " + modelData[3] + "." } }
            Repeater { model: root.v.steps ?? []; MonoText { required property string modelData; objectName: "powerStep"; width: bill.inside; wrapMode: Text.WordWrap; font.pixelSize: 12; text: modelData } }
        }
        AcCard {
            id: job
            Layout.fillWidth: true; Layout.preferredWidth: 5; Layout.alignment: Qt.AlignTop
            readonly property real inside: width - 2 * Theme.card_x
            readonly property bool slim: inside < 420
            Head { width: job.inside; text: "Una tarea con plazo: ¿deprisa o despacio?" }
            Flow {
                width: job.inside
                spacing: 10
                Field { key: "power:cycles"; label: "Ciclos"; wide: 80; value: root.a.cycles; onPut: text => logicpower.put("cycles", text) }
                Field { key: "power:limit"; label: "Plazo"; wide: 80; value: root.a.limit; onPut: text => logicpower.put("limit", text) }
                Field { key: "power:vt"; label: "Umbral (V)"; wide: 80; value: root.a.vt; onPut: text => logicpower.put("vt", text) }
            }
            WarnNote { objectName: "powerJobWrong"; visible: (root.j.wrong ?? "") !== ""; width: job.inside; text: root.j.wrong ?? "" }
            PickTable { objectName: "powerWays"; visible: root.j.ready && !job.slim; width: job.inside; choosable: false; least: 60; heads: ["", "Reloj", "Tensión", "Energía"]; shares: [24, 10, 9, 9]; rows: root.j.rows ?? []; now: root.j.row ?? -1 }
            Repeater { model: job.slim ? (root.j.rows ?? []) : []; Words { required property var modelData; required property int index; width: job.inside; color: index === root.j.row ? Theme.success_ink : Theme.ink; text: modelData[0] + ": " + modelData[3] + ", a " + modelData[1] + " y " + modelData[2] + "." } }
            Words { visible: root.j.ready; width: job.inside; text: root.j.least ?? "" }
            AcPlot { objectName: "powerPlot"; visible: !!logicpower.figure; width: job.inside; height: 230; figure: logicpower.figure }
            Small { width: job.inside; text: "La curva es apagando al acabar. Mientras dura, trabajan todos los bloques; la tensión que hace falta sale de que el retardo va como V/(V − Vt)². Las fugas se toman iguales a cualquier tensión, y apagar y encender no gasta." }
        }
    }
    AcCard {
        id: stop
        width: root.width
        readonly property real inside: width - 2 * Theme.card_x
        Head { width: stop.inside; text: "Parar el reloj sin romperlo" }
        Flow {
            width: stop.inside
            spacing: 10
            Field { key: "power:period"; label: "Periodo"; wide: 80; value: root.c.period; onPut: text => logicpower.enable("period", text) }
            Field { key: "power:changes"; label: "El permiso cambia en"; wide: Math.min(220, stop.inside); value: root.c.changes; onPut: text => logicpower.enable("changes", text) }
        }
        Flow { width: stop.inside; spacing: 6; Repeater { model: root.c.gates; ToggleChip { required property var modelData; objectName: "powerGate:" + modelData.id; text: modelData.text; on: modelData.id === root.c.gate; onClicked: logicpower.gate(modelData.id) } } }
        WarnNote { objectName: "powerClockWrong"; visible: root.c.wrong !== ""; width: stop.inside; text: root.c.wrong }
        WaveItem {
            objectName: "powerWaves"
            visible: (plot?.rows?.length ?? 0) > 0
            width: stop.inside
            height: implicitHeight
            names: Math.min(120, Math.max(94, width * 0.12))
            plot: root.c.plot
            family: Theme.font
            colors: root.inks
            Accessible.role: Accessible.Graphic
            Accessible.name: "Cronograma del reloj parado"
            Accessible.description: root.c.said
        }
        AcText { objectName: "powerClockSaid"; visible: text !== ""; width: stop.inside; wrapMode: Text.WordWrap; font.pixelSize: 14; color: root.c.good ? Theme.success_ink : Theme.error_ink; text: root.c.said }
        Small { width: stop.inside; text: "Con una AND, el permiso solo puede cambiar con el reloj a 0; con una OR, a 1. El latch deja pasar el permiso con el reloj a 0 y lo guarda mientras está a 1: por eso las células de librería lo llevan." }
    }
    AcCard {
        id: drill
        width: root.width
        readonly property real inside: width - 2 * Theme.card_x
        Head { width: drill.inside; text: "Practicar" }
        Flow { width: drill.inside; spacing: 6; Repeater { model: root.h.kinds; ToggleChip { required property var modelData; objectName: "powerTask:" + modelData.id; text: modelData.text; on: modelData.id === root.h.kind; onClicked: logicpower.practise(modelData.id) } } }
        Words { visible: root.h.text === ""; width: drill.inside; text: "Elige un tipo de ejercicio. Si te equivocas en algo habitual, te dice en qué." }
        Column {
            visible: root.h.text !== ""
            width: drill.inside
            spacing: 10
            Words { objectName: "powerTaskText"; color: Theme.ink; font.pixelSize: 14; text: root.h.text }
            Repeater { model: root.h.given; Words { required property string modelData; width: drill.inside; color: Theme.ink; text: modelData } }
            Flow {
                width: parent.width
                spacing: 8
                CommitField { id: mine; objectName: "powerMine"; width: 110; name: "Tu respuesta en " + root.h.unit; placeholderText: root.h.hint; value: root.h.mine; onCommitted: text => logicpower.answer(text) }
                AcText { height: 28; verticalAlignment: Text.AlignVCenter; font.pixelSize: 13; color: Theme.secondary; text: root.h.unit }
                AcButton { objectName: "powerJudge"; small: true; kind: "primary"; text: "Corregir"; onClicked: logicpower.answer(mine.text) }
                AcButton { objectName: "powerReveal"; small: true; text: root.h.shown ? "Ocultar la solución" : "Ver la solución"; onClicked: logicpower.reveal() }
                AcButton { objectName: "powerOpen"; visible: root.h.opens; small: true; text: "Verlo arriba"; onClicked: logicpower.open() }
                AcButton { objectName: "powerAnother"; small: true; text: "Otro"; onClicked: logicpower.another() }
            }
            AcText { objectName: "powerVerdict"; visible: text !== ""; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: root.h.good ? Theme.success_ink : Theme.error_ink; text: (root.h.good && root.h.said !== "" ? "✓ " : "") + root.h.said }
            Repeater { model: root.h.steps; MonoText { required property string modelData; objectName: "powerSolution"; width: drill.inside; wrapMode: Text.WordWrap; font.pixelSize: 13; text: modelData } }
        }
    }
}
