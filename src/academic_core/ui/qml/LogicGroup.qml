// SPDX-License-Identifier: MIT
// Varias a la vez: máquinas de estados que se hablan, lo que se comprueba de ellas y la práctica.
import QtQuick
import QtQuick.Layouts
import AcademicCore 1.0

Column {
    id: root
    objectName: "logicGroup"
    readonly property var a: logicgroup.ask
    readonly property var v: logicgroup.view
    readonly property var h: logicgroup.hand
    readonly property var r: logicgroup.report
    readonly property bool wide: width >= 940
    spacing: 18
    component Words: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary }
    component Small: Words { font.pixelSize: 12 }
    component Head: AcText { wrapMode: Text.WordWrap; font.pixelSize: 15; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
    component LabelTag: AcText { height: 28; verticalAlignment: Text.AlignVCenter; font.pixelSize: 12; color: Theme.secondary }
    component Line: MonoText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13 }
    Words { width: root.width; text: "Dos o más máquinas con el mismo reloj que se miran entre ellas. Escríbelas, síguelas y mira si pueden quedarse esperando o hacer a la vez algo que no deben." }
    GridLayout {
        width: root.width
        columns: root.wide ? 2 : 1
        columnSpacing: 18; rowSpacing: 18
        AcCard {
            id: from
            Layout.fillWidth: true; Layout.preferredWidth: 6; Layout.alignment: Qt.AlignTop
            readonly property real inside: width - 2 * Theme.card_x
            Head { width: from.inside; text: "Las máquinas" }
            Flow { width: from.inside; spacing: 6; Repeater { model: root.a.examples; AcButton { required property string modelData; required property int index; objectName: "groupTry:" + index; small: true; kind: index === root.a.example ? "primary" : "normal"; text: modelData; onClicked: logicgroup.example(index) } } }
            CodeArea { objectName: "groupText"; width: from.inside; lines: 17; name: "Máquinas"; value: root.a.text; onEdited: text => logicgroup.write(text) }
            WarnNote { objectName: "groupWrong"; visible: root.a.wrong !== ""; width: from.inside; text: root.a.wrong }
            Flow {
                visible: root.a.inputs.length > 0
                width: from.inside
                spacing: 12
                Repeater {
                    model: root.a.inputs.length
                    Row {
                        id: entry
                        required property int index
                        readonly property var one: root.a.inputs[index] ?? ({ name: "", value: "" })
                        spacing: 6
                        LabelTag { text: entry.one.name }
                        CommitField { objectName: "groupInput:" + entry.one.name; width: 110; mono: true; name: "Valores de " + entry.one.name; value: entry.one.value; onCommitted: text => logicgroup.feed(entry.one.name, text) }
                    }
                }
            }
            Small { width: from.inside; text: "En cada señal de fuera, un 0 o un 1 por ciclo; el último se mantiene." }
            Small { width: from.inside; text: "Cada máquina empieza con «máquina» y su nombre y se escribe como una carta: el estado con sus salidas, Pide / req, y debajo sus caminos, ack = 1 → Suelta. Lo que da una lo pueden mirar las demás en ese mismo ciclo. Con «nunca: Uno.Usa, Dos.Usa» se comprueba que esos estados, o esas señales, no coinciden." }
        }
        AcCard {
            id: play
            visible: root.v.ready
            Layout.fillWidth: true; Layout.preferredWidth: 6; Layout.alignment: Qt.AlignTop
            readonly property real inside: width - 2 * Theme.card_x
            Flow {
                width: play.inside
                spacing: 12
                Head { height: 28; verticalAlignment: Text.AlignVCenter; text: root.v.title ?? "" }
                AcButton { objectName: "groupBefore"; small: true; text: "‹ Anterior"; enabled: (root.v.row ?? 0) > 0; onClicked: logicgroup.look(root.v.row - 1) }
                AcButton { objectName: "groupNext"; small: true; text: "Siguiente ›"; enabled: (root.v.row ?? 0) + 1 < (root.v.rows ?? []).length; onClicked: logicgroup.look(root.v.row + 1) }
            }
            Words { objectName: "groupSaid"; width: play.inside; font.pixelSize: 14; color: Theme.ink; text: root.v.said ?? "" }
            Words { width: play.inside; text: root.v.on ?? "" }
            Flickable {
                width: play.inside
                height: Math.min(330, table.implicitHeight)
                contentHeight: table.implicitHeight
                interactive: contentHeight > height
                clip: true
                PickTable { id: table; objectName: "groupCycles"; width: parent.width; heads: root.v.heads ?? []; shares: heads.map((h, i) => i === 0 ? 6 : i <= heads.length - 1 - (root.v.signals ?? 0) ? 10 : 6); least: 52; rows: root.v.rows ?? []; now: root.v.row ?? -1; onChosen: i => logicgroup.look(i) }
            }
            Words { objectName: "groupEnd"; width: play.inside; color: Theme.ink; text: root.v.end ?? "" }
            TakeAway { visible: root.v.ready && root.a.wrong === ""; source: "logicgroup"; width: parent.width }
        }
    }
    AcCard {
        id: proof
        visible: root.v.ready || root.r.ready
        width: root.width
        readonly property real inside: width - 2 * Theme.card_x
        Head { width: proof.inside; text: "Con cualquier valor de fuera" }
        WarnNote { visible: root.r.wrong !== "" && root.a.wrong === ""; width: proof.inside; text: root.r.wrong }
        Repeater {
            model: root.r.facts ?? []
            Flow {
                id: fact
                required property var modelData
                required property int index
                width: proof.inside
                spacing: 10
                AcText { objectName: "groupFact"; width: Math.min(implicitWidth, proof.inside); wrapMode: Text.WordWrap; font.pixelSize: 14; color: fact.modelData.good ? Theme.success_ink : Theme.warning_ink; text: (fact.modelData.good ? "✓ " : "") + fact.modelData.text }
                AcButton { objectName: "groupWay:" + fact.index; visible: fact.modelData.way >= 0; small: true; text: "Ver cómo se llega"; onClicked: logicgroup.reach(fact.modelData.way) }
            }
        }
        Small { visible: text !== ""; width: proof.inside; text: root.r.count ?? "" }
        AcButton { objectName: "groupToStates"; visible: root.r.opens ?? false; text: "Verlas como una sola"; onClicked: logicgroup.toStates() }
        Small { visible: text !== ""; width: proof.inside; text: root.r.apart ?? "" }
    }
    AcCard {
        id: board
        visible: root.v.ready
        width: root.width
        readonly property real inside: width - 2 * Theme.card_x
        Head { width: board.inside; text: "Cronograma" }
        WaveItem {
            id: wave
            objectName: "groupWaves"
            visible: (plot?.rows?.length ?? 0) > 0
            width: board.inside
            height: implicitHeight
            names: Math.min(120, Math.max(58, width * 0.09))
            plot: logicgroup.waves
            family: Theme.font
            colors: ({ "ink": Theme.ink, "dim": Theme.secondary, "grid": Theme.hairline, "soft": Theme.accent_soft, "input": Theme.series[0], "output": Theme.series[1], "wrong": Theme.error_bg, "bad": Theme.error_ink, "mark": Theme.accent, "card": Theme.card })
            Accessible.role: Accessible.Graphic
            Accessible.name: "Cronograma de las máquinas"
            Accessible.description: root.v.said ?? ""
            TapHandler { onTapped: point => { const s = wave.under(point.position.x, point.position.y); if (s.inside) logicgroup.look(s.slot) } }
        }
    }
    AcCard {
        id: drill
        width: root.width
        readonly property real inside: width - 2 * Theme.card_x
        Head { width: drill.inside; text: "Practicar" }
        Flow { width: drill.inside; spacing: 6; Repeater { model: root.h.kinds; ToggleChip { required property var modelData; objectName: "groupTask:" + modelData.id; text: modelData.text; on: modelData.id === root.h.kind; onClicked: logicgroup.practise(modelData.id) } } }
        Words { visible: root.h.text === ""; width: drill.inside; text: "Elige un tipo de ejercicio. Si te equivocas en algo habitual, te dice en qué." }
        Column {
            visible: root.h.text !== ""
            width: drill.inside
            spacing: 6
            Words { objectName: "groupTaskText"; color: Theme.ink; font.pixelSize: 14; text: root.h.text }
            Repeater { model: root.h.given; Line { required property string modelData; width: drill.inside; text: modelData } }
            Flow {
                width: parent.width
                spacing: 8
                CommitField { id: mine; objectName: "groupMine"; width: 110; mono: true; name: "Tu respuesta"; value: root.h.mine; onCommitted: text => logicgroup.answer(text) }
                AcButton { objectName: "groupJudge"; small: true; kind: "primary"; text: "Corregir"; onClicked: logicgroup.answer(mine.text) }
                AcButton { objectName: "groupReveal"; small: true; text: root.h.shown ? "Ocultar la solución" : "Ver la solución"; onClicked: logicgroup.reveal() }
                AcButton { objectName: "groupAnother"; small: true; text: "Otro"; onClicked: logicgroup.another() }
                AcButton { objectName: "groupStudy"; small: true; kind: "ghost"; text: "Verlo arriba"; onClicked: logicgroup.study() }
            }
            AcText { objectName: "groupVerdict"; visible: text !== ""; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: root.h.good ? Theme.success_ink : Theme.error_ink; text: (root.h.good && root.h.said !== "" ? "✓ " : "") + root.h.said }
            Repeater { model: root.h.steps; Line { required property string modelData; objectName: "groupSolution"; width: drill.inside; text: modelData } }
        }
    }
}
