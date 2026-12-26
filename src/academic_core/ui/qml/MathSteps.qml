// SPDX-License-Identifier: MIT
// Los pasos: la lista a la izquierda y el que se mira a la derecha, o todos seguidos.
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

AcCard {
    id: root
    readonly property var s: maths.steps
    readonly property real inside: width - 2 * Theme.card_x
    readonly property bool wide: inside >= 700
    readonly property bool last: s.at >= s.total - 1
    objectName: "mathSteps"
    Timer { id: play; interval: 2600; repeat: true; running: false; onTriggered: { maths.go(root.s.at + 1); if (root.last) stop() } }
    onVisibleChanged: if (!visible) play.stop()
    component Words: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13 }
    component Body: Column {
        id: body
        property var step
        property real size: 20
        spacing: 10
        Words { visible: !!body.step && body.step.beforeShow !== ""; text: body.step ? "Antes: " + body.step.beforeShow : ""; color: Theme.secondary }
        MathText { visible: !!body.step && (body.step.tex !== "" || body.step.afterShow !== ""); width: parent.width; tex: body.step ? body.step.tex : ""; show: body.step ? body.step.afterShow : ""; size: body.size }
        Words { visible: !!body.step && body.step.verdict !== ""; text: body.step ? body.step.verdict : "" }
        Words { visible: !!body.step && body.step.whyShow !== ""; text: body.step ? body.step.whyShow : ""; color: Theme.secondary }
        Words { visible: !!body.step && body.step.conditions !== ""; text: body.step ? "Vale si " + body.step.conditions : ""; color: Theme.secondary }
        Column {
            visible: !!body.step && body.step.others.length > 0
            width: parent.width
            spacing: 3
            AcText { text: "Otros caminos"; font.pixelSize: 12; font.weight: Font.DemiBold; color: Theme.secondary }
            Repeater { model: body.step ? body.step.others : []; AcText { required property var modelData; width: body.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.secondary; text: modelData.name + (modelData.why ? ": " + modelData.why : "") } }
        }
    }
    AcCardHead { width: root.inside; title: "Paso a paso"; note: root.s.total === 1 ? "1 paso" : root.s.total + " pasos" }
    Flow {
        width: root.inside
        spacing: 12
        PickStrip { width: Math.min(root.inside, bar.implicitWidth); bar.small: true; bar.objectName: "mathLevel"; rows: root.s.levels; now: root.s.level; onChosen: id => maths.pickLevel(id) }
        ToggleChip { objectName: "mathWhole"; text: "Todos seguidos"; on: root.s.whole; topPadding: 4; bottomPadding: 4; onClicked: { play.stop(); maths.whole(!root.s.whole) } }
        ToggleChip { objectName: "mathDiscover"; text: "Ir descubriendo"; on: root.s.discover; topPadding: 4; bottomPadding: 4; onClicked: { play.stop(); maths.discover(!root.s.discover) } }
        AcButton { id: copy; property bool done: false; objectName: "mathCopySteps"; small: true; text: done ? "Copiados" : "Copiar los pasos"; onClicked: { done = maths.copySteps(); wait.restart() } Timer { id: wait; interval: 1600; onTriggered: copy.done = false } }
        FilmButton { key: "film:maths"; source: "maths"; bridge: films }
    }
    Column {
        visible: root.s.whole
        width: root.inside
        spacing: 18
        Repeater {
            model: root.s.whole ? root.s.rows : []
            Column {
                id: item
                required property var modelData
                width: root.inside
                spacing: 6
                AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 14; font.weight: Font.DemiBold; text: item.modelData.n + ". " + item.modelData.titleShow }
                Body { x: 18; width: parent.width - 18; step: item.modelData; size: 18 }
            }
        }
    }
    RowLayout {
        visible: !root.s.whole
        width: root.inside
        spacing: 20
        Column {
            visible: root.wide
            Layout.preferredWidth: 270
            Layout.alignment: Qt.AlignTop
            spacing: 2
            Repeater {
                model: root.wide && !root.s.whole ? root.s.rows : []
                AbstractButton {
                    id: stop
                    required property var modelData
                    required property int index
                    readonly property bool on: index === root.s.at
                    objectName: "mathStep:" + index
                    width: 270
                    padding: 8
                    text: modelData.n + ". " + modelData.title
                    Accessible.checked: on
                    onClicked: { play.stop(); maths.go(index) }
                    Keys.onReturnPressed: clicked()
                    HoverHandler { cursorShape: Qt.PointingHandCursor }
                    contentItem: AcText { text: stop.modelData.n + ". " + stop.modelData.titleShow; font.pixelSize: 13; font.weight: stop.on ? Font.DemiBold : Font.Normal; color: stop.on ? Theme.ink : Theme.secondary; wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight }
                    background: Rectangle { radius: 8; color: stop.on ? Theme.accent_soft : stop.hovered ? Theme.ground : "transparent"; border.width: stop.visualFocus ? 2 : 0; border.color: Theme.accent }
                }
            }
        }
        FocusScope {
            id: focus
            objectName: "mathFocus"
            Layout.fillWidth: true
            Layout.alignment: Qt.AlignTop
            implicitHeight: shown.implicitHeight
            activeFocusOnTab: true
            Accessible.role: Accessible.Grouping
            Accessible.name: "Paso " + (root.s.at + 1) + " de " + root.s.total
            Keys.onLeftPressed: maths.go(root.s.at - 1)
            Keys.onRightPressed: maths.go(root.s.at + 1)
            Keys.onPressed: event => { if (event.key === Qt.Key_Home) { maths.go(0); event.accepted = true } else if (event.key === Qt.Key_End) { maths.go(root.s.total - 1); event.accepted = true } }
            Rectangle { anchors.fill: parent; anchors.margins: -6; radius: 8; color: "transparent"; border.color: Theme.accent; border.width: focus.activeFocus && !back.activeFocus && !next.activeFocus && !run.activeFocus ? 2 : 0 }
            Column {
                id: shown
                width: parent.width
                spacing: 12
                AcText { text: "Paso " + (root.s.at + 1) + " de " + root.s.total; font.pixelSize: 12; color: Theme.secondary }
                AcText { objectName: "mathStepTitle"; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 16; font.weight: Font.DemiBold; text: root.s.now ? root.s.now.titleShow : "" }
                Body { width: parent.width; step: root.s.now; size: 24 }
                Flow {
                    width: parent.width
                    spacing: 8
                    AcButton { id: back; small: true; objectName: "mathBack"; text: "‹ Anterior"; enabled: root.s.at > 0; onClicked: { play.stop(); maths.go(root.s.at - 1) } }
                    AcButton { id: run; small: true; objectName: "mathPlay"; text: play.running ? "Parar" : "Reproducir"; enabled: root.s.total > 1; onClicked: { if (play.running) { play.stop(); return } if (root.last) maths.go(0); play.start() } }
                    AcButton { id: next; small: true; objectName: "mathNext"; text: "Siguiente ›"; enabled: !root.last; onClicked: { play.stop(); maths.go(root.s.at + 1) } }
                }
            }
        }
    }
}
