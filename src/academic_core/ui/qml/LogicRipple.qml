// SPDX-License-Identifier: MIT
// Contadores de rizado: pedir uno o escribirlo, ver por dónde pasa en cada cuenta, a qué velocidad puede ir y practicar.
import QtQuick
import QtQuick.Layouts
import AcademicCore 1.0

Column {
    id: root
    objectName: "logicRipple"
    readonly property var a: logicripple.ask
    readonly property var v: logicripple.view
    readonly property var h: logicripple.hand
    readonly property bool wide: width >= 940
    spacing: 18
    Component.onCompleted: logicripple.start()
    Component.onDestruction: logicripple.leave()
    component Words: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary }
    component Small: Words { font.pixelSize: 12 }
    component Head: AcText { wrapMode: Text.WordWrap; font.pixelSize: 15; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
    component LabelTag: AcText { height: 28; verticalAlignment: Text.AlignVCenter; font.pixelSize: 12; color: Theme.secondary }
    Words { width: root.width; text: "El reloj solo llega al primer biestable; cada uno mueve al siguiente. Con menos cables que un contador síncrono, pero los cambios llegan en fila y entre una cuenta y otra aparecen códigos que no tocan." }
    GridLayout {
        width: root.width
        columns: root.wide ? 2 : 1
        columnSpacing: 18; rowSpacing: 18
        AcCard {
            id: from
            Layout.fillWidth: true; Layout.preferredWidth: 5; Layout.alignment: Qt.AlignTop
            readonly property real inside: width - 2 * Theme.card_x
            Head { width: from.inside; text: "El contador" }
            Flow {
                width: from.inside
                spacing: 10
                Row {
                    spacing: 6
                    AcButton { objectName: "rippleLess"; small: true; text: "−"; Accessible.name: "Un biestable menos"; enabled: root.a.bits > 1; onClicked: logicripple.want("bits", root.a.bits - 1) }
                    LabelTag { objectName: "rippleBits"; text: root.a.bits === 1 ? "1 biestable" : root.a.bits + " biestables" }
                    AcButton { objectName: "rippleMore"; small: true; text: "+"; Accessible.name: "Un biestable más"; enabled: root.a.bits < root.a.most; onClicked: logicripple.want("bits", root.a.bits + 1) }
                }
                AcSegmented { objectName: "rippleFlip"; Accessible.name: "Biestable"; small: true; controlled: true; model: root.a.flips; currentIndex: root.a.flips.indexOf(root.a.flip); onPicked: i => logicripple.want("flip", root.a.flips[i]) }
                AcSegmented { objectName: "rippleEdge"; Accessible.name: "Flanco"; small: true; controlled: true; model: root.a.edges.map(e => e.text); currentIndex: root.a.edges.findIndex(e => e.id === root.a.edge); onPicked: i => logicripple.want("edge", root.a.edges[i].id) }
                AcSegmented { objectName: "rippleWay"; Accessible.name: "Sentido"; small: true; controlled: true; model: ["Sube", "Baja"]; currentIndex: !root.a.plan ? -1 : root.a.up ? 0 : 1; onPicked: i => logicripple.want("up", i === 0) }
                Row { spacing: 6; LabelTag { text: "Cuenta" } CommitField { objectName: "rippleCount"; width: 56; mono: true; name: "Cuántos valores cuenta"; value: root.a.count; onCommitted: text => logicripple.want("count", text) } LabelTag { text: "valores" } }
            }
            CodeArea { objectName: "rippleText"; width: from.inside; lines: 5; name: "Biestables del contador"; value: root.a.text; onEdited: text => logicripple.write(text) }
            Small { width: from.inside; text: "O escríbelo: uno por línea, del de menos peso al de más. ↓ es flanco de bajada; clr y pre borran o ponen a 1 sin esperar al reloj." }
            Repeater {
                model: root.a.fields
                RowLayout {
                    required property var modelData
                    width: from.inside
                    spacing: 8
                    AcText { Layout.fillWidth: true; wrapMode: Text.WordWrap; font.pixelSize: 13; text: modelData.label }
                    CommitField { objectName: "rippleTime:" + modelData.id; Layout.preferredWidth: 92; mono: true; name: modelData.label; placeholderText: modelData.hint; value: modelData.value; onCommitted: text => logicripple.time(modelData.id, text) }
                    AcText { font.pixelSize: 12; color: Theme.secondary; text: modelData.unit }
                }
            }
            WarnNote { objectName: "rippleWrong"; visible: root.a.wrong !== ""; width: from.inside; text: root.a.wrong }
            Flow {
                width: from.inside
                spacing: 8
                AcButton { objectName: "rippleFromDraw"; small: true; text: "Lo que hay en el logigrama"; onClicked: logicripple.fromDrawing() }
                AcButton { objectName: "rippleToDraw"; small: true; text: "Abrir en el logigrama"; onClicked: logicripple.toDraw() }
            }
        }
        AcCard {
            id: play
            Layout.fillWidth: true; Layout.preferredWidth: 7; Layout.alignment: Qt.AlignTop
            readonly property real inside: width - 2 * Theme.card_x
            Head { width: play.inside; text: (root.v.near ?? "") === "" ? "Cronograma" : "Una cuenta, de cerca" }
            Words { visible: root.v.ready !== true; width: play.inside; text: "Aquí se ve cuando el contador esté bien escrito." }
            WaveItem {
                objectName: "rippleWaves"
                visible: (plot?.rows?.length ?? 0) > 0
                width: play.inside
                height: implicitHeight
                names: Math.min(120, Math.max(60, width * 0.1))
                plot: logicripple.waves
                family: Theme.font
                colors: ({ "ink": Theme.ink, "dim": Theme.secondary, "grid": Theme.hairline, "soft": Theme.accent_soft, "input": Theme.series[0], "output": Theme.series[1], "wrong": Theme.error_bg, "bad": Theme.error_ink, "mark": Theme.accent, "card": Theme.card })
                Accessible.role: Accessible.Graphic
                Accessible.name: "Cronograma del contador"
                Accessible.description: root.v.near || root.v.late || ""
            }
            Words { objectName: "rippleNear"; visible: text !== ""; width: play.inside; color: Theme.ink; font.pixelSize: 14; text: root.v.near ?? "" }
            Flow {
                visible: root.v.ready ?? false
                width: play.inside
                spacing: 8
                AcButton { objectName: "rippleNext"; small: true; text: (root.v.step ?? -1) < 0 ? "Ver una cuenta de cerca" : "Siguiente cuenta"; onClicked: logicripple.look(((root.v.step ?? -1) + 1) % Math.max(1, root.v.steps?.length ?? 1)) }
                AcButton { objectName: "rippleAll"; visible: (root.v.step ?? -1) >= 0; small: true; kind: "ghost"; text: "Ver todo"; onClicked: logicripple.look(root.v.step) }
            }
            Words { objectName: "rippleLate"; visible: root.v.ready ?? false; width: play.inside; color: root.v.slow ? Theme.error_ink : Theme.success_ink; text: root.v.late ?? "" }
            Words { objectName: "rippleBroken"; visible: text !== ""; width: play.inside; color: Theme.error_ink; text: root.v.broken ?? "" }
            Words { objectName: "rippleRisk"; visible: text !== ""; width: play.inside; color: root.v.risky ? Theme.warning_ink : Theme.secondary; text: root.v.risk ?? "" }
            Words { visible: text !== ""; width: play.inside; text: root.v.before ?? "" }
            Words { objectName: "rippleStart"; visible: text !== ""; width: play.inside; color: root.v.lost ? Theme.warning_ink : Theme.secondary; text: root.v.start ?? "" }
            Flow {
                visible: root.v.ready ?? false
                width: play.inside
                spacing: 6
                LabelTag { text: "Después de" }
                CommitField { objectName: "ripplePulses"; width: 72; mono: true; name: "Pulsos de reloj"; placeholderText: "100"; value: root.v.pulses ?? ""; onCommitted: text => logicripple.pulses(text) }
                LabelTag { objectName: "rippleAfter"; color: root.v.after ? Theme.ink : Theme.secondary; text: "pulsos" + (root.v.after ? ": " + root.v.after : "") }
            }
            WarnNote { visible: text !== ""; width: play.inside; text: root.v.pulsesWrong ?? "" }
        }
    }
    AcCard {
        id: board
        visible: root.v.ready ?? false
        width: root.width
        readonly property real inside: width - 2 * Theme.card_x
        SimKpis { objectName: "rippleFacts"; width: board.inside; rows: root.v.facts ?? [] }
        TakeAway { visible: root.v.ready && root.a.wrong === ""; width: board.inside; source: "logicripple"; steps: (root.v.steps?.length ?? 0) > 0 }
        GridLayout {
            width: board.inside
            columns: root.wide ? 2 : 1
            columnSpacing: 28; rowSpacing: 18
            Column {
                Layout.fillWidth: true; Layout.preferredWidth: 10; Layout.alignment: Qt.AlignTop
                spacing: 8
                Head { width: parent.width; text: "Por dónde pasa en cada cuenta" }
                PickTable { objectName: "rippleSteps"; width: parent.width; heads: ["De", "Un instante en", "A", "Tarda"]; shares: [10, 14, 10, 7]; least: 84; rows: root.v.steps ?? []; now: root.v.step ?? -1; onChosen: i => logicripple.look(i) }
                Small { text: ((root.v.more ?? 0) > 0 ? "Hay " + root.v.more + " cuentas más. " : "") + "Pulsa una para verla de cerca en el cronograma." }
            }
            Column {
                Layout.fillWidth: true; Layout.preferredWidth: 10; Layout.alignment: Qt.AlignTop
                spacing: 8
                Head { width: parent.width; text: "Como divisor de frecuencia" }
                PickTable { objectName: "rippleSplits"; width: parent.width; choosable: false; heads: ["Salida", "Divide", "Con este reloj", "Tiempo a 1"]; shares: [7, 8, 11, 9]; least: 84; rows: root.v.splits ?? [] }
                Head { width: parent.width; topPadding: 10; text: "Si detecto un valor con una puerta" }
                Row { spacing: 6; LabelTag { text: "Valor" } CommitField { objectName: "rippleDecode"; width: 110; mono: true; name: "Valor que se detecta"; placeholderText: "0"; value: root.v.decode ?? ""; onCommitted: text => logicripple.decode(text) } }
                WarnNote { visible: text !== ""; width: parent.width; text: root.v.decodeWrong ?? "" }
                Words { objectName: "rippleClean"; visible: text !== ""; color: Theme.success_ink; text: root.v.clean ?? "" }
                Words { objectName: "ripplePeaks"; visible: (root.v.glitches ?? []).length > 0; color: Theme.warning_ink; text: "La puerta da " + (root.v.glitches?.length === 1 ? "un pico" : root.v.glitches?.length + " picos") + " en cada vuelta sin que la cuenta sea esa:" }
                PickTable { objectName: "rippleGlitches"; visible: rows.length > 0; width: parent.width; choosable: false; heads: ["Al pasar de", "Aparece a los", "Dura"]; least: 84; rows: root.v.glitches ?? [] }
                Small { text: "La puerta se supone sin retardo. Se evita leyendo la salida solo cuando la cuenta está quieta." }
            }
        }
        Small { width: board.inside; text: "Todos los biestables tardan lo mismo y los cables nada. No se comprueban setup y hold." }
    }
    AcCard {
        id: drill
        width: root.width
        readonly property real inside: width - 2 * Theme.card_x
        Head { width: drill.inside; text: "Practicar" }
        Flow { width: drill.inside; spacing: 6; Repeater { model: root.h.kinds; ToggleChip { required property var modelData; objectName: "rippleTask:" + modelData.id; text: modelData.text; on: modelData.id === root.h.kind; onClicked: logicripple.practise(modelData.id) } } }
        Words { visible: root.h.text === ""; width: drill.inside; text: "Elige un tipo de ejercicio. Si fallas, te dice por qué." }
        Column {
            visible: root.h.text !== ""
            width: drill.inside
            spacing: 10
            Words { objectName: "rippleTaskText"; color: Theme.ink; font.pixelSize: 14; text: root.h.text }
            MonoText { width: parent.width; font.pixelSize: 13; text: root.h.given }
            Flow {
                width: parent.width
                spacing: 8
                CommitField { id: mine; objectName: "rippleMine"; width: Math.min(280, drill.inside); mono: true; name: "Tu respuesta"; value: root.h.mine; onCommitted: text => logicripple.answer(text) }
                LabelTag { visible: text !== ""; text: root.h.unit }
                AcButton { objectName: "rippleJudge"; small: true; kind: "primary"; text: "Corregir"; onClicked: logicripple.answer(mine.text) }
                AcButton { objectName: "rippleReveal"; small: true; text: root.h.shown ? "Ocultar la solución" : "Ver la solución"; onClicked: logicripple.reveal() }
                AcButton { objectName: "rippleAnother"; small: true; text: "Otro"; onClicked: logicripple.another() }
                AcButton { objectName: "rippleStudy"; small: true; kind: "ghost"; text: "Verlo arriba"; onClicked: logicripple.study() }
            }
            AcText { objectName: "rippleVerdict"; visible: text !== ""; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: root.h.good ? Theme.success_ink : Theme.error_ink; text: (root.h.good && root.h.said !== "" ? "✓ " : "") + root.h.said }
            MonoText { objectName: "rippleSolution"; visible: text !== ""; width: parent.width; font.pixelSize: 13; text: root.h.solution }
        }
    }
}
