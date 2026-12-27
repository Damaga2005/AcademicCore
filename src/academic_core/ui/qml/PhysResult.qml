// SPDX-License-Identifier: MIT
// El resultado: lo principal arriba, si está comprobado, y debajo el desarrollo, todas las magnitudes, lo supuesto, la gráfica y el informe.
import QtQuick
import QtQuick.Layouts

AcCard {
    id: root
    readonly property var v: physics.view
    readonly property real inside: width - 2 * Theme.card_x
    objectName: "physResult"
    component Words: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13 }
    component Line: GridLayout {
        id: line
        property var row
        readonly property bool narrow: width < 420
        columns: narrow ? 1 : 2
        columnSpacing: 14; rowSpacing: 1
        AcText { Layout.preferredWidth: line.narrow ? line.width : line.width * 0.46; Layout.maximumWidth: line.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary; text: line.row.name + (line.row.symbol ? " " + line.row.symbol : "") }
        AcText { Layout.fillWidth: true; wrapMode: Text.WordWrap; font.pixelSize: 14; font.weight: line.row.given ? Font.Normal : Font.DemiBold; text: line.row.text + (line.row.unit && line.row.text !== "no existe" ? (line.row.unit === "°" ? "" : " ") + line.row.unit : "") }
    }
    GridLayout {
        width: root.inside
        columns: root.inside < 460 ? 1 : 4                  // en el móvil los botones no caben al lado
        AcText { Layout.fillWidth: true; text: "Resultado"; font.pixelSize: 15; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
        AcButton { id: copy; property bool done: false; objectName: "physCopy"; small: true; text: done ? "Copiado" : "Copiar informe"; onClicked: { done = physics.copy(); wait.restart() } Timer { id: wait; interval: 1600; onTriggered: copy.done = false } }
        NoteButton { source: "physics" }
        SaveProjectButton { lab: "physics"; titleText: root.v.title ?? "Cálculo de Física"; bodyText: root.v.report ?? "" }
    }
    SimKpis { objectName: "physKpis"; visible: rows.length > 0; width: root.inside; rows: root.v.kpis ?? [] }
    Repeater { model: root.v.main ?? []; Line { required property var modelData; width: root.inside; row: modelData } }
    Column {
        width: root.inside
        spacing: 3
        AcText { objectName: "physSeal"; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; font.weight: Font.DemiBold; text: root.v.seal ? (root.v.seal.id === "ok" ? "✓ " : root.v.seal.id === "warn" ? "≈ " : "✗ ") + root.v.seal.name : ""; color: !root.v.seal || root.v.seal.id === "ok" ? Theme.accent_text : root.v.seal.id === "warn" ? Theme.warning_ink : Theme.error_ink }
        AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.secondary; text: root.v.seal ? root.v.seal.why + "." : "" }
    }
    Repeater { model: (root.v.doubts ?? []).concat(root.v.warnings ?? []); WarnNote { required property string modelData; objectName: "physWarning"; width: root.inside; text: modelData } }
    AcScene3D { objectName: "physSpace"; visible: !!physics.space; width: root.inside; height: 340; figure: physics.space }
    PhysSketch { objectName: "physSketch"; visible: !!physics.sketch; width: root.inside; height: Math.min(380, Math.max(250, width * 0.62)); drawing: physics.sketch }
    Repeater { model: physics.sketchNotes; Words { required property string modelData; width: root.inside; font.pixelSize: 12; color: Theme.secondary; text: modelData } }
    PickStrip { width: root.inside; bar.objectName: "physTabs"; bar.small: true; rows: root.v.tabs; now: root.v.tab; onChosen: id => physics.show(id) }
    Column {
        objectName: "physSteps"
        visible: root.v.tab === "steps"
        width: root.inside
        spacing: 18
        Repeater {
            model: root.v.tab === "steps" ? root.v.steps ?? [] : []
            Column {
                id: step
                required property var modelData
                required property int index
                width: root.inside
                spacing: 8
                Words { text: ((root.v.steps ?? []).length > 1 ? (step.index + 1) + ". " : "") + step.modelData.title; font.pixelSize: 14; font.weight: Font.DemiBold }
                Words { visible: step.modelData.why !== ""; text: step.modelData.why; color: Theme.secondary }
                Words { visible: step.modelData.before !== "" && step.modelData.lines.length === 0; text: "Con: " + step.modelData.before; color: Theme.secondary }
                Repeater { model: step.modelData.lines; MathText { required property string modelData; objectName: "physLine"; width: step.width; tex: modelData; size: 18 } }
                Words { visible: step.modelData.after !== "" && step.modelData.lines.length === 0; text: "Sale: " + step.modelData.after }
                Words { visible: step.modelData.conditions !== ""; text: "Vale si " + step.modelData.conditions; color: Theme.secondary }
            }
        }
    }
    Column {
        objectName: "physRows"
        visible: root.v.tab === "all"
        width: root.inside
        spacing: 8
        Repeater { model: root.v.tab === "all" ? root.v.rows ?? [] : []; Line { required property var modelData; width: root.inside; row: modelData } }
    }
    Column {
        objectName: "physHypotheses"
        visible: root.v.tab === "assume"
        width: root.inside
        spacing: 6
        Words { visible: (root.v.hypotheses ?? []).length === 0; text: "El motor no declara ninguna suposición para este cálculo."; color: Theme.secondary }
        Repeater {
            model: root.v.tab === "assume" ? root.v.hypotheses ?? [] : []
            Words { required property var modelData; width: root.inside; text: (modelData.level === "ok" ? "✓ " : modelData.level === "warn" ? "≈ " : "✗ ") + modelData.text + (modelData.said ? ": " + modelData.said : ""); color: modelData.level === "ok" ? Theme.ink : modelData.level === "warn" ? Theme.warning_ink : Theme.error_ink }
        }
        Words { visible: !!root.v.seal; topPadding: 6; color: Theme.secondary; text: root.v.seal ? "Comprobación: " + root.v.seal.method + (root.v.seal.detail ? " (" + root.v.seal.detail + ")" : "") : "" }
    }
    Column {
        visible: root.v.tab === "plot"
        width: root.inside
        spacing: 8
        AcPlot { objectName: "physPlot"; visible: root.v.tab === "plot" && !!physics.plot; width: root.inside; height: root.inside > 600 ? 340 : 280; figure: physics.plot }
        Words { text: physics.plotAbout; font.pixelSize: 12; color: Theme.secondary }
    }
    Rectangle {
        visible: root.v.tab === "report"
        width: root.inside
        height: paper.implicitHeight + 24
        radius: 10
        color: Theme.ground
        TextEdit { id: paper; objectName: "physReport"; x: 12; y: 12; width: parent.width - 24; readOnly: true; selectByMouse: true; wrapMode: TextEdit.WrapAtWordBoundaryOrAnywhere; text: root.v.report ?? ""; font.family: Theme.font; font.pixelSize: 13; color: Theme.ink; selectionColor: Theme.accent_soft; selectedTextColor: Theme.ink; Accessible.name: "Informe" }
    }
}
