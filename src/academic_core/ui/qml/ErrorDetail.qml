// SPDX-License-Identifier: MIT
// El fallo elegido: qué pusiste, qué era, dónde te separaste, y rehacerlo.
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

ColumnLayout {
    id: root
    objectName: "errorDetail"
    readonly property var mistake: notebook.detail
    readonly property bool some: mistake.key !== undefined
    readonly property bool hidden: notebook.covered
    spacing: 18

    component Small: AcText { font.pixelSize: 12; font.weight: Font.DemiBold; color: Theme.secondary }
    component Label: AcText { font.pixelSize: 11; font.weight: Font.DemiBold; font.capitalization: Font.AllUppercase; font.letterSpacing: 0.55; color: Theme.tertiary }

    AcCard {
        visible: !root.some
        Layout.fillWidth: true
        AcText { width: parent.width; text: notebook.filter === 0 ? "Nada que repasar hoy con estos filtros." : "Elige un fallo de la lista."; color: Theme.tertiary; wrapMode: Text.WordWrap }
    }

    AcCard {
        visible: root.some
        Layout.fillWidth: true
        RowLayout {
            width: parent.width
            spacing: 10
            AcPill { text: root.mistake.state ?? ""; tone: root.mistake.tone ?? "" }
            AcText { Layout.fillWidth: true; text: root.mistake.subject ?? ""; font.pixelSize: 12; color: Theme.secondary; elide: Text.ElideRight }
            AcText { text: root.mistake.origin ?? ""; font.pixelSize: 12; color: Theme.tertiary }
        }
        Label { width: parent.width; text: root.mistake.place ?? ""; wrapMode: Text.WordWrap }
        AcText { objectName: "ask"; width: parent.width; text: root.mistake.ask ?? ""; textFormat: Text.PlainText; font.pixelSize: 16; lineHeight: 1.25; wrapMode: Text.Wrap }
        Flow {
            visible: (root.mistake.data ?? []).length > 0
            width: parent.width
            spacing: 6
            Repeater { model: root.mistake.data ?? []; AcTag { required property string modelData; text: modelData } }
        }
        AcText { objectName: "words"; visible: text !== ""; width: parent.width; text: root.mistake.words ?? ""; font.pixelSize: 13; color: Theme.secondary; wrapMode: Text.Wrap }
        Loader { objectName: "figure"; visible: active; active: root.mistake.box?.items !== undefined; width: parent.width; sourceComponent: SimSheet { box: root.mistake.box; most: 190 } }
        GridLayout {
            width: parent.width
            columns: width >= 300 ? 2 : 1
            columnSpacing: 14; rowSpacing: 14
            component Answer: Rectangle {
                id: box
                property string heading
                property string value
                property bool good
                Layout.fillWidth: true; Layout.preferredWidth: 1; Layout.fillHeight: true
                implicitHeight: inside.implicitHeight + 24
                radius: 10
                color: good ? Theme.success_bg : Theme.error_bg
                border.width: Theme.contrast === "high" ? 1 : 0
                border.color: Theme.ink
                Column {
                    id: inside
                    x: 14; y: 12
                    width: parent.width - 28
                    spacing: 4
                    Label { width: parent.width; text: box.heading; color: Theme.secondary; wrapMode: Text.WordWrap }
                    AcText { width: parent.width; text: box.value; textFormat: Text.PlainText; font.pixelSize: 18; font.weight: Font.DemiBold; font.strikeout: !box.good; color: box.good ? Theme.success_ink : Theme.error_ink; wrapMode: Text.Wrap }
                }
            }
            Answer { objectName: "given"; heading: "Tu respuesta"; value: root.mistake.given ?? "" }
            Answer { objectName: "correct"; good: true; heading: "Correcta · " + (root.mistake.correctFrom ?? ""); value: root.hidden ? "tapada" : root.mistake.correct ?? "" }
        }
        Rectangle {
            visible: !root.hidden
            width: parent.width
            height: step.implicitHeight + 24
            radius: 10
            color: root.mistake.known ? Theme.warning_bg : Theme.ground
            border.width: Theme.contrast === "high" ? 1 : 0
            border.color: Theme.ink
            Rectangle { visible: root.mistake.known ?? false; width: 3; height: parent.height; color: Theme.warning_ink }
            Column {
                id: step
                x: 14; y: 12
                width: parent.width - 28
                spacing: 4
                Label { text: "Dónde te separaste"; color: Theme.secondary }
                AcText { objectName: "where"; width: parent.width; text: root.mistake.where ?? ""; textFormat: Text.PlainText; font.pixelSize: 14; lineHeight: 1.25; color: root.mistake.known ? Theme.ink : Theme.tertiary; wrapMode: Text.WordWrap }
                Label { visible: method.count > 0; topPadding: 6; text: "Las cuentas"; color: Theme.secondary }
                Repeater { id: method; model: root.mistake.method ?? []; AcText { required property string modelData; objectName: "method"; width: step.width; text: modelData; textFormat: Text.PlainText; font.pixelSize: 13; color: Theme.secondary; wrapMode: Text.Wrap } }
            }
        }
        Flow {
            width: parent.width
            spacing: 16
            AcText {
                objectName: "reason"
                visible: !root.hidden
                width: Math.min(implicitWidth, parent.width)
                textFormat: Text.StyledText  // el motivo es un código de una lista cerrada
                text: "Motivo del corrector <b>" + (root.mistake.reason ?? "") + "</b>" + (root.mistake.reasonText ? " · " + root.mistake.reasonText : "")
                font.pixelSize: 12; color: Theme.tertiary; wrapMode: Text.WordWrap
            }
            Row { visible: !root.hidden; spacing: 5; AcText { text: "Tipo"; font.pixelSize: 12; color: Theme.tertiary } Small { text: root.mistake.type ?? "" } }
            Row { spacing: 5; AcText { text: "Concepto"; font.pixelSize: 12; color: Theme.tertiary } AcLink { objectName: "concept"; size: 12; text: root.mistake.concept ?? ""; Accessible.name: "Dominio de " + text; onClicked: nav.go("learn/mastery") } }
            Row { visible: (root.mistake.project ?? "") !== ""; spacing: 5; AcText { text: "Proyecto"; font.pixelSize: 12; color: Theme.tertiary } AcLink { objectName: "project"; size: 12; text: root.mistake.projectName ?? ""; onClicked: nav.openProject(root.mistake.project) } }
            AcLink { objectName: "cover"; size: 12; text: root.hidden ? "Destapar la solución" : "Tapar la solución"; onClicked: notebook.cover(!root.hidden) }
        }
    }

    AcCard {
        id: again
        visible: root.some
        Layout.fillWidth: true
        readonly property var redo: notebook.redo
        readonly property bool blank: redo.kind === "none"
        Flow {
            width: parent.width
            spacing: 10
            AcText { text: "Rehacer"; font.pixelSize: 15; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
            AcText { objectName: "progress"; width: Math.min(implicitWidth, parent.width); topPadding: 3; text: root.mistake.progress ?? ""; font.pixelSize: 12; color: Theme.tertiary; wrapMode: Text.WordWrap }
        }
        AcText { visible: again.blank; width: parent.width; text: again.redo.note ?? ""; color: Theme.secondary; wrapMode: Text.WordWrap }
        AcSegmented {
            objectName: "choice"
            visible: again.redo.inline ?? false
            room: again.width - 40
            controlled: true
            model: visible ? again.redo.options.map(o => o.name) : []
            currentIndex: again.redo.chosen && again.redo.chosen.length ? again.redo.chosen[0] : -1
            onPicked: index => notebook.choose(index)
        }
        Repeater {
            model: again.redo.inline ? 0 : (again.redo.options ?? []).length
            AcCheckBox {
                required property int index
                readonly property var option: again.redo.options[index] ?? {name: "", on: false}
                objectName: "option"
                width: parent.width
                text: option.name
                checked: option.on
                onClicked: { notebook.choose(index); checked = Qt.binding(() => option.on) }
                contentItem: AcText { leftPadding: 26; text: parent.text; textFormat: Text.PlainText; wrapMode: Text.Wrap }
            }
        }
        Repeater {
            model: (again.redo.fields ?? []).length
            Flow {
                id: slot
                required property int index
                readonly property var entry: again.redo.fields[index] ?? {name: "", label: "", value: "", hint: "", unit: ""}
                width: parent.width
                spacing: 8
                AcText { height: 34; verticalAlignment: Text.AlignVCenter; text: slot.entry.label + " ="; font.weight: Font.DemiBold }
                LiveField {
                    objectName: "answer"
                    width: Math.min(260, slot.width)
                    name: slot.entry.label
                    value: slot.entry.value
                    placeholderText: slot.entry.hint
                    onTyped: text => notebook.write(slot.entry.name, text)
                    Keys.onReturnPressed: notebook.check()
                }
                AcText { visible: slot.entry.unit !== ""; height: 34; verticalAlignment: Text.AlignVCenter; text: "las unidades cuentan"; font.pixelSize: 12; color: Theme.tertiary }
            }
        }
        Flow {
            width: parent.width
            spacing: 8
            AcButton { objectName: "check"; visible: !again.blank; text: "Comprobar"; kind: "primary"; onClicked: notebook.check() }
            AcButton { objectName: "saveExercise"; visible: root.mistake.savable ?? false; text: "Guardar el ejercicio…"; onClicked: notebook.saveExercise() }
            AcButton { objectName: "openSource"; text: root.mistake.opens ?? ""; onClicked: nav.go(root.mistake.route) }
            AcButton { objectName: "known"; visible: !(root.mistake.done ?? false); text: "Ya lo entiendo"; kind: "ghost"; onClicked: notebook.markKnown() }
            AcButton { objectName: "unknown"; visible: root.mistake.byHand ?? false; text: "Volver a repasarlo"; kind: "ghost"; onClicked: notebook.unmarkKnown() }
            AcText { visible: root.mistake.byHand ?? false; height: 33; verticalAlignment: Text.AlignVCenter; text: "marcado por ti"; font.pixelSize: 12; color: Theme.tertiary }
        }
        Rectangle {
            id: verdict
            objectName: "verdict"
            readonly property var outcome: notebook.result
            readonly property var pair: ({ok: [Theme.success_bg, Theme.success_ink], bad: [Theme.error_bg, Theme.error_ink]})[outcome.tone] ?? [Theme.warning_bg, Theme.warning_ink]
            visible: outcome.text !== undefined
            width: parent.width
            height: said.implicitHeight + 20
            radius: 10
            color: pair[0]
            border.width: Theme.contrast === "high" ? 1 : 0
            border.color: pair[1]
            AcText { id: said; objectName: "verdictText"; x: 12; y: 10; width: parent.width - 24; text: (({ok: "✓ ", bad: "✕ "})[verdict.outcome.tone] ?? "") + (verdict.outcome.text ?? ""); textFormat: Text.PlainText; font.pixelSize: 13; font.weight: Font.Medium; color: verdict.pair[1]; wrapMode: Text.WordWrap; Accessible.role: Accessible.AlertMessage; Accessible.name: text }
        }
    }
}
