// SPDX-License-Identifier: MIT
// El resultado, con su sello, lo que se ha supuesto y a dónde se puede mandar.
import QtQuick
import QtQuick.Layouts

AcCard {
    id: root
    readonly property var v: maths.view
    readonly property real inside: width - 2 * Theme.card_x
    readonly property bool one: (root.v.rows ?? []).length === 1
    objectName: "mathResult"
    AcCardHead { width: root.inside; title: "Resultado" }
    AcText { objectName: "mathAsked"; visible: text !== ""; width: root.inside; wrapMode: Text.WordWrap; text: root.v.asked ?? ""; font.pixelSize: 13; color: Theme.secondary }
    Column {
        width: root.inside
        spacing: root.one ? 0 : 10
        Repeater {
            model: root.v.rows ?? []
            GridLayout {
                id: row
                required property var modelData
                readonly property bool narrow: root.inside < 480
                width: root.inside
                columns: narrow ? 1 : 2
                columnSpacing: 14; rowSpacing: 2
                AcText { visible: row.modelData.label !== ""; Layout.preferredWidth: row.narrow ? row.width : Math.min(220, row.width * 0.32); Layout.alignment: Qt.AlignVCenter; wrapMode: Text.WordWrap; text: row.modelData.label; font.pixelSize: 13; color: Theme.secondary }
                MathText { Layout.fillWidth: true; Layout.columnSpan: row.modelData.label === "" ? row.columns : 1; tex: row.modelData.tex; show: row.modelData.show; size: root.one ? 26 : 19; strong: root.one }
            }
        }
        AcText { objectName: "mathRead"; visible: (root.v.read ?? "") !== ""; width: parent.width; topPadding: 6; wrapMode: Text.WordWrap; text: (root.v.read ?? "") + "."; font.pixelSize: 13; color: Theme.secondary }
        AcText { visible: (root.v.approx ?? "") !== ""; width: parent.width; topPadding: 6; wrapMode: Text.WrapAnywhere; text: "≈ " + root.v.approx; font.pixelSize: 15; color: Theme.secondary }
    }
    Column {
        width: root.inside
        spacing: 3
        AcText { objectName: "mathSeal"; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; font.weight: Font.DemiBold; text: root.v.seal ? (root.v.seal.id === "ok" ? "✓ " : root.v.seal.id === "warn" ? "≈ " : "✗ ") + root.v.seal.name : ""; color: !root.v.seal || root.v.seal.id === "ok" ? Theme.accent_text : root.v.seal.id === "warn" ? Theme.warning_ink : Theme.error_ink }
        AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.secondary; text: root.v.seal ? root.v.seal.why + (root.v.seal.how ? ": " + root.v.seal.how : "") + "." : "" }
    }
    Repeater { model: root.v.notes ?? []; AcText { required property string modelData; objectName: "mathNote"; width: root.inside; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary; text: "Ten en cuenta: " + modelData } }
    Column {
        visible: (root.v.hypotheses ?? []).length > 0
        width: root.inside
        spacing: 4
        AcText { text: "Se supone que"; font.pixelSize: 12; font.weight: Font.DemiBold; color: Theme.secondary }
        Repeater {
            model: root.v.hypotheses ?? []
            AcText { required property var modelData; width: root.inside; wrapMode: Text.WordWrap; font.pixelSize: 13; text: (modelData.ok ? "✓ " : "✗ ") + modelData.text + (modelData.verdict ? ": " + modelData.verdict : ""); color: modelData.ok ? Theme.ink : Theme.warning_ink }
        }
    }
    Flow {
        width: root.inside
        spacing: 6
        AcButton { id: copy; property bool done: false; objectName: "mathCopy"; small: true; text: done ? "Copiado" : "Copiar"; onClicked: { done = maths.copy(); wait.restart() } Timer { id: wait; interval: 1600; onTriggered: copy.done = false } }
        NoteButton { source: "maths" }
        SaveProjectButton { lab: "maths"; titleText: root.v.asked ?? "Resultado de Matemáticas"; bodyText: (root.v.rows ?? []).map(r => (r.label ? r.label + ": " : "") + (r.show || r.tex)).join("\n") }
        AcText { visible: (root.v.send ?? []).length > 0; text: "Seguir con él:"; height: 26; leftPadding: 6; verticalAlignment: Text.AlignVCenter; font.pixelSize: 12; color: Theme.secondary }
        Repeater { model: root.v.send ?? []; ToggleChip { required property var modelData; objectName: "mathSend:" + modelData.id; text: modelData.text; topPadding: 4; bottomPadding: 4; onClicked: maths.send(modelData.id) } }
    }
    AcText { visible: text !== ""; width: root.inside; wrapMode: Text.WordWrap; text: root.v.conventions ?? ""; font.pixelSize: 11; color: Theme.tertiary }
}
