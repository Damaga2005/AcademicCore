// SPDX-License-Identifier: MIT
// Recorrer una tabla de páginas de varios niveles leyendo la memoria.
import QtQuick
import QtQuick.Layouts
import AcademicCore 1.0

Column {
    id: root
    objectName: "logicWalk"
    readonly property var a: logicwalk.ask
    readonly property var v: logicwalk.view
    readonly property var h: logicwalk.hand
    readonly property bool wide: width >= 940
    spacing: 18
    component Words: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary }
    component Small: Words { font.pixelSize: 12 }
    component Head: AcText { wrapMode: Text.WordWrap; font.pixelSize: 15; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
    component LabelTag: AcText { height: 28; verticalAlignment: Text.AlignVCenter; font.pixelSize: 12; color: Theme.secondary }
    component Line: MonoText { width: parent.width; wrapMode: Text.Wrap; font.pixelSize: 13 }
    component Rolled: Flickable {
        id: rolled
        property var lines: []
        height: said.implicitHeight
        contentWidth: said.implicitWidth
        interactive: contentWidth > width
        flickableDirection: Flickable.HorizontalFlick
        clip: true
        MonoText { id: said; font.pixelSize: 12; text: rolled.lines.join("\n") }
    }
    Words { width: root.width; text: "La tabla entera no cabría en memoria, así que se parte: cada nivel dice dónde está el trozo siguiente, y el último, dónde está la página. Aquí se lee la memoria paso a paso, como lo hace el procesador." }
    GridLayout {
        width: root.width
        columns: root.wide ? 2 : 1
        columnSpacing: 18; rowSpacing: 18
        AcCard {
            id: from
            Layout.fillWidth: true; Layout.preferredWidth: 6; Layout.alignment: Qt.AlignTop
            readonly property real inside: width - 2 * Theme.card_x
            Head { width: from.inside; text: "La memoria y lo que se pide" }
            Flow { width: from.inside; spacing: 6; Repeater { model: root.a.examples; AcButton { required property string modelData; required property int index; objectName: "walkTry:" + index; small: true; kind: index === root.a.example ? "primary" : "normal"; text: modelData; onClicked: logicwalk.example(index) } } }
            Flow {
                width: from.inside
                spacing: 10
                SimPick { key: "walkFmt"; label: "Formato"; field: 190; rows: root.a.formats; current: root.a.fmt; onPicked: id => logicwalk.put("fmt", id) }
                Row { spacing: 6; LabelTag { text: from.inside < 380 ? "Empieza en" : "La tabla empieza en" } CommitField { objectName: "walkRoot"; width: 120; mono: true; name: "Dirección de la tabla del primer nivel"; value: root.a.root; onCommitted: text => logicwalk.put("root", text) } }
                SimPick { visible: root.a.bytes; key: "walkOrder"; label: "Bytes"; field: Math.min(250, from.inside - 50); rows: root.a.orders; current: root.a.order; onPicked: id => logicwalk.put("order", id) }
            }
            AcCheckBox { objectName: "walkSystem"; visible: root.a.rights; width: from.inside; text: from.inside < 380 ? "Accede el sistema" : "Accede el sistema, no un programa"; checked: root.a.system; onToggled: logicwalk.put("system", checked ? "1" : "0") }
            LabelTag { text: "Memoria" }
            CodeArea { objectName: "walkMemory"; width: from.inside; lines: 9; name: "Memoria"; value: root.a.memory; onEdited: text => logicwalk.put("memory", text) }
            Small { width: from.inside; text: "En hexadecimal: la dirección y lo que hay desde ella, en bytes (07 20 00 00) o en palabras (00002007). Lo que no se escribe no se sabe." }
            LabelTag { text: "Accesos" }
            CodeArea { objectName: "walkAsked"; width: from.inside; lines: 2; name: "Accesos, en orden"; value: root.a.asked; onEdited: text => logicwalk.put("asked", text) }
            Small { width: from.inside; text: "Separados por comas. Delante, E escribe, X ejecuta y C lee y escribe; sin nada, lee." }
            WarnNote { objectName: "walkWrong"; visible: root.a.wrong !== ""; width: from.inside; text: root.a.wrong }
        }
        AcCard {
            id: play
            visible: root.v.ready
            Layout.fillWidth: true; Layout.preferredWidth: 6; Layout.alignment: Qt.AlignTop
            readonly property real inside: width - 2 * Theme.card_x
            Head { objectName: "walkTitle"; width: play.inside; text: root.v.title ?? "" }
            Flow {
                width: play.inside
                spacing: 4
                Repeater {
                    model: (root.v.fields ?? []).length
                    Rectangle {
                        id: piece
                        required property int index
                        readonly property var it: root.v.fields[index] ?? ({ name: "", bits: 0, text: "" })
                        objectName: "walkField:" + index
                        width: Math.max(value.implicitWidth, name.implicitWidth) + 20; height: value.implicitHeight + name.implicitHeight + 12; radius: 6
                        color: index < root.v.fields.length - 1 ? Theme.accent_soft : Theme.field
                        border.width: 1; border.color: Theme.hairline
                        Accessible.role: Accessible.StaticText
                        Accessible.name: it.name + ", " + it.bits + " bits: " + it.text
                        MonoText { id: value; x: 10; y: 5; font.pixelSize: 14; text: piece.it.text }
                        AcText { id: name; x: 10; anchors.top: value.bottom; font.pixelSize: 11; color: Theme.secondary; text: piece.it.name + ", " + piece.it.bits }
                    }
                }
            }
            Repeater {
                model: (root.v.levels ?? []).length
                Rectangle {
                    id: level
                    required property int index
                    readonly property var it: root.v.levels[index] ?? ({ name: "", where: "", entry: "", bits: [] })
                    objectName: "walkLevel:" + index
                    width: play.inside; height: inner.implicitHeight + 20; radius: 8
                    color: Theme.field
                    border.width: 1; border.color: Theme.hairline
                    Column {
                        id: inner
                        x: 12; y: 10; width: parent.width - 24
                        spacing: 6
                        Flow {
                            width: parent.width
                            spacing: 10
                            AcText { font.pixelSize: 12; font.weight: Font.DemiBold; text: level.it.name }
                            MonoText { font.pixelSize: 12; color: Theme.secondary; text: "en " + level.it.where }
                            MonoText { font.pixelSize: 14; text: level.it.entry }
                        }
                        Flow {
                            width: parent.width
                            spacing: 4
                            Repeater {
                                model: level.it.bits.length
                                Rectangle {
                                    id: bit
                                    required property int index
                                    readonly property var it: level.it.bits[index] ?? ({ name: "", on: false })
                                    width: label.implicitWidth + 14; height: 22; radius: 5
                                    color: it.on ? Theme.accent_soft : "transparent"
                                    border.width: 1; border.color: Theme.hairline
                                    AcText { id: label; anchors.centerIn: parent; font.pixelSize: 11; color: bit.it.on ? Theme.accent_text : Theme.secondary; text: bit.it.name + " " + (bit.it.on ? "1" : "0") }
                                }
                            }
                        }
                    }
                }
            }
            Repeater { model: root.v.steps ?? []; Line { required property string modelData; objectName: "walkStep"; width: play.inside; text: modelData } }
            AcText { objectName: "walkResult"; width: play.inside; wrapMode: Text.WordWrap; font.pixelSize: 15; font.weight: Font.DemiBold; color: root.v.good ? Theme.success_ink : Theme.error_ink; text: root.v.result ?? "" }
            Small { visible: text !== ""; width: play.inside; text: root.v.extra ?? "" }
        }
    }
    AcCard {
        id: all
        visible: root.v.ready
        width: root.width
        readonly property real inside: width - 2 * Theme.card_x
        readonly property bool slim: inside < 420
        Head { width: all.inside; text: "Todos los accesos" }
        PickTable { objectName: "walkRows"; width: all.inside; heads: all.slim ? ["Acceso", "Resultado"] : ["Acceso", "Dirección real", "Resultado"]; shares: all.slim ? [10, 12] : [10, 9, 14]; least: 60; rows: (all.slim ? root.v.short : root.v.rows) ?? []; now: root.v.row ?? -1; onChosen: i => logicwalk.look(i) }
        SimKpis { width: all.inside; most: 3; rows: root.v.facts ?? [] }
        TakeAway { visible: root.v.ready && root.a.wrong === ""; source: "logicwalk"; width: all.inside }
    }
    AcCard {
        id: drill
        width: root.width
        readonly property real inside: width - 2 * Theme.card_x
        Head { width: drill.inside; text: "Practicar" }
        Flow { width: drill.inside; spacing: 6; Repeater { model: root.h.kinds; ToggleChip { required property var modelData; objectName: "walkTask:" + modelData.id; text: modelData.text; on: modelData.id === root.h.kind; onClicked: logicwalk.practise(modelData.id) } } }
        Words { visible: root.h.text === ""; width: drill.inside; text: "Elige un tipo de ejercicio. Si te equivocas en algo habitual, te dice en qué." }
        Column {
            visible: root.h.text !== ""
            width: drill.inside
            spacing: 10
            Words { objectName: "walkTaskText"; color: Theme.ink; font.pixelSize: 14; text: root.h.text }
            Repeater { model: root.h.given.slice(0, 3); Words { required property string modelData; text: modelData } }
            Rolled { objectName: "walkGiven"; width: parent.width; lines: root.h.given.slice(4) }
            Flow {
                visible: root.h.choices.length > 0
                width: parent.width
                spacing: 6
                Repeater { model: root.h.choices; AcButton { required property var modelData; objectName: "walkChoice:" + modelData.id; small: true; text: modelData.text; onClicked: logicwalk.answer(modelData.id) } }
            }
            Flow {
                width: parent.width
                spacing: 8
                CommitField { id: mine; objectName: "walkMine"; visible: root.h.choices.length === 0; width: 130; mono: true; name: "Tu respuesta, en hexadecimal"; placeholderText: "0x…"; value: root.h.choices.length === 0 ? root.h.mine : ""; onCommitted: text => logicwalk.answer(text) }
                AcButton { objectName: "walkJudge"; visible: root.h.choices.length === 0; small: true; kind: "primary"; text: "Corregir"; onClicked: logicwalk.answer(mine.text) }
                AcButton { objectName: "walkReveal"; small: true; text: root.h.shown ? "Ocultar la solución" : "Ver la solución"; onClicked: logicwalk.reveal() }
                AcButton { objectName: "walkAnother"; small: true; text: "Otro"; onClicked: logicwalk.another() }
                AcButton { objectName: "walkOpen"; small: true; kind: "ghost"; text: "Verlo arriba"; onClicked: logicwalk.open() }
            }
            AcText { objectName: "walkVerdict"; visible: text !== ""; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: root.h.good ? Theme.success_ink : Theme.error_ink; text: (root.h.good && root.h.said !== "" ? "✓ " : "") + root.h.said }
            Repeater { model: root.h.steps; Line { required property string modelData; objectName: "walkSolution"; width: drill.inside; text: modelData } }
        }
    }
}
