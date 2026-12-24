// SPDX-License-Identifier: MIT
// Transistores (CMOS): de la función a la red, qué conduce, cuánto tarda y cuánto gasta.
import QtQuick
import QtQuick.Layouts
import AcademicCore 1.0

Column {
    id: root
    objectName: "logicCmos"
    readonly property var a: cmos.ask
    readonly property var v: cmos.view
    readonly property bool wide: width >= 940
    spacing: 18
    Component.onCompleted: cmos.start()
    Component.onDestruction: cmos.leave()
    component Words: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary }
    component Head: AcText { wrapMode: Text.WordWrap; font.pixelSize: 15; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
    component Bit: AcButton { property var pin: ({ id: "", value: 0 }); small: true; kind: pin.value ? "primary" : "normal"; text: pin.id + " = " + pin.value; Accessible.name: pin.id + " vale " + pin.value + ". Cambiar" }
    Words { width: root.width; text: "Escribe una función y mira cómo se monta con transistores, o escribe el circuito tal como está en tu ejercicio." }
    GridLayout {
        width: root.width
        columns: root.wide ? 2 : 1
        columnSpacing: 18; rowSpacing: 18
        AcCard {
            id: from
            Layout.fillWidth: true; Layout.preferredWidth: 5; Layout.alignment: Qt.AlignTop
            readonly property real inside: width - 2 * Theme.card_x
            Head { width: from.inside; text: "Desde una función" }
            CommitField { objectName: "cmosWish"; width: from.inside; mono: true; name: "Función"; value: root.a.wish; placeholderText: "A·B + C'"; onCommitted: text => cmos.want(text) }
            WarnNote { objectName: "cmosRefused"; visible: root.a.refused !== ""; width: from.inside; text: root.a.refused }
            PickTable { objectName: "cmosWays"; visible: root.a.ways.length > 0; width: from.inside; heads: ["Cómo", "Transistores", "Etapas"]; shares: [16, 8, 6]; least: 70; rows: root.a.ways; now: root.a.way; onChosen: i => cmos.build(i) }
            Words { visible: root.a.ways.length > 0; font.pixelSize: 12; text: "Elige una y se escribe al lado. Son formas de una o dos puertas con factor común, y todas cumplen la función; puede haber otra más corta." }
        }
        AcCard {
            id: given
            Layout.fillWidth: true; Layout.preferredWidth: 7; Layout.alignment: Qt.AlignTop
            readonly property real inside: width - 2 * Theme.card_x
            Head { width: given.inside; text: "El circuito" }
            Flow { width: given.inside; spacing: 6; Repeater { model: root.a.examples; ToggleChip { required property string modelData; required property int index; objectName: "cmosTry:" + index; text: modelData; on: index === root.a.example; onClicked: cmos.example(index) } } }
            CodeArea { objectName: "cmosText"; width: given.inside; name: "Circuito, una señal por línea"; lines: 4; value: root.a.text; onEdited: text => cmos.write(text) }
            WarnNote { objectName: "cmosError"; visible: root.a.error !== ""; width: given.inside; text: root.a.error }
            Words { visible: text !== ""; color: Theme.ink; text: root.a.about }
            Repeater { model: root.v.notes ?? []; Words { required property string modelData; width: given.inside; text: modelData } }
            FoldCard {
                width: given.inside
                heading: "Cómo se escribe"
                Words { font.pixelSize: 12; text: "• F = (A·B + C)' es una puerta. La red NMOS es lo negado y la PMOS, su dual.\n• F = N(A·B) P(A + B) da las dos redes. Dentro van las señales de cada puerta: · en serie y + en paralelo.\n• PASO(D, CLK) es un NMOS de paso, PASOP un PMOS y TG una puerta de transmisión.\n• Al final, entre corchetes, medidas en µm y carga: [WN=2 WP=6 C=5p].\n• A' se hace con un inversor aparte; si ya lo has escrito (nA = A'), se aprovecha." }
            }
            FoldCard {
                width: given.inside
                heading: "Datos de la tecnología"
                Flow { width: parent.width; spacing: 12; Repeater { model: root.a.data; SimInput { required property var modelData; key: "cmos:" + modelData.id; label: modelData.label; unit: modelData.unit; field: 64; value: modelData.value; onCommitted: text => cmos.put(modelData.id, text) } } }
                Words { font.pixelSize: 12; text: "R = R_cuadro·L/W y C = C_ox·W·L por cada puerta. Son los de ejemplo de un curso: cambia los del enunciado." }
            }
        }
    }
    AcCard {
        id: board
        visible: root.v.ready
        width: root.width
        readonly property real inside: width - 2 * Theme.card_x
        SimKpis { objectName: "cmosFacts"; width: board.inside; rows: root.v.facts ?? [] }
        AcSegmented { objectName: "cmosSection"; visible: root.width >= 720; small: true; controlled: true; model: root.a.sections; currentIndex: root.a.section; onPicked: i => cmos.section(["see", "delay", "power", "size", "waves", "hand"][i]) }
        SimPick { visible: root.width < 720; key: "cmosSection"; label: "Ver"; field: 200; rows: root.a.sections.map((t, i) => ({ id: ["see", "delay", "power", "size", "waves", "hand"][i], text: t })); current: root.a.now; onPicked: id => cmos.section(id) }
        NoteButton { visible: root.v.ready && root.a.error === "" && root.a.now !== "hand"; source: "cmos" }
        Flow { visible: root.a.now === "see"; width: board.inside; spacing: 8; Repeater { model: root.a.now === "see" ? root.v.inputs ?? [] : []; Bit { required property var modelData; objectName: "cmosBit:" + modelData.id; pin: modelData; onClicked: cmos.flip(modelData.id) } } }
        Column {
            visible: root.a.now === "delay" || root.a.now === "power"
            width: board.inside
            spacing: 8
            Repeater {
                model: root.v.pair ?? []
                Flow {
                    id: line
                    required property var modelData
                    required property int index
                    width: board.inside
                    spacing: 8
                    AcText { width: 58; height: 26; verticalAlignment: Text.AlignVCenter; font.pixelSize: 12; color: Theme.secondary; text: line.index ? "Después" : "Antes" }
                    Repeater { model: line.modelData; Bit { required property var modelData; objectName: "cmosSide:" + line.index + ":" + modelData.id; pin: modelData; onClicked: cmos.side(line.index, modelData.id) } }
                }
            }
            Flow {
                width: board.inside
                spacing: 8
                AcButton { objectName: "cmosSwap"; small: true; text: "Al revés"; onClicked: cmos.swap() }
                Repeater { model: root.v.worst ?? []; AcButton { required property var modelData; objectName: "cmosWorst:" + modelData.node + ":" + modelData.up; small: true; text: modelData.text; onClicked: cmos.worst(modelData.node, modelData.up) } }
                AcButton { objectName: "cmosBurnt"; visible: (root.v.burnt ?? "") !== ""; small: true; text: root.v.burnt ?? ""; onClicked: cmos.worstPower() }
                SimInput { visible: root.a.now === "power"; key: "cmos:f"; label: "Idas y vueltas por segundo"; unit: "Hz"; field: 70; value: root.a.f; onCommitted: text => cmos.put("f", text) }
            }
        }
        Column {
            visible: root.a.now === "hand" && root.v.hand !== undefined
            width: board.inside
            spacing: 10
            readonly property var h: root.v.hand ?? ({ halves: [], gates: [], text: "", said: "", good: false, row: -1, drawn: false, picked: false, node: "", net: "" })
            id: hand
            Words { text: "Como en los exámenes: se da media puerta y hay que poner la otra. Escríbela (· en serie, + en paralelo) o constrúyela pulsando." }
            Flow {
                width: parent.width
                spacing: 6
                Repeater { model: hand.h.halves; ToggleChip { required property var modelData; objectName: "cmosHide:" + modelData[0] + ":" + modelData[1]; text: modelData[2]; on: modelData[0] === hand.h.node && modelData[1] === hand.h.net; onClicked: cmos.hide(modelData[0], modelData[1]) } }
            }
            CommitField { id: mine; objectName: "cmosMine"; width: Math.min(420, parent.width); mono: true; name: "Tu red"; placeholderText: "C·(A + B)"; value: hand.h.text; onCommitted: text => cmos.net(text) }
            Flow {
                width: parent.width
                spacing: 8
                AcComboBox { id: gate; objectName: "cmosGate"; width: 110; model: hand.h.gates; Accessible.name: "Señal de la puerta" }
                AcButton { objectName: "cmosAdd:s"; small: true; text: hand.h.drawn ? "+ en serie" : "Poner el primero"; onClicked: cmos.add(hand.h.drawn ? "s" : "g", gate.currentText) }
                AcButton { objectName: "cmosAdd:p"; visible: hand.h.drawn; small: true; text: "+ en paralelo"; onClicked: cmos.add("p", gate.currentText) }
                AcButton { objectName: "cmosNext"; visible: hand.h.drawn; small: true; text: "Elegir el siguiente"; onClicked: cmos.following() }
                AcButton { objectName: "cmosAdd:g"; visible: hand.h.picked; small: true; text: "Cambiar su señal"; onClicked: cmos.add("g", gate.currentText) }
                AcButton { objectName: "cmosAdd:x"; visible: hand.h.drawn; small: true; text: hand.h.picked ? "Quitar el elegido" : "Quitar todo"; onClicked: cmos.add("x", "") }
                AcButton { objectName: "cmosJudge"; small: true; kind: "primary"; enabled: hand.h.drawn; text: "Comprobar"; onClicked: cmos.judge() }
                AcButton { objectName: "cmosSolve"; small: true; text: "Ver la solución"; onClicked: cmos.solve() }
            }
            Words { visible: hand.h.drawn; font.pixelSize: 12; text: hand.h.picked ? "Lo que añadas va con el transistor elegido." : "Lo que añadas va con toda la red. Pulsa un transistor para ponerlo con ese." }
            AcText { objectName: "cmosSaid"; visible: text !== ""; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: hand.h.good ? Theme.success_ink : Theme.ink; text: (hand.h.good ? "✓ " : "") + hand.h.said }
            AcButton { objectName: "cmosCase"; visible: hand.h.row >= 0; small: true; text: "Ver ese caso en el dibujo"; onClicked: cmos.judged() }
        }
        CmosItem {
            id: drawing
            objectName: "cmosDrawing"
            visible: root.a.now !== "waves"
            width: board.inside
            height: implicitHeight
            plot: cmos.plot
            family: Theme.font
            colors: ({ "ink": Theme.ink, "dim": Theme.secondary, "off": Theme.border_control, "hot": Theme.series[1], "mark": Theme.accent, "soft": Theme.accent_soft, "bad": Theme.error_ink, "card": Theme.card })
            Accessible.role: Accessible.Graphic
            Accessible.name: "Circuito con transistores: " + (root.v.facts ?? []).map(f => f.name + " = " + f.value).join(", ")
            TapHandler { onTapped: point => { const s = drawing.under(point.position.x, point.position.y); if (s.hit) cmos.tap(s.node, s.net, s.path, s.gate) } }
            HoverHandler { enabled: root.a.now === "see" || root.a.now === "hand"; cursorShape: drawing && drawing.under(point.position.x, point.position.y).hit ? Qt.PointingHandCursor : Qt.ArrowCursor }
        }
        WaveItem {
            id: wave
            objectName: "cmosWaves"
            visible: (plot?.rows?.length ?? 0) > 0
            width: board.inside
            height: implicitHeight
            names: Math.min(140, Math.max(64, width * 0.12))
            plot: cmos.waves
            family: Theme.font
            colors: ({ "ink": Theme.ink, "dim": Theme.secondary, "grid": Theme.hairline, "soft": Theme.accent_soft, "input": Theme.series[0], "made": Theme.series[1], "bus": Theme.secondary, "mine": Theme.series[2], "wrong": Theme.error_bg, "bad": Theme.error_ink, "mark": Theme.accent, "card": Theme.card })
            property int row: 0
            property int slot: 0
            picked: activeFocus ? ({ row: row, slot: slot, c0: -1, c1: -1, r0: -1, r1: -1 }) : ({})
            activeFocusOnTab: root.a.now === "waves" && inputs > 0
            Accessible.role: Accessible.Graphic
            Accessible.name: "Cronograma"
            readonly property int inputs: (root.v.inputs ?? []).length
            Keys.onLeftPressed: slot = Math.max(0, slot - 1)
            Keys.onRightPressed: slot = Math.min(15, slot + 1)
            Keys.onUpPressed: row = Math.max(0, row - 1)
            Keys.onDownPressed: row = Math.min(inputs - 1, row + 1)
            Keys.onSpacePressed: cmos.draw(row, slot)
            TapHandler { onTapped: point => { const s = wave.under(point.position.x, point.position.y); if (root.a.now === "waves" && s.inside && s.row >= 0) cmos.draw(s.row, s.slot) } }
        }
        Words { visible: root.a.now === "waves" && wave.inputs > 0; font.pixelSize: 12; text: "Pulsa una entrada para cambiarla en ese tramo. Sin retardos: cada nodo, ya asentado. A media altura y a rayas, un nodo que nadie mueve." }
        Words { visible: root.a.now === "see"; font.pixelSize: 12; text: "Pulsa una entrada o un transistor. En color y más gruesos, los transistores por los que la salida se une a V_DD o a masa." }
        Repeater { model: root.v.states ?? []; Words { required property string modelData; objectName: "cmosState"; width: board.inside; color: Theme.warning_ink; text: modelData } }
        Repeater { model: root.v.warn ?? []; Words { required property string modelData; objectName: "cmosWarn"; width: board.inside; color: Theme.warning_ink; text: modelData } }
        PickTable { objectName: "cmosTable"; visible: root.a.now === "see" && (root.v.table?.rows?.length ?? 0) > 0; width: board.inside; heads: root.v.table?.heads ?? []; shares: heads.map(() => 10); least: 44; rows: root.v.table?.rows ?? []; now: root.v.now ?? -1; onChosen: i => cmos.row(i) }
        SimKpis { objectName: "cmosTiles"; visible: (root.v.tiles?.length ?? 0) > 0; width: board.inside; most: 3; rows: root.v.tiles ?? [] }
        PickTable { objectName: "cmosSteps"; visible: root.a.now === "delay" && (root.v.steps?.length ?? 0) > 0; width: board.inside; choosable: false; heads: ["Nodo", "Cambia", "Resistencia", "Capacidad", "Empieza en", "Acaba en"]; rows: root.v.steps ?? [] }
        PickTable { objectName: "cmosSpent"; visible: root.a.now === "power" && (root.v.spent?.length ?? 0) > 0; width: board.inside; choosable: false; heads: ["Nodo", "Subidas", "Capacidad", "Potencia"]; rows: root.v.spent ?? [] }
        Repeater { model: root.v.caps ?? []; Words { required property string modelData; width: board.inside; font.pixelSize: 12; text: modelData } }
        Words { visible: root.a.now === "delay"; font.pixelSize: 12; text: "Cada nodo tarda R·C, con la red que conduce al final, y empieza cuando ha llegado la última de sus entradas. No cuenta los nodos internos ni la capacidad de difusión." }
        Words { visible: root.a.now === "power"; font.pixelSize: 12; text: "Solo el consumo por cargar capacidades: no están las fugas ni la corriente de cortocircuito." }
        PickTable { objectName: "cmosSizes"; visible: root.a.now === "size"; width: board.inside; choosable: false; heads: ["Etapa", "W_N", "W_P", "NMOS en serie", "PMOS en serie", "W_P para igualar", "Como un inversor"]; least: 100; rows: root.v.sizes ?? [] }
        Flow { visible: root.a.now === "size"; width: board.inside; spacing: 8; Repeater { model: root.v.can ?? []; AcButton { required property string modelData; objectName: "cmosEqual:" + modelData; small: true; text: "Igualar subida y bajada de " + modelData; onClicked: cmos.equal(modelData) } } }
        Words { visible: root.a.now === "size"; font.pixelSize: 12; text: "En serie: la resistencia del peor camino, contada en transistores. «Como un inversor»: el W_N y el W_P con los que esa puerta resiste lo mismo que un inversor equilibrado de su W_N. Medidas en µm. Suma de W·L: " + (root.v.area ?? "") + "." }
        Flow {
            width: board.inside
            spacing: 8
            Repeater { model: root.a.now === "see" ? (root.v.facts ?? []).slice(0, -1) : []; AcButton { required property var modelData; objectName: "cmosToTable:" + modelData.name; visible: !modelData.value.includes(" si "); small: true; text: "Estudiar la función de " + modelData.name; onClicked: cmos.toTable(modelData.name) } }
            AcButton { objectName: "cmosInverter"; visible: root.a.now === "see"; small: true; text: board.inside < 340 ? "El inversor por dentro" : "El inversor por dentro: curva y márgenes de ruido"; onClicked: cmos.toInverter() }
        }
    }
}
