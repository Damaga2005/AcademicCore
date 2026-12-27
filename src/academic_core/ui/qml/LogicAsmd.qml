// SPDX-License-Identifier: MIT
// Control y datos: un algoritmo con registros, ciclo a ciclo, el circuito que pide, su control y la práctica.
import QtQuick
import QtQuick.Layouts
import AcademicCore 1.0

Column {
    id: root
    objectName: "logicAsmd"
    readonly property var a: logicasmd.ask
    readonly property var v: logicasmd.view
    readonly property var h: logicasmd.hand
    readonly property var m: logicasmd.micro
    readonly property bool wide: width >= 940
    spacing: 18
    component Words: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary }
    component Small: Words { font.pixelSize: 12 }
    component Head: AcText { wrapMode: Text.WordWrap; font.pixelSize: 15; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
    component LabelTag: AcText { height: 28; verticalAlignment: Text.AlignVCenter; font.pixelSize: 12; color: Theme.secondary }
    component Line: MonoText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13 }
    Words { width: root.width; text: "Un algoritmo hecho circuito: unos registros que guardan datos y un control que dice qué se hace en cada ciclo. Escríbelo, dale valores y síguelo." }
    GridLayout {
        width: root.width
        columns: root.wide ? 2 : 1
        columnSpacing: 18; rowSpacing: 18
        AcCard {
            id: from
            Layout.fillWidth: true; Layout.preferredWidth: 6; Layout.alignment: Qt.AlignTop
            readonly property real inside: width - 2 * Theme.card_x
            Head { width: from.inside; text: "El algoritmo" }
            Flow { width: from.inside; spacing: 6; Repeater { model: root.a.examples; AcButton { required property string modelData; required property int index; objectName: "asmdTry:" + index; small: true; kind: index === root.a.example ? "primary" : "normal"; text: modelData; onClicked: logicasmd.example(index) } } }
            CodeArea { objectName: "asmdText"; width: from.inside; lines: 15; name: "Algoritmo"; value: root.a.text; onEdited: text => logicasmd.write(text) }
            WarnNote { objectName: "asmdWrong"; visible: root.a.wrong !== ""; width: from.inside; text: root.a.wrong }
            Flow {
                visible: root.a.inputs.length > 0
                width: from.inside
                spacing: 12
                Repeater {
                    model: root.a.inputs.length
                    Row {
                        id: entry
                        required property int index
                        readonly property var one: root.a.inputs[index] ?? ({ name: "", value: "" })
                        spacing: 6
                        LabelTag { text: entry.one.name }
                        CommitField { objectName: "asmdInput:" + entry.one.name; width: 110; mono: true; name: "Valores de " + entry.one.name; value: entry.one.value; onCommitted: text => logicasmd.feed(entry.one.name, text) }
                    }
                }
            }
            Small { width: from.inside; text: "En cada entrada, un valor por ciclo; el último se mantiene. Vale 13, 0b1101 y 0xD." }
            Small { width: from.inside; text: "«A 4» es un registro de 4 bits. Cada estado va en una línea, con lo que hace siempre: S1 / listo, A ← A + 1. Debajo, un camino por línea: N = 0 → S2 / B ← A. Las flechas se pueden escribir con guion y mayor que, y con dos puntos e igual. Para juntar o partir registros: {C, A} y A[3:1]. Lo que va separado del control se pone en «cables:» y «siempre:», como en el último ejemplo." }
            Small { visible: text !== ""; width: from.inside; color: Theme.warning_ink; text: root.a.unproven }
        }
        AcCard {
            id: play
            visible: root.v.ready
            Layout.fillWidth: true; Layout.preferredWidth: 6; Layout.alignment: Qt.AlignTop
            readonly property real inside: width - 2 * Theme.card_x
            Flow {
                width: play.inside
                spacing: 12
                Head { height: 28; verticalAlignment: Text.AlignVCenter; text: root.v.title ?? "" }
                AcButton { objectName: "asmdBefore"; small: true; text: "‹ Anterior"; enabled: (root.v.row ?? 0) > 0; onClicked: logicasmd.look(root.v.row - 1) }
                AcButton { objectName: "asmdNext"; small: true; text: "Siguiente ›"; enabled: (root.v.row ?? 0) + 1 < (root.v.rows ?? []).length; onClicked: logicasmd.look(root.v.row + 1) }
            }
            Words { objectName: "asmdSaid"; width: play.inside; font.pixelSize: 14; color: Theme.ink; text: root.v.said ?? "" }
            Words { visible: text !== ""; width: play.inside; text: root.v.marks ?? "" }
            Repeater { model: root.v.puts ?? []; Line { required property string modelData; objectName: "asmdPut"; width: play.inside; text: modelData } }
            Flow {
                width: play.inside
                spacing: 6
                Repeater {
                    model: root.v.after ?? []
                    Rectangle {
                        id: box
                        required property var modelData
                        objectName: "asmdReg:" + modelData.name
                        width: Math.max(64, words.implicitWidth + 24); height: 48; radius: 6
                        color: modelData.new ? Theme.accent_soft : Theme.field
                        border.width: 1; border.color: modelData.new ? Theme.accent : Theme.hairline
                        Accessible.role: Accessible.StaticText
                        Accessible.name: modelData.name + " queda en " + modelData.value
                        AcText { x: 10; y: 5; font.pixelSize: 11; color: Theme.secondary; text: box.modelData.name }
                        MonoText { id: words; x: 10; y: 21; font.pixelSize: 15; text: box.modelData.value }
                    }
                }
            }
            Small { width: play.inside; text: "Lo que queda tras el flanco. Todo lo de un ciclo se hace a la vez y con los valores de antes." }
            AcSegmented { objectName: "asmdBase"; small: true; controlled: true; model: play.inside < 300 ? ["Dec", "Bin", "Hex"] : root.a.bases.map(b => b.text); currentIndex: root.a.bases.findIndex(b => b.id === root.a.base); onPicked: i => logicasmd.base(root.a.bases[i].id) }
            Flickable {
                width: play.inside
                height: Math.min(330, table.implicitHeight)
                contentHeight: table.implicitHeight
                interactive: contentHeight > height
                clip: true
                PickTable { id: table; objectName: "asmdCycles"; width: parent.width; heads: root.v.heads ?? []; shares: heads.map((h, i) => i === 0 ? 6 : 10); least: 62; rows: root.v.rows ?? []; now: root.v.row ?? -1; onChosen: i => logicasmd.look(i) }
            }
            Words { objectName: "asmdEnd"; width: play.inside; color: root.v.rests ? Theme.ink : Theme.warning_ink; text: root.v.end ?? "" }
            TakeAway { visible: root.v.ready && root.a.wrong === ""; source: "logicasmd"; width: parent.width }
        }
    }
    AcCard {
        id: board
        visible: root.v.ready
        width: root.width
        readonly property real inside: width - 2 * Theme.card_x
        AcSegmented { objectName: "asmdSection"; visible: root.width >= 560; small: true; controlled: true; model: root.a.sections.map(s => s.text); currentIndex: root.a.sections.findIndex(s => s.id === root.a.section); onPicked: i => logicasmd.section(root.a.sections[i].id) }
        SimPick { visible: root.width < 560; key: "asmdSection"; label: "Ver"; field: 160; rows: root.a.sections; current: root.a.section; onPicked: id => logicasmd.section(id) }
        WaveItem {
            id: wave
            objectName: "asmdWaves"
            visible: root.a.section === "waves" && (plot?.rows?.length ?? 0) > 0
            width: board.inside
            height: implicitHeight
            names: Math.min(120, Math.max(58, width * 0.09))
            plot: logicasmd.waves
            family: Theme.font
            colors: ({ "ink": Theme.ink, "dim": Theme.secondary, "grid": Theme.hairline, "soft": Theme.accent_soft, "input": Theme.series[0], "output": Theme.series[1], "wrong": Theme.error_bg, "bad": Theme.error_ink, "mark": Theme.accent, "card": Theme.card })
            Accessible.role: Accessible.Graphic
            Accessible.name: "Cronograma del algoritmo"
            Accessible.description: root.v.said ?? ""
            TapHandler { onTapped: point => { const s = wave.under(point.position.x, point.position.y); if (s.inside) logicasmd.look(s.slot) } }
        }
        Column {
            visible: root.a.section === "parts"
            width: board.inside
            spacing: 8
            Words { text: "Cada registro, con lo que puede cargar. Si son varias cosas hace falta un multiplexor; si algún ciclo no carga, una habilitación." }
            Repeater { model: root.v.parts ?? []; Line { required property var modelData; objectName: "asmdPart"; width: board.inside; text: modelData.name + " (" + modelData.bits + (modelData.bits === 1 ? " bit): " : " bits): ") + modelData.text } }
            Repeater { model: root.v.units ?? []; Words { required property string modelData; objectName: "asmdUnit"; width: board.inside; color: Theme.ink; text: modelData } }
            Words { text: root.v.status ?? "" }
            Small { text: "«(parte)» es el trozo que le toca de una unión de registros. Los desplazamientos de una cantidad fija son solo cables. Es un inventario: no está optimizado." }
        }
        Column {
            visible: root.a.section === "control"
            width: board.inside
            spacing: 10
            Words { text: "El control solo: qué mira y qué órdenes da. Lo que se hace siempre a la vez es una sola orden." }
            WarnNote { visible: (root.v.apart ?? "") !== ""; width: parent.width; text: root.v.apart ?? "" }
            Repeater { model: root.v.legend ?? []; Line { required property string modelData; objectName: "asmdLegend"; width: board.inside; text: modelData } }
            AsmCharts { objectName: "asmdCharts"; visible: plots.length > 0; width: parent.width; part: "asmdChart:"; plots: logicasmd.charts }
            AcButton { objectName: "asmdToStates"; visible: root.v.opens ?? false; kind: "primary"; text: "Abrir en «Máquinas de estados»"; onClicked: logicasmd.toStates() }
            Small { visible: root.v.opens ?? false; text: "Allí salen sus ecuaciones y su circuito con biestables. Con valores que no pueden darse a la vez, se toma el primer camino." }
        }
        Column {
            visible: root.a.section === "micro"
            width: board.inside
            spacing: 10
            Words { text: "El mismo control guardado en una memoria: una palabra por ciclo. Cada una da sus órdenes, mira una condición y dice a qué dirección se va si se cumple y si no." }
            WarnNote { visible: root.m.wrong !== ""; width: parent.width; text: root.m.wrong }
            Repeater { model: root.m.legend ?? []; Line { required property string modelData; width: board.inside; text: modelData } }
            PickTable { objectName: "asmdMicro"; visible: root.m.ready; width: parent.width; heads: root.m.heads ?? []; shares: [8, 10, 14, 10, 6, 6, 20]; least: 62; rows: root.m.rows ?? []; now: -1 }
            Words { objectName: "asmdSize"; visible: root.m.ready; color: Theme.ink; text: root.m.size ?? "" }
            Words { visible: text !== ""; text: root.m.less ?? "" }
            Words { objectName: "asmdSame"; visible: text !== ""; color: root.m.same ? Theme.ink : Theme.warning_ink; text: root.m.said ?? "" }
            AcButton { objectName: "asmdToMicro"; visible: root.m.ready; kind: "primary"; text: "Seguirlo ciclo a ciclo"; onClicked: logicasmd.toMicro() }
            Small { visible: root.m.ready; text: "Tarda más porque en un ciclo no puede mirar dos cosas, ni mirar y decidir la orden a la vez." }
        }
    }
    AcCard {
        id: drill
        width: root.width
        readonly property real inside: width - 2 * Theme.card_x
        Head { width: drill.inside; text: "Practicar" }
        Flow { width: drill.inside; spacing: 6; Repeater { model: root.h.kinds; ToggleChip { required property var modelData; objectName: "asmdTask:" + modelData.id; text: modelData.text; on: modelData.id === root.h.kind; onClicked: logicasmd.practise(modelData.id) } } }
        Words { visible: root.h.text === ""; width: drill.inside; text: "Elige un tipo de ejercicio. Si te equivocas en algo habitual, te dice en qué." }
        Column {
            visible: root.h.text !== ""
            width: drill.inside
            spacing: 6
            Words { objectName: "asmdTaskText"; color: Theme.ink; font.pixelSize: 14; text: root.h.text }
            Repeater { model: root.h.given; Line { required property string modelData; width: drill.inside; text: modelData } }
            Flow {
                width: parent.width
                spacing: 8
                CommitField { id: mine; objectName: "asmdMine"; width: 110; mono: true; name: "Tu respuesta"; value: root.h.mine; onCommitted: text => logicasmd.answer(text) }
                AcButton { objectName: "asmdJudge"; small: true; kind: "primary"; text: "Corregir"; onClicked: logicasmd.answer(mine.text) }
                AcButton { objectName: "asmdReveal"; small: true; text: root.h.shown ? "Ocultar la solución" : "Ver la solución"; onClicked: logicasmd.reveal() }
                AcButton { objectName: "asmdAnother"; small: true; text: "Otro"; onClicked: logicasmd.another() }
                AcButton { objectName: "asmdStudy"; small: true; kind: "ghost"; visible: root.h.opens ?? false; text: "Verlo arriba"; onClicked: logicasmd.study() }
            }
            AcText { objectName: "asmdVerdict"; visible: text !== ""; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: root.h.good ? Theme.success_ink : Theme.error_ink; text: (root.h.good && root.h.said !== "" ? "✓ " : "") + root.h.said }
            Repeater { model: root.h.steps; Line { required property string modelData; objectName: "asmdSolution"; width: drill.inside; text: modelData } }
        }
    }
}
