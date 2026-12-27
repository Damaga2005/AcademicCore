// SPDX-License-Identifier: MIT
// Tiempos de un circuito síncrono: las piezas con sus retardos, los caminos entre registros, el sincronizador y la práctica.
import QtQuick
import QtQuick.Layouts
import AcademicCore 1.0

Column {
    id: root
    objectName: "logicTiming"
    readonly property var a: logictimes.ask
    readonly property var v: logictimes.view
    readonly property var h: logictimes.hand
    readonly property var m: logictimes.meta
    readonly property bool wide: width >= 940
    readonly property var inks: ({ "ink": Theme.ink, "dim": Theme.secondary, "line": Theme.secondary, "card": Theme.card, "soft": Theme.accent_soft, "hot": Theme.accent, "grid": Theme.border_control, "clock": Theme.secondary, "data": Theme.series[0], "moving": Theme.field, "good": Theme.accent_soft, "bad": Theme.error_bg, "badInk": Theme.error_ink, "goodInk": Theme.success_ink, "mark": Theme.accent, "blur": Theme.field })
    spacing: 18
    Component.onCompleted: logictimes.start()
    Component.onDestruction: logictimes.leave()
    component Words: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary }
    component Head: AcText { wrapMode: Text.WordWrap; font.pixelSize: 15; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
    component LabelTag: AcText { height: 28; verticalAlignment: Text.AlignVCenter; font.pixelSize: 12; color: Theme.secondary }
    component Parts: Column {
        id: parts
        property string part
        property string label
        property string add
        property var heads: []
        property var hints: []
        property var rows: []
        property real first: 64
        property real second: 110
        spacing: 4
        readonly property int cols: heads.length
        readonly property real cell: Math.max(50, Math.min(74, (width - 30 - first - second - 4 * cols) / Math.max(1, cols - 2)))
        readonly property var sizes: heads.map((h, i) => i === 0 ? first : i === 1 ? (cols === 2 ? second : Math.max(second, Math.min(190, width - 30 - first - (cell + 4) * (cols - 2) - 8))) : cell)
        AcText { text: parts.label; font.pixelSize: 13; font.weight: Font.DemiBold }
        Flickable {
            visible: parts.rows.length > 0
            width: parts.width
            height: grid.implicitHeight
            contentWidth: grid.implicitWidth
            interactive: contentWidth > width
            flickableDirection: Flickable.HorizontalFlick
            clip: true
            Column {
                id: grid
                spacing: 4
                Row { spacing: 4; Repeater { model: parts.heads; AcText { required property string modelData; required property int index; width: parts.sizes[index]; font.pixelSize: 12; color: Theme.secondary; elide: Text.ElideRight; text: modelData } } }
                Repeater {
                    model: parts.rows.length
                    Row {
                        id: line
                        required property int index
                        readonly property var row: parts.rows[index] ?? []
                        spacing: 4
                        Repeater { model: parts.heads.length; CommitField { required property int index; objectName: "timing:" + parts.part + ":" + line.index + ":" + index; width: parts.sizes[index]; mono: true; name: (line.row[0] ?? "") + ", " + (parts.hints[index] ?? parts.heads[index]); value: line.row[index] ?? ""; onCommitted: text => logictimes.cell(parts.part, line.index, index, text) } }
                        AcButton { objectName: "timingLess:" + parts.part + ":" + line.index; small: true; kind: "ghost"; text: "✕"; Accessible.name: "Quitar " + (line.row[0] ?? ""); onClicked: logictimes.less(parts.part, line.index) }
                    }
                }
            }
        }
        AcButton { objectName: "timingMore:" + parts.part; small: true; enabled: !root.a.full; text: parts.add; onClicked: logictimes.more(parts.part) }
    }
    Words { width: root.width; text: "A qué velocidad puede ir un circuito con registros, y si cada dato llega a tiempo y aguanta lo que tiene que aguantar." }
    GridLayout {
        width: root.width
        columns: root.wide ? 2 : 1
        columnSpacing: 18; rowSpacing: 18
        AcCard {
            id: from
            Layout.fillWidth: true; Layout.preferredWidth: 6; Layout.alignment: Qt.AlignTop
            readonly property real inside: width - 2 * Theme.card_x
            Head { width: from.inside; text: "El circuito" }
            Flow { width: from.inside; spacing: 6; Repeater { model: root.a.examples; AcButton { required property string modelData; required property int index; objectName: "timingTry:" + index; small: true; width: Math.min(implicitWidth, from.inside); kind: index === root.a.example ? "primary" : "normal"; text: modelData; onClicked: logictimes.example(index) } } }
            Flow {
                width: from.inside
                spacing: 8
                AcButton { objectName: "timingFromDraw"; small: true; text: "Lo que hay en el logigrama"; onClicked: logictimes.fromDrawing() }
                Repeater { model: [["gate", "Puerta"], ["setup", "Setup"], ["hold", "Hold"]]; Row { id: gate; required property var modelData; spacing: 5; LabelTag { text: gate.modelData[1] } CommitField { objectName: "timingGate:" + gate.modelData[0]; width: 52; mono: true; name: gate.modelData[1] + " del logigrama, ns"; value: root.a.gate[gate.modelData[0]]; onCommitted: text => logictimes.given(gate.modelData[0], text) } } }
                LabelTag { text: "ns" }
            }
            WarnNote { objectName: "timingWrong"; visible: root.a.wrong !== ""; width: from.inside; text: root.a.wrong }
            Rectangle { width: from.inside; height: 1; color: Theme.hairline }
            Parts { visible: !root.a.raw; width: from.inside; part: "regs"; label: "Registros"; add: "+ Registro"; heads: ["Nombre", "Le llega", "t_cq mín.", "t_cq máx.", "Setup", "Hold", "Desfase"]; rows: root.a.regs; second: 84 }
            AcCheckBox { objectName: "timingAlike"; visible: !root.a.raw; width: Math.min(implicitWidth, from.inside); text: from.inside < 360 ? "Todos con los mismos" : "Todos los registros con los mismos tiempos"; checked: root.a.alike; onClicked: logictimes.alike(checked) }
            Parts { visible: !root.a.raw; width: from.inside; part: "logic"; label: "Lógica"; add: "+ Bloque"; heads: ["Nombre", "Le llega", "Mín.", "Máx."]; hints: ["Nombre", "Le llega", "retardo mínimo", "retardo máximo"]; rows: root.a.logic }
            Parts { visible: !root.a.raw; width: from.inside; part: "outs"; label: "Salidas"; add: "+ Salida"; heads: ["Nombre", "Sale de"]; rows: root.a.outs }
            Words { visible: !root.a.raw; width: from.inside; font.pixelSize: 12; text: (root.a.inputs !== "" ? "Entradas: " + root.a.inputs + ". " : "") + "En «Le llega», los nombres separados por espacios. Uno que no sea una pieza es una entrada. El desfase es lo que se retrasa el reloj de ese registro." }
            CodeArea { objectName: "timingText"; visible: root.a.raw; width: from.inside; lines: 12; name: "El circuito como texto"; value: root.a.text; onEdited: text => logictimes.paste(text) }
            AcButton { objectName: "timingRaw"; small: true; kind: "ghost"; text: root.a.raw ? "Ver en casillas" : "Escribirlo como texto"; onClicked: logictimes.asText(!root.a.raw) }
        }
        AcCard {
            id: seen
            visible: root.v.ready
            Layout.fillWidth: true; Layout.preferredWidth: 6; Layout.alignment: Qt.AlignTop
            readonly property real inside: width - 2 * Theme.card_x
            Head { width: seen.inside; text: "De registro a registro" }
            Flickable {
                width: seen.inside
                height: net.height
                contentWidth: net.width
                interactive: contentWidth > width
                flickableDirection: Flickable.HorizontalFlick
                clip: true
                PathItem {
                    id: net
                    objectName: "timingNet"
                    width: Math.max(seen.inside, 96 * (plot?.columns ?? 0))
                    height: Math.max(120, implicitHeight)
                    plot: logictimes.picture
                    family: Theme.font
                    colors: root.inks
                    Accessible.role: Accessible.Graphic
                    Accessible.name: "Circuito desplegado, con el camino elegido resaltado"
                    Accessible.description: root.v.steps ?? ""
                }
            }
            Words { width: seen.inside; font.pixelSize: 12; text: "A la izquierda, lo que lanza el dato en un flanco; a la derecha, lo que lo captura en el siguiente. Un registro puede salir en los dos lados. Debajo de cada nombre, retardo mínimo–máximo; en los de la derecha, setup y hold." }
            Rectangle { width: seen.inside; height: 1; color: Theme.hairline }
            Flow {
                width: seen.inside
                spacing: 10
                AcSegmented { objectName: "timingUnit"; small: true; controlled: true; model: root.a.units; currentIndex: root.a.units.indexOf(root.a.unit); onPicked: i => logictimes.unit(root.a.units[i]) }
                Row { spacing: 6; LabelTag { text: "Periodo" } CommitField { objectName: "timingPeriod"; width: 84; mono: true; name: "Periodo del reloj"; placeholderText: "mínimo"; value: root.a.period; onCommitted: text => logictimes.period(text) } }
                Row { spacing: 6; LabelTag { text: "Desfase entre relojes" } CommitField { objectName: "timingSkew"; width: 64; mono: true; name: "Desfase entre dos registros cualesquiera"; placeholderText: "0"; value: root.a.skew; onCommitted: text => logictimes.skew(text) } }
            }
            WarnNote { visible: root.a.periodWrong !== ""; width: seen.inside; text: root.a.periodWrong }
            Words { width: seen.inside; font.pixelSize: 12; text: "El desfase entre relojes es el peor caso: el flanco puede llegar a un registro ese tiempo antes o después que a otro." }
        }
    }
    AcCard {
        id: board
        visible: root.v.ready
        width: root.width
        readonly property real inside: width - 2 * Theme.card_x
        SimKpis { objectName: "timingFacts"; width: board.inside; rows: root.v.facts ?? [] }
        NoteButton { source: "logictimes" }
        WarnNote { objectName: "timingLate"; visible: (root.v.late ?? "") !== ""; width: board.inside; text: root.v.late ?? "" }
        WarnNote { objectName: "timingBroken"; visible: (root.v.broken ?? "") !== ""; width: board.inside; text: root.v.broken ?? "" }
        AcButton { objectName: "timingRepair"; visible: (root.v.broken ?? "") !== ""; small: true; kind: "primary"; text: "Poner los retardos que faltan"; onClicked: logictimes.repair() }
        Words { objectName: "timingFixed"; visible: text !== ""; width: board.inside; color: Theme.success_ink; text: root.v.fixed ?? "" }
        PickStrip { width: board.inside; bar.objectName: "timingSection"; bar.small: true; rows: root.a.sections; now: root.a.section; onChosen: id => logictimes.section(id) }
        Column {
            visible: root.a.section === "paths"
            width: board.inside
            spacing: 12
            Words { visible: root.v.none ?? false; text: "Ningún registro alimenta a otro: no hay camino que limite el reloj." }
            AcSegmented { objectName: "timingWhat"; visible: !(root.v.none ?? false); small: true; controlled: true; model: board.inside < 300 ? ["Setup", "Hold"] : ["Setup: llega a tiempo", "Hold: no llega antes"]; currentIndex: root.a.what === "hold" ? 1 : 0; onPicked: i => logictimes.watch(["setup", "hold"][i]) }
            PickTable { objectName: "timingPaths"; visible: rows.length > 0; width: parent.width; heads: root.v.heads ?? []; shares: [12, 16, 10, 8]; least: 84; rows: root.v.rows ?? []; now: root.v.row ?? -1; onChosen: i => logictimes.pick(i) }
            MonoText { objectName: "timingSteps"; visible: text !== ""; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: root.v.good ? Theme.ink : Theme.error_ink; text: root.v.steps ?? "" }
            EdgeItem {
                id: chart
                objectName: "timingEdges"
                visible: (plot?.rows?.length ?? 0) > 0
                width: board.inside
                height: implicitHeight
                plot: logictimes.edges
                family: Theme.font
                colors: root.inks
                Accessible.role: Accessible.Graphic
                Accessible.name: "Cronograma del camino elegido"
                Accessible.description: plot?.text ?? ""
            }
            Words { visible: text !== ""; color: Theme.ink; text: logictimes.edges?.text ?? "" }
            Words { visible: chart.visible; font.pixelSize: 12; text: "En la franja sombreada el dato tiene que estar quieto. La línea discontinua es el flanco que lo captura" + (root.a.what === "hold" ? ": el mismo que lanza el dato nuevo." : root.a.period === "" ? ". Está dibujado con el periodo mínimo." : ".") }
        }
        Column {
            visible: root.a.section === "speed"
            width: board.inside
            spacing: 12
            Words { text: "Cuánto podría tardar de más cada bloque sin bajar la frecuencia, y en cuánto se quedaría el periodo si ese bloque no tardara nada: es lo máximo que se gana mejorándolo." }
            PickTable { objectName: "timingBlocks"; visible: rows.length > 0; width: parent.width; choosable: false; heads: ["Bloque", "Le sobra", "Periodo si no tardara"]; rows: root.v.blocks ?? [] }
            Words { visible: (root.v.blocks ?? []).length === 0; text: "No hay lógica entre los registros." }
        }
        Column {
            visible: root.a.section === "ports"
            width: board.inside
            spacing: 12
            Words { visible: (root.v.ins ?? []).length > 0; text: "Lo que se le pide a quien genera cada entrada, respecto al flanco." }
            PickTable { objectName: "timingIns"; visible: rows.length > 0; width: parent.width; choosable: false; heads: ["Entrada", "Quieta desde antes", "Quieta hasta después"]; rows: root.v.ins ?? [] }
            Words { visible: (root.v.outs ?? []).length > 0; text: "Cuándo cambia cada salida después del flanco." }
            PickTable { objectName: "timingOuts"; visible: rows.length > 0; width: parent.width; choosable: false; heads: ["Salida", "Como pronto", "Como tarde"]; rows: root.v.outs ?? [] }
            Words { visible: (root.v.through ?? []).length > 0; text: "De una entrada a una salida sin pasar por ningún registro." }
            PickTable { objectName: "timingThrough"; visible: rows.length > 0; width: parent.width; choosable: false; heads: ["De → a", "Mínimo", "Máximo"]; rows: root.v.through ?? [] }
            Words { visible: root.a.skew !== "" && root.a.skew !== "0"; font.pixelSize: 12; text: "Aquí no se cuenta el desfase entre relojes." }
        }
    }
    AcCard {
        id: async
        width: root.width
        readonly property real inside: width - 2 * Theme.card_x
        Head { width: async.inside; text: "Una entrada que no va con el reloj" }
        Words { width: async.inside; text: "Un botón o una señal de otro reloj puede cambiar justo en el flanco y dejar el biestable a medias. Varios biestables seguidos le dan tiempo a decidirse; cuantos más, menos falla." }
        Flow {
            width: async.inside
            spacing: 14
            Repeater {
                model: root.m.fields.length
                Column {
                    id: entry
                    required property int index
                    readonly property var f: root.m.fields[index]
                    width: Math.min(190, async.inside)
                    spacing: 3
                    AcText { width: parent.width; elide: Text.ElideRight; font.pixelSize: 12; color: Theme.secondary; text: entry.f.text }
                    CommitField { objectName: "timingSync:" + entry.f.id; width: parent.width; mono: true; name: entry.f.text; value: entry.f.value; onCommitted: text => logictimes.sync(entry.f.id, text) }
                }
            }
        }
        WarnNote { objectName: "timingSyncWrong"; visible: root.m.wrong !== ""; width: async.inside; text: root.m.wrong }
        PickTable { objectName: "timingStages"; visible: rows.length > 0; width: async.inside; choosable: false; heads: ["Biestables seguidos", "Tiempo para decidirse", "Un fallo cada"]; rows: root.m.rows; now: root.m.now }
        Words { objectName: "timingSyncSaid"; visible: text !== ""; width: async.inside; color: root.m.now >= 0 ? Theme.success_ink : Theme.warning_ink; text: root.m.said }
        Words { visible: root.m.rows.length > 0; width: async.inside; font.pixelSize: 12; text: "Es un tiempo medio: e^(espera/τ) / (T₀ · reloj · cambios). τ y T₀ vienen en la hoja de datos del biestable." }
    }
    AcCard {
        id: drill
        width: root.width
        readonly property real inside: width - 2 * Theme.card_x
        Head { width: drill.inside; text: "Practicar" }
        Flow { width: drill.inside; spacing: 6; Repeater { model: root.h.kinds; ToggleChip { required property var modelData; objectName: "timingTask:" + modelData.id; text: modelData.text; on: modelData.id === root.h.kind; onClicked: logictimes.practise(modelData.id) } } }
        Words { visible: root.h.text === ""; width: drill.inside; text: "Elige un tipo de ejercicio. Si te equivocas en algo habitual, te dice en qué." }
        Column {
            visible: root.h.text !== ""
            width: drill.inside
            spacing: 10
            Words { objectName: "timingTaskText"; color: Theme.ink; font.pixelSize: 14; text: root.h.text }
            PathItem { objectName: "timingTaskNet"; width: Math.min(720, parent.width); height: implicitHeight; plot: root.h.plot; family: Theme.font; colors: root.inks; Accessible.role: Accessible.Graphic; Accessible.name: "Circuito del ejercicio" }
            Repeater { model: root.h.given; MonoText { required property string modelData; text: modelData } }
            Flow {
                width: parent.width
                spacing: 8
                CommitField { id: mine; objectName: "timingMine"; width: 120; mono: true; name: "Tu respuesta, en ps"; placeholderText: "en ps"; value: root.h.mine; onCommitted: text => logictimes.answer(text) }
                AcButton { objectName: "timingJudge"; kind: "primary"; text: "Corregir"; onClicked: logictimes.answer(mine.text) }
                AcButton { objectName: "timingReveal"; text: root.h.shown ? "Ocultar la solución" : "Ver la solución"; onClicked: logictimes.reveal() }
                AcButton { objectName: "timingAnother"; text: "Otro"; onClicked: logictimes.another() }
                AcButton { objectName: "timingStudy"; kind: "ghost"; text: "Verlo arriba"; onClicked: logictimes.study() }
            }
            AcText { objectName: "timingVerdict"; visible: text !== ""; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: root.h.good ? Theme.success_ink : Theme.error_ink; text: (root.h.good && root.h.said !== "" ? "✓ " : "") + root.h.said }
            Repeater { model: root.h.steps; MonoText { required property string modelData; objectName: "timingStep"; width: drill.inside; wrapMode: Text.WordWrap; text: modelData } }
        }
    }
}
