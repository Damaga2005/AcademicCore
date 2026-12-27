// SPDX-License-Identifier: MIT
// El procesador educativo: el programa, sus registros y su memoria paso a paso, las instrucciones y la práctica.
import QtQuick
import QtQuick.Layouts
import AcademicCore 1.0

Column {
    id: root
    objectName: "logicCpu"
    readonly property var a: logiccpu.ask
    readonly property var v: logiccpu.view
    readonly property var h: logiccpu.hand
    readonly property bool wide: width >= 940
    spacing: 18
    component Words: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary }
    component Small: Words { font.pixelSize: 12 }
    component Head: AcText { wrapMode: Text.WordWrap; font.pixelSize: 15; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
    component LabelTag: AcText { height: 28; verticalAlignment: Text.AlignVCenter; font.pixelSize: 12; color: Theme.secondary }
    component Line: MonoText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13 }
    component Rolling: Flickable { id: rolling; default property alias inner: hold.data; property int now: -1; onNowChanged: Qt.callLater(follow); function follow() { if (now >= 0 && interactive) contentY = Math.max(0, Math.min(contentHeight - height, (now + 1.5) * contentHeight / (hold.children[0].rows.length + 1) - height / 2)) } height: Math.min(360, hold.implicitHeight); contentHeight: hold.implicitHeight; interactive: contentHeight > height; clip: true; Column { id: hold; width: parent.width } }
    component Boxes: Flow {
        id: boxes
        property var model
        spacing: 6
        Repeater {
            model: boxes.model
            Rectangle {
                id: box
                required property var modelData
                objectName: "cpuBox:" + modelData.name
                width: Math.max(56, words.implicitWidth + 20); height: 48; radius: 6
                color: modelData.new ? Theme.accent_soft : Theme.field
                border.width: 1; border.color: modelData.new || (modelData.seen ?? false) ? Theme.accent : Theme.hairline
                Accessible.role: Accessible.StaticText
                Accessible.name: modelData.name + " vale " + modelData.value
                AcText { x: 10; y: 5; font.pixelSize: 11; color: Theme.secondary; text: box.modelData.name }
                MonoText { id: words; x: 10; y: 21; font.pixelSize: 15; text: box.modelData.value }
            }
        }
    }
    Words { width: root.width; text: "Un procesador pequeño de 16 bits, con cuatro registros. Escribe un programa y mira qué hace cada instrucción." }
    GridLayout {
        width: root.width
        columns: root.wide ? 2 : 1
        columnSpacing: 18; rowSpacing: 18
        AcCard {
            id: from
            Layout.fillWidth: true; Layout.preferredWidth: 6; Layout.alignment: Qt.AlignTop
            readonly property real inside: width - 2 * Theme.card_x
            Head { width: from.inside; text: "El programa" }
            Flow { width: from.inside; spacing: 6; Repeater { model: root.a.examples; AcButton { required property string modelData; required property int index; objectName: "cpuTry:" + index; small: true; kind: index === root.a.example ? "primary" : "normal"; text: modelData; onClicked: logiccpu.example(index) } } }
            CodeArea { objectName: "cpuText"; width: from.inside; lines: 15; name: "Programa"; value: root.a.text; onEdited: text => logiccpu.write(text) }
            WarnNote { objectName: "cpuWrong"; visible: root.a.wrong !== ""; width: from.inside; text: root.a.wrong }
            Small { width: from.inside; text: "Una instrucción por línea. Una etiqueta lleva dos puntos: bucle: ADD R0, R1. Los comentarios empiezan por punto y coma. «M[16] = 12, 7» deja datos en la memoria antes de empezar. Vale 13, 0b1101 y 0xD." }
        }
        AcCard {
            id: play
            visible: root.v.ready
            Layout.fillWidth: true; Layout.preferredWidth: 6; Layout.alignment: Qt.AlignTop
            readonly property real inside: width - 2 * Theme.card_x
            Flow {
                width: play.inside
                spacing: 8
                Head { height: 28; verticalAlignment: Text.AlignVCenter; rightPadding: 6; text: root.v.title ?? "" }
                AcButton { objectName: "cpuFirst"; small: true; text: "Al principio"; enabled: (root.v.at ?? 0) > 0; onClicked: logiccpu.look(0) }
                AcButton { objectName: "cpuBefore"; small: true; text: "‹ Anterior"; enabled: (root.v.at ?? 0) > 0; onClicked: logiccpu.look(root.v.at - 1) }
                AcButton { objectName: "cpuNext"; small: true; text: "Siguiente ›"; enabled: (root.v.at ?? 0) + 1 < (root.v.total ?? 0); onClicked: logiccpu.look(root.v.at + 1) }
                AcButton { objectName: "cpuLast"; small: true; text: "Al final"; enabled: (root.v.at ?? 0) + 1 < (root.v.total ?? 0); onClicked: logiccpu.look(root.v.total - 1) }
            }
            Line { objectName: "cpuCode"; width: play.inside; font.pixelSize: 16; text: root.v.code ?? "" }
            Words { objectName: "cpuSaid"; width: play.inside; font.pixelSize: 14; color: Theme.ink; text: root.v.said ?? "" }
            Boxes { width: play.inside; model: root.v.regs ?? [] }
            Boxes { width: play.inside; model: root.v.state ?? [] }
            Small { width: play.inside; text: "Como quedan después de la instrucción. PC es la siguiente que toca; SP, el próximo hueco de la pila." }
            AcSegmented { objectName: "cpuBase"; small: true; controlled: true; model: play.inside < 300 ? ["Dec", "Bin", "Hex"] : root.a.bases.map(b => b.text); currentIndex: root.a.bases.findIndex(b => b.id === root.a.base); onPicked: i => logiccpu.base(root.a.bases[i].id) }
            Head { visible: (root.v.cells ?? []).length > 0; width: play.inside; text: "Memoria" }
            Boxes { width: play.inside; model: root.v.cells ?? [] }
            Small { visible: text !== ""; width: play.inside; text: root.v.more ?? "" }
            Words { objectName: "cpuEnd"; width: play.inside; color: root.v.good ? Theme.ink : Theme.warning_ink; text: root.v.end ?? "" }
            TakeAway { visible: root.v.ready && root.a.wrong === ""; source: "logiccpu"; width: parent.width }
        }
    }
    GridLayout {
        visible: root.v.ready
        width: root.width
        columns: root.wide ? 2 : 1
        columnSpacing: 18; rowSpacing: 18
        AcCard {
            id: listing
            Layout.fillWidth: true; Layout.preferredWidth: 6; Layout.alignment: Qt.AlignTop
            readonly property real inside: width - 2 * Theme.card_x
            Head { width: listing.inside; text: "En la memoria de programa" }
            Rolling { objectName: "cpuListing"; width: listing.inside; now: root.v.pc ?? -1; PickTable { objectName: "cpuProgram"; width: parent.width; heads: listing.inside < 380 ? ["Dir.", "Instrucción"] : ["Dir.", "Etiqueta", "Instrucción", "Palabra"]; shares: listing.inside < 380 ? [4, 14] : [5, 9, 14, 18]; least: 62; rows: listing.inside < 380 ? (root.v.program ?? []).map(r => [r[0], (r[1] !== "" ? r[1] + ": " : "") + r[2]]) : root.v.program ?? []; now: root.v.pc ?? -1; onChosen: i => logiccpu.visit(i) } }
            Line { objectName: "cpuWord"; width: listing.inside; text: root.v.word ?? "" }
            Small { width: listing.inside; text: "Operación, Rd, Rs y número. Pulsa una fila para ir a la siguiente vez que se ejecuta." }
        }
        AcCard {
            id: past
            Layout.fillWidth: true; Layout.preferredWidth: 6; Layout.alignment: Qt.AlignTop
            readonly property real inside: width - 2 * Theme.card_x
            Head { width: past.inside; text: "Paso a paso" }
            Rolling { objectName: "cpuPast"; width: past.inside; now: (root.v.at ?? 0) - (root.v.first ?? 0); PickTable { objectName: "cpuSteps"; width: parent.width; heads: ["Paso", "Instrucción", "R0", "R1", "R2", "R3", "Z", "C"]; shares: past.inside < 380 ? [5, 12, 8, 8, 8, 8, 4, 4] : [6, 14, 8, 8, 8, 8, 4, 4]; least: past.inside < 380 ? 60 : 44; rows: root.v.steps ?? []; now: (root.v.at ?? 0) - (root.v.first ?? 0); onChosen: i => logiccpu.look(i + root.v.first) } }
            Small { visible: root.a.base === "bin"; width: past.inside; text: "En esta lista los registros salen en hexadecimal, que ocupa menos." }
        }
    }
    AcCard {
        id: isa
        width: root.width
        readonly property real inside: width - 2 * Theme.card_x
        Head { width: isa.inside; text: "Las instrucciones" }
        Repeater { model: isa.inside < 380 ? root.a.isa : []; Small { required property var modelData; width: isa.inside; text: modelData[0] + ": " + modelData[1] + (modelData[2] === "—" ? "" : ". Cambia " + modelData[2]) } }
        Rolling { visible: isa.inside >= 380; width: Math.min(isa.inside, 660); PickTable { objectName: "cpuIsa"; width: parent.width; heads: ["Se escribe", "Hace", "Banderas"]; shares: [12, 19, 15]; least: 100; rows: root.a.isa; now: -1 } }
        Small { width: isa.inside; text: "M es la memoria de datos, 256 celdas de 16 bits, aparte de la del programa. Los números que van en la instrucción son de 8 bits." }
    }
    AcCard {
        id: drill
        width: root.width
        readonly property real inside: width - 2 * Theme.card_x
        Head { width: drill.inside; text: "Practicar" }
        Flow { width: drill.inside; spacing: 6; Repeater { model: root.h.kinds; ToggleChip { required property var modelData; objectName: "cpuTask:" + modelData.id; text: modelData.text; on: modelData.id === root.h.kind; onClicked: logiccpu.practise(modelData.id) } } }
        Words { visible: root.h.text === ""; width: drill.inside; text: "Elige un tipo de ejercicio. Si te equivocas en algo habitual, te dice en qué." }
        Column {
            visible: root.h.text !== ""
            width: drill.inside
            spacing: 6
            Words { objectName: "cpuTaskText"; color: Theme.ink; font.pixelSize: 14; text: root.h.text }
            Repeater { model: root.h.given; Line { required property string modelData; width: drill.inside; text: modelData } }
            CodeArea { id: whole; objectName: "cpuWhole"; visible: root.h.long; width: parent.width; lines: 10; name: "Tu programa"; value: root.h.mine }
            Flow {
                width: parent.width
                spacing: 8
                CommitField { id: mine; visible: !root.h.long; objectName: "cpuMine"; width: 190; mono: true; name: "Tu respuesta"; value: root.h.mine; onCommitted: text => logiccpu.answer(text) }
                AcButton { objectName: "cpuJudge"; small: true; kind: "primary"; text: "Corregir"; onClicked: logiccpu.answer(root.h.long ? whole.text : mine.text) }
                AcButton { objectName: "cpuReveal"; small: true; text: root.h.shown ? "Ocultar la solución" : "Ver la solución"; onClicked: logiccpu.reveal() }
                AcButton { objectName: "cpuAnother"; small: true; text: "Otro"; onClicked: logiccpu.another() }
                AcButton { objectName: "cpuStudy"; small: true; kind: "ghost"; visible: root.h.opens ?? false; text: "Verlo arriba"; onClicked: logiccpu.study() }
            }
            AcText { objectName: "cpuVerdict"; visible: text !== ""; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: root.h.good ? Theme.success_ink : Theme.error_ink; text: (root.h.good && root.h.said !== "" ? "✓ " : "") + root.h.said }
            Repeater { model: root.h.steps; Line { required property string modelData; objectName: "cpuSolution"; width: drill.inside; text: modelData } }
        }
    }
}
