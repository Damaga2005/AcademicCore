// SPDX-License-Identifier: MIT
// Latches y varios relojes: el circuito, quién toma tiempo prestado, qué ventana captura cada dato y la práctica.
import QtQuick
import QtQuick.Layouts
import AcademicCore 1.0

Column {
    id: root
    objectName: "logicPhases"
    readonly property var a: logicphases.ask
    readonly property var v: logicphases.view
    readonly property var h: logicphases.hand
    readonly property bool wide: width >= 940
    readonly property var inks: ({ "ink": Theme.ink, "dim": Theme.secondary, "line": Theme.secondary, "card": Theme.card, "soft": Theme.accent_soft, "hot": Theme.accent, "grid": Theme.hairline, "input": Theme.series[0], "output": Theme.series[1], "wrong": Theme.error_bg, "bad": Theme.error_ink, "mark": Theme.accent })
    spacing: 18
    Component.onCompleted: logicphases.start()
    Component.onDestruction: logicphases.leave()
    component Words: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary }
    component Small: Words { font.pixelSize: 12 }
    component Head: AcText { wrapMode: Text.WordWrap; font.pixelSize: 15; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
    component LabelTag: AcText { height: 28; verticalAlignment: Text.AlignVCenter; font.pixelSize: 12; color: Theme.secondary }
    component Lines: Column {
        id: part
        property string key
        property string label
        property string add
        property var heads: []
        property var sizes: []
        property int turns: -1                              // la columna que se cambia pulsando
        property var rows: []
        spacing: 4
        AcText { visible: part.rows.length > 0; text: part.label; font.pixelSize: 13; font.weight: Font.DemiBold }
        Flickable {
            objectName: "phaseRows"
            visible: part.rows.length > 0
            width: part.width
            height: grid.implicitHeight
            contentWidth: grid.implicitWidth
            interactive: contentWidth > width
            flickableDirection: Flickable.HorizontalFlick
            clip: true
            Column {
                id: grid
                spacing: 4
                readonly property real total: part.sizes.reduce((s, x) => s + x + 4, 32)
                readonly property real extra: Math.max(0, Math.min(150, part.width - total))
                function wide(i) { return part.sizes[i] + (part.heads[i] === "Le llega" || part.heads[i] === "Sale de" ? extra : 0) }
                Row { spacing: 4; Repeater { model: part.heads; AcText { required property string modelData; required property int index; width: grid.wide(index); font.pixelSize: 12; color: Theme.secondary; elide: Text.ElideRight; text: modelData } } }
                Repeater {
                    model: part.rows.length
                    Row {
                        id: line
                        required property int index
                        readonly property var row: part.rows[index] ?? []
                        spacing: 4
                        Repeater {
                            model: part.heads.length
                            Item {
                                id: spot
                                required property int index
                                width: grid.wide(index)
                                height: field.implicitHeight
                                CommitField { id: field; visible: spot.index !== part.turns; objectName: "phase:" + part.key + ":" + line.index + ":" + spot.index; width: parent.width; mono: true; name: (line.row[0] ?? "") + ", " + part.heads[spot.index]; value: line.row[spot.index] ?? ""; onCommitted: text => logicphases.cell(part.key, line.index, spot.index, text) }
                                AcButton { visible: spot.index === part.turns; objectName: "phaseTurn:" + part.key + ":" + line.index; anchors.verticalCenter: parent.verticalCenter; width: parent.width; small: true; text: line.row[spot.index] ?? ""; Accessible.name: (line.row[0] ?? "") + ": " + text + ". Pulsa para cambiarlo"; onClicked: logicphases.turn(part.key, line.index) }
                            }
                        }
                        AcButton { objectName: "phaseLess:" + part.key + ":" + line.index; small: true; kind: "ghost"; text: "✕"; Accessible.name: "Quitar " + (line.row[0] ?? ""); onClicked: logicphases.less(part.key, line.index) }
                    }
                }
            }
        }
        AcButton { objectName: "phaseMore:" + part.key; small: true; enabled: !root.a.full; text: part.add; onClicked: logicphases.more(part.key) }
    }
    Words { width: root.width; text: "Un latch deja pasar el dato mientras está abierto: si un tramo tarda de más, le toma tiempo prestado al siguiente. Con varios relojes, cada dato se mira contra el cierre que le toca." }
    GridLayout {
        width: root.width
        columns: root.wide ? 2 : 1
        columnSpacing: 18; rowSpacing: 18
        AcCard {
            id: from
            Layout.fillWidth: true; Layout.preferredWidth: 6; Layout.alignment: Qt.AlignTop
            readonly property real inside: width - 2 * Theme.card_x
            Head { width: from.inside; text: "El circuito" }
            Flow { width: from.inside; spacing: 6; Repeater { model: root.a.examples; AcButton { required property string modelData; required property int index; objectName: "phaseTry:" + index; small: true; kind: index === root.a.example ? "primary" : "normal"; text: modelData; onClicked: logicphases.example(index) } } }
            Flow {
                width: from.inside
                spacing: 8
                AcButton { objectName: "phaseFromDraw"; small: true; text: "Lo que hay en el logigrama"; onClicked: logicphases.fromDrawing() }
                Repeater { model: [["period", "Periodo"], ["gate", "Puerta"], ["setup", "Setup"], ["hold", "Hold"]]; Row { id: gate; required property var modelData; spacing: 5; LabelTag { text: gate.modelData[1] } CommitField { objectName: "phaseGate:" + gate.modelData[0]; width: 52; mono: true; name: gate.modelData[1] + " del logigrama, ns"; value: root.a.gate[gate.modelData[0]]; onCommitted: text => logicphases.given(gate.modelData[0], text) } } }
                LabelTag { text: "ns" }
            }
            WarnNote { objectName: "phaseWrong"; visible: root.a.wrong !== ""; width: from.inside; text: root.a.wrong }
            Rectangle { width: from.inside; height: 1; color: Theme.hairline }
            Lines { visible: !root.a.raw; width: from.inside; key: "clocks"; label: "Relojes"; add: "+ Reloj"; heads: ["Nombre", "Periodo", "Sube en", "Baja en"]; sizes: [72, 72, 72, 72]; rows: root.a.clocks }
            Lines { visible: !root.a.raw; width: from.inside; key: "parts"; label: "Biestables y latches"; add: "+ Biestable o latch"; heads: ["Nombre", "Le llega", "Tipo", "Reloj"]; sizes: [56, 76, 108, 64]; turns: 2; rows: root.a.parts }
            Repeater {
                model: root.a.raw ? 0 : root.a.times.length
                Column {
                    id: fam
                    required property int index
                    readonly property var t: root.a.times[index] ?? ({ id: "", text: "", heads: [], row: [] })
                    width: from.inside
                    spacing: 4
                    AcText { font.pixelSize: 13; font.weight: Font.DemiBold; text: "Tiempos de los " + fam.t.text.toLowerCase() }
                    Flow {
                        width: parent.width
                        spacing: 6
                        Repeater { model: fam.t.heads.length; Column { id: time; required property int index; width: 66; spacing: 2; AcText { font.pixelSize: 12; color: Theme.secondary; text: fam.t.heads[time.index] ?? "" } CommitField { objectName: "phaseTime:" + fam.t.id + ":" + time.index; width: parent.width; mono: true; name: fam.t.text + ", " + (fam.t.heads[time.index] ?? ""); value: fam.t.row[time.index] ?? ""; onCommitted: text => logicphases.common(fam.t.id, time.index, text) } } }
                    }
                }
            }
            Repeater { model: root.a.raw ? [] : root.a.own; Column { id: own; required property var modelData; width: from.inside; spacing: 4; Small { text: own.modelData.text } AcButton { objectName: "phaseAlike:" + own.modelData.name; small: true; kind: "ghost"; text: own.modelData.name + ", con los tiempos comunes"; onClicked: logicphases.alike(own.modelData.name) } } }
            Lines { visible: !root.a.raw; width: from.inside; key: "logic"; label: "Lógica"; add: "+ Bloque"; heads: ["Nombre", "Le llega", "Mín.", "Máx."]; sizes: [56, 76, 64, 64]; rows: root.a.logic }
            Lines { visible: !root.a.raw; width: from.inside; key: "ins"; label: "Entradas que van con un reloj"; add: "+ Entrada con reloj"; heads: ["Nombre", "Reloj", "Flanco", "Mín.", "Máx."]; sizes: [56, 64, 48, 60, 60]; turns: 2; rows: root.a.ins }
            Lines { visible: !root.a.raw; width: from.inside; key: "outs"; label: "Salidas que captura otro circuito"; add: "+ Salida con reloj"; heads: ["Nombre", "Sale de", "Reloj", "Flanco", "Mín.", "Máx."]; sizes: [56, 64, 56, 48, 52, 52]; turns: 3; rows: root.a.outs }
            Small { visible: !root.a.raw; width: from.inside; text: (root.a.free !== "" ? "No se sabe cuándo cambia: " + root.a.free + ". " : "") + "En «Le llega», nombres separados por espacios. Una entrada cambia entre su mínimo y su máximo después del flanco; una salida tiene que estar quieta desde el máximo hasta el mínimo antes del suyo." }
            CodeArea { objectName: "phaseText"; visible: root.a.raw; width: from.inside; lines: 14; name: "El circuito como texto"; value: root.a.text; onEdited: text => logicphases.paste(text) }
            AcButton { objectName: "phaseRaw"; small: true; kind: "ghost"; text: root.a.raw ? "Ver en casillas" : "Escribirlo como texto"; onClicked: logicphases.asText(!root.a.raw) }
        }
        AcCard {
            id: seen
            visible: root.v.ready
            Layout.fillWidth: true; Layout.preferredWidth: 6; Layout.alignment: Qt.AlignTop
            readonly property real inside: width - 2 * Theme.card_x
            Head { width: seen.inside; text: "De uno a otro" }
            Flickable {
                width: seen.inside
                height: net.height
                contentWidth: net.width
                interactive: contentWidth > width
                flickableDirection: Flickable.HorizontalFlick
                clip: true
                PathItem { id: net; objectName: "phaseNet"; width: Math.max(seen.inside, 96 * (plot?.columns ?? 0)); height: Math.max(120, implicitHeight); plot: logicphases.picture; family: Theme.font; colors: root.inks; Accessible.role: Accessible.Graphic; Accessible.name: "Circuito desplegado"; Accessible.description: root.v.steps ?? "" }
            }
            Small { width: seen.inside; text: "Debajo de cada nombre, su reloj: con ↑ o ↓ cambia en ese flanco; con = 1 o = 0 está abierto mientras el reloj vale eso; con ⊓ se abre en ese flanco y dura lo que el pulso. Uno mismo puede salir a los dos lados." }
            Rectangle { width: seen.inside; height: 1; color: Theme.hairline }
            Flow {
                width: seen.inside
                spacing: 10
                AcSegmented { objectName: "phaseUnit"; small: true; controlled: true; model: root.a.units; currentIndex: root.a.units.indexOf(root.a.unit); onPicked: i => logicphases.unit(root.a.units[i]) }
                Row { spacing: 6; LabelTag { text: "Probar con periodo" } CommitField { objectName: "phasePeriod"; width: 84; mono: true; name: "Periodo con el que se mira"; placeholderText: "el suyo"; value: root.a.period; onCommitted: text => logicphases.period(text) } }
                Row { spacing: 6; LabelTag { text: "Desfase" } CommitField { objectName: "phaseSkew"; width: 64; mono: true; name: "Desfase entre relojes"; placeholderText: "0"; value: root.a.skew; onCommitted: text => logicphases.skew(text) } }
            }
            Small { width: seen.inside; text: "Al probar otro periodo, los flancos de todos los relojes se estiran o se encogen en proporción. El desfase es lo que puede llegar antes o después el reloj de uno respecto a otro." }
            SimKpis { objectName: "phaseFacts"; width: seen.inside; most: 2; rows: root.v.facts ?? [] }
            Words { objectName: "phaseSaid"; width: seen.inside; color: root.v.good ? Theme.success_ink : Theme.error_ink; text: root.v.said ?? "" }
            Repeater { model: root.v.risky ?? []; Words { required property string modelData; objectName: "phaseRisky"; width: seen.inside; color: Theme.warning_ink; text: modelData } }
        }
    }
    AcCard {
        id: board
        visible: root.v.ready
        width: root.width
        readonly property real inside: width - 2 * Theme.card_x
        AcSegmented { objectName: "phaseSection"; visible: root.width >= 480; small: true; controlled: true; model: root.a.sections.map(s => s.text); currentIndex: root.a.sections.findIndex(s => s.id === root.a.section); onPicked: i => logicphases.section(root.a.sections[i].id) }
        SimPick { visible: root.width < 480; key: "phaseSection"; label: "Ver"; field: 180; rows: root.a.sections; current: root.a.section; onPicked: id => logicphases.section(id) }
        NoteButton { visible: root.v.ready && root.a.wrong === ""; source: "logicphases" }
        Column {
            visible: root.a.section === "loans"
            width: board.inside
            spacing: 12
            PickTable { objectName: "phaseLoans"; visible: rows.length > 0; width: parent.width; choosable: false; heads: ["Latch", "Se abre", "Llega", "Toma prestado", "Como mucho"]; least: 84; rows: root.v.loans ?? [] }
            Small { visible: (root.v.loans ?? []).length > 0; text: "Cuando ya se repite en cada vuelta. Un tiempo negativo es de antes de que empiece el periodo. Como mucho se puede pedir lo que está abierto menos el setup." }
            Head { width: parent.width; text: "Seguir un dato" }
            Flow { width: parent.width; spacing: 6; LabelTag { text: "Sale de" } Repeater { model: root.v.starts ?? []; ToggleChip { required property string modelData; objectName: "phaseStart:" + modelData; text: modelData; on: modelData === root.v.start; onClicked: logicphases.follow(modelData) } } }
            PickTable { objectName: "phaseTrip"; visible: rows.length > 0; width: parent.width; choosable: false; heads: ["", "Llega a", "Se abre", "Llega en", "Toma prestado", "Setup"]; shares: [3, 9, 8, 8, 10, 11]; least: 74; rows: root.v.trip ?? [] }
            Words { objectName: "phaseEnd"; color: Theme.ink; text: root.v.end ?? "" }
        }
        Column {
            visible: root.a.section === "paths"
            width: board.inside
            spacing: 12
            AcSegmented { objectName: "phaseWhat"; small: true; controlled: true; model: root.width < 480 ? ["Setup", "Hold"] : ["Setup: llega a tiempo", "Hold: no llega antes"]; currentIndex: root.a.what === "hold" ? 1 : 0; onPicked: i => logicphases.watch(["setup", "hold"][i]) }
            PickTable { objectName: "phasePaths"; visible: rows.length > 0; width: parent.width; heads: ["De → a", "Por", "Sobra"]; shares: [10, 16, 7]; least: 96; rows: root.v.rows ?? []; now: root.v.row ?? -1; onChosen: i => logicphases.pick(i) }
            Words { visible: (root.v.rows ?? []).length === 0; text: "No hay ningún camino que mirar." }
            MonoText { objectName: "phaseSteps"; visible: text !== ""; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: root.v.fine ? Theme.ink : Theme.error_ink; text: root.v.steps ?? "" }
            Words { objectName: "phaseNeeds"; visible: text !== ""; text: root.v.needs ?? "" }
            PickTable { objectName: "phaseWindows"; visible: rows.length > 0; width: Math.min(560, parent.width); choosable: false; heads: ["Sale en", root.a.what === "hold" ? "Cierre anterior" : "Se captura en", "Sobra"]; least: 84; rows: root.v.windows ?? [] }
            Small { visible: (root.v.windows ?? []).length > 0; text: "Los relojes no van a la par: estas son todas las veces, hasta que se repite." }
        }
        WaveItem {
            objectName: "phaseWaves"
            visible: (plot?.rows?.length ?? 0) > 0
            width: board.inside
            height: implicitHeight
            names: Math.min(130, Math.max(72, width * 0.12))
            plot: logicphases.waves
            family: Theme.font
            colors: root.inks
            Accessible.role: Accessible.Graphic
            Accessible.name: "Cronograma"
            Accessible.description: root.a.section === "loans" ? (root.v.end ?? "") : (root.v.steps ?? "")
        }
        Column {
            visible: root.a.section === "speed"
            width: board.inside
            spacing: 12
            Words { text: root.v.in_time ? "Cuánto puede tardar de más cada bloque, él solo, con este periodo. En el que menos sobra es donde conviene mejorar." : "Primero hay que arreglar lo que falla: con este periodo no sobra nada que repartir." }
            PickTable { objectName: "phaseMargins"; visible: rows.length > 0; width: Math.min(560, parent.width); choosable: false; heads: ["Bloque", "Le sobra"]; rows: root.v.margins ?? [] }
        }
    }
    AcCard {
        id: drill
        width: root.width
        readonly property real inside: width - 2 * Theme.card_x
        Head { width: drill.inside; text: "Practicar" }
        Flow { width: drill.inside; spacing: 6; Repeater { model: root.h.kinds; ToggleChip { required property var modelData; objectName: "phaseTask:" + modelData.id; text: modelData.text; on: modelData.id === root.h.kind; onClicked: logicphases.practise(modelData.id) } } }
        Words { visible: root.h.text === ""; width: drill.inside; text: "Elige un tipo de ejercicio. Si te equivocas en algo habitual, te dice en qué." }
        Column {
            visible: root.h.text !== ""
            width: drill.inside
            spacing: 10
            Words { objectName: "phaseTaskText"; color: Theme.ink; font.pixelSize: 14; text: root.h.text }
            Repeater { model: root.h.given; MonoText { required property string modelData; width: drill.inside; wrapMode: Text.WordWrap; font.pixelSize: 13; text: modelData } }
            Flow {
                width: parent.width
                spacing: 8
                CommitField { id: mine; objectName: "phaseMine"; width: 120; mono: true; name: "Tu respuesta, en ps"; placeholderText: "en ps"; value: root.h.mine; onCommitted: text => logicphases.answer(text) }
                AcButton { objectName: "phaseJudge"; small: true; kind: "primary"; text: "Corregir"; onClicked: logicphases.answer(mine.text) }
                AcButton { objectName: "phaseReveal"; small: true; text: root.h.shown ? "Ocultar la solución" : "Ver la solución"; onClicked: logicphases.reveal() }
                AcButton { objectName: "phaseAnother"; small: true; text: "Otro"; onClicked: logicphases.another() }
                AcButton { objectName: "phaseStudy"; small: true; kind: "ghost"; text: "Verlo arriba"; onClicked: logicphases.study() }
            }
            AcText { objectName: "phaseVerdict"; visible: text !== ""; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: root.h.good ? Theme.success_ink : Theme.error_ink; text: (root.h.good && root.h.said !== "" ? "✓ " : "") + root.h.said }
            Repeater { model: root.h.steps; MonoText { required property string modelData; objectName: "phaseStep"; width: drill.inside; wrapMode: Text.WordWrap; font.pixelSize: 13; text: modelData } }
        }
    }
}
