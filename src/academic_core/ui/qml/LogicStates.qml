// SPDX-License-Identifier: MIT
// Máquinas de estados: la tabla (o de dónde sale), el diagrama, el circuito con biestables, la simulación y la práctica.
import QtQuick
import QtQuick.Layouts
import AcademicCore 1.0

Column {
    id: root
    objectName: "logicStates"
    readonly property var a: logicstates.ask
    readonly property var v: logicstates.view
    readonly property var h: logicstates.hand
    readonly property bool wide: width >= 940
    spacing: 18
    Component.onCompleted: logicstates.start()
    Component.onDestruction: logicstates.leave()
    component Words: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary }
    component Head: AcText { wrapMode: Text.WordWrap; font.pixelSize: 15; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
    component LabelTag: AcText { height: 28; verticalAlignment: Text.AlignVCenter; font.pixelSize: 12; color: Theme.secondary }
    Words { width: root.width; text: "Circuitos que recuerdan: escribe la tabla de estados, o di qué tiene que hacer, y salen el diagrama, los estados que sobran y el circuito con biestables." }
    GridLayout {
        width: root.width
        columns: root.wide ? 2 : 1
        columnSpacing: 18; rowSpacing: 18
        AcCard {
            id: from
            Layout.fillWidth: true; Layout.preferredWidth: 6; Layout.alignment: Qt.AlignTop
            readonly property real inside: width - 2 * Theme.card_x
            Head { width: from.inside; text: "La máquina" }
            Flow { width: from.inside; spacing: 6; Repeater { model: root.a.ways; ToggleChip { required property var modelData; objectName: "statesWay:" + modelData.id; text: modelData.text; on: modelData.id === root.a.way; onClicked: logicstates.way(modelData.id) } } }
            Flow {
                visible: root.a.way === "table"
                width: from.inside
                spacing: 6
                Repeater { model: root.a.examples; AcButton { required property string modelData; required property int index; objectName: "statesTry:" + index; small: true; kind: index === root.a.example ? "primary" : "normal"; text: modelData; onClicked: logicstates.example(index) } }
                AcButton { objectName: "statesFromDraw"; small: true; text: "Lo que hay en el logigrama"; onClicked: logicstates.fromDrawing() }
            }
            Flow {
                visible: root.a.way === "detector"
                width: from.inside
                spacing: 10
                CommitField { objectName: "statesPattern"; width: 130; mono: true; name: "Secuencia que detecta"; placeholderText: "1011"; value: root.a.det.pattern; onCommitted: text => logicstates.detect("pattern", text) }
                AcSegmented { objectName: "statesDetKind"; small: true; controlled: true; model: ["Moore", "Mealy"]; currentIndex: root.a.det.kind === "mealy" ? 1 : 0; onPicked: i => logicstates.detect("kind", ["moore", "mealy"][i]) }
                AcCheckBox { objectName: "statesOverlap"; text: "Con solapamiento"; checked: root.a.det.overlap; onClicked: logicstates.detect("overlap", checked) }
            }
            Words { visible: root.a.way === "detector"; width: from.inside; font.pixelSize: 12; text: "Con solapamiento, el final de una vale como principio de la siguiente. En Moore, la salida va con el estado; en Mealy, con el estado y la entrada, y sale un ciclo antes." }
            Flow {
                visible: root.a.way === "counter"
                width: from.inside
                spacing: 10
                CommitField { objectName: "statesValues"; width: Math.min(260, from.inside); mono: true; name: "Por dónde pasa el contador"; placeholderText: "0 1 3 2, o 0..9"; value: root.a.cnt.values; onCommitted: text => logicstates.count("values", text) }
                AcCheckBox { objectName: "statesUpDown"; text: "Sentido con M"; checked: root.a.cnt.direction; onClicked: logicstates.count("direction", checked) }
                AcCheckBox { objectName: "statesEnable"; text: "Se para con E = 0"; checked: root.a.cnt.enable; onClicked: logicstates.count("enable", checked) }
            }
            Words { visible: root.a.way === "counter"; width: from.inside; font.pixelSize: 12; text: "Al llegar al último vuelve al primero. Los biestables son la cuenta." }
            CodeArea { objectName: "statesGiven"; visible: root.a.way === "circuit"; width: from.inside; lines: 5; name: "Ecuaciones del circuito"; value: root.a.given; onEdited: text => logicstates.write(text) }
            Words { visible: root.a.way === "circuit"; width: from.inside; font.pixelSize: 12; text: "Una por línea: D0, T0, J0 y K0, o S0 y R0, y las salidas. Q0 es la salida del biestable 0. Empieza todo a 0; si no, añade «inicial: 01»." }
            Flow { visible: root.a.way === "asm"; width: from.inside; spacing: 6; Repeater { model: root.a.chartTries; AcButton { required property string modelData; required property int index; objectName: "statesChartTry:" + index; small: true; text: modelData; onClicked: logicstates.chartExample(index) } } }
            CodeArea { objectName: "statesChart"; visible: root.a.way === "asm"; width: from.inside; lines: 10; name: "Carta ASM"; value: root.a.chart; onEdited: text => logicstates.writeChart(text) }
            Words { visible: root.a.way === "asm"; width: from.inside; font.pixelSize: 12; text: "Cada estado en una línea, con las salidas que valen 1: S1 / Carga. Debajo, un camino por línea: X = 1, Y = 0 → S2 / Suma. Lo que va tras la segunda barra solo sale por ese camino. «si no → S1» recoge lo demás." }
            Repeater { model: root.a.next; MonoText { required property string modelData; objectName: "statesNext"; width: from.inside; wrapMode: Text.WordWrap; text: modelData } }
            Words { visible: text !== ""; width: from.inside; text: root.a.note }
            WarnNote { objectName: "statesWrong"; visible: root.a.wrong !== ""; width: from.inside; text: root.a.wrong }
            Rectangle { width: from.inside; height: 1; color: Theme.hairline }
            Flow {
                width: from.inside
                spacing: 10
                AcSegmented { objectName: "statesKind"; small: true; controlled: true; model: ["Moore", "Mealy"]; currentIndex: root.a.kind === "mealy" ? 1 : 0; onPicked: i => logicstates.kind(["moore", "mealy"][i]) }
                Row { spacing: 6; LabelTag { text: "Entradas" } CommitField { objectName: "statesInputs"; width: 90; mono: true; name: "Entradas"; placeholderText: "ninguna"; value: root.a.inputs; onCommitted: text => logicstates.names("inputs", text) } }
                Row { spacing: 6; LabelTag { text: "Salidas" } CommitField { objectName: "statesOutputs"; width: 110; mono: true; name: "Salidas"; placeholderText: "ninguna"; value: root.a.outputs; onCommitted: text => logicstates.names("outputs", text) } }
                Row { spacing: 6; LabelTag { text: "Empieza en" } AcComboBox { objectName: "statesStart"; width: 90; model: root.a.states; currentIndex: root.a.states.indexOf(root.a.start); Accessible.name: "Estado inicial"; onActivated: i => logicstates.begin(root.a.states[i]) } }
            }
            Flickable {
                objectName: "statesGrid"
                visible: !root.a.raw
                width: from.inside
                height: cells.implicitHeight
                contentWidth: cells.implicitWidth
                interactive: contentWidth > width
                flickableDirection: Flickable.HorizontalFlick
                clip: true
                Column {
                    id: cells
                    spacing: 4
                    readonly property real cell: Math.max(62, 24 + 8 * Math.max(...root.a.states.map(e => e.length)), Math.min(110, (from.inside - 32) / root.a.heads.length - 4))
                    Row { spacing: 4; Repeater { model: root.a.heads; AcText { required property string modelData; width: cells.cell; font.pixelSize: 12; color: Theme.secondary; elide: Text.ElideRight; text: modelData } } }
                    Repeater {
                        model: root.a.rows.length
                        Row {
                            id: line
                            required property int index
                            spacing: 4
                            Repeater { model: root.a.rows[line.index]?.length ?? 0; CommitField { required property int index; objectName: "statesCell:" + line.index + ":" + index; width: cells.cell; mono: true; name: (root.a.rows[line.index]?.[0] ?? "") + ", " + (root.a.heads[index] ?? ""); value: root.a.rows[line.index]?.[index] ?? ""; onCommitted: text => logicstates.cell(line.index, index, text) } }
                            AcButton { objectName: "statesLess:" + line.index; small: true; kind: "ghost"; enabled: root.a.rows.length > 1; text: "✕"; Accessible.name: "Quitar " + (root.a.rows[line.index]?.[0] ?? ""); onClicked: logicstates.less(line.index) }
                        }
                    }
                }
            }
            Words { visible: text !== "" && !root.a.raw; width: from.inside; font.pixelSize: 12; text: root.a.order }
            CodeArea { objectName: "statesText"; visible: root.a.raw; width: from.inside; lines: 8; name: "Tabla de estados"; value: root.a.text; onEdited: text => logicstates.paste(text) }
            Flow {
                width: from.inside
                spacing: 8
                AcButton { objectName: "statesMore"; visible: !root.a.raw; small: true; enabled: !root.a.full; text: "+ Estado"; onClicked: logicstates.more() }
                AcButton { objectName: "statesRaw"; small: true; kind: "ghost"; text: root.a.raw ? "Ver en casillas" : "Escribirla como texto"; onClicked: logicstates.asText(!root.a.raw) }
            }
        }
        AcCard {
            id: seen
            Layout.fillWidth: true; Layout.preferredWidth: 6; Layout.alignment: Qt.AlignTop
            readonly property real inside: width - 2 * Theme.card_x
            Head { width: seen.inside; text: root.a.face === "asm" ? "Su carta ASM" : "Su diagrama" }
            AcSegmented { objectName: "statesFace"; small: true; controlled: true; model: ["Diagrama", "Carta ASM"]; currentIndex: root.a.face === "asm" ? 1 : 0; onPicked: i => logicstates.face(["diagram", "asm"][i]) }
            AsmCharts { objectName: "statesCharts"; visible: root.a.face === "asm" && plots.length > 0; width: seen.inside; plots: logicstates.charts; at: logicstates.now?.at ?? ""; comb: logicstates.now?.comb ?? -1 }
            Words { visible: root.a.face === "asm" && logicstates.charts.length > 0; width: seen.inside; font.pixelSize: 12; text: "Rectángulo: el estado y las salidas que da siempre. Rombo: una entrada. Redondeado: salidas que solo da por ese camino. Todo un dibujo es un ciclo de reloj." }
            Words { objectName: "statesSteady"; visible: root.a.steady; width: seen.inside; text: "Las salidas no dependen de la entrada: puede escribirse como Moore." }
            StateItem {
                id: chart
                objectName: "statesDiagram"
                property string held: ""
                property string aim: ""
                readonly property var names: (plot?.nodes ?? []).map(n => n.name)
                visible: root.a.face !== "asm" && names.length > 0
                width: seen.inside
                height: Math.min(560, Math.max(260, Math.min(width, 200 + 34 * names.length)))
                plot: logicstates.plot
                now: logicstates.now
                family: Theme.font
                colors: ({ "ink": Theme.ink, "line": Theme.secondary, "card": Theme.card, "soft": Theme.accent_soft, "hot": Theme.accent, "group0": Theme.series[0], "group1": Theme.series[1], "group2": Theme.series[2], "group3": Theme.series[3], "group4": Theme.series[4 % Theme.series.length], "group5": Theme.series[5 % Theme.series.length] })
                Accessible.role: Accessible.Graphic
                property string chosen: ""      // el que mueven las flechas
                activeFocusOnTab: true
                Keys.onPressed: e => {
                    const way = ({[Qt.Key_Left]: [-0.05, 0], [Qt.Key_Right]: [0.05, 0], [Qt.Key_Up]: [0, -0.05], [Qt.Key_Down]: [0, 0.05]})[e.key]
                    if (e.key === Qt.Key_Space || e.key === Qt.Key_Return) { chosen = names[(names.indexOf(chosen) + 1) % names.length]; e.accepted = true }
                    else if (way && names.includes(chosen)) { const p = where(chosen); logicstates.move(chosen, Math.max(0, Math.min(1, p[0] + way[0])), Math.max(0, Math.min(1, p[1] + way[1]))); logicstates.dropped(); e.accepted = true }
                }
                Rectangle { anchors.fill: parent; visible: chart.activeFocus; color: "transparent"; radius: 8; border.width: 2; border.color: Theme.accent }
                Accessible.name: "Diagrama de estados: " + names.join(", ")
                Accessible.description: (now?.text ?? "") + (activeFocus ? (chosen ? " Las flechas mueven " + chosen + "." : " Con espacio eliges un estado y con las flechas lo mueves.") : "")
                MouseArea {
                    anchors.fill: parent
                    hoverEnabled: true
                    preventStealing: chart.held !== ""
                    cursorShape: chart.aim !== "" ? Qt.SizeAllCursor : Qt.ArrowCursor
                    onPressed: mouse => { chart.held = chart.under(mouse.x, mouse.y); if (chart.held === "") mouse.accepted = false }
                    onPositionChanged: mouse => { if (chart.held !== "") { const p = chart.place(mouse.x, mouse.y); logicstates.move(chart.held, p[0], p[1]) } else chart.aim = chart.under(mouse.x, mouse.y) }
                    onReleased: { chart.held = ""; logicstates.dropped() }
                }
            }
            Words { objectName: "statesNow"; visible: text !== ""; width: seen.inside; color: Theme.ink; text: logicstates.now?.text ?? "" }
            Words { visible: chart.visible; width: seen.inside; font.pixelSize: 12; text: root.a.legend }
            Words { visible: text !== ""; width: seen.inside; color: Theme.warning_ink; text: root.v.lonely ?? "" }
            AcButton { objectName: "statesTidy"; visible: chart.visible; small: true; kind: "ghost"; text: "Volver a ponerlos en círculo"; onClicked: logicstates.tidy() }
        }
    }
    AcCard {
        id: board
        visible: root.v.ready
        width: root.width
        readonly property real inside: width - 2 * Theme.card_x
        SimKpis { objectName: "statesFacts"; width: board.inside; rows: root.v.facts ?? [] }
        NoteButton { source: "logicstates" }
        AcSegmented { objectName: "statesSection"; visible: root.width >= 480; small: true; controlled: true; model: root.a.sections.map(s => s.text); currentIndex: root.a.sections.findIndex(s => s.id === root.a.section); onPicked: i => logicstates.section(root.a.sections[i].id) }
        SimPick { visible: root.width < 480; key: "statesSection"; label: "Ver"; field: 180; rows: root.a.sections; current: root.a.section; onPicked: id => logicstates.section(id) }
        Column {
            visible: root.a.section === "reduce"
            width: board.inside
            spacing: 10
            Words { text: "Dos estados son el mismo si dan la misma salida y, con cada entrada, van a estados que también son el mismo. Se parte de los que dan la misma salida y se van separando." }
            Repeater {
                model: root.a.section === "reduce" ? root.v.splits ?? [] : []
                Column {
                    id: split
                    required property var modelData
                    width: board.inside
                    spacing: 3
                    MonoText { objectName: "statesSplit"; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; text: split.modelData.name + ":  " + split.modelData.groups }
                    Repeater { model: split.modelData.why; Words { required property string modelData; width: split.width; font.pixelSize: 12; text: modelData } }
                }
            }
            Words { visible: (root.v.same ?? []).length === 0; color: Theme.ink; text: "No sobra ningún estado." }
            Repeater { model: root.v.same ?? []; Words { required property string modelData; objectName: "statesSame"; width: board.inside; color: Theme.success_ink; text: modelData } }
            MonoText { objectName: "statesSmall"; visible: text !== ""; width: parent.width; text: root.v.small ?? "" }
        }
        Column {
            id: build
            visible: root.a.section === "build"
            width: board.inside
            spacing: 12
            Flow {
                width: parent.width
                spacing: 12
                Row { spacing: 8; LabelTag { text: "Biestables" } AcSegmented { objectName: "statesFlip"; small: true; controlled: true; model: root.a.flips; currentIndex: root.a.flips.indexOf(root.a.opt.flip); onPicked: i => logicstates.choose("flip", root.a.flips[i]) } }
                SimPick { key: "statesCode"; label: "Código de los estados"; field: 150; rows: root.a.codes; current: root.a.opt.code; onPicked: id => logicstates.choose("code", id) }
                SimPick { key: "statesUnused"; label: "Códigos sin estado"; field: 140; rows: root.a.unused; current: root.a.opt.unused; onPicked: id => logicstates.choose("unused", id) }
                AcCheckBox { objectName: "statesReduce"; text: "Quitar antes los que sobran"; checked: root.a.opt.reduce; onClicked: logicstates.choose("reduce", checked) }
            }
            WarnNote { objectName: "statesRefused"; visible: (root.v.refused ?? "") !== ""; width: parent.width; text: root.v.refused ?? "" }
            MonoText { visible: text !== ""; width: parent.width; wrapMode: Text.WordWrap; text: (root.v.codes ?? []).join("    ") }
            Repeater {
                model: root.v.equations ?? []
                Item {
                    id: formula
                    required property var modelData
                    width: build.width
                    height: Math.max(26, words.implicitHeight)
                    MonoText { id: words; objectName: "statesEquation"; width: Math.min(implicitWidth, parent.width - 80); anchors.verticalCenter: parent.verticalCenter; wrapMode: Text.WordWrap; font.pixelSize: 13; text: formula.modelData.text }
                    AcButton { objectName: "statesMap:" + formula.modelData.id; visible: formula.modelData.map; anchors { left: words.right; leftMargin: 6; verticalCenter: parent.verticalCenter } small: true; kind: "ghost"; text: "Su mapa"; Accessible.name: "Mapa de Karnaugh de " + formula.modelData.id; onClicked: logicstates.toTable(formula.modelData.id) }
                }
            }
            Words { objectName: "statesChecked"; visible: root.v.synth ?? false; color: root.v.checked ? Theme.success_ink : Theme.error_ink; text: root.v.checked ? "✓ Comprobado: con estas ecuaciones hace lo mismo que la tabla." : "Estas ecuaciones no hacen lo mismo que la tabla." }
            Words { objectName: "statesLost"; visible: (root.v.lost ?? "") !== ""; color: root.v.stuck ? Theme.warning_ink : Theme.secondary; text: "Si arranca en un código sin estado: " + (root.v.lost ?? "") }
            AcButton { objectName: "statesToDraw"; visible: root.v.synth ?? false; kind: "primary"; text: "Abrir en el logigrama"; onClicked: logicstates.toDraw() }
            Head { visible: root.v.synth ?? false; width: parent.width; text: "Qué necesita cada biestable" }
            Words { visible: root.v.synth ?? false; font.pixelSize: 12; text: "Pulsa una fila para ver por qué. X es «da igual»." }
            Repeater { model: root.v.why ?? []; Words { required property string modelData; objectName: "statesWhy"; width: build.width; color: Theme.ink; text: modelData } }
            PickTable { objectName: "statesNeeds"; visible: root.v.synth ?? false; width: parent.width; heads: root.v.heads ?? []; shares: heads.map(() => 10); least: 62; rows: root.a.section === "build" ? root.v.rows ?? [] : []; now: root.v.row ?? -1; onChosen: i => logicstates.look(i) }
            Head { visible: (root.v.rivals ?? []).length > 0; width: parent.width; text: "Qué sale más corto" }
            PickTable { objectName: "statesRivals"; visible: (root.v.rivals ?? []).length > 0; width: parent.width; heads: ["Código y biestable", "Biestables", "Letras", "Términos"]; shares: [16, 8, 8, 8]; least: 80; rows: root.v.rivals ?? []; now: root.v.rival ?? -1; onChosen: i => logicstates.pick(root.v.rivalIds[i][0], root.v.rivalIds[i][1]) }
            Words { visible: (root.v.rivals ?? []).length > 0; font.pixelSize: 12; text: "Letras y términos de todas las ecuaciones, sumados una a una: no cuenta lo que dos ecuaciones puedan compartir, ni otras formas de repartir los códigos." }
        }
        Column {
            visible: root.a.section === "run"
            width: board.inside
            spacing: 10
            Flow {
                width: parent.width
                spacing: 8
                CommitField { objectName: "statesSeq"; width: Math.min(320, board.inside); mono: true; name: root.a.free ? "Cuántos ciclos" : "Entradas, una por ciclo"; value: root.a.seq; onCommitted: text => logicstates.feed(text) }
                AcButton { objectName: "statesTour"; small: true; text: root.a.free ? "Dar dos vueltas" : "Pasar por todas las flechas"; onClicked: logicstates.tour() }
            }
            WarnNote { visible: root.a.seqWrong !== ""; width: parent.width; text: root.a.seqWrong }
            Flow {
                visible: root.a.last >= 0
                width: parent.width
                spacing: 8
                AcButton { objectName: "statesFirst"; small: true; text: "Al principio"; enabled: root.a.at >= 0; onClicked: logicstates.go(-1) }
                AcButton { objectName: "statesBack"; small: true; text: "‹ Atrás"; enabled: root.a.at >= 0; onClicked: logicstates.go(root.a.at - 1) }
                AcButton { objectName: "statesStep"; small: true; kind: "primary"; text: "Siguiente ciclo ›"; enabled: root.a.at < root.a.last; onClicked: logicstates.go(root.a.at + 1) }
                FilmButton { key: "statesSave"; bridge: logicstates }
            }
            WarnNote { objectName: "statesUnsaved"; visible: text !== ""; width: parent.width; text: root.a.unsaved ?? "" }
            Words { visible: root.a.last >= 0; color: Theme.ink; text: logicstates.now?.text ?? "" }
            WaveItem {
                id: wave
                objectName: "statesWaves"
                visible: (plot?.rows?.length ?? 0) > 0
                width: board.inside
                height: implicitHeight
                names: Math.min(140, Math.max(64, width * 0.1))
                plot: logicstates.waves
                family: Theme.font
                colors: ({ "ink": Theme.ink, "dim": Theme.secondary, "grid": Theme.hairline, "soft": Theme.accent_soft, "input": Theme.series[0], "output": Theme.series[1], "wrong": Theme.error_bg, "bad": Theme.error_ink, "mark": Theme.accent, "card": Theme.card })
                activeFocusOnTab: visible
                Accessible.role: Accessible.Graphic
                Accessible.name: "Cronograma de la máquina de estados"
                Accessible.description: logicstates.now?.text ?? ""
                Keys.onLeftPressed: logicstates.go(root.a.at - 1)
                Keys.onRightPressed: logicstates.go(root.a.at + 1)
                TapHandler { onTapped: point => { const s = wave.under(point.position.x, point.position.y); if (s.inside) logicstates.go(s.slot) } }
            }
            Words { font.pixelSize: 12; text: "Pulsa un ciclo para verlo en el diagrama. El estado cambia con el flanco de subida que cierra cada ciclo. Sin retardos." }
        }
    }
    AcCard {
        id: drill
        width: root.width
        readonly property real inside: width - 2 * Theme.card_x
        Head { width: drill.inside; text: "Practicar" }
        Flow { width: drill.inside; spacing: 6; Repeater { model: root.h.kinds; ToggleChip { required property var modelData; objectName: "statesTask:" + modelData.id; text: modelData.text; on: modelData.id === root.h.kind; onClicked: logicstates.practise(modelData.id) } } }
        Words { visible: root.h.text === ""; width: drill.inside; text: "Elige un tipo de ejercicio. Se corrige cualquier respuesta que haga lo mismo, aunque los estados se llamen de otra forma." }
        Column {
            visible: root.h.text !== ""
            width: drill.inside
            spacing: 10
            Words { objectName: "statesTaskText"; color: Theme.ink; font.pixelSize: 14; text: root.h.text }
            MonoText { visible: text !== ""; width: parent.width; font.pixelSize: 13; text: root.h.given }
            AsmCharts { objectName: "statesTaskCharts"; visible: plots.length > 0; width: parent.width; plots: root.h.charts }
            CodeArea { id: mine; objectName: "statesMine"; width: parent.width; lines: 5; name: "Tu respuesta"; value: root.h.mine; onEdited: text => logicstates.answer(text) }
            Words { font.pixelSize: 12; text: root.h.how }
            Flow {
                width: parent.width
                spacing: 8
                AcButton { objectName: "statesJudge"; kind: "primary"; text: "Corregir"; onClicked: { mine.flush(); logicstates.judge() } }
                AcButton { objectName: "statesReveal"; text: root.h.shown ? "Ocultar la solución" : "Ver una solución"; onClicked: logicstates.reveal() }
                AcButton { objectName: "statesAnother"; text: "Otro"; onClicked: logicstates.another() }
                AcButton { objectName: "statesStudy"; kind: "ghost"; text: "Verlo arriba"; onClicked: logicstates.study() }
            }
            AcText { objectName: "statesVerdict"; visible: text !== ""; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: root.h.good ? Theme.success_ink : Theme.error_ink; text: (root.h.good && root.h.said !== "" ? "✓ " : "") + root.h.said }
            PickTable { objectName: "statesPath"; visible: root.h.path.length > 0; width: parent.width; choosable: false; heads: ["Ciclo", "Entrada", "Tu estado", "Tu salida", "Estado", "Salida"]; shares: heads.map(() => 10); least: 70; rows: root.h.path }
            MonoText { objectName: "statesSolution"; visible: text !== ""; width: parent.width; font.pixelSize: 13; text: root.h.solution }
        }
    }
}
