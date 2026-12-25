// SPDX-License-Identifier: MIT
// Corrige tu desarrollo: se escribe el problema a mano, una igualdad por línea, y se dice qué está bien, qué no y por qué.
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

FoldCard {
    id: root
    objectName: "physCorrect"
    heading: "Corrige tu desarrollo"
    readonly property var v: physfix.view
    readonly property real room: width - 2 * Theme.card_x
    readonly property var marks: ({ ok: "✓", bad: "✗", carried: "~", own: "≡", unread: "?", todo: "·" })
    function ink(kind) { return kind === "ok" ? Theme.success_ink : kind === "bad" ? Theme.error_ink : kind === "carried" || kind === "warn" ? Theme.warning_ink : Theme.secondary }
    onOpenChanged: physfix.open(open)
    component Words: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary }
    Words { text: "Resuelve a mano el problema de arriba, con esos mismos datos, y escríbelo aquí: una igualdad por línea, con el nombre o el símbolo de cada magnitud. Se corrigen fórmulas y números, no las explicaciones." }
    TextArea {
        id: input
        objectName: "physWork"
        width: root.room
        height: Math.max(120, implicitHeight)
        padding: 9
        wrapMode: TextArea.WrapAtWordBoundaryOrAnywhere
        textFormat: TextEdit.PlainText
        placeholderText: "Por ejemplo:\nN = 10·9,8·cos(30) = 84,87 N\nFr = 0,2·84,87 = 16,97 N"
        placeholderTextColor: Theme.tertiary
        color: Theme.ink
        selectionColor: Theme.accent_soft
        selectedTextColor: Theme.ink
        font.family: Theme.font
        font.pixelSize: 14
        selectByMouse: true
        KeyNavigation.priority: KeyNavigation.BeforeItem
        KeyNavigation.tab: go
        Accessible.name: "Tu desarrollo, una igualdad por línea"
        text: physfix.text
        onTextChanged: physfix.write(text)
        background: Rectangle { radius: 8; color: Theme.card; border.width: input.activeFocus ? 2 : 1; border.color: input.activeFocus ? Theme.accent : Theme.border_control }
        Connections { target: physfix; function onWrote() { if (input.text !== physfix.text) input.text = physfix.text } }
    }
    Flow {
        width: root.room
        spacing: 8
        AcButton { id: go; objectName: "physCheck"; kind: "primary"; text: "Corregir"; enabled: root.v.written; onClicked: physfix.check() }
        AcButton { objectName: "physHint"; text: root.v.more ? "Una pista más clara" : "Dame una pista"; onClicked: physfix.hint() }
        AcButton { objectName: "physFill"; visible: !root.v.written; text: "Pon lo que hay que hallar"; onClicked: physfix.fill() }
        AcButton { objectName: "physClear"; visible: root.v.written; kind: "ghost"; text: "Borrar"; onClicked: physfix.clear() }
    }
    WarnNote { objectName: "physCorrectError"; visible: text !== ""; width: root.room; text: root.v.error }
    Rectangle {
        visible: root.v.hint !== ""
        width: root.room
        height: tipBody.implicitHeight + 20
        radius: 10
        color: Theme.accent_soft
        Column {
            id: tipBody
            x: 12
            y: 10
            width: parent.width - 24
            spacing: 6
            AcText { objectName: "physTip"; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; text: root.v.hint }
            Loader { active: root.v.tex !== ""; visible: active; width: parent.width; sourceComponent: MathText { width: tipBody.width; tex: root.v.tex; size: 17 } }
        }
    }
    Column {
        objectName: "physVerdict"
        visible: root.v.ready && root.v.lines.length > 0
        width: root.room
        spacing: 3
        AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 14; font.weight: Font.DemiBold; color: root.ink(root.v.verdict.id); text: root.v.verdict.text }
        Words { text: root.v.summary }
    }
    Repeater {
        model: root.v.lines
        RowLayout {
            id: line
            required property var modelData
            objectName: "physChecked:" + modelData.n
            width: root.room
            spacing: 10
            AcText { Layout.alignment: Qt.AlignTop; Layout.preferredWidth: 14; text: root.marks[line.modelData.kind]; font.weight: Font.Bold; color: root.ink(line.modelData.kind); Accessible.name: line.modelData.said }
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 2
                Flow {
                    Layout.fillWidth: true
                    Repeater {
                        model: [[line.modelData.before, false], [line.modelData.marked, true], [line.modelData.after, false]].filter(p => p[0] !== "")
                        AcText { required property var modelData; width: Math.min(implicitWidth, line.width - 24); wrapMode: Text.Wrap; textFormat: Text.PlainText; font.pixelSize: 14; font.underline: modelData[1]; color: modelData[1] ? Theme.error_ink : Theme.ink; text: modelData[0] }
                    }
                }
                AcText { Layout.fillWidth: true; visible: text !== ""; wrapMode: Text.WordWrap; textFormat: Text.PlainText; font.pixelSize: 12; color: Theme.secondary; text: line.modelData.why || (line.modelData.kind === "ok" ? "" : line.modelData.said) }
            }
        }
    }
    Column {
        objectName: "physPath"
        visible: root.v.steps.length > 1 && root.v.hint !== ""
        width: root.room
        spacing: 4
        Words { font.pixelSize: 12; text: "Los pasos del motor: " + root.v.done + " de " + root.v.steps.length + " hechos. Otro camino también vale." }
        Flow {
            width: parent.width
            spacing: 6
            Repeater {
                model: root.v.hint !== "" ? root.v.steps : []
                Rectangle {
                    id: chip
                    required property var modelData
                    width: Math.min(said.implicitWidth + 16, root.room)
                    height: 24
                    radius: 12
                    color: "transparent"
                    border.width: 1
                    border.color: modelData.next ? Theme.accent : Theme.hairline
                    AcText { id: said; anchors.centerIn: parent; width: Math.min(implicitWidth, chip.width - 16); elide: Text.ElideRight; font.pixelSize: 12; color: root.ink(chip.modelData.kind); text: root.marks[chip.modelData.kind] + " " + chip.modelData.name }
                }
            }
        }
    }
}
