// SPDX-License-Identifier: MIT
// Entre dos relojes: un aviso que pasa de uno a otro, tres maneras de hacerlo, varios bits a la vez y la práctica.
import QtQuick
import QtQuick.Layouts
import AcademicCore 1.0

Column {
    id: root
    objectName: "logicCrossing"
    readonly property var a: logiccross.ask
    readonly property var v: logiccross.view
    readonly property var b: logiccross.bits
    readonly property var h: logiccross.hand
    readonly property bool wide: width >= 940
    readonly property var inks: ({ "ink": Theme.ink, "dim": Theme.secondary, "line": Theme.ink, "card": Theme.card, "soft": Theme.accent_soft, "hot": Theme.accent, "grid": Theme.hairline, "input": Theme.series[0], "output": Theme.series[1], "wrong": Theme.error_bg, "bad": Theme.error_ink, "mark": Theme.accent })
    spacing: 18
    component Words: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary }
    component Small: Words { font.pixelSize: 12 }
    component Head: AcText { wrapMode: Text.WordWrap; font.pixelSize: 15; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
    component Field: Column { id: field; property string label: ""; property string key: ""; property string value: ""; property real wide: 110; signal put(string text); spacing: 4; width: wide; Small { text: field.label } CommitField { objectName: field.key; width: parent.width; name: field.label; value: field.value; onCommitted: text => field.put(text) } }
    Words { width: root.width; text: "A avisa y B escucha, cada uno con su reloj. Si el aviso cambia justo cuando B mira, B puede ver lo nuevo o lo viejo." }
    AcCard {
        id: from
        width: root.width
        readonly property real inside: width - 2 * Theme.card_x
        readonly property real part: inside < 420 ? (inside - 10) / 2 : 124
        Head { width: from.inside; text: "Los dos relojes" }
        Flow { width: from.inside; spacing: 6; Repeater { model: root.a.examples; AcButton { required property string modelData; required property int index; objectName: "crossTry:" + index; small: true; kind: index === root.a.example ? "primary" : "normal"; text: modelData; onClicked: logiccross.example(index) } } }
        Flow {
            width: from.inside
            spacing: 10
            Field { key: "cross:ta"; label: "Periodo de A (ns)"; wide: from.part; value: root.a.ta; onPut: text => logiccross.put("ta", text) }
            Field { key: "cross:tb"; label: "Periodo de B (ns)"; wide: from.part; value: root.a.tb; onPut: text => logiccross.put("tb", text) }
            Field { key: "cross:off"; label: "B empieza en"; wide: from.part; value: root.a.off; onPut: text => logiccross.put("off", text) }
            Field { key: "cross:setup"; label: "Setup"; wide: from.part; value: root.a.setup; onPut: text => logiccross.put("setup", text) }
            Field { key: "cross:hold"; label: "Hold"; wide: from.part; value: root.a.hold; onPut: text => logiccross.put("hold", text) }
            Field { key: "cross:at"; label: "Ciclos de A con aviso"; wide: from.inside < 420 ? from.inside : 200; value: root.a.at; onPut: text => logiccross.put("at", text) }
        }
        Flow { width: from.inside; spacing: 6; Repeater { model: root.a.ways; ToggleChip { required property var modelData; objectName: "crossWay:" + modelData.id; text: from.inside < 330 ? ({ pulse: "Un pulso", toggle: "Cambio de nivel", hand: "Con respuesta" })[modelData.id] : modelData.text; on: modelData.id === root.a.way; onClicked: logiccross.way(modelData.id) } } }
        Row { spacing: 10; AcText { height: 32; verticalAlignment: Text.AlignVCenter; font.pixelSize: 12; color: Theme.secondary; text: "Biestables" } AcSegmented { objectName: "crossStages"; Accessible.name: "Biestables seguidos"; small: true; controlled: true; model: ["2", "3", "4"]; currentIndex: root.a.stages - 2; onPicked: i => logiccross.stages(i + 2) } }
        WarnNote { objectName: "crossWrong"; visible: root.a.wrong !== ""; width: from.inside; text: root.a.wrong }
    }
    AcCard {
        id: film
        visible: root.v.ready
        width: root.width
        readonly property real inside: width - 2 * Theme.card_x
        Head { width: film.inside; text: "Lo que ve cada uno" }
        AcText { objectName: "crossSaid"; width: film.inside; wrapMode: Text.WordWrap; font.pixelSize: 14; color: root.v.good ? Theme.success_ink : Theme.warning_ink; text: root.v.said ?? "" }
        NoteButton { visible: root.v.ready && root.a.wrong === ""; source: "logiccross" }
        WaveItem {
            objectName: "crossWaves"
            visible: (plot?.rows?.length ?? 0) > 0
            width: film.inside
            height: implicitHeight
            names: Math.min(110, Math.max(84, width * 0.12))
            plot: logiccross.waves
            family: Theme.font
            colors: root.inks
            Accessible.role: Accessible.Graphic
            Accessible.name: "Cronograma de los dos relojes"
            Accessible.description: root.v.said ?? ""
        }
        Flow {
            width: film.inside
            spacing: 10
            Row {
                visible: (root.v.pages ?? 0) > 0
                spacing: 6
                AcButton { objectName: "crossBefore"; small: true; enabled: (root.v.page ?? 0) > 0; text: "‹ Antes"; onClicked: logiccross.slide(-1) }
                AcButton { objectName: "crossAfter"; small: true; enabled: (root.v.page ?? 0) < (root.v.pages ?? 0); text: "Después ›"; onClicked: logiccross.slide(1) }
            }
            AcSegmented { objectName: "crossDoubt"; visible: (root.v.doubts ?? 0) > 0; Accessible.name: "Qué ve B en la duda"; small: true; controlled: true; model: film.inside < 420 ? ["Lo viejo", "Lo nuevo"] : ["En la duda, lo viejo", "En la duda, lo nuevo"]; currentIndex: root.a.new ? 1 : 0; onPicked: i => logiccross.doubt(i === 1) }
        }
        Small { width: film.inside; text: "Cada ciclo en alto de «B: aviso» es un aviso que ha llegado." }
        Small { visible: (root.v.doubts ?? 0) > 0; width: film.inside; text: "Las líneas a trazos son los flancos en que la señal cambia demasiado cerca." }
    }
    GridLayout {
        visible: root.v.ready
        width: root.width
        columns: root.wide ? 2 : 1
        columnSpacing: 18; rowSpacing: 18
        AcCard {
            id: ways
            Layout.fillWidth: true; Layout.preferredWidth: 5; Layout.alignment: Qt.AlignTop
            readonly property real inside: width - 2 * Theme.card_x
            Head { width: ways.inside; text: "Las tres maneras, con los mismos avisos" }
            PickTable { objectName: "crossWays"; width: ways.inside; least: 44; heads: ["", "Salen", "Llegan", ways.inside < 420 ? "Tarda" : "Tarda como mucho"]; shares: ways.inside < 420 ? [12, 9, 10, 9] : [12, 7, 8, 14]; rows: (root.v.rows ?? []).map((r, i) => ways.inside < 420 ? [["Pulso", "Nivel", "Respuesta"][i], r[1], r[2], r[3]] : r); now: root.v.row ?? -1; onChosen: i => logiccross.way(root.a.ways[i].id) }
            Words { objectName: "crossTip"; width: ways.inside; color: Theme.ink; text: root.v.tip ?? "" }
            Small { width: ways.inside; text: "Se siguen todas las maneras de que acabe cada duda. Que un biestable tarde más de un ciclo en decidirse se mira en «Un solo reloj», en la entrada que no va con el reloj." }
        }
        AcCard {
            id: many
            Layout.fillWidth: true; Layout.preferredWidth: 5; Layout.alignment: Qt.AlignTop
            readonly property real inside: width - 2 * Theme.card_x
            readonly property bool slim: inside < 420
            Head { width: many.inside; text: "Varios bits a la vez" }
            Words { width: many.inside; text: "Cada bit puede verse ya nuevo o todavía viejo. Si cambian varios, B puede leer un número que nunca ha estado." }
            Flow {
                width: many.inside
                spacing: 10
                Field { key: "cross:from"; label: "Pasa de"; wide: 80; value: root.b.from; onPut: text => logiccross.number("from", text) }
                Field { key: "cross:to"; label: "a"; wide: 80; value: root.b.to; onPut: text => logiccross.number("to", text) }
            }
            WarnNote { objectName: "crossBitsWrong"; visible: root.b.wrong !== ""; width: many.inside; text: root.b.wrong }
            PickTable { objectName: "crossBits"; visible: root.b.rows.length > 0 && !many.slim; width: many.inside; choosable: false; heads: ["", "Antes", "Después", "Cambian", "Se puede leer"]; shares: [8, 9, 9, 8, 17]; least: 50; rows: root.b.rows }
            Repeater { model: many.slim ? root.b.rows : []; Words { required property var modelData; width: many.inside; color: Theme.ink; text: modelData[0] + ": " + modelData[1] + " → " + modelData[2] + ". Cambian " + modelData[3] + ". Se puede leer " + modelData[4] + "." } }
            Words { objectName: "crossBitsSaid"; visible: text !== ""; width: many.inside; color: Theme.ink; text: root.b.said }
        }
    }
    AcCard {
        id: drill
        width: root.width
        readonly property real inside: width - 2 * Theme.card_x
        Head { width: drill.inside; text: "Practicar" }
        Flow { width: drill.inside; spacing: 6; Repeater { model: root.h.kinds; ToggleChip { required property var modelData; objectName: "crossTask:" + modelData.id; text: modelData.text; on: modelData.id === root.h.kind; onClicked: logiccross.practise(modelData.id) } } }
        Words { visible: root.h.text === ""; width: drill.inside; text: "Elige un tipo de ejercicio. Si te equivocas en algo habitual, te dice en qué." }
        Column {
            visible: root.h.text !== ""
            width: drill.inside
            spacing: 10
            Words { objectName: "crossTaskText"; color: Theme.ink; font.pixelSize: 14; text: root.h.text }
            Repeater { model: root.h.given; Words { required property string modelData; width: drill.inside; color: Theme.ink; text: modelData } }
            Flow {
                width: parent.width
                spacing: 8
                CommitField { id: mine; objectName: "crossMine"; width: 110; name: "Tu respuesta"; placeholderText: root.h.hint; value: root.h.mine; onCommitted: text => logiccross.answer(text) }
                AcButton { objectName: "crossJudge"; small: true; kind: "primary"; text: "Corregir"; onClicked: logiccross.answer(mine.text) }
                AcButton { objectName: "crossReveal"; small: true; text: root.h.shown ? "Ocultar la solución" : "Ver la solución"; onClicked: logiccross.reveal() }
                AcButton { objectName: "crossOpen"; visible: root.h.opens; small: true; text: "Verlo arriba"; onClicked: logiccross.open() }
                AcButton { objectName: "crossAnother"; small: true; text: "Otro"; onClicked: logiccross.another() }
            }
            AcText { objectName: "crossVerdict"; visible: text !== ""; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: root.h.good ? Theme.success_ink : Theme.error_ink; text: (root.h.good && root.h.said !== "" ? "✓ " : "") + root.h.said }
            Repeater { model: root.h.steps; MonoText { required property string modelData; objectName: "crossSolution"; width: drill.inside; wrapMode: Text.WordWrap; font.pixelSize: 13; text: modelData } }
        }
    }
}
