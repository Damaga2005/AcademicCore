// SPDX-License-Identifier: MIT
// Los tiempos entre un procesador y su memoria: las dos hojas de datos, los márgenes, las esperas y la práctica.
import QtQuick
import QtQuick.Layouts
import AcademicCore 1.0

Column {
    id: root
    objectName: "logicMemoryTime"
    readonly property var a: logicmemtime.ask
    readonly property var v: logicmemtime.view
    readonly property var h: logicmemtime.hand
    readonly property bool wide: width >= 940
    readonly property var inks: ({ "ink": Theme.ink, "dim": Theme.secondary, "line": Theme.ink, "card": Theme.card, "soft": Theme.accent_soft, "hot": Theme.accent, "grid": Theme.hairline, "input": Theme.series[0], "output": Theme.series[1], "wrong": Theme.error_bg, "bad": Theme.error_ink, "mark": Theme.accent })
    spacing: 18
    component Words: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary }
    component Small: Words { font.pixelSize: 12 }
    component Head: AcText { wrapMode: Text.WordWrap; font.pixelSize: 15; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
    component Field: Column { id: field; property string label: ""; property string key: ""; property string value: ""; property string hint: ""; property real wide: 110; signal put(string text); spacing: 4; width: wide; Small { text: field.label } CommitField { objectName: field.key; width: parent.width; name: field.label; placeholderText: field.hint; value: field.value; onCommitted: text => field.put(text) } }
    component Fields: Flow { id: many; property var list: []; property real part: 150; spacing: 10; Repeater { model: many.list.length; Field { required property int index; readonly property var it: many.list[index] ?? ({ group: "", key: "", name: "", value: "" }); key: "memtime:" + it.key; label: it.name; value: it.value; wide: many.part; onPut: text => logicmemtime.put(it.group, it.key, text, 0) } } }
    Words { width: root.width; text: "¿Llega la memoria a tiempo? Copia los tiempos de las dos hojas de datos, en ns. Lo que dejes en blanco no se mira." }
    Flow {
        width: root.width
        spacing: 10
        AcSegmented { objectName: "memtimeSide"; Accessible.name: "Qué acceso"; small: true; controlled: true; model: ["Leer", "Escribir"]; currentIndex: root.a.write ? 1 : 0; onPicked: i => logicmemtime.writing(i === 1) }
        Repeater { model: root.a.examples; AcButton { required property string modelData; required property int index; objectName: "memtimeTry:" + index; small: true; kind: index === root.a.example ? "primary" : "normal"; text: modelData; onClicked: logicmemtime.example(index) } }
    }
    GridLayout {
        width: root.width
        columns: root.wide ? 2 : 1
        columnSpacing: 18; rowSpacing: 18
        AcCard {
            id: cpu
            Layout.fillWidth: true; Layout.preferredWidth: 5; Layout.alignment: Qt.AlignTop
            readonly property real inside: width - 2 * Theme.card_x
            readonly property real part: inside < 420 ? (inside - 10) / 2 : Math.min(160, (inside - 20) / 3)
            Head { width: cpu.inside; text: "El procesador" }
            Flow {
                width: cpu.inside
                spacing: 10
                Field { key: "memtime:clock"; label: "Reloj"; wide: cpu.part; value: root.a.clock; onPut: text => logicmemtime.put("", "clock", text, 0) }
                Field { key: "memtime:cycles"; label: "Ciclos por acceso"; wide: cpu.part; value: root.a.cycles; onPut: text => logicmemtime.put("", "cycles", text, 0) }
            }
            Column {
                width: cpu.inside
                spacing: 6
                readonly property bool slim: width < 300
                readonly property real first: slim ? width : width - 70 - 100 - 16
                id: table
                Row { visible: !table.slim; spacing: 8; Small { width: table.first; text: "Señal" } Small { width: 70; text: "Ciclo" } Small { width: 100; text: "Tarda (ns)" } }
                Repeater {
                    model: root.a.signals.length
                    Flow {
                        id: line
                        required property int index
                        readonly property var it: root.a.signals[index] ?? ({ key: "", name: "", cycle: "", delay: "", late: false })
                        width: table.width
                        spacing: table.slim ? 4 : 8
                        AcText { width: table.first; height: table.slim ? implicitHeight : 32; verticalAlignment: Text.AlignVCenter; wrapMode: Text.WordWrap; font.pixelSize: 13; text: line.it.name + (table.slim ? (line.it.late ? ": ciclo y ns" : ": ciclo") : "") }
                        CommitField { objectName: "memtimeCycle:" + line.it.key; width: 70; name: "Ciclo: " + line.it.name; value: line.it.cycle; onCommitted: text => logicmemtime.put("signals", line.it.key, text, 0) }
                        CommitField { objectName: "memtimeDelay:" + line.it.key; visible: line.it.late; width: 100; name: "Tarda: " + line.it.name; value: line.it.delay; onCommitted: text => logicmemtime.put("signals", line.it.key, text, 1) }
                    }
                }
            }
            Small { width: cpu.inside; text: "El ciclo 2 es T2, y 2,5 es a mitad de T2. En lo que tarda, 10-165 es el mínimo y el máximo; un solo número es el máximo." }
            Fields { width: cpu.inside; part: cpu.part; list: root.a.cpu }
            Small { width: cpu.inside; text: "El ancho puede llevar el periodo, como 2T-75. Si no se da, sale de las señales." }
        }
        AcCard {
            id: chip
            Layout.fillWidth: true; Layout.preferredWidth: 5; Layout.alignment: Qt.AlignTop
            readonly property real inside: width - 2 * Theme.card_x
            readonly property real part: inside < 420 ? (inside - 10) / 2 : (inside - 20) / 3
            Head { width: chip.inside; text: "Lo que pide la memoria" }
            Fields { width: chip.inside; part: chip.part; list: root.a.memory }
            Head { width: chip.inside; text: "Lo que hay en medio" }
            Fields { width: chip.inside; part: chip.part; list: root.a.glue }
        }
    }
    WarnNote { objectName: "memtimeWrong"; visible: root.a.wrong !== ""; width: root.width; text: root.a.wrong }
    AcCard {
        id: film
        visible: root.v.ready
        width: root.width
        readonly property real inside: width - 2 * Theme.card_x
        readonly property bool slim: inside < 600
        Head { width: film.inside; text: root.a.write ? "La escritura" : "La lectura" }
        AcText { objectName: "memtimeSaid"; width: film.inside; wrapMode: Text.WordWrap; font.pixelSize: 14; color: root.v.good ? Theme.success_ink : Theme.warning_ink; text: root.v.said ?? "" }
        SimPick { visible: (root.v.picks ?? []).length > 0; key: "memtimeWaits"; label: "Esperas"; field: 140; rows: root.v.picks ?? []; current: root.v.pick ?? "-1"; onPicked: id => logicmemtime.waits(Number(id)) }
        SimKpis { width: film.inside; visible: (root.v.kpis ?? []).length > 0; rows: root.v.kpis ?? [] }
        NoteButton { visible: root.v.ready && root.a.wrong === ""; source: "logicmemtime" }
        WaveItem {
            objectName: "memtimeWaves"
            visible: (plot?.rows?.length ?? 0) > 0
            width: film.inside
            height: implicitHeight
            names: 84
            plot: logicmemtime.waves
            family: Theme.font
            colors: root.inks
            Accessible.role: Accessible.Graphic
            Accessible.name: "Cronograma del acceso, en el peor caso"
            Accessible.description: root.v.said ?? ""
        }
        Small { visible: (root.v.rows ?? []).length > 0; width: film.inside; text: "Es el peor caso. La línea a trazos marca " + (root.a.write ? "cuándo sube WR." : "cuándo tiene que estar ya el dato.") }
        PickTable { objectName: "memtimeRows"; visible: !film.slim && rows.length > 0; width: film.inside; choosable: false; least: 80; heads: ["Camino", "Hay (ns)", "Pide", "Margen", "La cuenta"]; shares: [20, 8, 7, 8, 26]; rows: (root.v.rows ?? []).map(r => [r.name, r.has, r.need, (r.good ? "" : "✕ ") + r.margin, r.how]) }
        Repeater {
            model: film.slim ? (root.v.rows ?? []) : []
            Words { required property var modelData; objectName: "memtimeRow"; width: film.inside; color: modelData.good ? Theme.ink : Theme.error_ink; text: modelData.name + ": hay " + modelData.has + " y pide " + modelData.need + ". Margen: " + modelData.margin + " ns." }
        }
    }
    AcCard {
        id: plan
        visible: root.v.ready && (root.v.plan ?? []).length > 0
        width: root.width
        readonly property real inside: width - 2 * Theme.card_x
        readonly property bool slim: inside < 600
        Head { width: plan.inside; text: "Según las esperas" }
        Words { width: plan.inside; text: "Cuántos ns da el procesador por cada camino con este reloj, y hasta qué reloj llegaría esta memoria." }
        PickTable { objectName: "memtimePlan"; visible: !plan.slim; width: plan.inside; least: 90; heads: root.v.heads ?? []; shares: (root.v.heads ?? []).map((_h, i) => i === 0 ? 7 : 14); rows: root.v.plan ?? []; now: root.v.now ?? -1; onChosen: i => logicmemtime.waits(i) }
        Repeater {
            model: plan.slim ? (root.v.plan ?? []) : []
            Words { required property var modelData; width: plan.inside; color: Theme.ink; text: "Con " + modelData[0] + ": " + modelData.slice(1).map((x, i) => root.v.heads[i + 1].charAt(0).toLowerCase() + root.v.heads[i + 1].slice(1) + ", " + x).join("; ") + "." }
        }
        Small { width: plan.inside; text: "Los tiempos que se han escrito en ns se dejan igual al cambiar el reloj." }
    }
    AcCard {
        id: drill
        width: root.width
        readonly property real inside: width - 2 * Theme.card_x
        Head { width: drill.inside; text: "Practicar" }
        Flow { width: drill.inside; spacing: 6; Repeater { model: root.h.kinds; ToggleChip { required property var modelData; objectName: "memtimeTask:" + modelData.id; text: modelData.text; on: modelData.id === root.h.kind; onClicked: logicmemtime.practise(modelData.id) } } }
        Words { visible: root.h.text === ""; width: drill.inside; text: "Elige un tipo de ejercicio. Si te equivocas en algo habitual, te dice en qué." }
        Column {
            visible: root.h.text !== ""
            width: drill.inside
            spacing: 10
            Words { color: Theme.ink; font.pixelSize: 14; text: root.h.text }
            Repeater { model: root.h.given; Words { required property string modelData; width: drill.inside; color: Theme.ink; text: modelData } }
            Flow {
                width: parent.width
                spacing: 8
                CommitField { id: mine; objectName: "memtimeMine"; width: 110; name: "Tu respuesta"; placeholderText: root.h.hint; value: root.h.mine; onCommitted: text => logicmemtime.answer(text) }
                AcText { visible: root.h.unit !== ""; height: 32; verticalAlignment: Text.AlignVCenter; font.pixelSize: 13; color: Theme.secondary; text: root.h.unit }
                AcButton { objectName: "memtimeJudge"; small: true; kind: "primary"; text: "Corregir"; onClicked: logicmemtime.answer(mine.text) }
                AcButton { objectName: "memtimeReveal"; small: true; text: root.h.shown ? "Ocultar la solución" : "Ver la solución"; onClicked: logicmemtime.reveal() }
                AcButton { objectName: "memtimeOpen"; small: true; text: "Verlo arriba"; onClicked: logicmemtime.open() }
                AcButton { objectName: "memtimeAnother"; small: true; text: "Otro"; onClicked: logicmemtime.another() }
            }
            AcText { objectName: "memtimeVerdict"; visible: text !== ""; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: root.h.good ? Theme.success_ink : Theme.error_ink; text: (root.h.good && root.h.said !== "" ? "✓ " : "") + root.h.said }
            Repeater { model: root.h.steps; MonoText { required property string modelData; objectName: "memtimeSolution"; width: drill.inside; wrapMode: Text.WordWrap; font.pixelSize: 13; text: modelData } }
        }
    }
}
