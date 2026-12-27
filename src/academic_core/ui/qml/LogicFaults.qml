// SPDX-License-Identifier: MIT
// Averías: un cable que se queda a 0 o a 1, qué entradas lo descubren, buscarlo midiendo y la práctica.
import QtQuick
import QtQuick.Layouts
import AcademicCore 1.0

Column {
    id: root
    objectName: "logicFaults"
    readonly property var a: logicfaults.ask
    readonly property var v: logicfaults.view
    readonly property var h: logicfaults.hand
    readonly property var r: logicfaults.hunt
    readonly property bool wide: width >= 940
    spacing: 18
    Component.onCompleted: logicfaults.start()
    Component.onDestruction: logicfaults.leave()
    component Words: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary }
    component Small: Words { font.pixelSize: 12 }
    component Head: AcText { wrapMode: Text.WordWrap; font.pixelSize: 15; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
    component Label2: AcText { font.pixelSize: 12; font.weight: Font.DemiBold; color: Theme.secondary }
    component LabelTag: AcText { height: 28; verticalAlignment: Text.AlignVCenter; font.pixelSize: 12; color: Theme.secondary }
    component Line: MonoText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13 }
    Words { width: root.width; text: "Un cable cortado o tocando masa se queda siempre con el mismo valor. Aquí se ve qué entradas lo descubren y cómo encontrarlo midiendo solo las salidas." }
    GridLayout {
        width: root.width
        columns: root.wide ? 2 : 1
        columnSpacing: 18; rowSpacing: 18
        AcCard {
            id: from
            Layout.fillWidth: true; Layout.preferredWidth: 6; Layout.alignment: Qt.AlignTop
            readonly property real inside: width - 2 * Theme.card_x
            Head { width: from.inside; text: "El circuito" }
            Flow {
                width: from.inside
                spacing: 6
                Repeater { model: root.a.examples; AcButton { required property string modelData; required property int index; objectName: "faultTry:" + index; small: true; kind: index === root.a.example ? "primary" : "normal"; text: modelData; onClicked: logicfaults.example(index) } }
                AcButton { objectName: "faultDrawn"; small: true; text: "El del logigrama"; onClicked: logicfaults.fromDrawing() }
            }
            CodeArea { objectName: "faultText"; width: from.inside; lines: 7; name: "Circuito"; value: root.a.text; onEdited: text => logicfaults.write(text) }
            WarnNote { objectName: "faultWrong"; visible: root.a.wrong !== ""; width: from.inside; text: root.a.wrong }
            Small { width: from.inside; text: "Una expresión por línea. Dale nombre a los cables de en medio para reconocerlos luego: N1 = A·B, F = N1 + C'. También con biestables: Q = D(N1, CLK)." }
            Label2 { visible: root.v.ready; text: "Puerta a puerta" }
            Repeater { model: root.v.lines ?? []; Line { required property string modelData; width: from.inside; text: modelData } }
        }
        AcCard {
            id: tests
            visible: root.v.ready
            Layout.fillWidth: true; Layout.preferredWidth: 6; Layout.alignment: Qt.AlignTop
            readonly property real inside: width - 2 * Theme.card_x
            Head { width: tests.inside; text: "Cómo probarlo" }
            SimKpis { width: tests.inside; most: 3; rows: root.v.facts ?? [] }
            Words { width: tests.inside; text: "Con estas entradas basta para descubrir cualquier avería que se pueda notar:" }
            PickTable { objectName: "faultTests"; width: tests.inside; choosable: false; heads: root.v.heads ?? []; least: 60; rows: root.v.tests ?? [] }
            Small { width: tests.inside; text: root.v.least ?? "" }
            Small { visible: (root.v.flips ?? []).length > 0; width: tests.inside; text: "Cada biestable cuenta como una entrada más, y lo que va a guardar (" + (root.v.flips ?? []).map(q => q + "+").join(", ") + "), como una salida más. Se ponen y se leen con la cadena de scan." }
            Words { objectName: "faultHidden"; width: tests.inside; text: root.v.hidden ?? "" }
            NoteButton { source: "logicfaults" }
        }
    }
    GridLayout {
        visible: root.v.ready
        width: root.width
        columns: root.wide ? 2 : 1
        columnSpacing: 18; rowSpacing: 18
        AcCard {
            id: each
            Layout.fillWidth: true; Layout.preferredWidth: 6; Layout.alignment: Qt.AlignTop
            readonly property real inside: width - 2 * Theme.card_x
            readonly property bool slim: inside < 380
            Head { width: each.inside; text: "Una a una" }
            Flickable {
                width: each.inside
                height: Math.min(330, groups.implicitHeight)
                contentHeight: groups.implicitHeight
                interactive: contentHeight > height
                clip: true
                PickTable { id: groups; objectName: "faultGroups"; width: parent.width; heads: each.slim ? ["Avería", "Se nota con"] : ["Avería", "Iguales", "Se nota con"]; shares: each.slim ? [10, 16] : [10, 7, 22]; least: each.slim ? 60 : 80; rows: (root.v.groups ?? []).map(r => each.slim ? [r[0], r[2]] : r); now: root.v.pick ?? -1; onChosen: i => logicfaults.pick(i) }
            }
            Words { objectName: "faultWhy"; width: each.inside; color: Theme.ink; font.pixelSize: 14; text: root.v.why ?? "" }
            Words { objectName: "faultAlike"; width: each.inside; text: root.v.alike ?? "" }
        }
        AcCard {
            id: hunt
            Layout.fillWidth: true; Layout.preferredWidth: 6; Layout.alignment: Qt.AlignTop
            readonly property real inside: width - 2 * Theme.card_x
            Head { width: hunt.inside; text: "Encontrar la avería" }
            Flow {
                width: hunt.inside
                spacing: 6
                AcButton { objectName: "faultHide"; small: true; text: root.r.secret ? "Esconder otra" : "Esconder una y buscarla"; onClicked: logicfaults.hide() }
                AcButton { objectName: "faultTell"; visible: root.r.secret; small: true; text: "Decir cuál era"; onClicked: logicfaults.tell() }
                AcButton { objectName: "faultClean"; small: true; kind: "ghost"; text: root.r.secret ? "Medir yo" : "Borrar"; onClicked: logicfaults.clean() }
            }
            Words { objectName: "faultSaid"; width: hunt.inside; color: Theme.ink; font.pixelSize: 14; text: root.r.said }
            Repeater { model: root.r.left; Line { required property string modelData; objectName: "faultLeft"; width: hunt.inside; text: modelData } }
            Words { objectName: "faultAnswer"; visible: text !== ""; width: hunt.inside; color: Theme.accent; text: root.r.answer }
            Repeater {
                model: root.r.rows.length
                Row {
                    id: one
                    required property int index
                    readonly property var it: root.r.rows[index] ?? ({ m: 0, bits: "", good: "", read: "", off: false })
                    spacing: 10
                    MonoText { height: 30; verticalAlignment: Text.AlignVCenter; font.pixelSize: 13; text: one.it.bits }
                    CommitField { objectName: "faultRead:" + one.it.bits; width: 30 + 12 * root.r.size; mono: true; readOnly: root.r.secret; name: "Medido con " + one.it.bits; value: one.it.read; onCommitted: text => logicfaults.read(one.it.m, text) }
                    AcText { width: Math.max(60, hunt.inside - x); height: 30; verticalAlignment: Text.AlignVCenter; wrapMode: Text.WordWrap; font.pixelSize: 12; color: one.it.off ? Theme.error_ink : Theme.secondary; text: one.it.read === "" ? "sin avería, " + one.it.good : one.it.off ? "tenía que dar " + one.it.good : "bien" }
                }
            }
            Flow {
                width: hunt.inside
                spacing: 8
                LabelTag { text: "Probar " + (root.r.order ?? "") }
                CommitField { id: more; objectName: "faultMore"; width: 110; mono: true; name: "Entradas que probar"; value: ""; onCommitted: text => logicfaults.add(text) }
                AcButton { objectName: "faultAdd"; small: true; text: "Añadir"; onClicked: logicfaults.add(more.text) }
                AcButton { objectName: "faultNext"; visible: root.r.next !== ""; small: true; text: "La que más aclara: " + root.r.next; onClicked: logicfaults.add(root.r.next) }
            }
            Small { width: hunt.inside; text: "Se escribe un bit por salida" + (root.r.size > 1 ? ", en el orden " + root.r.outs : "") + ". Vale para una sola avería, en un cable o en una entrada de puerta." }
        }
    }
    LogicBridges { visible: root.v.ready; width: root.width }
    LogicProbe { visible: root.v.ready; width: root.width }
    AcCard {
        id: drill
        width: root.width
        readonly property real inside: width - 2 * Theme.card_x
        Head { width: drill.inside; text: "Practicar" }
        Flow { width: drill.inside; spacing: 6; Repeater { model: root.h.kinds; ToggleChip { required property var modelData; objectName: "faultTask:" + modelData.id; text: modelData.text; on: modelData.id === root.h.kind; onClicked: logicfaults.practise(modelData.id) } } }
        Words { visible: root.h.text === ""; width: drill.inside; text: "Elige un tipo de ejercicio. Si te equivocas en algo habitual, te dice en qué." }
        Column {
            visible: root.h.text !== ""
            width: drill.inside
            spacing: 6
            Words { objectName: "faultTaskText"; color: Theme.ink; font.pixelSize: 14; text: root.h.text }
            Repeater { model: root.h.given; Line { required property string modelData; width: drill.inside; text: modelData } }
            Flow {
                width: parent.width
                spacing: 8
                CommitField { id: mine; objectName: "faultMine"; width: 110; mono: true; name: "Tu respuesta"; value: root.h.mine; onCommitted: text => logicfaults.answer(text) }
                AcButton { objectName: "faultJudge"; small: true; kind: "primary"; text: "Corregir"; onClicked: logicfaults.answer(mine.text) }
                AcButton { objectName: "faultReveal"; small: true; text: root.h.shown ? "Ocultar la solución" : "Ver la solución"; onClicked: logicfaults.reveal() }
                AcButton { objectName: "faultAnother"; small: true; text: "Otro"; onClicked: logicfaults.another() }
                AcButton { objectName: "faultStudy"; visible: root.h.canStudy; small: true; kind: "ghost"; text: "Verlo arriba"; onClicked: logicfaults.study() }
            }
            AcText { objectName: "faultVerdict"; visible: text !== ""; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: root.h.good ? Theme.success_ink : Theme.error_ink; text: (root.h.good && root.h.said !== "" ? "✓ " : "") + root.h.said }
            Repeater { model: root.h.steps; Line { required property string modelData; objectName: "faultSolution"; width: drill.inside; text: modelData } }
        }
    }
}
