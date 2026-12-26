// SPDX-License-Identifier: MIT
// El enunciado: dice qué operación es, qué datos ha sacado de él y cuáles faltan.
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

AcCard {
    id: root
    readonly property var g: physics.guess
    readonly property real inside: width - 2 * Theme.card_x
    GridLayout {
        width: root.inside
        columns: root.inside > 480 ? 2 : 1
        columnSpacing: 8; rowSpacing: 8
        TextArea {
            id: input
            objectName: "physAsk"
            Layout.fillWidth: true
            padding: 9
            wrapMode: TextArea.WrapAtWordBoundaryOrAnywhere
            textFormat: TextEdit.PlainText
            placeholderText: "Describe el problema con sus datos y unidades…"
            placeholderTextColor: Theme.tertiary
            color: Theme.ink
            selectionColor: Theme.accent_soft
            selectedTextColor: Theme.ink
            font.family: Theme.font
            font.pixelSize: 14
            selectByMouse: true
            KeyNavigation.priority: KeyNavigation.BeforeItem
            KeyNavigation.tab: find
            Accessible.name: "El enunciado del problema"
            Keys.onReturnPressed: event => { if (event.modifiers & Qt.ShiftModifier) event.accepted = false; else if (root.g.found && root.g.typed === text) physics.accept(); else physics.detect(text) }
            background: Rectangle { radius: 8; color: Theme.card; border.width: input.activeFocus ? 2 : 1; border.color: input.activeFocus ? Theme.accent : Theme.border_control }
            Connections { target: physics; function onGuessed() { if (physics.guess.typed !== input.text) input.text = physics.guess.typed } }
        }
        Column {
            Layout.alignment: Qt.AlignTop
            spacing: 6
            AcButton { id: find; objectName: "physDetect"; text: "Leer el enunciado"; onClicked: physics.detect(input.text) }
            AcButton { objectName: "physPhoto"; kind: "ghost"; text: "Foto / PDF…"; onClicked: physics.fromPhoto() }
            AcButton { objectName: "physClip"; kind: "ghost"; text: "Pegar captura"; onClicked: physics.fromClipboard() }
        }
    }
    Flow {
        visible: !root.g.found && root.g.parts.length === 0
        width: root.inside
        spacing: 6
        AcText { text: "Por ejemplo"; height: 28; verticalAlignment: Text.AlignVCenter; font.pixelSize: 12; color: Theme.secondary }
        Repeater { model: root.g.examples; ToggleChip { required property string modelData; required property int index; objectName: "physTry:" + index; limit: root.inside; text: modelData; onClicked: { input.text = modelData; physics.detect(modelData) } } }
    }
    Column {
        visible: root.g.parts.length > 0
        width: root.inside
        spacing: 6
        AcText { text: "Trae " + root.g.parts.length + " apartados. Se resuelven de uno en uno:"; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.secondary }
        Repeater { model: root.g.parts; ToggleChip { required property var modelData; objectName: "physPart:" + modelData.i; limit: root.inside; on: modelData.on; text: (modelData.done ? "✓ " : "") + modelData.label + ") " + modelData.text; Accessible.name: "Apartado " + modelData.label + (modelData.done ? ", resuelto: " : ": ") + modelData.text; onClicked: physics.part(modelData.i) } }
    }
    WarnNote { objectName: "physMissed"; visible: root.g.missed && !root.g.circuit && !root.g.elsewhere.go && physics.second.view.state !== "reading"; width: root.inside; text: root.g.parts.length > 0 ? "Este apartado no lo sé leer. Prueba a contarlo tú con sus datos, o elige la operación debajo." : "No reconozco el problema. Di qué cuerpo o aparato es y qué le pasa, o elige la operación debajo." }
    SecondNote { width: root.inside; second: physics.second }
    ElsewhereNote { objectName: "physElsewhere"; width: root.inside; place: root.g.elsewhere }
    Flow {
        objectName: "physCircuit"
        visible: root.g.circuit
        width: root.inside
        spacing: 10
        AcText { width: Math.min(implicitWidth, parent.width); wrapMode: Text.WordWrap; topPadding: 4; font.pixelSize: 13; text: root.g.found ? "También se puede dibujar y medir:" : "Es un circuito: lo resuelve «Circuitos», con su dibujo y sus pasos." }
        AcButton { objectName: "physToCircuits"; small: root.g.found; kind: root.g.found ? "normal" : "primary"; text: "Abrir en Circuitos ›"; onClicked: { bench.interpret(root.g.typed, ""); nav.go("engineering/circuits") } }
    }
    Rectangle {
        objectName: "physGuess"
        visible: root.g.found
        width: root.inside
        height: said.implicitHeight + 24
        radius: 10
        color: Theme.accent_soft
        Column {
            id: said
            x: 14; y: 12
            width: parent.width - 28
            spacing: 10
            Column {
                width: parent.width
                spacing: 2
                AcText { width: parent.width; wrapMode: Text.WordWrap; text: root.g.name; font.pixelSize: 15; font.weight: Font.DemiBold; Accessible.role: Accessible.AlertMessage; Accessible.name: "Detectado: " + text }
                AcText { visible: text !== ""; width: parent.width; wrapMode: Text.WordWrap; text: root.g.why; font.pixelSize: 12; color: Theme.secondary }
            }
            Column {
                visible: root.g.answer !== ""
                width: parent.width
                spacing: 2
                AcText { objectName: "physAnswer"; width: parent.width; wrapMode: Text.WordWrap; text: root.g.answer; font.pixelSize: 18; font.weight: Font.DemiBold; Accessible.role: Accessible.AlertMessage; Accessible.name: "Hallado: " + text }
                AcText { width: parent.width; wrapMode: Text.WordWrap; text: root.g.since; font.pixelSize: 12; color: Theme.secondary }
                AcText { objectName: "physLeans"; visible: root.g.leans !== ""; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.warning_ink; text: "Depende de datos que el enunciado no da; se ha supuesto " + root.g.leans }
            }
            Column {
                visible: root.g.taken.length > 0
                width: parent.width
                spacing: 3
                AcText { text: "Datos del enunciado"; font.pixelSize: 12; font.weight: Font.DemiBold; color: Theme.secondary }
                Repeater { model: root.g.taken; AcText { required property var modelData; objectName: "physTaken"; width: said.width; wrapMode: Text.WordWrap; font.pixelSize: 13; text: "✓ " + modelData.text + "  ← " + modelData.from } }
            }
            Column {
                visible: root.g.missing.length > 0
                width: parent.width
                spacing: 3
                AcText { width: parent.width; wrapMode: Text.WordWrap; text: "No los dice: se pondrían estos"; font.pixelSize: 12; font.weight: Font.DemiBold; color: Theme.secondary }
                AcText { objectName: "physMissing"; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary; text: root.g.missing.join("; ") }
            }
            AcText { objectName: "physSpare"; visible: root.g.spare !== ""; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.warning_ink; text: "No veo dónde va: " + root.g.spare + ". Puede que sobre; si no, ponlo tú en su campo." }
            Row {
                spacing: 8
                AcButton { objectName: "physAccept"; text: root.g.answer ? "Ver la cuenta" : "Resolver"; kind: "primary"; onClicked: physics.accept() }
                AcButton { text: "Descartar"; kind: "ghost"; onClicked: physics.forget() }
            }
            Flow {
                visible: root.g.others.length > 0
                width: parent.width
                spacing: 6
                AcText { text: "No, es otra:"; height: 28; verticalAlignment: Text.AlignVCenter; font.pixelSize: 12; color: Theme.secondary }
                Repeater { model: root.g.others; ToggleChip { required property var modelData; objectName: "physOther:" + modelData.i; limit: said.width; text: modelData.text; onClicked: physics.other(modelData.i) } }
            }
        }
    }
}
