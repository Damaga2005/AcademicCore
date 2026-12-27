// SPDX-License-Identifier: MIT
// Interrupciones: quién se atiende en cada momento, cuánto espera cada una, el peor caso y la práctica.
import QtQuick
import QtQuick.Layouts
import AcademicCore 1.0

Column {
    id: root
    objectName: "logicInterrupts"
    readonly property var a: logicirq.ask
    readonly property var v: logicirq.view
    readonly property var w: logicirq.worst
    readonly property var h: logicirq.hand
    readonly property bool wide: width >= 940
    spacing: 18
    component Words: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary }
    component Small: Words { font.pixelSize: 12 }
    component Head: AcText { wrapMode: Text.WordWrap; font.pixelSize: 15; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
    component LabelTag: AcText { height: 28; verticalAlignment: Text.AlignVCenter; font.pixelSize: 12; color: Theme.secondary }
    component Field: Row { id: field; property string label: ""; property string key: ""; property string value: ""; property string about: ""; property real wide: 48; signal put(string text); spacing: 6; LabelTag { visible: field.label !== ""; text: field.label } CommitField { objectName: field.key; width: field.wide; name: field.about !== "" ? field.about : field.label; value: field.value; onCommitted: text => field.put(text) } }
    Words { width: root.width; text: "Un aparato avisa, el procesador deja lo que hacía, atiende su rutina y vuelve. Si avisan varios, manda la prioridad." }
    AcCard {
        id: from
        width: root.width
        readonly property real inside: width - 2 * Theme.card_x
        readonly property bool slim: inside < 620
        Head { width: from.inside; text: "Quién avisa" }
        Flow { width: from.inside; spacing: 6; Repeater { model: root.a.examples; AcButton { required property string modelData; required property int index; objectName: "irqTry:" + index; small: true; kind: index === root.a.example ? "primary" : "normal"; text: modelData; onClicked: logicirq.example(index) } } }
        Repeater {
            model: root.a.rows.length
            Column {
                id: one
                required property int index
                readonly property var row: root.a.rows[index] ?? ({ name: "", prio: "", lasts: "", comes: "", limit: "", on: true })
                width: from.inside
                spacing: 6
                Rectangle { visible: from.slim && one.index > 0; width: parent.width; height: 1; color: Theme.hairline }
                Flow {
                    width: parent.width
                    spacing: 10
                    Field { key: "irq:name:" + one.index; about: "Nombre"; wide: 126; value: one.row.name; onPut: text => logicirq.write(one.index, "name", text) }
                    Field { key: "irq:prio:" + one.index; label: "Prioridad"; about: "Prioridad de " + one.row.name; wide: 40; value: one.row.prio; onPut: text => logicirq.write(one.index, "prio", text) }
                    Field { key: "irq:lasts:" + one.index; label: "Dura"; about: "Duración de " + one.row.name; value: one.row.lasts; onPut: text => logicirq.write(one.index, "lasts", text) }
                    Field { key: "irq:comes:" + one.index; label: "Llega"; about: "Llegadas de " + one.row.name; wide: 150; value: one.row.comes; onPut: text => logicirq.write(one.index, "comes", text) }
                    Field { key: "irq:limit:" + one.index; label: "Plazo"; about: "Plazo de " + one.row.name; value: one.row.limit; onPut: text => logicirq.write(one.index, "limit", text) }
                    AcCheckBox { objectName: "irq:on:" + one.index; text: "Permitida"; checked: one.row.on; onClicked: logicirq.allow(one.index, checked) }
                    AcButton { objectName: "irqLess:" + one.index; visible: root.a.rows.length > 1; small: true; kind: "ghost"; text: "✕"; Accessible.name: "Quitar " + one.row.name; onClicked: logicirq.less(one.index) }
                }
            }
        }
        Flow {
            width: from.inside
            spacing: 10
            AcButton { objectName: "irqMore"; small: true; enabled: !root.a.full; text: "+ Interrupción"; onClicked: logicirq.more() }
            AcButton { objectName: "irqByLimit"; small: true; text: "Prioridad según el plazo"; onClicked: logicirq.byLimit() }
        }
        WarnNote { objectName: "irqWrong"; visible: root.a.wrong !== ""; width: from.inside; text: root.a.wrong }
        AcCheckBox { objectName: "irqNested"; width: from.inside; text: from.inside < 330 ? "La que manda más, corta" : "Una que manda más corta a la que se atiende"; checked: root.a.nested; onClicked: logicirq.put("nested", checked ? "1" : "0") }
        Flow {
            width: from.inside
            spacing: 12
            Field { key: "irqEnter"; label: "Guardar el estado"; value: root.a.enter; onPut: text => logicirq.put("enter", text) }
            Field { key: "irqLeave"; label: "Recuperarlo"; value: root.a.leave; onPut: text => logicirq.put("leave", text) }
            Field { key: "irqUntil"; label: "Mirar hasta"; wide: 60; value: root.a.until; onPut: text => logicirq.put("until", text) }
        }
        Small { width: from.inside; text: "La prioridad 0 es la que más manda. Llega «cada 20», «cada 20 desde 5» o en momentos sueltos: «3; 12; 30». Todos los tiempos, en la misma unidad. Sin plazo, vale el periodo." }
    }
    AcCard {
        id: film
        visible: root.v.ready
        width: root.width
        readonly property real inside: width - 2 * Theme.card_x
        readonly property real names: inside < 420 ? 74 : 130
        readonly property real wide: inside - names - 12
        Head { width: film.inside; text: "Quién tiene el procesador" }
        Item {
            objectName: "irqChart"
            width: film.inside
            height: (root.v.lanes ?? []).length * 34 + 24
            Repeater { model: root.v.marks ?? []; Item { id: mark; required property var modelData; x: film.names + modelData.at * film.wide; height: parent.height; Rectangle { width: 1; height: parent.height - 20; color: Theme.hairline } AcText { anchors.horizontalCenter: parent.left; anchors.bottom: parent.bottom; font.pixelSize: 11; color: Theme.secondary; text: mark.modelData.text } } }
            Repeater {
                model: root.v.lanes ?? []
                Item {
                    id: lane
                    required property var modelData
                    required property int index
                    readonly property bool main: modelData.prio < 0
                    objectName: "irqLane:" + index
                    y: index * 34; width: film.inside; height: 34
                    Accessible.role: Accessible.StaticText
                    Accessible.name: modelData.name + ": " + modelData.asks.length + " peticiones, " + modelData.lost.length + " perdidas"
                    AcText { width: film.names - 8; height: 34; verticalAlignment: Text.AlignVCenter; elide: Text.ElideRight; font.pixelSize: 12; color: lane.modelData.on ? Theme.ink : Theme.secondary; text: lane.modelData.name }
                    Repeater { model: lane.modelData.waits; Rectangle { required property var modelData; x: film.names + modelData[0] * film.wide; width: Math.max(1, (modelData[1] - modelData[0]) * film.wide); y: 16; height: 3; color: Theme.warning_ink; opacity: 0.55 } }
                    Repeater { model: lane.modelData.runs; Rectangle { required property var modelData; x: film.names + modelData[0] * film.wide; width: Math.max(1.5, (modelData[1] - modelData[0]) * film.wide); y: 8; height: 19; radius: 4; color: lane.main ? Theme.field : Theme.series[lane.index % Theme.series.length]; border.width: 1; border.color: lane.main ? Theme.hairline : Theme.card } }
                    Repeater { model: lane.modelData.asks; AcText { required property real modelData; x: film.names + modelData * film.wide - width / 2; y: -4; font.pixelSize: 10; color: Theme.ink; text: "▼" } }
                    Repeater { model: lane.modelData.lost; AcText { required property real modelData; x: film.names + modelData * film.wide - width / 2; y: -6; font.pixelSize: 13; font.weight: Font.DemiBold; color: Theme.error_ink; text: "×" } }
                }
            }
            Rectangle { visible: (root.v.at ?? -1) >= 0; x: film.names + (root.v.at ?? 0) * film.wide - 1; width: 2; height: parent.height - 20; color: Theme.accent }
        }
        Small { width: film.inside; text: "▼ avisa. La línea fina, desde que avisa hasta que acaba. × se pierde, porque su aviso anterior aún esperaba." }
        Row {
            visible: (root.v.count ?? 0) > 0
            spacing: 8
            AcButton { objectName: "irqBefore"; small: true; text: "‹ Anterior"; onClicked: logicirq.look(root.v.row - 1) }
            AcButton { objectName: "irqNext"; small: true; text: "Siguiente ›"; onClicked: logicirq.look(root.v.row + 1) }
        }
        Words { objectName: "irqSaid"; width: film.inside; color: Theme.ink; font.pixelSize: 14; text: root.v.said ?? "" }
        Small { visible: text !== ""; width: film.inside; text: root.v.few ?? "" }
    }
    GridLayout {
        visible: root.v.ready
        width: root.width
        columns: root.wide ? 2 : 1
        columnSpacing: 18; rowSpacing: 18
        AcCard {
            id: seen
            Layout.fillWidth: true; Layout.preferredWidth: 5; Layout.alignment: Qt.AlignTop
            readonly property real inside: width - 2 * Theme.card_x
            readonly property bool slim: inside < 420
            Head { width: seen.inside; text: "Lo que ha pasado" }
            SimKpis { width: seen.inside; most: 2; rows: root.v.facts ?? [] }
            TakeAway { visible: root.v.ready && root.a.wrong === ""; source: "logicirq"; width: parent.width }
            PickTable { objectName: "irqTable"; width: seen.inside; choosable: false; least: 48; heads: seen.slim ? ["", "Espera", "Acaba", "Pierde"] : ["", "Avisos", "Espera más larga", "Hasta acabar", "Pierde"]; shares: seen.slim ? [12, 8, 8, 8] : [12, 7, 13, 11, 7]; rows: (root.v.rows ?? []).map(r => seen.slim ? [r[0], r[2], r[3], r[4]] : r) }
            Small { width: seen.inside; text: "Lo más que ha tardado cada una en empezar y en acabar, desde que avisa." }
        }
        AcCard {
            id: worst
            Layout.fillWidth: true; Layout.preferredWidth: 5; Layout.alignment: Qt.AlignTop
            readonly property real inside: width - 2 * Theme.card_x
            readonly property bool slim: inside < 420
            Head { width: worst.inside; text: "Lo peor que puede pasar" }
            WarnNote { objectName: "irqWorstWrong"; visible: root.w.wrong !== undefined && root.w.wrong !== ""; width: worst.inside; text: root.w.wrong ?? "" }
            PickTable { objectName: "irqWorst"; visible: (root.w.rows ?? []).length > 0; width: worst.inside; least: 48; heads: worst.slim ? ["", "Tarda", "Plazo", "Llega"] : ["", "Tarda", "Plazo", "Llega", root.w.other ?? ""]; shares: worst.slim ? [12, 8, 8, 6] : [12, 8, 8, 6, 10]; rows: (root.w.rows ?? []).map(r => worst.slim ? r.slice(0, 4) : r); now: root.w.row ?? -1; onChosen: i => logicirq.pick(i) }
            Words { objectName: "irqLoad"; visible: text !== ""; width: worst.inside; text: root.w.load ?? "" }
            Words { visible: (root.w.steps ?? []).length > 0; width: worst.inside; color: Theme.ink; text: "La cuenta de " + (root.w.name ?? "") }
            Repeater { model: root.w.steps ?? []; MonoText { required property string modelData; objectName: "irqStep"; width: worst.inside; wrapMode: Text.WordWrap; font.pixelSize: 12; text: modelData } }
            Small { visible: (root.w.steps ?? []).length > 0; width: worst.inside; text: root.a.nested ? "Lo peor es que avisen todas a la vez. Se repite hasta que no cambia." : "Lo peor es que justo antes haya entrado la más larga de las que mandan menos." }
        }
    }
    AcCard {
        id: drill
        width: root.width
        readonly property real inside: width - 2 * Theme.card_x
        Head { width: drill.inside; text: "Practicar" }
        Flow { width: drill.inside; spacing: 6; Repeater { model: root.h.kinds; ToggleChip { required property var modelData; objectName: "irqTask:" + modelData.id; text: modelData.text; on: modelData.id === root.h.kind; onClicked: logicirq.practise(modelData.id) } } }
        Words { visible: root.h.text === ""; width: drill.inside; text: "Elige un tipo de ejercicio. Si te equivocas en algo habitual, te dice en qué." }
        Column {
            visible: root.h.text !== ""
            width: drill.inside
            spacing: 10
            Words { objectName: "irqTaskText"; color: Theme.ink; font.pixelSize: 14; text: root.h.text }
            Repeater { model: root.h.given; Words { required property string modelData; width: drill.inside; color: Theme.ink; text: modelData } }
            Flow {
                width: parent.width
                spacing: 8
                CommitField { id: mine; objectName: "irqMine"; width: 110; name: "Tu respuesta"; placeholderText: root.h.hint; value: root.h.mine; onCommitted: text => logicirq.answer(text) }
                AcButton { objectName: "irqJudge"; small: true; kind: "primary"; text: "Corregir"; onClicked: logicirq.answer(mine.text) }
                AcButton { objectName: "irqReveal"; small: true; text: root.h.shown ? "Ocultar la solución" : "Ver la solución"; onClicked: logicirq.reveal() }
                AcButton { objectName: "irqOpen"; small: true; text: "Verlo arriba"; onClicked: logicirq.open() }
                AcButton { objectName: "irqAnother"; small: true; text: "Otro"; onClicked: logicirq.another() }
            }
            AcText { objectName: "irqVerdict"; visible: text !== ""; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: root.h.good ? Theme.success_ink : Theme.error_ink; text: (root.h.good && root.h.said !== "" ? "✓ " : "") + root.h.said }
            Repeater { model: root.h.steps; MonoText { required property string modelData; objectName: "irqSolution"; width: drill.inside; wrapMode: Text.WordWrap; font.pixelSize: 13; text: modelData } }
        }
    }
}
