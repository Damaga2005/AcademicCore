// SPDX-License-Identifier: MIT
// Ejercicios de un laboratorio (Matemáticas, Física): el motor los pone y los corrige; las pistas y la solución, cuando se piden.
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

RowLayout {
    id: root
    required property var ex                                // el puente: ``mathex``, ``physex`` o ``signalex``
    readonly property var v: ex.view
    readonly property bool wide: width >= 760
    spacing: 20
    Component.onCompleted: root.ex.start()
    Component.onDestruction: root.ex.leave()
    component Line: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13 }
    Column {
        visible: root.wide
        Layout.preferredWidth: 210
        Layout.alignment: Qt.AlignTop
        spacing: 2
        Repeater {
            model: root.wide ? root.v.topics : []
            AbstractButton {
                id: topic
                required property var modelData
                readonly property bool on: modelData.id === root.v.topic
                objectName: "drillTopic:" + modelData.id
                width: 210
                padding: 9
                text: modelData.text
                Accessible.checked: on
                Accessible.description: modelData.note
                onClicked: root.ex.pickTopic(modelData.id)
                Keys.onReturnPressed: clicked()
                HoverHandler { cursorShape: Qt.PointingHandCursor }
                contentItem: RowLayout {
                    AcText { Layout.fillWidth: true; text: topic.text; elide: Text.ElideRight; font.pixelSize: 13; font.weight: topic.on ? Font.DemiBold : Font.Normal; color: topic.on ? Theme.ink : Theme.secondary }
                    AcText { text: topic.modelData.note; font.pixelSize: 12; color: Theme.secondary }
                }
                background: Rectangle { radius: 8; color: topic.on ? Theme.accent_soft : topic.hovered ? Theme.card : "transparent"; border.width: topic.visualFocus ? 2 : 0; border.color: Theme.accent }
            }
        }
    }
    Column {
        id: page
        Layout.fillWidth: true
        Layout.alignment: Qt.AlignTop
        spacing: 14
        AcComboBox { visible: !root.wide; objectName: "drillPick"; width: Math.min(parent.width, 320); model: root.v.topics.map(t => t.text); currentIndex: root.v.topics.findIndex(t => t.id === root.v.topic); onActivated: index => root.ex.pickTopic(root.v.topics[index].id); Accessible.name: "Tema" }
        AcCard {
            id: sheet
            width: page.width
            readonly property real inside: width - 2 * Theme.card_x
            Flow {
                width: sheet.inside
                spacing: 12
                PickStrip { width: Math.min(sheet.inside, bar.implicitWidth); bar.small: true; bar.objectName: "drillLevel"; rows: root.v.levels; now: root.v.level; onChosen: id => root.ex.pickLevel(id) }
                AcText { height: 28; verticalAlignment: Text.AlignVCenter; font.pixelSize: 12; color: Theme.secondary; text: !root.v.ready ? "" : root.v.subject + (root.v.again ? " · otra vez, el número " : " · número ") + root.v.seed }
            }
            Line { visible: !root.v.ready && root.v.working; text: "Preparando el ejercicio…"; color: Theme.secondary }
            Line { objectName: "drillAsk"; visible: root.v.ready; text: root.v.ask ?? ""; font.pixelSize: 16 }
            MathText { objectName: "drillTex"; visible: root.v.ready && root.v.tex !== ""; width: sheet.inside; tex: root.v.tex ?? ""; size: 26 }
            Repeater {
                model: root.v.hints ?? []
                Row {
                    id: clue
                    required property string modelData
                    required property int index
                    width: sheet.inside
                    spacing: 8
                    AcText { id: number; text: "Pista " + (clue.index + 1); font.pixelSize: 13; font.weight: Font.DemiBold; color: Theme.accent_text }
                    AcText { width: clue.width - number.width - 8; wrapMode: Text.WordWrap; text: clue.modelData; font.pixelSize: 13 }
                }
            }
            Column {
                visible: root.v.ready
                width: sheet.inside
                spacing: 6
                AcText { text: "Tu respuesta"; font.pixelSize: 12; font.weight: Font.DemiBold }
                RowLayout {
                    width: parent.width
                    spacing: 8
                    TextField {
                        id: input
                        objectName: "drillInput"
                        Layout.fillWidth: true
                        implicitHeight: 38
                        padding: 8
                        color: Theme.ink
                        selectionColor: Theme.accent_soft
                        selectedTextColor: Theme.ink
                        placeholderText: root.v.write ?? ""
                        placeholderTextColor: Theme.tertiary
                        font.family: "monospace"
                        font.pixelSize: 15
                        selectByMouse: true
                        Accessible.name: "Tu respuesta"
                        Accessible.description: placeholderText
                        Component.onCompleted: text = root.ex.preview.text
                        onTextEdited: root.ex.typed(text)
                        onAccepted: { if (root.v.right) root.ex.next(); else root.ex.check() }
                        background: Rectangle { radius: 8; color: Theme.card; border.width: input.activeFocus ? 2 : 1; border.color: input.activeFocus ? Theme.accent : Theme.border_control }
                        Connections { target: root.ex; function onMoved() { input.text = "" } }
                    }
                    AcButton { objectName: "drillCheck"; text: root.v.right ? "Siguiente" : "Corregir"; kind: "primary"; enabled: !root.v.working; onClicked: { if (root.v.right) root.ex.next(); else root.ex.check(); input.forceActiveFocus() } }
                }
                Line { objectName: "drillRead"; visible: text !== ""; text: root.ex.preview.read ?? ""; font.pixelSize: 12; color: Theme.secondary }
                MathText { visible: root.ex.preview.tex !== "" && drawn; width: parent.width; tex: root.ex.preview.tex; size: 18; color: Theme.secondary }
            }
            WarnNote { objectName: "drillError"; visible: root.v.error !== ""; width: sheet.inside; text: root.v.error }
            Rectangle {
                objectName: "drillMark"
                visible: !!root.v.mark
                width: sheet.inside
                height: verdict.implicitHeight + 20
                radius: 10
                color: root.v.right ? Theme.accent_soft : Theme.warning_bg
                Column {
                    id: verdict
                    x: 12; y: 10
                    width: parent.width - 24
                    spacing: 3
                    Line { text: (root.v.right ? "✓ " : "✗ ") + (root.v.mark ? root.v.mark.title : ""); font.weight: Font.DemiBold; color: root.v.right ? Theme.accent_text : Theme.warning_ink; Accessible.role: Accessible.AlertMessage; Accessible.name: text }
                    Line { visible: text !== ""; text: root.v.mark ? root.v.mark.text : ""; color: root.v.right ? Theme.ink : Theme.warning_ink }
                }
            }
            Flow {
                visible: root.v.ready
                width: sheet.inside
                spacing: 8
                AcButton { objectName: "drillHint"; text: root.v.left > 0 ? "Pista (" + (root.v.left === 1 ? "queda 1" : "quedan " + root.v.left) + ")" : "No hay más pistas"; enabled: root.v.left > 0; onClicked: root.ex.hint() }
                AcButton { objectName: "drillReveal"; text: "Ver la solución"; enabled: !root.v.shown && !root.v.working; onClicked: root.ex.reveal() }
                AcButton { objectName: "drillNext"; visible: !root.v.right; text: "Otro ejercicio"; kind: "ghost"; onClicked: root.ex.next() }
                AcButton { objectName: "drillRetry"; visible: root.v.missed > 0; text: root.v.missed === 1 ? "Repetir el que fallaste" : "Repetir los que fallaste (" + root.v.missed + ")"; kind: "ghost"; onClicked: root.ex.retry() }
            }
            Line { visible: root.v.score !== ""; text: root.v.score + "."; font.pixelSize: 12; color: Theme.secondary }
        }
        AcCard {
            id: solution
            objectName: "drillSolution"
            visible: !!root.v.shown
            width: page.width
            readonly property real inside: width - 2 * Theme.card_x
            AcCardHead { width: solution.inside; title: "Solución" }
            Repeater { model: root.v.answer ?? []; MathText { required property var modelData; width: solution.inside; tex: modelData.tex; show: modelData.show; size: 22; strong: true } }
            Repeater {
                model: root.v.steps ?? []
                Column {
                    id: step
                    required property var modelData
                    required property int index
                    width: solution.inside
                    spacing: 5
                    Line { text: (step.index + 1) + ". " + step.modelData.title; font.weight: Font.DemiBold }
                    Repeater { model: step.modelData.lines; MathText { required property var modelData; visible: tex !== "" || show !== ""; x: 18; width: step.width - 18; tex: modelData.tex; show: modelData.show; size: 18 } }
                    Line { visible: text !== ""; x: 18; width: parent.width - 18; text: step.modelData.why; color: Theme.secondary }
                }
            }
            AcButton { objectName: "drillOpen"; visible: !!root.v.canOpen; text: root.v.openText; onClicked: root.ex.open() }
        }
    }
}
