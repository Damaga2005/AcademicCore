// SPDX-License-Identifier: MIT
// Circuitos asíncronos: analizar uno que se realimenta o diseñarlo desde su tabla de flujo, recorrerlo cambio a cambio y practicar.
import QtQuick
import QtQuick.Layouts
import AcademicCore 1.0

Column {
    id: root
    objectName: "logicAsync"
    readonly property var a: logicasync.ask
    readonly property var v: logicasync.view
    readonly property var w: logicasync.walk
    readonly property var h: logicasync.hand
    readonly property bool wide: width >= 940
    readonly property bool given: a.way === "circuit"
    spacing: 18
    Component.onCompleted: logicasync.start()
    Component.onDestruction: logicasync.leave()
    component Words: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary }
    component Small: Words { font.pixelSize: 12 }
    component Head: AcText { wrapMode: Text.WordWrap; font.pixelSize: 15; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
    component LabelTag: AcText { height: 28; verticalAlignment: Text.AlignVCenter; font.pixelSize: 12; color: Theme.secondary }
    Words { width: root.width; text: "Circuitos que recuerdan sin reloj: puertas que se realimentan. Las entradas cambian de una en una, cuando el circuito ya está quieto." }
    GridLayout {
        width: root.width
        columns: root.wide ? 2 : 1
        columnSpacing: 18; rowSpacing: 18
        AcCard {
            id: from
            Layout.fillWidth: true; Layout.preferredWidth: 6; Layout.alignment: Qt.AlignTop
            readonly property real inside: width - 2 * Theme.card_x
            Head { width: from.inside; text: root.given ? "El circuito" : "La tabla de flujo" }
            Flow { width: from.inside; spacing: 6; Repeater { model: root.a.ways; ToggleChip { required property var modelData; objectName: "asyncWay:" + modelData.id; text: modelData.text; on: modelData.id === root.a.way; onClicked: logicasync.way(modelData.id) } } }
            Flow {
                width: from.inside
                spacing: 6
                Repeater { model: root.a.examples; AcButton { required property string modelData; required property int index; objectName: "asyncTry:" + index; small: true; kind: index === root.a.example ? "primary" : "normal"; text: modelData; onClicked: logicasync.example(index) } }
                AcButton { objectName: "asyncFromDraw"; visible: root.given; small: true; text: "Lo que hay en el logigrama"; onClicked: logicasync.fromDrawing() }
            }
            CodeArea { objectName: "asyncCircuit"; visible: root.given; width: from.inside; lines: 6; name: "Ecuaciones del circuito"; value: root.a.circuit; onEdited: text => logicasync.write(text) }
            Small { visible: root.given; width: from.inside; text: "Una por línea. Lo que aparece también a la derecha se realimenta y es variable de estado; lo demás son salidas. Con latches, escribe S1 y R1 de cada uno: su estado se llama y1. Si se activan con 0, añade «latch: NAND»." }
            Flow {
                visible: !root.given
                width: from.inside
                spacing: 10
                Row { spacing: 6; LabelTag { text: "Entradas" } CommitField { objectName: "asyncInputs"; width: 90; mono: true; name: "Entradas"; value: root.a.inputs; onCommitted: text => logicasync.names("inputs", text) } }
                Row { spacing: 6; LabelTag { text: "Salidas" } CommitField { objectName: "asyncOutputs"; width: 90; mono: true; name: "Salidas"; placeholderText: "ninguna"; value: root.a.outputs; onCommitted: text => logicasync.names("outputs", text) } }
                AcSegmented { objectName: "asyncApart"; visible: root.a.outputs !== ""; Accessible.name: "La salida se da"; small: true; controlled: true; model: ["Por estado", "Por casilla"]; currentIndex: root.a.moore ? 0 : 1; onPicked: i => logicasync.apart(i === 0) }
            }
            Flickable {
                objectName: "asyncGrid"
                visible: !root.given && !root.a.raw
                width: from.inside
                height: cells.implicitHeight
                contentWidth: cells.implicitWidth
                interactive: contentWidth > width
                flickableDirection: Flickable.HorizontalFlick
                clip: true
                Column {
                    id: cells
                    spacing: 4
                    readonly property real cell: Math.max(56, Math.min(96, (from.inside - 32) / root.a.heads.length - 4))
                    Row { spacing: 4; Repeater { model: root.a.heads; AcText { required property string modelData; width: cells.cell; font.pixelSize: 12; color: Theme.secondary; elide: Text.ElideRight; text: modelData } } }
                    Repeater {
                        model: root.a.rows.length
                        Row {
                            id: line
                            required property int index
                            spacing: 4
                            Repeater { model: root.a.rows[line.index]?.length ?? 0; CommitField { required property int index; objectName: "asyncCell:" + line.index + ":" + index; width: cells.cell; mono: true; name: (root.a.rows[line.index]?.[0] ?? "") + ", " + (root.a.heads[index] ?? ""); value: root.a.rows[line.index]?.[index] ?? ""; onCommitted: text => logicasync.cell(line.index, index, text) } }
                            AcButton { objectName: "asyncLess:" + line.index; small: true; kind: "ghost"; enabled: root.a.rows.length > 1; text: "✕"; Accessible.name: "Quitar " + (root.a.rows[line.index]?.[0] ?? ""); onClicked: logicasync.less(line.index) }
                        }
                    }
                }
            }
            CodeArea { objectName: "asyncText"; visible: !root.given && root.a.raw; width: from.inside; lines: 8; name: "Tabla de flujo"; value: root.a.text; onEdited: text => logicasync.paste(text) }
            Flow {
                visible: !root.given
                width: from.inside
                spacing: 8
                AcButton { objectName: "asyncMore"; visible: !root.a.raw; small: true; enabled: !root.a.full; text: "+ Estado"; onClicked: logicasync.more() }
                AcButton { objectName: "asyncRaw"; small: true; kind: "ghost"; text: root.a.raw ? "Ver en casillas" : "Escribirla como texto"; onClicked: logicasync.asText(!root.a.raw) }
            }
            Small { visible: !root.given; width: from.inside; text: "Una fila por estado y una columna por entrada, cambiando un bit cada vez. En cada casilla, a qué estado va; si es el mismo, ahí se queda quieto. El guion es «no puede pasar»." + (root.a.moore ? "" : " Con salida: b,1.") }
            WarnNote { objectName: "asyncWrong"; visible: root.a.wrong !== ""; width: from.inside; text: root.a.wrong }
        }
        AcCard {
            id: play
            Layout.fillWidth: true; Layout.preferredWidth: 6; Layout.alignment: Qt.AlignTop
            readonly property real inside: width - 2 * Theme.card_x
            Head { width: play.inside; text: root.given ? "Qué hace" : "Qué hace el circuito que sale" }
            Words { visible: !root.w.on; width: play.inside; text: root.given || root.v.ready !== true ? "Aquí se ve cuando el circuito esté bien escrito." : "No hay circuito que recorrer." }
            Column {
                visible: root.w.on
                width: play.inside
                spacing: 12
                FlowGrid { objectName: "asyncMap"; width: parent.width; choosable: true; board: root.w.grid ?? ({}); row: root.w.row ?? -1; col: root.w.col ?? -1; onChosen: (row, col) => logicasync.stand(row, col) }
                Small { text: "En cada casilla, el código al que va. Las rodeadas están quietas. Con ! puede acabar mal u oscilar; con * hay una carrera sin peligro." }
                Words { objectName: "asyncNow"; color: Theme.ink; font.pixelSize: 14; text: root.w.text ?? "" }
                Flow {
                    visible: (root.w.choices ?? []).length > 0
                    width: parent.width
                    spacing: 8
                    Repeater { model: root.w.choices ?? []; AcButton { required property string modelData; required property int index; objectName: "asyncWin:" + index; small: true; kind: "primary"; text: modelData.startsWith("oscila") ? "Oscila" : "Acaba en " + modelData; onClicked: logicasync.win(index) } }
                }
                Flow {
                    width: parent.width
                    spacing: 8
                    Repeater { model: root.w.inputs ?? []; AcButton { required property var modelData; required property int index; objectName: "asyncFlip:" + index; small: true; enabled: root.w.free ?? false; text: "Poner " + modelData.name + " a " + modelData.next; onClicked: logicasync.flip(index) } }
                    AcButton { objectName: "asyncBack"; small: true; kind: "ghost"; enabled: root.w.undo ?? false; text: "‹ Atrás"; onClicked: logicasync.back() }
                }
                WaveItem {
                    objectName: "asyncWaves"
                    visible: (plot?.rows?.length ?? 0) > 0
                    width: parent.width
                    height: implicitHeight
                    names: Math.min(120, Math.max(56, width * 0.1))
                    plot: logicasync.waves
                    family: Theme.font
                    colors: ({ "ink": Theme.ink, "dim": Theme.secondary, "grid": Theme.hairline, "soft": Theme.accent_soft, "input": Theme.series[0], "output": Theme.series[1], "wrong": Theme.error_bg, "bad": Theme.error_ink, "mark": Theme.accent, "card": Theme.card })
                    Accessible.role: Accessible.Graphic
                    Accessible.name: "Cronograma del recorrido"
                    Accessible.description: root.w.text ?? ""
                }
                Small { visible: (logicasync.waves?.rows?.length ?? 0) > 0; text: "Las líneas separan un cambio del siguiente. El ancho no es tiempo: no se sabe cuánto tarda cada variable." }
                AcButton { objectName: "asyncToDraw"; small: true; text: "Abrir en el logigrama"; onClicked: logicasync.toDraw() }
            }
        }
    }
    AcCard {
        id: board
        visible: root.v.ready ?? false
        width: root.width
        readonly property real inside: width - 2 * Theme.card_x
        SimKpis { objectName: "asyncFacts"; width: board.inside; rows: root.v.facts ?? [] }
        TakeAway { visible: root.v.ready && root.a.wrong === ""; width: board.inside; source: "logicasync"; steps: (logicasync.waves.rows?.length ?? 0) > 0 }
        Column {
            visible: root.given
            width: board.inside
            spacing: 10
            Repeater { model: root.v.next ?? []; MonoText { required property string modelData; objectName: "asyncNext"; width: board.inside; wrapMode: Text.WordWrap; font.pixelSize: 13; text: modelData } }
            Words { objectName: "asyncForbidden"; visible: text !== ""; color: root.v.clash ? Theme.warning_ink : Theme.success_ink; text: root.v.forbidden ?? "" }
            Words { visible: text !== ""; color: Theme.warning_ink; text: root.v.empty ?? "" }
            Head { visible: (root.v.troubles ?? []).length > 0; width: parent.width; text: "Cambios que no van directos" }
            PickTable { objectName: "asyncTroubles"; visible: rows.length > 0; width: parent.width; heads: root.v.heads ?? []; shares: [8, 10, 14, 14]; least: 96; rows: root.v.troubles ?? []; onChosen: i => logicasync.trouble(i) }
            Small { visible: (root.v.troubles ?? []).length > 0; text: "Pulsa uno para verlo arriba. Se cuentan todos los órdenes en que pueden cambiar las variables." }
            Words { visible: root.v.ready === true && root.given && (root.v.troubles ?? []).length === 0; color: Theme.success_ink; text: "Todos los cambios van directos: no hay carreras ni oscilaciones." }
            Small { text: "Se supone que cada variable de estado tarda lo suyo y que el resto de puertas no tardan. No dice nada de los picos dentro de las puertas." }
        }
        AcSegmented { objectName: "asyncSection"; visible: !root.given && root.width >= 480; small: true; controlled: true; model: root.a.sections.map(s => s.text); currentIndex: root.a.sections.findIndex(s => s.id === root.a.section); onPicked: i => logicasync.section(root.a.sections[i].id) }
        SimPick { visible: !root.given && root.width < 480; key: "asyncSection"; label: "Ver"; field: 180; rows: root.a.sections; current: root.a.section; onPicked: id => logicasync.section(id) }
        Column {
            visible: !root.given && root.a.section === "merge"
            width: board.inside
            spacing: 10
            Flow {
                width: parent.width
                spacing: 14
                AcCheckBox { width: Math.min(implicitWidth, board.inside); objectName: "asyncReduce"; text: "Juntar las filas que se pueda"; checked: root.a.opt.reduce; onClicked: logicasync.choose("reduce", checked) }
                AcCheckBox { width: Math.min(implicitWidth, board.inside); objectName: "asyncTrim"; text: "Vaciar antes las casillas a las que no se llega"; checked: root.a.opt.trim; onClicked: logicasync.choose("trim", checked) }
            }
            Small { visible: text !== ""; text: root.v.gone ?? "" }
            Words { text: "Dos filas se pueden juntar si no se contradicen: ni en la salida, ni en los estados a los que van. En la escalera, ✓ es que sí y ✕ que no; las parejas son las que también habría que juntar, en rojo si no se puede." }
            FlowGrid { objectName: "asyncStairs"; width: parent.width; least: 48; board: root.v.stairs ?? ({}) }
            Words { objectName: "asyncMost"; text: root.v.most ?? "" }
            Words { objectName: "asyncGroups"; color: Theme.ink; text: (root.v.groups ?? "") + ((root.v.others ?? 0) > 0 ? " Hay " + (root.v.others === 1 ? "otra forma" : "otras " + root.v.others + " formas") + " con las mismas filas." : "") }
            Words { visible: root.v.sure === false; color: Theme.warning_ink; text: "Hay demasiadas combinaciones: puede haber una forma con menos filas." }
        }
        Column {
            visible: !root.given && root.a.section === "codes"
            width: board.inside
            spacing: 10
            Words { text: "Si un cambio mueve dos variables a la vez, no se sabe cuál llega antes. Se buscan códigos en los que cada cambio mueva una sola, dando un rodeo si hace falta." }
            Repeater { model: root.v.merged ?? []; Small { required property string modelData; width: board.inside; text: modelData } }
            Flow {
                width: parent.width
                spacing: 8
                LabelTag { text: "Mis códigos, para " + (root.v.order ?? "") }
                CommitField { objectName: "asyncCodes"; width: 190; mono: true; name: "Códigos de los estados"; placeholderText: "los mejores"; value: root.a.opt.codes; onCommitted: text => logicasync.choose("codes", text) }
                AcButton { objectName: "asyncBest"; visible: root.a.opt.codes !== ""; small: true; text: "Los mejores"; onClicked: logicasync.choose("codes", "") }
            }
            WarnNote { objectName: "asyncRefused"; visible: text !== ""; width: parent.width; text: root.v.refused ?? "" }
            Words { visible: root.v.best === false; color: Theme.warning_ink; text: "No se han probado todos los códigos: puede haberlos mejores." }
            GridLayout {
                width: parent.width
                columns: root.wide ? 2 : 1
                columnSpacing: 24; rowSpacing: 12
                Column { Layout.fillWidth: true; Layout.preferredWidth: 10; Layout.alignment: Qt.AlignTop; spacing: 6; Small { text: "Tabla con la que se sigue" } FlowGrid { objectName: "asyncSmall"; width: parent.width; board: root.v.small ?? ({}) } }
                Column { visible: root.v.built ?? false; Layout.fillWidth: true; Layout.preferredWidth: 10; Layout.alignment: Qt.AlignTop; spacing: 6; Small { text: "Con sus códigos" } FlowGrid { objectName: "asyncCoded"; width: parent.width; board: root.v.coded ?? ({}) } }
            }
        }
        Column {
            id: build
            visible: !root.given && root.a.section === "build"
            width: board.inside
            spacing: 10
            Flow {
                width: parent.width
                spacing: 14
                AcSegmented { objectName: "asyncLatch"; small: true; controlled: true; model: ["Solo puertas", "Latches SR"]; currentIndex: root.a.opt.latch ? 1 : 0; onPicked: i => logicasync.choose("latch", i === 1) }
                AcCheckBox { width: Math.min(implicitWidth, board.inside); objectName: "asyncClean"; text: "Añadir términos para que no haya picos"; checked: root.a.opt.clean; onClicked: logicasync.choose("clean", checked) }
            }
            WarnNote { visible: text !== ""; width: parent.width; text: root.v.refused ?? "" }
            Repeater { model: root.v.equations ?? []; MonoText { required property string modelData; objectName: "asyncEquation"; width: build.width; wrapMode: Text.WordWrap; font.pixelSize: 14; text: modelData } }
            Words { objectName: "asyncWorks"; visible: root.v.built ?? false; color: root.v.works ? Theme.success_ink : Theme.error_ink; text: root.v.works ? "✓ Comprobado: con cada cambio acaba donde dice la tabla, cambien las variables en el orden que cambien." : "Este circuito no hace lo que dice la tabla." }
            Small { objectName: "asyncSpare"; visible: root.v.spare ?? false; text: "S y R solo coinciden a 1 en casillas vacías, a las que no se llega cambiando una entrada cada vez." }
            Words { objectName: "asyncLate"; visible: text !== ""; color: root.v.late?.tone === "good" ? Theme.success_ink : root.v.late?.tone === "bad" ? Theme.error_ink : Theme.warning_ink; text: root.v.late?.text ?? "" }
            Head { width: parent.width; text: "Riesgos esenciales" }
            Words { visible: (root.v.hazards ?? []).length === 0; text: (root.v.unsure ?? 0) > 0 ? "No se ve ninguno, pero hay " + (root.v.unsure === 1 ? "un cambio" : root.v.unsure + " cambios") + " que no se puede decidir porque pasa por casillas vacías." : "No hay ninguno." }
            Repeater { model: root.v.hazards ?? []; Words { required property string modelData; objectName: "asyncHazard"; width: build.width; color: Theme.ink; text: modelData } }
            Small { visible: (root.v.hazards ?? []).length > 0; text: "Son de la tabla, no de las ecuaciones: si una puerta tarda en enterarse de que la entrada ha cambiado, el circuito puede seguir de largo. Se evitan retrasando el lazo." }
            AcButton { objectName: "asyncAnalyse"; visible: root.v.built ?? false; small: true; text: "Analizar este circuito"; onClicked: logicasync.analyse() }
        }
    }
    AcCard {
        id: drill
        width: root.width
        readonly property real inside: width - 2 * Theme.card_x
        Head { width: drill.inside; text: "Practicar" }
        Flow { width: drill.inside; spacing: 6; Repeater { model: root.h.kinds; ToggleChip { required property var modelData; objectName: "asyncTask:" + modelData.id; text: modelData.text; on: modelData.id === root.h.kind; onClicked: logicasync.practise(modelData.id) } } }
        Words { visible: root.h.text === ""; width: drill.inside; text: "Elige un tipo de ejercicio. Si fallas, te dice en qué casilla." }
        Column {
            visible: root.h.text !== ""
            width: drill.inside
            spacing: 10
            Words { objectName: "asyncTaskText"; color: Theme.ink; font.pixelSize: 14; text: root.h.text }
            MonoText { visible: text !== ""; width: parent.width; font.pixelSize: 13; text: root.h.given }
            CodeArea { id: mine; objectName: "asyncMine"; width: parent.width; lines: root.h.tall ? 4 : 1; name: "Tu respuesta"; value: root.h.mine; onEdited: text => logicasync.answer(text) }
            Flow {
                width: parent.width
                spacing: 8
                AcButton { objectName: "asyncJudge"; kind: "primary"; text: "Corregir"; onClicked: { mine.flush(); logicasync.judge() } }
                AcButton { objectName: "asyncReveal"; text: root.h.shown ? "Ocultar la solución" : "Ver una solución"; onClicked: logicasync.reveal() }
                AcButton { objectName: "asyncAnother"; text: "Otro"; onClicked: logicasync.another() }
                AcButton { objectName: "asyncStudy"; kind: "ghost"; text: "Verlo arriba"; onClicked: logicasync.study() }
            }
            AcText { objectName: "asyncVerdict"; visible: text !== ""; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: root.h.good ? Theme.success_ink : Theme.error_ink; text: (root.h.good && root.h.said !== "" ? "✓ " : "") + root.h.said }
            MonoText { objectName: "asyncSolution"; visible: text !== ""; width: parent.width; font.pixelSize: 13; text: root.h.solution }
        }
    }
}
