// SPDX-License-Identifier: MIT
// Logigrama: se dibuja, se prueba tocando las entradas y se lee lo que hace.
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import AcademicCore 1.0

Column {
    id: root
    objectName: "logicDraw"
    readonly property var a: logicdraw.ask
    readonly property var v: logicdraw.view
    readonly property bool wide: width >= 940
    spacing: 18
    Component.onCompleted: { logicdraw.start(); Qt.callLater(logicdraw.settle) }
    Component.onDestruction: logicdraw.leave()
    component Words: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary }
    component Head: AcText { wrapMode: Text.WordWrap; font.pixelSize: 15; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
    component Tall: Flickable {
        default property alias inside: body.data
        width: parent.width
        height: Math.min(body.implicitHeight, 420)
        contentHeight: body.implicitHeight
        clip: true
        interactive: contentHeight > height
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar { policy: parent.interactive ? ScrollBar.AlwaysOn : ScrollBar.AlwaysOff }
        Column { id: body; width: parent.width - (parent.parent.interactive ? 12 : 0) }
    }
    Words { width: root.width; text: "Dibuja el circuito y pruébalo: pulsa una entrada y mira cómo le llega el cambio a cada puerta. La tabla, el cronograma y los avisos salen del dibujo." }
    AcCard {
        id: board
        width: root.width
        readonly property real inside: width - 2 * Theme.card_x
        Flow {
            width: board.inside
            spacing: 6
            Repeater { model: logicdraw.parts.examples; ToggleChip { required property string modelData; required property int index; objectName: "drawTry:" + index; limit: board.inside; text: modelData; on: index === root.a.now; onClicked: logicdraw.example(index) } }
        }
        Flow {
            width: board.inside
            spacing: 8
            AcSegmented { objectName: "drawMode"; small: true; controlled: true; model: ["Dibujar", "Probar"]; currentIndex: root.a.live ? 1 : 0; onPicked: i => logicdraw.live(i === 1) }
            AcButton { objectName: "drawNew"; small: true; text: "Nuevo"; onClicked: logicdraw.new() }
            AcButton { objectName: "drawOpen"; small: true; text: "Abrir"; onClicked: logicdraw.browse() }
            AcButton {
                id: save
                objectName: "drawSave"
                small: true; text: "Guardar ▾"
                onClicked: files.open()
                AcMenu {
                    id: files
                    y: save.height + 4
                    MenuItem { text: "Logigrama, para abrirlo aquí"; onTriggered: logicdraw.export("json") }
                    MenuItem { text: "Dibujo SVG"; onTriggered: logicdraw.export("svg") }
                    MenuItem { text: "Imagen PNG"; onTriggered: logicdraw.export("png") }
                    MenuItem { text: "BLIF, para otras herramientas"; onTriggered: logicdraw.export("blif") }
                    MenuItem { text: "Copiar como texto"; onTriggered: logicdraw.copyText() }
                    implicitWidth: 230
                }
            }
            AcSegmented { objectName: "drawSymbols"; small: true; controlled: true; model: ["Americanos", "Europeos (IEC)"]; currentIndex: root.a.iec ? 1 : 0; onPicked: i => logicdraw.symbols(i === 1) }
        }
        Flow {
            visible: root.v.photo ?? false
            width: board.inside
            spacing: 8
            AcText { height: 26; verticalAlignment: Text.AlignVCenter; font.pixelSize: 12; color: Theme.secondary; text: "Foto de fondo, para calcarla" }
            Repeater { model: [["smaller", "Más pequeña", 0.8], ["bigger", "Más grande", 1.25], ["off", "Quitarla", 0]]; AcButton { required property var modelData; objectName: "drawPhoto:" + modelData[0]; small: true; text: modelData[1]; onClicked: logicdraw.tracing(modelData[2]) } }
        }
        Flow {
            objectName: "drawParts"
            visible: !root.a.live
            width: board.inside
            spacing: 6
            Repeater { model: logicdraw.parts.quick; AcButton { required property var modelData; objectName: "drawAdd:" + modelData.id; small: true; text: (["INPUT", "OUTPUT"].includes(modelData.id) ? "+ " : "") + modelData.text; Accessible.name: "Añadir " + modelData.text; onClicked: logicdraw.add(modelData.id) } }
            AcButton {
                id: more
                objectName: "drawMore"
                small: true; text: "Más piezas ▾"
                onClicked: list.open()
                Popup {
                    id: list
                    objectName: "drawList"
                    y: more.height + 4
                    x: Math.min(0, board.inside - more.x - width)
                    width: Math.min(560, board.inside)
                    height: Math.min(420, all.implicitHeight + 24)
                    padding: 12
                    focus: true
                    onOpened: all.nextItemInFocusChain().forceActiveFocus(Qt.TabFocusReason)
                    background: Rectangle { radius: 12; color: Theme.popover; border.color: Theme.hairline }
                    contentItem: Flickable {
                        contentHeight: all.implicitHeight
                        clip: true
                        ScrollBar.vertical: ScrollBar {}
                        Column {
                            id: all
                            width: parent.width - 12
                            spacing: 12
                            Repeater {
                                model: logicdraw.parts.groups
                                Column {
                                    id: group
                                    required property var modelData
                                    width: all.width
                                    spacing: 6
                                    AcText { text: group.modelData.name; font.pixelSize: 12; font.weight: Font.DemiBold; color: Theme.secondary }
                                    Flow { width: parent.width; spacing: 6; Repeater { model: group.modelData.rows; AcButton { required property var modelData; objectName: "drawPart:" + modelData.id; small: true; text: modelData.text; onClicked: { list.close(); logicdraw.add(modelData.id) } } } }
                                }
                            }
                        }
                    }
                }
            }
        }
        Flow {
            visible: root.a.live
            width: board.inside
            spacing: 8
            Repeater {
                model: root.v.inputs ?? []
                Row {
                    id: one
                    required property var modelData
                    spacing: 6
                    AcButton { objectName: "drawGive:" + one.modelData.id; visible: !one.modelData.wide; small: true; kind: one.modelData.value === "1" ? "primary" : "normal"; text: one.modelData.id + " = " + one.modelData.value; Accessible.name: one.modelData.id + " vale " + one.modelData.value + ". Cambiar"; onClicked: logicdraw.give(one.modelData.id, "") }
                    SimInput { visible: one.modelData.wide; key: "drawGive:" + one.modelData.id; label: one.modelData.id; unit: "hex"; field: 60; value: one.modelData.value; onCommitted: text => logicdraw.give(one.modelData.id, text) }
                }
            }
            AcButton { objectName: "drawRestart"; visible: root.v.kind === "memory"; small: true; text: "Volver al principio"; onClicked: logicdraw.restart() }
        }
        GridLayout {
            width: board.inside
            columns: root.wide && side.visible ? 2 : 1
            columnSpacing: 16; rowSpacing: 12
            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: Math.max(340, Math.min(560, board.inside * 0.5))
                radius: 10
                color: Theme.card
                border.width: canvas.activeFocus ? 2 : 1
                border.color: canvas.activeFocus ? Theme.accent : Theme.hairline
                DigitalCanvas {
                    id: canvas
                    objectName: "drawCanvas"
                    anchors.fill: parent
                    anchors.margins: 2
                    board: logicdraw.board
                    activeFocusOnTab: true
                    onWidthChanged: Qt.callLater(logicdraw.settle)
                    Accessible.role: Accessible.Graphic
                    Accessible.name: "Logigrama"
                    Accessible.description: logicdraw.picked.about || (root.a.empty ? "Vacío" : "")
                }
                AcText { visible: root.a.empty && !(root.v.photo ?? false); anchors.centerIn: parent; width: parent.width - 40; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap; color: Theme.secondary; text: "Añade una entrada y una puerta. Para unirlas, arrastra de una salida a un pin." }
                Row {
                    anchors { right: parent.right; top: parent.top; margins: 8 }
                    spacing: 4
                    Repeater { model: [["out", "−", "Alejar"], ["in", "+", "Acercar"], ["fit", "Encajar", "Ver el circuito entero"]]; AcButton { required property var modelData; objectName: "drawView:" + modelData[0]; small: true; text: modelData[1]; Accessible.name: modelData[2]; onClicked: logicdraw.act(modelData[0]) } }
                }
            }
            Column {
                id: side
                readonly property var p: logicdraw.picked
                visible: !root.a.live && (root.wide || p.many > 0)
                Layout.fillWidth: !root.wide
                Layout.preferredWidth: root.wide ? 270 : board.inside
                Layout.alignment: Qt.AlignTop
                spacing: 10
                Head { objectName: "drawPicked"; width: parent.width; text: side.p.title || "Nada elegido" }
                Words { visible: side.p.many === 0; text: "Pulsa una pieza para ver sus datos.\n\nPara unir, arrastra de una salida a un pin, o suelta el cable encima de la puerta. Para cambiar un cable de sitio, arrastra su extremo.\n\nCon el teclado: A, O, N, X, I y Q eligen pieza e Intro la pone; las flechas mueven, R gira y Supr borra." }
                Repeater {
                    model: side.p.fields
                    Column {
                        id: field
                        required property var modelData
                        width: side.width
                        spacing: 3
                        AcText { visible: field.modelData.kind !== "bool"; width: parent.width; wrapMode: Text.WordWrap; text: field.modelData.label; font.pixelSize: 12; color: Theme.secondary }
                        CommitField { objectName: "drawField:" + field.modelData.id; visible: ["text", "int", "json"].includes(field.modelData.kind); width: Math.min(parent.width, field.modelData.kind === "int" ? 90 : 260); name: field.modelData.label; value: field.modelData.kind === "bool" ? "" : field.modelData.value; onCommitted: text => logicdraw.put(field.modelData.id, text) }
                        AcComboBox {
                            objectName: "drawChoice:" + field.modelData.id
                            visible: field.modelData.kind === "choice"
                            width: Math.min(parent.width, 260)
                            model: field.modelData.options.map(o => o.text)
                            currentIndex: field.modelData.options.findIndex(o => o.id === field.modelData.value)
                            Accessible.name: field.modelData.label
                            onActivated: i => logicdraw.put(field.modelData.id, field.modelData.options[i].id)
                        }
                        AcCheckBox { objectName: "drawTick:" + field.modelData.id; visible: field.modelData.kind === "bool"; width: parent.width; text: field.modelData.label; checked: field.modelData.value === true; onToggled: logicdraw.put(field.modelData.id, checked ? "1" : "0") }
                    }
                }
                Flow {
                    visible: side.p.many > 0
                    width: parent.width
                    spacing: 6
                    Repeater { model: [["rotate", "Girar"], ["flip", "Voltear"], ["twice", "Duplicar"], ["delete", "Borrar"]].concat(side.p.many > 1 ? [["align:left", "Alinear a la izquierda"], ["align:top", "Alinear arriba"]] : []); AcButton { required property var modelData; objectName: "drawAct:" + modelData[0]; small: true; text: modelData[1]; onClicked: logicdraw.act(modelData[0]) } }
                }
                Words { visible: text !== ""; font.pixelSize: 12; text: side.p.about }
                Words { visible: text !== ""; font.pixelSize: 12; text: side.p.note }
            }
        }
        Loader { active: logicplay.view.on; visible: active; width: board.inside; sourceComponent: LogicPlayback { width: board.inside } }
        WarnNote { objectName: "drawRefused"; visible: root.a.bad; width: board.inside; text: root.a.said }
        Words { objectName: "drawHint"; visible: text !== ""; width: board.inside; font.pixelSize: 12; text: !root.a.bad && root.a.said ? root.a.said : root.a.live ? "Pulsa una entrada para cambiarla. Arrastra el fondo para mover la vista; Ctrl y la rueda acercan." : root.wide ? "" : "Arrastra de una salida a un pin para unirlos, o suelta el cable encima de la puerta." }
        Flow {
            width: board.inside
            spacing: 8
            AcButton { objectName: "drawUndo"; visible: !root.a.live; small: true; text: "Deshacer"; enabled: root.a.undo !== ""; onClicked: logicdraw.act("undo") }
            AcButton { objectName: "drawRedo"; visible: !root.a.live; small: true; text: "Rehacer"; enabled: root.a.redo !== ""; onClicked: logicdraw.act("redo") }
            AcButton { objectName: "drawPrevious"; visible: root.a.previous; small: true; text: "Volver a mi dibujo anterior"; onClicked: logicdraw.previous() }
            AcButton { objectName: "drawTidy"; visible: !root.a.live; small: true; text: "Ordenar el dibujo"; enabled: !root.a.empty; onClicked: logicdraw.act("tidy") }
            AcButton { objectName: "drawWave"; visible: root.v.ready && root.v.problem === "" && root.v.kind !== "bus"; small: true; text: "Ver su cronograma"; onClicked: logicdraw.toWaves() }
            AcButton { objectName: "drawTable"; visible: root.v.toTable; small: true; text: "Estudiar su tabla y simplificarlo"; onClicked: logicdraw.toTable() }
            NoteButton { visible: root.v.ready && !root.a.empty; source: "logicdraw" }
            AcCheckBox { objectName: "drawNames"; text: "Nombres de las puertas"; checked: root.a.names; onToggled: logicdraw.showNames(checked) }
        }
    }
    LogicBoard { visible: root.a.live && !root.a.empty; width: root.width }
    WarnNote { objectName: "drawFailed"; visible: root.v.error !== ""; width: root.width; text: root.v.error }
    GridLayout {
        width: root.width
        columns: root.wide ? 2 : 1
        columnSpacing: 18; rowSpacing: 18
        AcCard {
            id: moves
            visible: root.a.live && root.v.ready
            Layout.fillWidth: true; Layout.preferredWidth: 7; Layout.alignment: Qt.AlignTop
            readonly property real inside: width - 2 * Theme.card_x
            Head { width: moves.inside; text: "Cómo llega el cambio" }
            Words { visible: root.v.steps.length === 0; width: moves.inside; text: root.v.kind === "bus" ? "Con tres estados se ven los valores en el dibujo, pero no los pasos." : "Cambia una entrada y verás aquí, en orden, qué puertas cambian y por qué. Cada una tarda 1." }
            Row {
                visible: root.v.steps.length > 0
                spacing: 8
                AcButton { objectName: "drawBack"; small: true; text: "‹"; Accessible.name: "Paso anterior"; enabled: root.v.at !== 0; onClicked: logicdraw.step(root.v.at < 0 ? root.v.steps.length - 1 : root.v.at - 1) }
                AcButton { objectName: "drawNext"; small: true; text: "›"; Accessible.name: "Paso siguiente"; enabled: root.v.at >= 0; onClicked: logicdraw.step(root.v.at + 1) }
                AcText { objectName: "drawAt"; anchors.verticalCenter: parent.verticalCenter; font.pixelSize: 13; color: Theme.secondary; text: root.v.at < 0 ? "Se ve el final" : "Paso " + (root.v.at + 1) + " de " + root.v.steps.length }
            }
            Tall {
                visible: root.v.steps.length > 0
                width: moves.inside
                PickTable { objectName: "drawSteps"; width: parent.width; heads: ["Cambia", "A los", "Por qué"]; shares: [10, 3, 14]; least: 60; rows: root.v.steps.map(s => [s.text, s.at, s.why]); now: root.v.at; onChosen: i => logicdraw.step(i) }
            }
            Repeater { model: root.v.risks; Words { required property var modelData; objectName: "drawRisk"; width: moves.inside; color: modelData.good ? Theme.secondary : Theme.warning_ink; text: modelData.name + ": " + modelData.text } }
        }
        AcCard {
            id: truth
            visible: (root.v.table?.rows?.length ?? 0) > 0
            Layout.fillWidth: true; Layout.preferredWidth: 5; Layout.alignment: Qt.AlignTop
            readonly property real inside: width - 2 * Theme.card_x
            readonly property var t: root.v.table ?? ({})
            Head { width: truth.inside; text: "Tabla de verdad" }
            Tall { width: truth.inside; PickTable { objectName: "drawTruth"; width: parent.width; heads: (truth.t.inputs ?? []).concat(truth.t.outs ?? []); shares: heads.map(() => 10); least: 38; rows: truth.t.rows ?? []; now: truth.t.now ?? -1; onChosen: i => logicdraw.row(i) } }
            Words { width: truth.inside; font.pixelSize: 12; text: "Pulsa una fila para ponerla en el dibujo." }
        }
        AcCard {
            id: cycle
            visible: (root.v.states?.rows?.length ?? 0) > 0 || root.v.refused !== ""
            Layout.fillWidth: true; Layout.preferredWidth: 5; Layout.alignment: Qt.AlignTop
            readonly property real inside: width - 2 * Theme.card_x
            readonly property var t: root.v.states ?? ({})
            Head { width: cycle.inside; text: "Tabla de estados" }
            Words { objectName: "drawStatesNo"; visible: text !== ""; width: cycle.inside; text: root.v.refused }
            Tall { visible: (cycle.t.rows?.length ?? 0) > 0; width: cycle.inside; PickTable { objectName: "drawStates"; width: parent.width; choosable: false; heads: [cycle.t.flips ?? ""].concat(cycle.t.inputs?.length ? [cycle.t.inputs.join(" ")] : [], ["Siguiente"], cycle.t.outs?.length ? [cycle.t.outs.join(" ")] : []); least: 60; rows: (cycle.t.rows ?? []).map(r => [r[0]].concat(cycle.t.inputs?.length ? [r[1]] : [], [r[2]], cycle.t.outs?.length ? [r[3]] : [])); now: (cycle.t.rows ?? []).findIndex(r => r[0] === cycle.t.now) } }
            Words { visible: (cycle.t.rows?.length ?? 0) > 0; width: cycle.inside; font.pixelSize: 12; text: "Desde el estado inicial se pasa por " + (cycle.t.count ?? 0) + (cycle.t.count === 1 ? " estado." : " estados.") }
            AcButton { objectName: "drawToRipple"; visible: root.v.refused.startsWith("Los biestables no cambian todos"); small: true; text: "Verlo como contador de rizado"; onClicked: logicdraw.toRipple() }
            AcButton { objectName: "drawToStates"; visible: (cycle.t.rows?.length ?? 0) > 0; small: true; text: "Ver su diagrama de estados"; onClicked: logicdraw.toStates() }
            AcButton { objectName: "drawToTimes"; visible: (cycle.t.rows?.length ?? 0) > 0; small: true; text: "Ver a qué velocidad puede ir"; onClicked: logicdraw.toTimes() }
        }
        AcCard {
            id: facts
            visible: root.v.facts.length > 0 || root.v.problem !== "" || root.v.findings.length > 0
            Layout.fillWidth: true; Layout.preferredWidth: 7; Layout.alignment: Qt.AlignTop
            readonly property real inside: width - 2 * Theme.card_x
            Head { width: facts.inside; text: "Qué hay y qué revisar" }
            Words { objectName: "drawProblem"; visible: text !== ""; width: facts.inside; text: root.v.problem }
            AcButton { objectName: "drawToAsync"; visible: root.v.problem.startsWith("Tiene un lazo"); small: true; text: "Ver en qué estados se queda"; onClicked: logicdraw.toAsync() }
            SimKpis { objectName: "drawFacts"; width: facts.inside; most: 2; rows: root.v.facts }
            AcButton { objectName: "drawPath"; visible: root.v.path.length > 0; small: true; text: "Marcar el camino más largo"; onClicked: logicdraw.light(root.v.path) }
            AcButton { objectName: "drawToFaults"; visible: root.v.path.length > 0; small: true; text: "Buscar averías"; onClicked: logicdraw.toFaults() }
            Repeater {
                model: root.v.findings
                Column {
                    id: finding
                    required property var modelData
                    objectName: "drawFinding"
                    width: facts.inside
                    spacing: 3
                    AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: finding.modelData.grave === "error" ? Theme.error_ink : finding.modelData.grave === "aviso" ? Theme.warning_ink : Theme.ink; text: finding.modelData.text }
                    Words { visible: text !== ""; font.pixelSize: 12; text: finding.modelData.fix }
                    Row {
                        spacing: 6
                        AcButton { objectName: "drawShow:" + finding.modelData.at; visible: finding.modelData.where !== ""; small: true; text: "Ver"; onClicked: logicdraw.show(finding.modelData.where) }
                        AcButton { objectName: "drawFix:" + finding.modelData.at; visible: finding.modelData.can; small: true; text: "Arreglar"; onClicked: logicdraw.fix(finding.modelData.at) }
                    }
                }
            }
            Words { objectName: "drawClean"; visible: root.v.ready && root.v.findings.length === 0 && root.v.problem === ""; width: facts.inside; text: "Sin avisos: no hay pines sueltos, salidas unidas ni puertas de más." }
        }
        LogicDelay { visible: root.v.ready && root.v.kind === "gates" && root.v.problem === "" && root.v.path.length > 0; Layout.fillWidth: true; Layout.preferredWidth: 5; Layout.alignment: Qt.AlignTop }
        AcCard {
            id: check
            visible: root.v.ready && root.v.kind === "gates" && root.v.problem === ""
            Layout.fillWidth: true; Layout.preferredWidth: 5; Layout.alignment: Qt.AlignTop
            readonly property real inside: width - 2 * Theme.card_x
            Head { width: check.inside; text: "¿Hace lo que querías?" }
            Words { width: check.inside; text: "Escribe la función que tiene que cumplir y se compara en todas las combinaciones." }
            RowLayout {
                width: check.inside
                spacing: 8
                CommitField { id: wish; objectName: "drawCheck"; Layout.fillWidth: true; name: "Función que tiene que cumplir"; placeholderText: "Y = A·B + C'"; value: root.a.asked; onCommitted: text => logicdraw.check(text) }
                AcButton { objectName: "drawCompare"; small: true; text: "Comparar"; onClicked: logicdraw.check(wish.text) }
            }
            AcText { objectName: "drawVerdict"; visible: text !== ""; width: check.inside; wrapMode: Text.WordWrap; font.pixelSize: 13; color: root.v.verdict?.good ? Theme.success_ink : Theme.ink; text: root.v.verdict?.text ? (root.v.verdict.good ? "✓ " : "") + root.v.verdict.text : "" }
            AcButton { objectName: "drawCase"; visible: root.v.verdict?.show === true; small: true; text: "Ver ese caso en el dibujo"; onClicked: logicdraw.showCase() }
        }
    }
}
