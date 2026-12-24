// SPDX-License-Identifier: MIT
// Un bus serie dentro del cronograma: UART, SPI o I²C. Lo leído sale en una fila más del dibujo y en una tabla.
import QtQuick

AcCard {
    id: root
    objectName: "logicSerial"
    readonly property var a: logicserial.ask
    readonly property var v: logicserial.view
    readonly property var h: logicserial.hand
    readonly property real inside: width - 2 * Theme.card_x
    Component.onCompleted: logicserial.start()
    Component.onDestruction: logicserial.leave()
    component Words: AcText { width: root.inside; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary }
    component Head: AcText { width: root.inside; wrapMode: Text.WordWrap; font.pixelSize: 15; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
    Head { text: "Leer un bus serie" }
    AcCheckBox { objectName: "serialOn"; width: root.inside; text: root.inside < 330 ? "Leer estas señales" : "Leer lo que mandan estas señales"; checked: root.a.on; onClicked: logicserial.turn(checked) }
    Words { visible: !root.a.on; text: "Lee lo que manda una UART, un SPI o un I²C en una captura o en el cronograma dibujado. Para probar:" }
    Flow {
        visible: !root.a.on
        width: root.inside
        spacing: 6
        Repeater { model: root.a.examples; AcButton { required property string modelData; required property int index; objectName: "serialTry:" + index; small: true; text: modelData; onClicked: logicserial.example(index) } }
    }
    Column {
        visible: root.a.on
        width: root.inside
        spacing: 12
        AcSegmented { objectName: "serialProto"; small: true; controlled: true; model: root.a.protos.map(p => p.text); currentIndex: root.a.protos.findIndex(p => p.id === root.a.proto); onPicked: i => logicserial.put("proto", root.a.protos[i].id) }
        Flow {
            width: parent.width
            spacing: 12
            Repeater { model: root.a.wires; SimPick { required property var modelData; key: "serial:" + modelData.id; label: modelData.label; field: 120; rows: modelData.options; current: modelData.now; onPicked: id => logicserial.put(modelData.id, id) } }
        }
        Flow {
            visible: root.a.proto === "uart"
            width: parent.width
            spacing: 12
            SimInput { key: "serialBauds"; label: "Velocidad"; unit: "baudios"; field: 90; value: root.a.bauds; onCommitted: text => logicserial.put("bauds", text) }
            SimPick { key: "serialBits"; label: "Bits"; field: 80; rows: root.a.allBits; current: root.a.bits; onPicked: id => logicserial.put("bits", id) }
            SimPick { key: "serialParity"; label: "Paridad"; field: 130; rows: root.a.parities; current: root.a.parity; onPicked: id => logicserial.put("parity", id) }
            SimPick { key: "serialStops"; label: "Paradas"; field: 80; rows: root.a.allStops; current: root.a.stops; onPicked: id => logicserial.put("stops", id) }
            AcCheckBox { objectName: "serialInverted"; text: "Invertida (RS-232)"; checked: root.a.inverted; onClicked: logicserial.put("inverted", checked ? "1" : "0") }
        }
        Flow {
            visible: root.a.proto === "spi"
            width: parent.width
            spacing: 12
            SimPick { key: "serialMode"; label: "Modo"; field: 230; rows: root.a.modes; current: root.a.mode; onPicked: id => logicserial.put("mode", id) }
            SimPick { key: "serialWord"; label: "Bits por palabra"; field: 80; rows: root.a.words; current: root.a.word; onPicked: id => logicserial.put("word", id) }
            SimPick { key: "serialOrder"; label: "Va primero"; field: 160; rows: root.a.orders; current: root.a.order; onPicked: id => logicserial.put("order", id) }
        }
        Words { visible: root.a.proto === "uart" && root.a.bauds === "" && !root.v.hidden; font.pixelSize: 12; text: "Sin velocidad, se estima con el pulso más corto." }
        WarnNote { objectName: "serialWrong"; visible: root.v.wrong !== ""; width: parent.width; text: root.v.wrong }
        Column {
            visible: root.v.ready
            width: parent.width
            spacing: 10
            SimKpis { width: parent.width; most: 4; rows: root.v.facts ?? [] }
            MonoText { objectName: "serialText"; visible: text !== ""; width: parent.width; wrapMode: Text.WrapAnywhere; font.pixelSize: 15; text: root.v.text ? "«" + root.v.text + "»" : "" }
            Repeater { model: root.v.notes; Words { required property string modelData; objectName: "serialNote"; color: Theme.warning_ink; text: modelData } }
            Flickable {
                visible: (root.v.rows ?? []).length > 0
                width: parent.width
                height: Math.min(330, table.implicitHeight)
                contentHeight: table.implicitHeight
                interactive: contentHeight > height
                clip: true
                PickTable { id: table; objectName: "serialRows"; width: parent.width; heads: root.v.heads ?? []; least: 70; rows: root.v.rows ?? []; now: root.v.row ?? -1; onChosen: i => logicserial.look(i) }
            }
            Words { visible: text !== ""; font.pixelSize: 12; text: root.v.few ?? "" }
            Flow {
                width: parent.width
                spacing: 8
                AcButton { objectName: "serialCopy"; visible: (root.v.rows ?? []).length > 0; small: true; text: "Copiar la tabla"; onClicked: logicserial.copy() }
                NoteButton { visible: (root.v.rows ?? []).length > 0; source: "logicserial" }
            }
            Words { visible: (root.v.rows ?? []).length > 0; font.pixelSize: 12; text: "Pulsa una fila para verla en el cronograma." }
        }
    }
    Head { text: "Practicar" }
    Flow { width: root.inside; spacing: 6; Repeater { model: root.h.kinds; ToggleChip { required property var modelData; objectName: "serialTask:" + modelData.id; text: modelData.text; on: modelData.id === root.h.kind; onClicked: logicserial.practise(modelData.id) } } }
    Words { visible: root.h.text === ""; text: "La señal se pone en el cronograma de arriba y la lees tú. Sustituye a la captura abierta." }
    Column {
        visible: root.h.text !== ""
        width: root.inside
        spacing: 6
        Words { objectName: "serialTaskText"; color: Theme.ink; font.pixelSize: 14; text: root.h.text }
        Flow {
            width: parent.width
            spacing: 8
            CommitField { id: mine; objectName: "serialMine"; width: 150; mono: true; name: "Tu respuesta"; placeholderText: root.h.hint; value: root.h.mine; onCommitted: text => logicserial.answer(text) }
            AcButton { objectName: "serialJudge"; small: true; kind: "primary"; text: "Corregir"; onClicked: logicserial.answer(mine.text) }
            AcButton { objectName: "serialReveal"; small: true; text: root.h.shown ? "Ocultar la solución" : "Ver la solución"; onClicked: logicserial.reveal() }
            AcButton { objectName: "serialAnother"; small: true; text: "Otro"; onClicked: logicserial.another() }
        }
        AcText { objectName: "serialVerdict"; visible: text !== ""; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: root.h.good ? Theme.success_ink : Theme.error_ink; text: (root.h.good && root.h.said !== "" ? "✓ " : "") + root.h.said }
        Repeater { model: root.h.steps; Words { required property string modelData; objectName: "serialSolution"; color: Theme.ink; text: modelData } }
    }
}
