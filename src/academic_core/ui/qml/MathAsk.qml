// SPDX-License-Identifier: MIT
// Escribe o pega el problema: propone la operación y deja cambiarla.
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

AcCard {
    id: root
    readonly property var g: maths.guess
    readonly property real inside: width - 2 * Theme.card_x
    GridLayout {
        width: root.inside
        columns: root.inside > 480 ? 2 : 1
        columnSpacing: 8; rowSpacing: 8
        TextArea {
            id: input
            objectName: "mathAsk"
            Layout.fillWidth: true
            padding: 9
            wrapMode: TextArea.WrapAtWordBoundaryOrAnywhere
            textFormat: TextEdit.PlainText
            placeholderText: "Escribe o pega el problema…"
            placeholderTextColor: Theme.tertiary
            color: Theme.ink
            selectionColor: Theme.accent_soft
            selectedTextColor: Theme.ink
            font.family: Theme.font
            font.pixelSize: 14
            selectByMouse: true
            KeyNavigation.priority: KeyNavigation.BeforeItem
            KeyNavigation.tab: go
            Accessible.name: "El problema, escrito o pegado"
            Keys.onReturnPressed: event => { if (event.modifiers & Qt.ShiftModifier) event.accepted = false; else if (root.g.found && root.g.typed === text) maths.accept(); else maths.detect(text) }
            background: Rectangle { radius: 8; color: Theme.card; border.width: input.activeFocus ? 2 : 1; border.color: input.activeFocus ? Theme.accent : Theme.border_control }
            Connections { target: maths; function onGuessed() { if (maths.guess.typed !== input.text) input.text = maths.guess.typed } }
        }
        Column {
            Layout.alignment: Qt.AlignTop
            spacing: 6
            AcButton { id: go; objectName: "mathDetect"; text: "Detectar"; onClicked: maths.detect(input.text) }
            AcButton { objectName: "mathPhoto"; kind: "ghost"; text: "Foto / PDF…"; onClicked: maths.fromPhoto() }
            AcButton { objectName: "mathClip"; kind: "ghost"; text: "Pegar captura"; onClicked: maths.fromClipboard() }
        }
    }
    Flow {
        visible: !root.g.found
        width: root.inside
        spacing: 6
        AcText { text: "Por ejemplo"; height: 28; verticalAlignment: Text.AlignVCenter; font.pixelSize: 12; color: Theme.secondary }
        Repeater { model: root.g.examples; ToggleChip { required property string modelData; required property int index; objectName: "mathTry:" + index; limit: root.inside; text: modelData; onClicked: { input.text = modelData; maths.detect(modelData) } } }
    }
    WarnNote { objectName: "mathMissed"; visible: root.g.missed && !root.g.elsewhere.go && !maths.second.view.waiting; width: root.inside; text: "No reconozco el problema. Prueba con la fórmula sola, o elige la operación debajo." }
    ElsewhereNote { objectName: "mathElsewhere"; width: root.inside; place: root.g.elsewhere }
    SecondNote { width: root.inside; second: maths.second }
    Rectangle {
        objectName: "mathGuess"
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
            AcText { width: parent.width; wrapMode: Text.WordWrap; text: root.g.name; font.pixelSize: 15; font.weight: Font.DemiBold; Accessible.role: Accessible.AlertMessage; Accessible.name: "Detectado: " + text }
            MathText { width: parent.width; tex: root.g.tex; show: root.g.text; visible: root.g.tex !== "" || root.g.text !== "" }
            AcText { width: parent.width; wrapMode: Text.WordWrap; text: root.g.why + "."; font.pixelSize: 12; color: Theme.secondary }
            AcText { objectName: "mathUnread"; visible: root.g.unread !== ""; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.warning_ink; text: "No sé leer: " + root.g.unread + ". Prueba a escribirlo aparte." }
            Row {
                spacing: 8
                AcButton { objectName: "mathAccept"; text: "Resolver"; kind: "primary"; onClicked: maths.accept() }
                AcButton { text: "Descartar"; kind: "ghost"; onClicked: maths.forget() }
            }
            Flow {
                visible: root.g.others.length > 0
                width: parent.width
                spacing: 6
                AcText { text: root.g.parts ? "Los demás apartados:" : "No, es otra:"; height: 28; verticalAlignment: Text.AlignVCenter; font.pixelSize: 12; color: Theme.secondary }
                Repeater { model: root.g.others; ToggleChip { required property var modelData; objectName: "mathOther:" + modelData.i; limit: said.width; text: modelData.text; onClicked: maths.other(modelData.i) } }
            }
        }
    }
}
