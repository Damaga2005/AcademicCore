// SPDX-License-Identifier: MIT
// Registros: qué hace cada combinación de control, qué guarda en cada ciclo, sus ecuaciones, cuándo se repite y la práctica.
import QtQuick
import QtQuick.Layouts
import AcademicCore 1.0

Column {
    id: root
    objectName: "logicRegisters"
    readonly property var a: logicregisters.ask
    readonly property var v: logicregisters.view
    readonly property var h: logicregisters.hand
    readonly property bool wide: width >= 940
    readonly property var inks: ({ "ink": Theme.ink, "dim": Theme.secondary, "line": Theme.secondary, "card": Theme.card, "soft": Theme.accent_soft, "hot": Theme.accent, "grid": Theme.hairline, "input": Theme.series[0], "output": Theme.series[1], "wrong": Theme.error_bg, "bad": Theme.error_ink, "mark": Theme.accent })
    property string note: ""
    spacing: 18
    Component.onCompleted: logicregisters.start()
    Component.onDestruction: logicregisters.leave()
    Connections { target: logicregisters; function onSaid(text) { root.note = text } function onChanged() { root.note = "" } }
    component Words: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary }
    component Small: Words { font.pixelSize: 12 }
    component Head: AcText { wrapMode: Text.WordWrap; font.pixelSize: 15; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
    component LabelTag: AcText { height: 28; verticalAlignment: Text.AlignVCenter; font.pixelSize: 12; color: Theme.secondary }
    Words { width: root.width; text: "Varios biestables con el mismo reloj que guardan un dato. Di qué hacen en cada ciclo y mira cómo se mueven los bits." }
    GridLayout {
        width: root.width
        columns: root.wide ? 2 : 1
        columnSpacing: 18; rowSpacing: 18
        AcCard {
            id: from
            Layout.fillWidth: true; Layout.preferredWidth: 5; Layout.alignment: Qt.AlignTop
            readonly property real inside: width - 2 * Theme.card_x
            Head { width: from.inside; text: "El registro" }
            Flow { width: from.inside; spacing: 6; Repeater { model: root.a.examples; AcButton { required property string modelData; required property int index; objectName: "regTry:" + index; small: true; kind: index === root.a.example ? "primary" : "normal"; text: modelData; onClicked: logicregisters.example(index) } } }
            Flow {
                width: from.inside
                spacing: 12
                SimPick { key: "regBits"; label: "Bits"; field: 72; rows: root.a.sizes.map(n => ({ id: String(n), text: String(n) })); current: String(root.a.bits); onPicked: id => logicregisters.bits(Number(id)) }
                SimPick { key: "regControls"; label: "Entradas de control"; field: 72; rows: [0, 1, 2, 3].map(n => ({ id: String(n), text: String(n) })); current: String(root.a.controls); onPicked: id => logicregisters.controls(Number(id)) }
                Row { spacing: 6; LabelTag { text: "Biestables" } AcSegmented { objectName: "regFlip"; small: true; controlled: true; model: root.a.flips; currentIndex: root.a.flips.indexOf(root.a.flip); onPicked: i => logicregisters.flip(root.a.flips[i]) } }
            }
            Column {
                width: from.inside
                spacing: 6
                AcText { font.pixelSize: 13; font.weight: Font.DemiBold; text: root.a.controls ? "Qué hace según " + root.a.heads : "Qué hace en cada ciclo" }
                Repeater {
                    model: root.a.ops.length
                    Row {
                        id: rule
                        required property int index
                        readonly property var op: root.a.ops[index] ?? ({ comb: "", op: "" })
                        width: from.inside
                        spacing: 10
                        MonoText { visible: root.a.controls > 0; anchors.verticalCenter: parent.verticalCenter; width: 34; font.pixelSize: 14; text: rule.op.comb }
                        SimPick { key: "regOp:" + rule.index; field: Math.min(190, from.inside - 44); rows: root.a.kinds; current: rule.op.op; onPicked: id => logicregisters.operation(rule.index, id) }
                    }
                }
            }
            Flow {
                visible: root.a.serial.right || root.a.serial.left
                width: from.inside
                spacing: 12
                Row { visible: root.a.serial.right; spacing: 6; LabelTag { text: "R" } CommitField { objectName: "regRight"; width: 130; mono: true; name: "Lo que entra al desplazar a la derecha"; placeholderText: "de fuera"; value: root.a.right; onCommitted: text => logicregisters.source("right", text) } }
                Row { visible: root.a.serial.left; spacing: 6; LabelTag { text: "L" } CommitField { objectName: "regLeft"; width: 130; mono: true; name: "Lo que entra al desplazar a la izquierda"; placeholderText: "de fuera"; value: root.a.left; onCommitted: text => logicregisters.source("left", text) } }
            }
            Small { visible: root.a.serial.right || root.a.serial.left; width: from.inside; text: "R es lo que entra al ir hacia Q0; L, al ir hacia el de más peso. Vacío, viene de fuera; o realimenta: Q0' hace un contador Johnson, y Q1 XOR Q0, números que parecen al azar." }
            Row { spacing: 6; LabelTag { text: "Empieza en" } CommitField { objectName: "regStart"; width: 130; mono: true; name: "Valor inicial"; value: root.a.start; onCommitted: text => logicregisters.begin(text) } }
            WarnNote { objectName: "regWrong"; visible: root.a.wrong !== ""; width: from.inside; text: root.a.wrong }
            AcButton { objectName: "regToDraw"; small: true; enabled: root.v.ready; text: "Abrir en el logigrama"; onClicked: logicregisters.toDraw() }
        }
        AcCard {
            id: play
            Layout.fillWidth: true; Layout.preferredWidth: 7; Layout.alignment: Qt.AlignTop
            readonly property real inside: width - 2 * Theme.card_x
            Head { width: play.inside; text: "Ciclo a ciclo" }
            Column {
                visible: (root.v.title ?? "") !== ""
                width: play.inside
                spacing: 8
                Words { objectName: "regTitle"; color: Theme.ink; font.pixelSize: 14; text: root.v.title ?? "" }
                ShiftItem { objectName: "regMoves"; width: parent.width; height: implicitHeight; plot: logicregisters.picture; family: Theme.font; colors: root.inks; Accessible.role: Accessible.Graphic; Accessible.name: "El registro antes y después del flanco"; Accessible.description: (root.v.title ?? "") + ". " + (root.v.number ?? "") }
                MonoText { objectName: "regNumber"; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; text: root.v.number ?? "" }
                Words { visible: text !== ""; text: [root.v.meaning ?? "", root.v.gone ?? ""].filter(x => x !== "").join(" ") }
                Row {
                    spacing: 8
                    AcButton { objectName: "regBefore"; small: true; text: "‹ Anterior"; onClicked: logicregisters.look((root.v.row ?? 0) - 1) }
                    AcButton { objectName: "regNext"; small: true; text: "Siguiente ›"; onClicked: logicregisters.look((root.v.row ?? 0) + 1) }
                }
                Rectangle { width: parent.width; height: 1; color: Theme.hairline }
            }
            Flickable {
                objectName: "regRows"
                visible: root.a.steps.length > 0
                width: play.inside
                height: grid.implicitHeight
                contentWidth: grid.implicitWidth
                interactive: contentWidth > width
                flickableDirection: Flickable.HorizontalFlick
                clip: true
                Column {
                    id: grid
                    spacing: 4
                    readonly property real wordWidth: Math.max(70, 26 + 9 * root.a.bits)
                    readonly property real entry: root.a.steps.some(s => s.asksWord) ? wordWidth + 26 : root.a.steps.some(s => s.asksRight || s.asksLeft) ? 60 : 0
                    Repeater {
                        model: root.a.steps.length
                        Row {
                            id: line
                            required property int index
                            readonly property var s: root.a.steps[index] ?? ({ comb: "", op: "", right: "", left: "", word: "" })
                            readonly property bool here: index === (root.v.row ?? -1)
                            spacing: 6
                            AcButton { objectName: "regStep:" + line.index; anchors.verticalCenter: parent.verticalCenter; small: true; width: 34; kind: line.here ? "primary" : "normal"; text: String(line.index + 1); Accessible.name: "Ver el ciclo " + text; onClicked: logicregisters.look(line.index) }
                            AcButton { objectName: "regTurn:" + line.index; anchors.verticalCenter: parent.verticalCenter; small: true; width: 150; enabled: root.a.controls > 0; text: (line.s.comb ? line.s.comb + "  " : "") + line.s.op; Accessible.name: "Ciclo " + (line.index + 1) + ": " + text + (root.a.controls ? ". Pulsa para cambiarlo" : ""); onClicked: logicregisters.turn(line.index) }
                            Item {
                                visible: grid.entry > 0
                                width: grid.entry
                                height: 32
                                Row {
                                    visible: (line.s.asksRight || line.s.asksLeft) ?? false
                                    anchors.verticalCenter: parent.verticalCenter
                                    spacing: 6
                                    LabelTag { width: 14; text: line.s.asksRight ? "R" : "L" }
                                    AcButton { objectName: "regBit:" + line.index; anchors.verticalCenter: parent.verticalCenter; small: true; width: 34; text: line.s.asksRight ? line.s.right : line.s.left; Accessible.name: "Lo que entra: " + text; onClicked: logicregisters.cell(line.index, line.s.asksRight ? "right" : "left", text === "1" ? "0" : "1") }
                                }
                                Row {
                                    visible: line.s.asksWord ?? false
                                    anchors.verticalCenter: parent.verticalCenter
                                    spacing: 6
                                    LabelTag { width: 14; text: "I" }
                                    CommitField { objectName: "regWord:" + line.index; width: grid.wordWidth; mono: true; name: "Dato que se carga en el ciclo " + (line.index + 1); value: line.s.word; onCommitted: text => logicregisters.cell(line.index, "word", text) }
                                }
                            }
                            AcCheckBox { objectName: "regClear:" + line.index; anchors.verticalCenter: parent.verticalCenter; text: "Borrar"; checked: line.s.clear ?? false; onClicked: logicregisters.clear(line.index, checked) }
                            MonoText { objectName: "regAfter:" + line.index; anchors.verticalCenter: parent.verticalCenter; width: 14 + 9 * root.a.bits; font.pixelSize: 14; font.weight: line.here ? Font.DemiBold : Font.Normal; color: line.here ? Theme.accent_text : Theme.ink; text: root.v.after[line.index] ?? "" }
                            AcButton { objectName: "regLess:" + line.index; anchors.verticalCenter: parent.verticalCenter; small: true; kind: "ghost"; text: "✕"; Accessible.name: "Quitar el ciclo " + (line.index + 1); onClicked: logicregisters.less(line.index) }
                        }
                    }
                }
            }
            Flow {
                width: play.inside
                spacing: 8
                AcButton { objectName: "regMore"; small: true; enabled: !root.a.full; text: "+ Ciclo"; onClicked: logicregisters.more() }
                AcButton { objectName: "regWipe"; visible: root.a.steps.length > 0; small: true; kind: "ghost"; text: "Quitarlos todos"; onClicked: logicregisters.wipe() }
            }
            Flow {
                visible: (root.a.serial.right && root.a.right === "") || (root.a.serial.left && root.a.left === "")
                width: play.inside
                spacing: 8
                Row { spacing: 6; LabelTag { text: "Meter en serie" } CommitField { id: serial; objectName: "regData"; width: 110; mono: true; name: "Dato que se mete bit a bit"; placeholderText: "1011"; value: root.a.data; onCommitted: text => logicregisters.serial(text) } }
                AcButton { objectName: "regSend:right"; visible: root.a.serial.right && root.a.right === ""; small: true; text: "Por R"; onClicked: { logicregisters.serial(serial.text); logicregisters.send("right") } }
                AcButton { objectName: "regSend:left"; visible: root.a.serial.left && root.a.left === ""; small: true; text: "Por L"; onClicked: { logicregisters.serial(serial.text); logicregisters.send("left") } }
            }
            WarnNote { objectName: "regNote"; visible: root.note !== ""; width: play.inside; text: root.note }
            Small { width: play.inside; text: "Los datos se escriben en binario, o con 0x en hexadecimal y 0d en decimal. «Borrar» pone todo a 0 sin esperar al reloj." }
        }
    }
    AcCard {
        id: board
        visible: root.v.ready
        width: root.width
        readonly property real inside: width - 2 * Theme.card_x
        AcSegmented { objectName: "regSection"; visible: root.width >= 440; small: true; controlled: true; model: root.a.sections.map(s => s.text); currentIndex: root.a.sections.findIndex(s => s.id === root.a.section); onPicked: i => logicregisters.section(root.a.sections[i].id) }
        SimPick { visible: root.width < 440; key: "regSection"; label: "Ver"; field: 180; rows: root.a.sections; current: root.a.section; onPicked: id => logicregisters.section(id) }
        TakeAway { visible: root.v.ready && root.a.wrong === ""; source: "logicregisters"; width: board.inside }
        WaveItem {
            objectName: "regWaves"
            visible: root.a.section === "waves" && (plot?.rows?.length ?? 0) > 0
            width: board.inside
            height: implicitHeight
            names: Math.min(100, Math.max(58, width * 0.09))
            plot: logicregisters.waves
            family: Theme.font
            colors: root.inks
            Accessible.role: Accessible.Graphic
            Accessible.name: "Cronograma del registro"
            Accessible.description: (root.v.after ?? []).join(", ")
        }
        Words { visible: root.a.section === "waves" && root.a.steps.length === 0; width: board.inside; text: "Añade algún ciclo para ver el cronograma." }
        GridLayout {
            visible: root.a.section === "equations"
            width: board.inside
            columns: root.wide ? 2 : 1
            columnSpacing: 28; rowSpacing: 14
            Column {
                Layout.fillWidth: true; Layout.preferredWidth: 12; Layout.alignment: Qt.AlignTop
                spacing: 6
                Repeater { model: root.v.equations ?? []; MonoText { required property string modelData; objectName: "regEquation"; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; text: modelData } }
            }
            Column {
                Layout.fillWidth: true; Layout.preferredWidth: 8; Layout.alignment: Qt.AlignTop
                spacing: 8
                PickTable { objectName: "regRivals"; width: parent.width; heads: ["Biestables", "Productos", "Literales"]; least: 70; rows: root.v.rivals ?? []; now: root.v.rival ?? -1; onChosen: i => logicregisters.flip(root.v.rivals[i][0]) }
                Small { text: root.v.cost ?? "" }
            }
        }
        Column {
            visible: root.a.section === "loops"
            width: board.inside
            spacing: 14
            Words { visible: (root.v.loops ?? []).length === 0; text: "Este registro necesita datos de fuera, así que no se repite solo. Haz que gire, o realimenta R o L." }
            Repeater {
                model: root.v.loops ?? []
                Column {
                    id: loop
                    required property var modelData
                    width: board.inside
                    spacing: 6
                    Words { objectName: "regLoop"; color: Theme.ink; font.pixelSize: 14; text: loop.modelData.title }
                    MonoText { visible: text !== ""; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; text: loop.modelData.path }
                    Words { text: loop.modelData.others }
                }
            }
        }
    }
    AcCard {
        id: drill
        width: root.width
        readonly property real inside: width - 2 * Theme.card_x
        Head { width: drill.inside; text: "Practicar" }
        Flow { width: drill.inside; spacing: 6; Repeater { model: root.h.kinds; ToggleChip { required property var modelData; objectName: "regTask:" + modelData.id; text: modelData.text; on: modelData.id === root.h.kind; onClicked: logicregisters.practise(modelData.id) } } }
        Words { visible: root.h.text === ""; width: drill.inside; text: "Elige un tipo de ejercicio. Si te equivocas en algo habitual, te dice en qué." }
        Column {
            visible: root.h.text !== ""
            width: drill.inside
            spacing: 10
            Words { objectName: "regTaskText"; color: Theme.ink; font.pixelSize: 14; text: root.h.text }
            Repeater { model: root.h.given; MonoText { required property string modelData; width: drill.inside; wrapMode: Text.WordWrap; font.pixelSize: 13; text: modelData } }
            Flow {
                width: parent.width
                spacing: 8
                CommitField { id: mine; objectName: "regMine"; width: root.h.kind === "equation" ? Math.min(320, parent.width) : 130; mono: true; name: "Tu respuesta"; placeholderText: root.h.hint; value: root.h.mine; onCommitted: text => logicregisters.answer(text) }
                AcButton { objectName: "regJudge"; small: true; kind: "primary"; text: "Corregir"; onClicked: logicregisters.answer(mine.text) }
                AcButton { objectName: "regReveal"; small: true; text: root.h.shown ? "Ocultar la solución" : "Ver la solución"; onClicked: logicregisters.reveal() }
                AcButton { objectName: "regAnother"; small: true; text: "Otro"; onClicked: logicregisters.another() }
                AcButton { objectName: "regStudy"; small: true; kind: "ghost"; text: "Verlo arriba"; onClicked: logicregisters.study() }
            }
            AcText { objectName: "regVerdict"; visible: text !== ""; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: root.h.good ? Theme.success_ink : Theme.error_ink; text: (root.h.good && root.h.said !== "" ? "✓ " : "") + root.h.said }
            Repeater { model: root.h.steps; MonoText { required property string modelData; objectName: "regSolution"; width: drill.inside; wrapMode: Text.WordWrap; font.pixelSize: 13; text: modelData } }
        }
    }
}
