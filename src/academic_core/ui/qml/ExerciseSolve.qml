// SPDX-License-Identifier: MIT
// UI-6: un ejercicio abierto. Datos de `drill`; medidas de la maqueta (V['exercises/do']).
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

PageFlick {
    id: root
    readonly property var sheet: drill.sheet
    readonly property bool some: sheet.key !== undefined
    readonly property bool roomy: width >= 860
    readonly property var outcome: drill.result
    readonly property bool checkable: some && drill.form.kind !== "none"
    onSheetChanged: if (page.key !== (sheet.key ?? "")) { page.key = sheet.key ?? ""; contentY = 0 }
    QtObject { id: page; property string key: "" }

    AcToast { id: toast }
    Connections { target: drill; function onSaid(text) { toast.show(text) } }
    component Small: AcText { font.pixelSize: 13; color: Theme.secondary; wrapMode: Text.WordWrap }
    component Go: AbstractButton {
        id: go
        width: parent.width
        topPadding: 7; bottomPadding: 7
        Keys.onReturnPressed: clicked()
        HoverHandler { cursorShape: Qt.PointingHandCursor }
        contentItem: RowLayout { AcText { Layout.fillWidth: true; text: go.text; font.pixelSize: 13; elide: Text.ElideRight; color: go.hovered ? Theme.accent_text : Theme.ink } AcText { text: "›"; color: Theme.tertiary } }
        background: Rectangle { color: "transparent"; radius: 6; border.width: go.visualFocus ? 2 : 0; border.color: Theme.accent }
    }

    AcCard {
        objectName: "nothing"
        visible: !root.some
        width: parent.width
        AcText { width: parent.width; text: drill.errorMessage !== "" ? drill.errorMessage + " " + drill.errorAction : "No hay ningún ejercicio abierto."; wrapMode: Text.WordWrap }
        AcButton { text: "Ver los ejercicios"; onClicked: nav.go("practice/exercises") }
    }

    AcLink { objectName: "backTo"; visible: root.some; text: "‹ " + (root.sheet.back ?? ""); onClicked: nav.go("practice/exercises") }
    Item { width: 1; height: 6 }
    GridLayout {
        visible: root.some
        width: parent.width
        columns: root.roomy ? 2 : 1
        columnSpacing: 20; rowSpacing: 10
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 8
            AcText { objectName: "title"; Layout.fillWidth: true; text: root.sheet.title ?? ""; textFormat: Text.PlainText; font.pixelSize: 24; font.weight: Font.Bold; wrapMode: Text.Wrap; maximumLineCount: 3; elide: Text.ElideRight; Accessible.role: Accessible.Heading; Accessible.name: text }
            Flow {
                Layout.fillWidth: true
                spacing: 8
                AcTag { text: root.sheet.topic ? "tema " + root.sheet.topic : "sin tema"; tone: root.sheet.topic ? "accent" : "warn" }
                AcText { visible: text !== ""; width: Math.min(implicitWidth, parent.width); text: root.sheet.concept ?? ""; font.pixelSize: 12; color: Theme.tertiary; elide: Text.ElideRight }
                AcTag { limit: Math.min(260, parent.width); text: root.sheet.origin ?? "" }
                AcTag { text: root.sheet.points ?? "" }
                DifficultyDots { topPadding: 5; level: root.sheet.level ?? 0 }
                AcText { text: root.sheet.note ?? ""; font.pixelSize: 12; color: Theme.tertiary }
                AcLink { objectName: "file"; size: 12; text: "Cambiar tema"; onClicked: filing.open() }
                AcLink { objectName: "removeIt"; visible: root.sheet.made ?? false; size: 12; text: "Quitar"; Accessible.name: "Quitar este ejercicio"; onClicked: removing.open() }
            }
        }
        Flow {
            Layout.alignment: root.roomy ? Qt.AlignRight | Qt.AlignTop : Qt.AlignLeft
            Layout.fillWidth: !root.roomy
            spacing: 8
            AcButton { objectName: "review"; text: root.sheet.review ? "↻ En repaso" : "↻ Para repasar"; onClicked: drill.toggleReview() }
            AcButton { objectName: "tool"; visible: (root.sheet.toolName ?? "") !== ""; text: "Abrir " + (root.sheet.toolName ?? ""); onClicked: nav.go(root.sheet.toolRoute) }
        }
    }
    Item { width: 1; height: 16 }

    GridLayout {
        visible: root.some
        width: parent.width
        columns: root.roomy ? 2 : 1
        columnSpacing: 20; rowSpacing: 16
        ColumnLayout {
            Layout.fillWidth: true; Layout.alignment: Qt.AlignTop
            spacing: 16
            AcCard {
                Layout.fillWidth: true
                AcText { objectName: "statement"; width: parent.width; text: root.sheet.text ?? ""; textFormat: Text.PlainText; font.pixelSize: 15; lineHeight: 1.35; wrapMode: Text.Wrap }
                Flow { visible: (root.sheet.data ?? []).length > 0; width: parent.width; spacing: 6; Repeater { model: root.sheet.data ?? []; AcTag { required property string modelData; text: modelData } } }
                Loader { objectName: "figure"; visible: active; active: drill.figure.box !== undefined; width: parent.width; sourceComponent: SimSheet { box: drill.figure.box; most: 320 } }
                Small { objectName: "figureNote"; visible: text !== ""; width: parent.width; text: drill.figure.note ?? "" }
                AnswerFields {
                    width: parent.width
                    form: drill.form
                    onWrote: (name, text) => drill.write(name, text)
                    onChose: index => drill.choose(index)
                    onEntered: drill.check()
                }
                Flow {
                    width: parent.width
                    spacing: 8
                    AcButton { objectName: "check"; visible: root.checkable; text: "Comprobar"; kind: "primary"; onClicked: drill.check() }
                    AcButton { objectName: "hint"; visible: drill.hints.length < (root.sheet.hints ?? 0); text: "Pista " + (drill.hints.length + 1) + " de " + (root.sheet.hints ?? 0); onClicked: drill.hint() }
                    AcLink { objectName: "showSolution"; visible: drill.hasSolution && drill.solution.lines === undefined; height: 33; text: root.checkable ? "No sé hacerlo · ver la solución" : "Ver la solución"; onClicked: drill.showSolution() }
                }
                Repeater {
                    model: drill.hints
                    Rectangle {
                        required property string modelData
                        required property int index
                        objectName: "hintText"
                        width: parent.width
                        height: tip.implicitHeight + 18
                        radius: 8
                        color: Theme.warning_bg
                        border.width: Theme.contrast === "high" ? 1 : 0
                        border.color: Theme.warning_ink
                        AcText { id: tip; x: 12; y: 9; width: parent.width - 24; text: "Pista " + (parent.index + 1) + " · " + parent.modelData; textFormat: Text.PlainText; font.pixelSize: 13; color: Theme.warning_ink; wrapMode: Text.Wrap }
                    }
                }
            }
            AcCard {
                objectName: "solution"
                visible: drill.solution.lines !== undefined
                Layout.fillWidth: true
                AcCardHead { width: parent.width; title: "Solución"; note: (drill.solution.lines ?? []).length > 0 ? drill.solution.source : "" }
                Repeater {
                    model: drill.solution.lines ?? []
                    RowLayout {
                        id: step
                        required property string modelData
                        required property int index
                        width: parent.width
                        spacing: 10
                        Rectangle { visible: (drill.solution.lines ?? []).length > 1; Layout.alignment: Qt.AlignTop; implicitWidth: 22; implicitHeight: 22; radius: 6; color: Theme.ground; AcText { anchors.centerIn: parent; text: step.index + 1; font.pixelSize: 12; font.weight: Font.Bold; color: Theme.secondary } }
                        AcText { objectName: "step"; Layout.fillWidth: true; text: step.modelData; textFormat: Text.PlainText; font.family: "monospace"; font.pixelSize: 13; wrapMode: Text.Wrap }
                    }
                }
                AcButton { objectName: "solutionFile"; visible: (drill.solution.file ?? "") !== ""; text: "Abrir el PDF de la solución"; onClicked: nav.go(drill.solution.file) }
            }
        }
        ColumnLayout {
            Layout.fillWidth: !root.roomy
            Layout.preferredWidth: root.roomy ? Math.min(360, root.width * 0.34) : -1
            Layout.alignment: Qt.AlignTop
            spacing: 16
            AcCard {
                objectName: "outcome"
                Layout.fillWidth: true
                Small { visible: root.checkable && root.outcome.how === undefined; width: parent.width; text: "Escribe tu resultado y pulsa Comprobar. " + (root.sheet.margin ?? "") }
                AcText {
                    objectName: "verdict"
                    visible: root.outcome.how !== undefined
                    width: parent.width
                    text: root.outcome.ok ? "✓ Correcto" : root.outcome.bad ? "✗ Aún no" : "Sin corregir"
                    font.pixelSize: 17; font.weight: Font.Bold
                    color: root.outcome.ok ? Theme.success_ink : root.outcome.bad ? Theme.error_ink : Theme.warning_ink
                    wrapMode: Text.WordWrap
                    Accessible.role: Accessible.AlertMessage
                    Accessible.name: text + ". " + (root.outcome.text ?? "")
                }
                Small { objectName: "how"; visible: root.outcome.ok ?? false; width: parent.width; text: root.outcome.how ?? "" }
                Small { objectName: "why"; visible: text !== ""; width: parent.width; textFormat: Text.PlainText; text: [root.outcome.score, root.outcome.text, root.outcome.advice].filter(t => t).join(" ") }
                Small { objectName: "peeked"; visible: root.outcome.seen ?? false; width: parent.width; text: "Has mirado la solución: hoy no cuenta como acierto." }
                Column {
                    visible: drill.verdict.ask ?? false
                    width: parent.width
                    spacing: 8
                    AcText { width: parent.width; text: "¿Lo tienes bien?"; font.pixelSize: 13; font.weight: Font.DemiBold }
                    Small { width: parent.width; text: "Este lo corriges tú: compáralo con la solución." }
                    AcSegmented { objectName: "own"; controlled: true; model: ["Mal", "Bien"]; tones: [Theme.error_ink, Theme.success_ink]; currentIndex: ["fail", "ok"].indexOf(drill.verdict.state ?? ""); onPicked: index => drill.mark(index === 1) }
                }
                Column {
                    visible: (root.outcome.ok ?? false) || drill.verdict.state === "ok"
                    width: parent.width
                    spacing: 8
                    AcText { width: parent.width; text: "¿Cómo te ha ido?"; font.pixelSize: 13; font.weight: Font.DemiBold }
                    AcSegmented { objectName: "rate"; controlled: true; model: drill.next.options; currentIndex: drill.next.index; onPicked: index => drill.rate(index) }
                    Small { objectName: "comesBack"; width: parent.width; text: drill.next.text }
                }
            }
            AcCard {
                visible: (root.sheet.concept ?? "") !== ""
                Layout.fillWidth: true
                AcCardHead { width: parent.width; title: "Mismo concepto"; note: drill.siblings.length }
                Small { visible: drill.siblings.length === 0; width: parent.width; text: "No hay más." }
                Repeater {
                    model: drill.siblings
                    AbstractButton {
                        id: other
                        required property var modelData
                        objectName: "sibling"
                        width: parent.width
                        topPadding: 6; bottomPadding: 6
                        text: modelData.title
                        Accessible.name: text + ", " + modelData.state
                        onClicked: drill.open(modelData.key)
                        Keys.onReturnPressed: clicked()
                        HoverHandler { cursorShape: Qt.PointingHandCursor }
                        contentItem: RowLayout { spacing: 8; StateMark { size: 18; sign: other.modelData.sign; tone: other.modelData.tone } AcText { Layout.fillWidth: true; text: other.text; textFormat: Text.PlainText; font.pixelSize: 13; elide: Text.ElideRight } DifficultyDots { level: other.modelData.level } }
                        background: Rectangle { color: "transparent"; radius: 6; border.width: other.visualFocus ? 2 : 0; border.color: Theme.accent }
                    }
                }
            }
            AcCard {
                visible: drill.material.length > 0
                Layout.fillWidth: true
                AcCardHead { width: parent.width; title: "Material" }
                Repeater { model: drill.material; Go { required property var modelData; objectName: "material"; text: modelData.name; onClicked: nav.go(modelData.route) } }
            }
        }
    }

    AcFormDialog {
        id: filing
        objectName: "filing"
        title: "Tema del ejercicio"
        error: drill.formError
        property string topic
        property string concept
        save: () => drill.fileUnder(topic, concept)
        onAboutToShow: { drill.clearFormError(); topic = root.sheet.topicId ?? ""; concept = root.sheet.concept ?? "" }
        OptionBox { objectName: "filingTopic"; width: parent.width; label: "Tema"; options: drill.topicOptions; value: filing.topic; onChosen: id => filing.topic = id }
        LiveField { objectName: "filingConcept"; width: parent.width; label: "Concepto"; value: filing.concept; placeholderText: "p. ej. Convolución"; onTyped: text => filing.concept = text }
        Flow {
            width: parent.width
            spacing: 6
            Repeater { model: drill.conceptsOf(filing.topic); AcButton { required property string modelData; small: true; text: modelData; width: Math.min(implicitWidth, parent.width); onClicked: filing.concept = modelData } }
        }
    }
    AcConfirmDialog {
        id: removing
        title: "Quitar el ejercicio"
        message: "Se quita de la lista. Lo que ya contestaste sigue en el cuaderno de errores."
        acceptText: "Quitar"
        onAccepted: drill.remove()
    }
}
