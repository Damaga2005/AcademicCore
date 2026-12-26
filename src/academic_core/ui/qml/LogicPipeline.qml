// SPDX-License-Identifier: MIT
// Segmentación: el programa etapa a etapa, por qué espera cada instrucción, el CPI medio y la práctica.
import QtQuick
import QtQuick.Layouts
import AcademicCore 1.0

Column {
    id: root
    objectName: "logicPipeline"
    readonly property var a: logicpipe.ask
    readonly property var v: logicpipe.view
    readonly property var h: logicpipe.hand
    readonly property var m: logicpipe.means
    readonly property bool wide: width >= 940
    spacing: 18
    component Words: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary }
    component Small: Words { font.pixelSize: 12 }
    component Head: AcText { wrapMode: Text.WordWrap; font.pixelSize: 15; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
    Words { width: root.width; text: "Cada instrucción pasa por cinco etapas y la siguiente entra sin esperar a que acabe. Si necesita un dato que aún no está, o si hay un salto, se pierden ciclos." }
    GridLayout {
        width: root.width
        columns: root.wide ? 2 : 1
        columnSpacing: 18; rowSpacing: 18
        AcCard {
            id: from
            Layout.fillWidth: true; Layout.preferredWidth: 5; Layout.alignment: Qt.AlignTop
            readonly property real inside: width - 2 * Theme.card_x
            Head { width: from.inside; text: "El programa" }
            Flow { width: from.inside; spacing: 6; Repeater { model: root.a.examples; AcButton { required property string modelData; required property int index; objectName: "pipeTry:" + index; small: true; kind: index === root.a.example ? "primary" : "normal"; text: modelData; width: Math.min(implicitWidth, from.inside); onClicked: logicpipe.example(index) } } }
            CodeArea { objectName: "pipeText"; width: from.inside; lines: 10; name: "Programa"; value: root.a.text; onEdited: text => logicpipe.write(text) }
            WarnNote { objectName: "pipeWrong"; visible: root.a.wrong !== ""; width: from.inside; text: root.a.wrong }
            Small { width: from.inside; text: "Registros como $t0, R1 o x5. Todos empiezan en 0, salvo que se diga: R4 = 3. La memoria, igual: M[100] = 7, 8." }
        }
        AcCard {
            id: how
            Layout.fillWidth: true; Layout.preferredWidth: 5; Layout.alignment: Qt.AlignTop
            readonly property real inside: width - 2 * Theme.card_x
            Head { width: how.inside; text: "El procesador" }
            AcCheckBox { objectName: "pipeForward"; width: how.inside; text: "Adelantar resultados"; checked: root.a.forward; onClicked: logicpipe.put("forward", checked ? "1" : "0") }
            Small { width: how.inside; text: root.a.forward ? "Un resultado se usa en cuanto sale, sin esperar a que se escriba en su registro." : "Cada instrucción espera a que el dato esté escrito en su registro." }
            AcCheckBox { objectName: "pipeSame"; visible: !root.a.forward; width: how.inside; text: how.inside < 330 ? "Escribir y leer a la vez" : "Un registro se escribe y se lee en el mismo ciclo"; checked: root.a.same; onClicked: logicpipe.put("same", checked ? "1" : "0") }
            AcCheckBox { objectName: "pipeLate"; visible: root.a.forward; width: how.inside; text: how.inside < 330 ? "Hasta MEM, para sw" : "Adelantar también hasta MEM lo que guarda un sw"; checked: root.a.late; onClicked: logicpipe.put("late", checked ? "1" : "0") }
            SimPick { key: "pipeWhere"; label: "Se sabe si salta en"; field: 90; rows: root.a.wheres; current: root.a.where; onPicked: id => logicpipe.put("where", id) }
            SimPick { key: "pipeGuess"; label: "Mientras"; field: Math.min(230, how.inside - 80); rows: root.a.guesses; current: root.a.guess; onPicked: id => logicpipe.put("guess", id) }
            Small { width: how.inside; text: ({ wait: "No se busca nada hasta saber por dónde sigue.", no: "Se busca la siguiente. Si al final salta, se anula lo buscado.", yes: "Se busca el destino en cuanto se conoce, al acabar ID. Si no salta, se anula.", slot: "La instrucción que va detrás del salto se ejecuta siempre. Cambia lo que hace el programa." })[root.a.guess] }
            SimKpis { visible: root.v.ready; width: how.inside; most: 2; rows: root.v.facts ?? [] }
            TakeAway { visible: root.v.ready && root.a.wrong === ""; source: "logicpipe"; width: parent.width }
        }
    }
    AcCard {
        id: film
        visible: root.v.ready
        width: root.width
        readonly property real inside: width - 2 * Theme.card_x
        readonly property real names: inside < 420 ? inside * 0.36 : 210
        readonly property int cell: inside < 420 ? 33 : 38
        Head { width: film.inside; text: "Etapa a etapa" }
        Row {
            width: film.inside
            Column {
                width: film.names
                Item { width: 1; height: 24 }
                Repeater {
                    model: root.v.rows ?? []
                    Rectangle {
                        id: line
                        required property var modelData
                        required property int index
                        objectName: "pipeRow:" + index
                        width: film.names - 8; height: 28; radius: 6
                        color: index === root.v.row ? Theme.accent_soft : over.hovered ? Theme.field : "transparent"
                        border.width: activeFocus ? 2 : 0; border.color: Theme.accent
                        activeFocusOnTab: true
                        Accessible.role: Accessible.Button
                        Accessible.name: modelData.text + (modelData.lost ? ", anulada" : "")
                        Accessible.onPressAction: logicpipe.look(index)
                        Keys.onReturnPressed: logicpipe.look(index)
                        Keys.onSpacePressed: logicpipe.look(index)
                        HoverHandler { id: over; cursorShape: Qt.PointingHandCursor }
                        TapHandler { onTapped: logicpipe.look(line.index) }
                        MonoText { x: 6; width: parent.width - 10; anchors.verticalCenter: parent.verticalCenter; elide: Text.ElideRight; font.pixelSize: 12; font.strikeout: line.modelData.lost; color: line.modelData.lost ? Theme.secondary : Theme.ink; text: line.modelData.text }
                    }
                }
            }
            Flickable {
                id: roll
                objectName: "pipeFilm"
                width: film.inside - film.names
                height: grid.height
                contentWidth: grid.width
                interactive: contentWidth > width
                flickableDirection: Flickable.HorizontalFlick
                clip: true
                readonly property var now: (root.v.rows ?? [])[root.v.row ?? 0]
                onNowChanged: {
                    if (!now) return
                    const x = (now.from - 1) * film.cell, w = now.cells.length * film.cell
                    if (x < contentX) contentX = x
                    else if (x + w > contentX + width) contentX = Math.max(0, Math.min(x, x + w - width))
                }
                Item {
                    id: grid
                    width: (root.v.cycles ?? 0) * film.cell
                    height: 24 + (root.v.rows ?? []).length * 28
                    Repeater { model: root.v.cycles ?? 0; AcText { required property int index; x: index * film.cell; width: film.cell; height: 24; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter; font.pixelSize: 11; color: Theme.secondary; text: index + 1 } }
                    Repeater {
                        model: root.v.rows ?? []
                        Row {
                            id: strip
                            required property var modelData
                            required property int index
                            x: (modelData.from - 1) * film.cell; y: 24 + index * 28
                            Repeater {
                                model: strip.modelData.cells
                                Item {
                                    id: box
                                    required property string modelData
                                    required property int index
                                    readonly property bool waits: modelData === "·"
                                    readonly property bool dead: modelData === "×" || modelData === "…"
                                    objectName: "pipeCell:" + strip.index + ":" + index
                                    width: film.cell; height: 28
                                    Rectangle {
                                        anchors.fill: parent; anchors.margins: 2; radius: 5
                                        color: box.waits ? Theme.error_bg : box.dead ? "transparent" : strip.index === root.v.row ? Theme.accent_soft : Theme.field
                                        border.width: 1; border.color: box.waits ? Theme.error_ink : strip.index === root.v.row && !box.dead ? Theme.accent : Theme.hairline
                                        AcText { anchors.centerIn: parent; font.pixelSize: 11; color: box.waits || box.modelData === "×" ? Theme.error_ink : Theme.ink; text: box.waits ? "esp." : box.modelData }
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
        Words { visible: text !== ""; width: film.inside; text: root.v.few ?? "" }
        Row {
            spacing: 8
            AcButton { objectName: "pipeBefore"; small: true; text: "‹ Anterior"; onClicked: logicpipe.look(root.v.row - 1) }
            AcButton { objectName: "pipeNext"; small: true; text: "Siguiente ›"; onClicked: logicpipe.look(root.v.row + 1) }
        }
        MonoText { width: film.inside; wrapMode: Text.WordWrap; font.pixelSize: 13; text: root.v.title ?? "" }
        Repeater { model: root.v.said ?? []; Words { required property string modelData; objectName: "pipeSaid"; width: film.inside; color: Theme.ink; font.pixelSize: 14; text: modelData } }
        Words { objectName: "pipeLap"; visible: text !== ""; width: film.inside; text: root.v.lap ?? "" }
    }
    GridLayout {
        visible: root.v.ready
        width: root.width
        columns: root.wide ? 2 : 1
        columnSpacing: 18; rowSpacing: 18
        AcCard {
            id: rest
            Layout.fillWidth: true; Layout.preferredWidth: 5; Layout.alignment: Qt.AlignTop
            readonly property real inside: width - 2 * Theme.card_x
            Head { width: rest.inside; text: "En otros procesadores" }
            PickTable { objectName: "pipeOthers"; width: rest.inside; choosable: false; least: 60; heads: ["", "Ciclos", "CPI"]; shares: [24, 6, 6]; rows: root.v.others ?? []; now: root.v.other ?? -1 }
            Small { width: rest.inside; text: root.a.guess === "slot" ? "Todos con hueco de retardo." : "Los cuatro siguen como si no saltara. Los tres primeros lo saben en EX." }
            Head { width: rest.inside; text: "Al acabar" }
            MonoText { objectName: "pipeRegs"; width: rest.inside; wrapMode: Text.WordWrap; font.pixelSize: 12; text: (root.v.regs ?? "") === "" ? "Ningún registro cambia." : root.v.regs }
            MonoText { visible: (root.v.cells ?? "") !== ""; width: rest.inside; wrapMode: Text.WordWrap; font.pixelSize: 12; text: root.v.cells ?? "" }
        }
        AcCard {
            id: needs
            Layout.fillWidth: true; Layout.preferredWidth: 5; Layout.alignment: Qt.AlignTop
            readonly property real inside: width - 2 * Theme.card_x
            Head { width: needs.inside; text: "Quién depende de quién" }
            Words { visible: (root.v.needs ?? []).length === 0; width: needs.inside; text: "Ninguna instrucción depende de otra." }
            Repeater {
                model: root.v.needs ?? []
                Column {
                    id: need
                    required property var modelData
                    objectName: "pipeNeed"
                    width: needs.inside
                    AcText { width: parent.width; elide: Text.ElideRight; font.pixelSize: 11; color: need.modelData.real ? Theme.accent_text : Theme.secondary; text: need.modelData.kind }
                    MonoText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; text: need.modelData.text }
                }
            }
            Small { visible: (root.v.needs ?? []).length > 0; width: needs.inside; text: "Aquí, en orden y con cinco etapas, solo hacen esperar las primeras (RAW). Las otras cuentan al reordenar." }
        }
    }
    AcCard {
        id: means
        width: root.width
        readonly property real inside: width - 2 * Theme.card_x
        Head { width: means.inside; text: "Dos procesadores, de media" }
        Words { width: means.inside; text: "Sin programa: con lo que pasa de media se saca el CPI y cuál es más rápido." }
        Column {
            spacing: 6
            Repeater {
                model: [{ id: "", name: "", a: "", b: "" }].concat(root.m.rows)
                delegate: Flow {
                    id: mix
                    required property var modelData
                    required property int index
                    readonly property bool head: index === 0
                    readonly property bool slim: means.inside < 420
                    width: means.inside
                    spacing: 10
                    AcText { visible: !(mix.head && mix.slim); width: mix.slim ? means.inside : 230; height: mix.slim ? 16 : 30; verticalAlignment: Text.AlignVCenter; font.pixelSize: 12; color: Theme.secondary; text: mix.modelData.name }
                    AcText { visible: mix.head; width: 74; height: 30; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter; font.pixelSize: 12; text: "A" }
                    AcText { visible: mix.head; width: 74; height: 30; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter; font.pixelSize: 12; text: "B" }
                    CommitField { visible: !mix.head; objectName: "pipeMix:0:" + mix.modelData.id; width: 74; name: mix.modelData.name + ", A"; value: mix.modelData.a; onCommitted: text => logicpipe.mix(0, mix.modelData.id, text) }
                    CommitField { visible: !mix.head; objectName: "pipeMix:1:" + mix.modelData.id; width: 74; name: mix.modelData.name + ", B"; value: mix.modelData.b; onCommitted: text => logicpipe.mix(1, mix.modelData.id, text) }
                }
            }
        }
        WarnNote { visible: root.m.wrong !== ""; width: means.inside; text: root.m.wrong }
        Repeater { model: root.m.said; Words { required property string modelData; objectName: "pipeMean"; width: means.inside; color: Theme.ink; font.pixelSize: 14; text: modelData } }
    }
    AcCard {
        id: drill
        width: root.width
        readonly property real inside: width - 2 * Theme.card_x
        readonly property bool order: root.h.kind === "order"
        Head { width: drill.inside; text: "Practicar" }
        Flow { width: drill.inside; spacing: 6; Repeater { model: root.h.kinds; ToggleChip { required property var modelData; objectName: "pipeTask:" + modelData.id; text: modelData.text; on: modelData.id === root.h.kind; onClicked: logicpipe.practise(modelData.id) } } }
        Words { visible: root.h.text === ""; width: drill.inside; text: "Elige un tipo de ejercicio. Si te equivocas en algo habitual, te dice en qué." }
        Column {
            visible: root.h.text !== ""
            width: drill.inside
            spacing: 10
            Words { objectName: "pipeTaskText"; color: Theme.ink; font.pixelSize: 14; text: root.h.text }
            MonoText { visible: !drill.order && root.h.code !== ""; width: drill.inside; wrapMode: Text.WordWrap; font.pixelSize: 13; text: root.h.code }
            CodeArea { id: whole; objectName: "pipeWhole"; visible: drill.order; width: Math.min(420, drill.inside); lines: 8; name: "Tu orden"; value: root.h.mine }
            Flow {
                width: parent.width
                spacing: 8
                CommitField { id: mine; objectName: "pipeMine"; visible: !drill.order; width: 110; name: "Tu respuesta"; placeholderText: root.h.hint; value: root.h.mine; onCommitted: text => logicpipe.answer(text) }
                AcButton { objectName: "pipeJudge"; small: true; kind: "primary"; text: "Corregir"; onClicked: logicpipe.answer(drill.order ? whole.text : mine.text) }
                AcButton { objectName: "pipeReveal"; small: true; text: root.h.shown ? "Ocultar la solución" : "Ver la solución"; onClicked: logicpipe.reveal() }
                AcButton { objectName: "pipeOpen"; visible: root.h.code !== ""; small: true; text: "Verlo etapa a etapa"; onClicked: logicpipe.open() }
                AcButton { objectName: "pipeAnother"; small: true; text: "Otro"; onClicked: logicpipe.another() }
            }
            AcText { objectName: "pipeVerdict"; visible: text !== ""; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: root.h.good ? Theme.success_ink : Theme.error_ink; text: (root.h.good && root.h.said !== "" ? "✓ " : "") + root.h.said }
            Repeater { model: root.h.steps; MonoText { required property string modelData; objectName: "pipeSolution"; width: drill.inside; wrapMode: Text.WordWrap; font.pixelSize: 13; text: modelData } }
        }
    }
}
