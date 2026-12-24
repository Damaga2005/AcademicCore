// SPDX-License-Identifier: MIT
// La tabla, qué función es, el mapa con sus grupos, el circuito y lo que un profesional mira después.
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import AcademicCore 1.0

Column {
    id: root
    readonly property var t: logictable.table
    readonly property var v: logictable.view
    readonly property bool wide: width >= 940
    spacing: 18
    component Words: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary }
    component Head: AcText { wrapMode: Text.WordWrap; font.pixelSize: 15; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
    component Label: AcText { width: parent.width; font.pixelSize: 12; font.weight: Font.DemiBold; color: Theme.secondary }
    AcCard {
        id: ask
        width: root.width
        readonly property real inside: width - 2 * Theme.card_x
        RowLayout {
            width: ask.inside
            spacing: 8
            CommitField { id: input; objectName: "logicText"; Layout.fillWidth: true; font.pixelSize: 15; name: "Expresión o lista de filas"; value: root.t.text; placeholderText: "F = A·B + C'   ·   Σm(1,3,5) + d(7)   ·   00010111"; onCommitted: text => logictable.write(text) }
            AcButton { objectName: "logicRead"; text: "Analizar"; onClicked: logictable.write(input.text) }
        }
        WarnNote { objectName: "logicError"; visible: root.t.error !== ""; width: ask.inside; text: root.t.error }
        Words { objectName: "logicOwn"; visible: root.t.own && root.t.text !== ""; width: ask.inside; text: "Has cambiado la tabla: ya no es la de esta expresión." }
        Flow {
            width: ask.inside
            spacing: 6
            AcText { text: "Por ejemplo"; height: 28; verticalAlignment: Text.AlignVCenter; font.pixelSize: 12; color: Theme.secondary }
            Repeater { model: root.t.examples; ToggleChip { required property var modelData; required property int index; objectName: "logicTry:" + index; limit: ask.inside; text: modelData.name; onClicked: logictable.write(modelData.text) } }
        }
        Words { width: ask.inside; font.pixelSize: 12; text: "Negar: A' o ¬A. También valen +, ·, ⊕ y letras seguidas (AB). Para varias salidas, sepáralas con «;». Con F(A,B,C) = … eliges tú el orden de las columnas." }
    }
    WarnNote { objectName: "logicFailed"; visible: root.v.error !== ""; text: root.v.error }
    GridLayout {
        width: root.width
        columns: root.wide ? 2 : 1
        columnSpacing: 18; rowSpacing: 18
        AcCard {
            id: truth
            Layout.fillWidth: true; Layout.preferredWidth: 4; Layout.alignment: Qt.AlignTop
            readonly property real inside: width - 2 * Theme.card_x
            Head { width: truth.inside; text: "Tabla de verdad" }
            Row {
                spacing: 8
                AcText { anchors.verticalCenter: parent.verticalCenter; text: "Entradas"; font.pixelSize: 12; color: Theme.secondary }
                AcSegmented { objectName: "logicSize"; small: true; controlled: true; model: ["2", "3", "4", "5", "6"]; currentIndex: root.t.size - 2; onPicked: i => logictable.size(i + 2) }
            }
            LogicTruth { objectName: "logicTable"; width: truth.inside }
            Words { width: truth.inside; font.pixelSize: 12; text: "Pulsa una salida para cambiarla: 0, 1 o X (da igual). Pulsa una fila para ver sus valores en el circuito." }
            Row {
                spacing: 8
                AcButton { objectName: "logicFill:0"; small: true; text: "Todo a 0"; onClicked: logictable.fill("0") }
                AcButton { objectName: "logicFill:1"; small: true; text: "Todo a 1"; onClicked: logictable.fill("1") }
            }
        }
        Column {
            id: right
            Layout.fillWidth: true; Layout.preferredWidth: 8; Layout.alignment: Qt.AlignTop
            spacing: 18
            visible: root.v.ready
            AcCard {
                id: what
                width: right.width
                readonly property real inside: width - 2 * Theme.card_x
                RowLayout {
                    width: what.inside
                    Head { Layout.fillWidth: true; text: "Qué función es" + (root.t.outs.length > 1 ? " " + (root.v.name ?? "") : "") }
                    AcButton { id: copy; property bool done: false; objectName: "logicCopy"; small: true; text: done ? "Copiado" : "Copiar"; onClicked: { done = logictable.copy(); wait.restart() } Timer { id: wait; interval: 1600; onTriggered: copy.done = false } }
                    NoteButton { source: "logictable" }
                }
                PickStrip { visible: root.t.outs.length > 1; width: what.inside; bar.objectName: "logicOut"; bar.small: true; rows: root.t.outs.map((o, i) => ({ id: String(i), text: o })); now: String(root.t.out); onChosen: id => logictable.choose(Number(id)) }
                AcText { objectName: "logicKnown"; visible: text !== ""; width: what.inside; wrapMode: Text.WordWrap; font.pixelSize: 14; font.weight: Font.DemiBold; color: Theme.success_ink; text: root.v.known ? "✓ Es " + root.v.known : "" }
                Words { objectName: "logicIdle"; visible: text !== ""; width: what.inside; color: Theme.warning_ink; text: root.v.idle ?? "" }
                GridLayout {
                    width: what.inside
                    columns: what.inside >= 620 && (root.v.chart?.maps?.length ?? 0) === 1 ? 2 : 1
                    columnSpacing: 26; rowSpacing: 14
                    Column {
                        visible: !!root.v.chart?.maps
                        Layout.alignment: Qt.AlignTop
                        Layout.fillWidth: parent.columns === 1
                        Layout.preferredWidth: parent.columns === 1 ? what.inside : Math.max(map.implicitWidth, forms.bar.implicitWidth)
                        spacing: 10
                        PickStrip { id: forms; bar.objectName: "logicForm"; bar.small: true; visible: !root.v.constant; rows: root.v.forms; now: root.v.form; onChosen: id => logictable.group(id) }
                        LogicMap { id: map; objectName: "logicMap"; width: parent.Layout.fillWidth ? parent.width : implicitWidth; chart: root.v.chart ?? ({}); outlines: root.v.outlines ?? []; onTapped: m => logictable.flip(m, root.t.out) }
                        Words { visible: text !== ""; width: Math.min(what.inside, 420); font.pixelSize: 12; text: root.v.chart?.note ?? "" }
                    }
                    Column {
                        Layout.fillWidth: true; Layout.alignment: Qt.AlignTop
                        spacing: 12
                        Repeater {
                            model: root.v.short ?? []
                            Column {
                                id: least
                                required property var modelData
                                width: parent.width
                                spacing: 1
                                Label { text: least.modelData.name }
                                AcText { objectName: "logicShort:" + least.modelData.id; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 20; text: least.modelData.text }
                                Words { font.pixelSize: 12; text: least.modelData.count + (least.modelData.sure ? "" : ". No se ha podido demostrar que sea la más corta.") }
                            }
                        }
                        Column {
                            width: parent.width
                            spacing: 1
                            Label { text: "Formas canónicas" }
                            MonoText { objectName: "logicSigma"; width: parent.width; wrapMode: Text.Wrap; font.pixelSize: 13; text: root.v.sigma ?? "" }
                            MonoText { width: parent.width; wrapMode: Text.Wrap; font.pixelSize: 13; text: root.v.pi ?? "" }
                        }
                    }
                }
                Row {
                    visible: (root.v.answers ?? 0) > 1
                    spacing: 8
                    AcButton { objectName: "logicPrev"; small: true; text: "‹"; Accessible.name: "Solución anterior"; enabled: root.v.answer > 0; onClicked: logictable.answer(root.v.answer - 1) }
                    AcText { objectName: "logicAnswers"; anchors.verticalCenter: parent.verticalCenter; font.pixelSize: 13; text: "Solución " + (root.v.answer + 1) + " de " + root.v.answers + (root.v.more ? " o más" : "") + ", todas igual de cortas" }
                    AcButton { objectName: "logicNext"; small: true; text: "›"; Accessible.name: "Solución siguiente"; enabled: root.v.answer < (root.v.answers ?? 0) - 1; onClicked: logictable.answer(root.v.answer + 1) }
                }
                Column {
                    visible: !root.v.constant
                    width: what.inside
                    spacing: 5
                    Label { text: root.v.form === "pos" ? "Grupos de ceros" : "Grupos de unos" }
                    Repeater {
                        model: root.v.constant ? [] : root.v.groups ?? []
                        Row {
                            id: group
                            required property var modelData
                            required property int index
                            width: parent.width
                            spacing: 8
                            Rectangle { y: 4; width: 10; height: 10; radius: 5; color: Theme.series[group.index % Theme.series.length] }
                            AcText { objectName: "logicGroup"; width: parent.width - 18; wrapMode: Text.WordWrap; font.pixelSize: 13; textFormat: Text.PlainText; text: group.modelData.term + "  ←  " + group.modelData.cells + ". " + group.modelData.why.charAt(0).toUpperCase() + group.modelData.why.slice(1) + (group.modelData.essential ? ". Obligatorio: es el único que cubre alguna de esas celdas." : ".") }
                        }
                    }
                }
                Flow {
                    width: parent.width
                    spacing: 8
                    AcButton { objectName: "logicByHand"; small: true; text: "Hacer esta a mano"; onClicked: logictable.mineToo() }
                    AcButton { objectName: "logicWave"; visible: !root.v.constant && root.t.size <= 6; small: true; text: "Ver su cronograma"; onClicked: { logicwaves.bring((root.v.short ?? []).find(f => f.id === root.v.form).text); logic.go("waves") } }
                    AcButton { objectName: "logicDrawIt"; visible: !root.v.constant && root.t.size <= 6; small: true; text: "Abrir en el logigrama"; onClicked: { logicdraw.write((root.v.short ?? []).find(f => f.id === root.v.form).text); logic.go("draw") } }
                }
            }
            AcCard {
                id: board
                width: right.width
                readonly property real inside: width - 2 * Theme.card_x
                readonly property var c: logictable.circuit
                Head { width: board.inside; text: "Circuito" }
                AcText { objectName: "logicFlat"; visible: !!root.v.constant; width: board.inside; wrapMode: Text.WordWrap; text: (root.v.name ?? "") + " vale siempre " + root.v.constant + ": no necesita puertas." }
                WarnNote { visible: board.c.error !== ""; width: board.inside; text: board.c.error }
                PickStrip { visible: !root.v.constant; width: board.inside; bar.objectName: "logicStyle"; bar.small: true; rows: root.v.styles; now: root.v.style; onChosen: id => logictable.style(id) }
                Flickable {
                    visible: board.c.items.length > 0
                    width: board.inside
                    readonly property real need: board.c.width ?? 10
                    readonly property real scale_: Math.max(0.8, Math.min(1.5, board.inside / need))
                    height: (board.c.height ?? 0) * scale_
                    contentWidth: Math.max(width, need * scale_)
                    clip: true
                    interactive: contentWidth > width
                    flickableDirection: Flickable.HorizontalFlick
                    GateItem {
                        objectName: "logicCircuit"
                        width: parent.width; height: parent.height
                        drawing: board.c
                        values: board.c.values
                        iec: root.v.iec
                        family: Theme.font
                        colors: ({ "ink": Theme.ink, "wire": Theme.secondary, "high": Theme.series[1], "low": Theme.tertiary, "card": Theme.card })
                        Accessible.role: Accessible.Graphic
                        Accessible.name: "Circuito de " + (root.v.name ?? "")
                        Accessible.description: root.v.about ?? ""
                    }
                }
                Words { objectName: "logicRow"; visible: root.t.row >= 0 && !root.v.constant; width: board.inside; color: Theme.ink; text: "Con los valores de la fila " + root.t.row + ": en color, lo que está a 1." }
                SimKpis { objectName: "logicFacts"; most: width < 750 ? 2 : 4; visible: board.c.facts.length > 0; width: board.inside; rows: board.c.facts }
                Words { visible: !root.v.constant; width: board.inside; text: root.v.about ?? "" }
                Flow {
                    visible: !root.v.constant
                    width: parent.width
                    spacing: 8
                    AcText { height: 28; verticalAlignment: Text.AlignVCenter; text: "Símbolos"; font.pixelSize: 12; color: Theme.secondary }
                    AcSegmented { objectName: "logicSymbols"; small: true; controlled: true; model: ["Americanos", "Europeos (IEC)"]; currentIndex: root.v.iec ? 1 : 0; onPicked: i => logictable.symbols(i === 1) }
                }
                Column {
                    visible: (root.v.manyGlitches ?? 0) > 0
                    width: board.inside
                    spacing: 6
                    Label { text: "Pulsos falsos" }
                    Repeater {
                        model: root.v.glitches ?? []
                        Words { required property var modelData; objectName: "logicGlitch"; text: "Con " + modelData.others + ", al cambiar " + modelData.name + " la salida tendría que quedarse quieta en " + (root.v.form === "pos" ? "0" : "1") + ", pero puede parpadear un instante (filas " + modelData.rows[0] + " y " + modelData.rows[1] + ")." }
                    }
                    Words { visible: root.v.manyGlitches > 4; text: "Y " + (root.v.manyGlitches - 4) + " más." }
                    AcCheckBox { objectName: "logicSafe"; visible: (root.v.cures ?? []).length > 0; width: parent.width; text: "Evitarlos añadiendo " + (root.v.cures ?? []).join(", "); checked: root.v.safe; onToggled: logictable.steady(checked) }
                }
                Words { objectName: "logicCalm"; visible: !root.v.constant && root.v.manyGlitches === 0; width: board.inside; text: "Sin pulsos falsos al cambiar una sola entrada." }
            }
            FoldCard {
                id: how
                width: right.width
                heading: "Cómo se llega: Quine-McCluskey"
                Words { width: how.width - 2 * Theme.card_x; text: "El mismo resultado que el mapa, con una tabla: se juntan las filas que solo se diferencian en una entrada hasta que no se puede más, y se eligen los términos que hacen falta." }
                Flickable { width: how.width - 2 * Theme.card_x; height: qm.implicitHeight; contentWidth: qm.implicitWidth; clip: true; interactive: contentWidth > width; flickableDirection: Flickable.HorizontalFlick; MonoText { id: qm; objectName: "logicSteps"; text: root.v.steps ?? "" } }
            }
            FoldCard {
                id: laws
                visible: (root.v.algebra ?? []).length > 0
                width: right.width
                heading: "Paso a paso con las leyes del álgebra"
                AcText { width: laws.width - 2 * Theme.card_x; wrapMode: Text.WordWrap; font.pixelSize: 15; text: root.v.algebraFrom ?? "" }
                Repeater {
                    model: root.v.algebra ?? []
                    Column {
                        id: step
                        required property var modelData
                        required property int index
                        width: laws.width - 2 * Theme.card_x
                        spacing: 1
                        Words { font.pixelSize: 12; text: (step.index + 1) + ". " + step.modelData.law + (step.modelData.what ? " en " + step.modelData.what : "") }
                        AcText { objectName: "logicLaw"; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 15; text: step.modelData.after }
                    }
                }
                Words { visible: text !== ""; width: laws.width - 2 * Theme.card_x; text: root.v.algebraNote ?? "" }
            }
            FoldCard {
                id: other
                property int now: 0
                readonly property var list: root.v.blocks ?? []
                readonly property var chosen: list[Math.min(now, list.length - 1)] ?? null
                visible: list.length > 0
                width: right.width
                heading: "Con otros bloques: multiplexor, decodificador o memoria"
                PickStrip { width: other.width - 2 * Theme.card_x; bar.objectName: "logicBlock"; bar.small: true; rows: other.list; now: other.chosen?.id ?? ""; onChosen: id => other.now = other.list.findIndex(b => b.id === id) }
                Flickable {
                    id: pane
                    readonly property var c: logictable.blocks[other.chosen?.id ?? ""] ?? null
                    readonly property real scale_: Math.max(0.8, Math.min(1.25, width / (c?.width ?? 1)))
                    visible: c !== null
                    width: other.width - 2 * Theme.card_x
                    height: (c?.height ?? 0) * scale_
                    contentWidth: Math.max(width, (c?.width ?? 0) * scale_)
                    clip: true
                    interactive: contentWidth > width
                    flickableDirection: Flickable.HorizontalFlick
                    GateItem {
                        objectName: "logicBlockPicture"
                        width: (pane.c?.width ?? 0) * pane.scale_; height: parent.height
                        drawing: pane.c
                        values: pane.c?.values ?? ({})
                        iec: root.v.iec ?? false
                        family: Theme.font
                        colors: ({ "ink": Theme.ink, "wire": Theme.secondary, "high": Theme.series[1], "low": Theme.tertiary, "card": Theme.card })
                        Accessible.role: Accessible.Graphic
                        Accessible.name: "Dibujo con " + (other.chosen?.text ?? "")
                        Accessible.description: pane.c?.about ?? ""
                    }
                }
                Words { visible: pane.c !== null; width: other.width - 2 * Theme.card_x; text: pane.c?.about ?? "" }
                AcButton { objectName: "logicBlockDraw"; visible: other.chosen?.opens ?? false; small: true; text: "Abrir en el logigrama"; onClicked: logicdraw.block(other.chosen.id) }
                MonoText { objectName: "logicBlockText"; width: other.width - 2 * Theme.card_x; wrapMode: Text.Wrap; text: other.chosen?.body ?? "" }
            }
            AcCard {
                id: share
                visible: !!root.v.shared?.lines
                width: right.width
                readonly property real inside: width - 2 * Theme.card_x
                Head { width: share.inside; text: "Las salidas juntas" }
                Words { objectName: "logicShared"; width: share.inside; text: !root.v.shared?.lines ? "" : root.v.shared.shared.length ? "Comparten " + root.v.shared.shared.join(", ") + ". Juntas son " + root.v.shared.together[0] + " puertas y " + root.v.shared.together[1] + " entradas; por separado, " + root.v.shared.apart[0] + " y " + root.v.shared.apart[1] + " (sin contar los inversores)." : "No tienen ningún término que convenga compartir: " + root.v.shared.together[0] + " puertas y " + root.v.shared.together[1] + " entradas (sin contar los inversores)." }
                Repeater { model: root.v.shared?.lines ?? []; AcText { required property string modelData; width: share.inside; wrapMode: Text.WordWrap; font.pixelSize: 15; text: modelData } }
            }
        }
    }
}
