// SPDX-License-Identifier: MIT
// Las respuestas, y la elegida con sus pasos, su gráfica, lo que ha probado el estudiante y las tolerancias.
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

GridLayout {
    id: root
    readonly property var a: bench.answer
    readonly property bool wide: width >= 820
    columns: wide ? 2 : 1
    columnSpacing: 18; rowSpacing: 18
    component Small: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.secondary }
    component Head: AcText { font.pixelSize: 12; font.weight: Font.DemiBold; color: Theme.tertiary }

    AcCard {
        Layout.alignment: Qt.AlignTop
        Layout.fillWidth: true
        Layout.preferredWidth: root.wide ? 340 : -1
        Layout.maximumWidth: root.wide ? 380 : Number.POSITIVE_INFINITY
        title: "Respuestas"
        Repeater {
            model: bench.answers.length
            AbstractButton {
                id: line
                required property int index
                readonly property var modelData: bench.answers[index] ?? {"ask": "", "text": "", "error": "", "method": "", "checked": false, "hidden": false, "on": false}
                objectName: "answer"
                width: parent.width
                padding: 11
                Accessible.name: modelData.ask + ": " + (modelData.error || modelData.text || "tapada")
                Accessible.checkable: true
                Accessible.checked: modelData.on
                onClicked: bench.show(index)
                Keys.onReturnPressed: clicked()
                HoverHandler { cursorShape: Qt.PointingHandCursor }
                contentItem: Column {
                    spacing: 5
                    MonoText { width: parent.width; text: line.modelData.ask; color: Theme.tertiary; elide: Text.ElideRight }
                    AcText { objectName: "answerText"; visible: text !== ""; width: parent.width; wrapMode: Text.Wrap; text: line.modelData.error !== "" ? "No resuelto: " + line.modelData.error : line.modelData.hidden ? "Tapada: inténtalo tú" : line.modelData.text; font.pixelSize: line.modelData.error !== "" ? 13 : 15; font.weight: Font.DemiBold; color: line.modelData.error !== "" ? Theme.error_ink : line.modelData.hidden ? Theme.tertiary : Theme.ink }
                    Flow {
                        visible: line.modelData.method !== "" || line.modelData.checked
                        width: parent.width
                        spacing: 6
                        AcPill { visible: line.modelData.method !== ""; text: line.modelData.method }
                        AcPill { visible: line.modelData.checked; tone: "ok"; text: "✓ comprobado" }
                    }
                }
                background: Rectangle { radius: 10; color: line.modelData.on ? Theme.accent_soft : line.hovered ? Theme.ground : Theme.card; border.width: line.visualFocus ? 2 : 1; border.color: line.modelData.on || line.visualFocus ? Theme.accent : Theme.hairline }
            }
        }
        Flow {
            visible: bench.answers.some(x => !x.hidden && x.error === "")
            width: parent.width
            spacing: 6
            NoteButton { source: "bench" }
            SaveProjectButton { lab: "circuits"; titleText: root.a.ask || "Circuito"; bodyText: (root.a.ask ? root.a.ask + " = " : "") + (root.a.text || "") }
        }
        Small { visible: bench.answers.some(x => x.checked); color: Theme.tertiary; text: "«Comprobado»: el motor lo ha calculado por dos caminos y cuadran KCL, KVL y potencias." }
    }
    Column {
        Layout.alignment: Qt.AlignTop
        Layout.fillWidth: true
        Layout.preferredWidth: root.wide ? 620 : -1
        spacing: 18
        AcCard {
            width: parent.width
            Flow {
                width: parent.width
                spacing: 8
                AcText { text: "Cómo se resuelve"; font.pixelSize: 15; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
                MonoText { objectName: "solving"; height: 19; verticalAlignment: Text.AlignVCenter; text: root.a.ask; font.pixelSize: 13; color: Theme.tertiary }
            }
            Rectangle {
                visible: root.a.notes.length > 0
                width: parent.width
                height: remarks.implicitHeight + 14
                radius: 8
                color: Theme.warning_bg
                Column { id: remarks; x: 10; y: 7; width: parent.width - 20; spacing: 4; Repeater { model: root.a.notes; Small { required property string modelData; objectName: "answerNote"; color: Theme.warning_ink; text: "ⓘ " + modelData } } }
            }
            AcText { objectName: "answerError"; visible: root.a.error !== ""; width: parent.width; wrapMode: Text.WordWrap; text: "⚠ " + root.a.error; color: Theme.error_ink; font.pixelSize: 13 }
            Column {
                id: mine
                visible: root.a.canTry || root.a.hidden
                width: parent.width
                spacing: 8
                Head { text: "Comprueba tu resultado" }
                Flow {
                    width: parent.width
                    spacing: 8
                    CommitField { id: given; objectName: "given"; visible: root.a.canTry; width: 170; placeholderText: root.a.unit !== "" ? "p. ej. 1,25 m" + root.a.unit : "p. ej. 12,5"; name: "Tu resultado"; value: root.a.attempt.given ?? ""; onCommitted: text => { if (text.trim() !== "") bench.attempt(text) } }
                    AcButton { objectName: "check"; visible: root.a.canTry; text: "Comprobar"; onClicked: given.finish() }
                    AcButton { objectName: "reveal"; visible: root.a.hidden; kind: "ghost"; text: "Ver la solución"; onClicked: bench.reveal() }
                }
                Small { objectName: "verdict"; visible: text !== ""; text: root.a.attempt.text ? (root.a.attempt.ok ? "✓ " : "✗ ") + root.a.attempt.text : ""; font.pixelSize: 13; color: root.a.attempt.ok ? Theme.success_ink : Theme.error_ink; Accessible.role: Accessible.AlertMessage; Accessible.name: text }
            }
            AcPlot { id: plot; objectName: "answerPlot"; visible: bench.figure !== null && bench.figure !== undefined; width: parent.width; height: 300; figure: bench.figure }
            Column {
                width: parent.width
                Repeater { model: root.a.steps; BenchStep { required property var modelData; required property int index; objectName: "step"; width: parent.width; step: modelData; number: index + 1 } }
            }
            AcButton { objectName: "nextStep"; visible: root.a.left > 0; text: "Siguiente paso (queda" + (root.a.left === 1 ? " 1)" : "n " + root.a.left + ")"); onClicked: bench.nextStep() }
            Small { visible: root.a.ask === ""; text: "Elige arriba qué quieres saber, o pulsa un punto del circuito." }
        }
        AcCard {
            visible: root.a.canCompare && !root.a.hidden
            width: parent.width
            AcCardHead { width: parent.width; title: "Por otros métodos"; AcButton { objectName: "compare"; small: true; text: "Comparar"; enabled: !bench.busy; onClicked: bench.compare() } }
            Small { visible: bench.comparison.length === 0; text: "Resuelve lo mismo por cada método que se puede aplicar a este circuito y di cuántas ecuaciones cuesta cada uno." }
            Repeater {
                model: bench.comparison
                Column {
                    id: way
                    required property var modelData
                    objectName: "way"
                    width: parent.width
                    spacing: 3
                    RowLayout {
                        width: parent.width
                        spacing: 8
                        AcText { Layout.fillWidth: true; text: way.modelData.name; font.pixelSize: 13; font.weight: Font.DemiBold; color: way.modelData.usable ? Theme.ink : Theme.tertiary; wrapMode: Text.WordWrap }
                        AcText { visible: way.modelData.usable; text: way.modelData.text; font.pixelSize: 13 }
                        AcLink { visible: way.modelData.usable; text: "Ver pasos"; Accessible.name: "Ver los pasos por " + way.modelData.name; onClicked: bench.setMethod(way.modelData.code) }
                    }
                    Small { text: way.modelData.usable ? way.modelData.steps + " pasos de planteo y cálculo. " + way.modelData.why : "No se puede: " + way.modelData.why }
                }
            }
        }
        AcCard {
            id: margin
            readonly property var t: bench.tolerance
            visible: root.a.canSpread && !root.a.hidden
            width: parent.width
            AcCardHead { width: parent.width; title: "Tolerancias"; note: "cuánto cambia con piezas reales" }
            Flow {
                width: parent.width
                spacing: 8
                AcText { height: 34; verticalAlignment: Text.AlignVCenter; text: "R, C y L de ±"; font.pixelSize: 13 }
                CommitField { id: percent; objectName: "percent"; width: 64; value: "5"; name: "Tolerancia en tanto por ciento"; function finish() {} Keys.onReturnPressed: bench.spread(text) }
                AcText { height: 34; verticalAlignment: Text.AlignVCenter; text: "%"; font.pixelSize: 13 }
                AcButton { objectName: "spread"; text: "Calcular"; enabled: !bench.busy; onClicked: bench.spread(percent.text) }
            }
            Small { visible: margin.t.error !== ""; color: Theme.error_ink; text: margin.t.error }
            Column {
                visible: margin.t.rows.length > 0
                width: parent.width
                spacing: 8
                AcText { objectName: "spreadText"; width: parent.width; wrapMode: Text.WordWrap; text: margin.t.rows.length ? "Entre " + margin.t.low + " y " + margin.t.high + (margin.t.spread !== "" ? "  (" + margin.t.spread + ")" : "") : ""; font.pixelSize: 15; font.weight: Font.DemiBold }
                Head { text: "Cuánto cambia si la pieza sube un 1 %" }
                Repeater {
                    model: margin.t.rows
                    RowLayout {
                        id: part
                        required property var modelData
                        objectName: "slope"
                        width: parent.width
                        spacing: 10
                        AcText { Layout.preferredWidth: 60; text: part.modelData.ref; font.pixelSize: 13; font.weight: Font.DemiBold }
                        Rectangle { Layout.fillWidth: true; height: 6; radius: 3; color: Theme.ground; Rectangle { width: Math.max(2, parent.width * part.modelData.bar); height: 6; radius: 3; color: Theme.accent } }
                        AcText { Layout.preferredWidth: 80; horizontalAlignment: Text.AlignRight; text: part.modelData.text; font.pixelSize: 13 }
                    }
                }
                Small { color: Theme.tertiary; objectName: "spreadHow"; text: margin.t.how ?? "" }
            }
        }
        AcCard {
            visible: root.a.theory.length > 0
            width: parent.width
            title: "Teoría"
            Repeater { model: root.a.theory; Column { id: note; required property var modelData; width: parent.width; spacing: 3; AcText { width: parent.width; wrapMode: Text.WordWrap; text: note.modelData.title; font.pixelSize: 13; font.weight: Font.DemiBold } AcText { width: parent.width; wrapMode: Text.WordWrap; text: note.modelData.text; font.pixelSize: 13; color: Theme.secondary; lineHeight: 1.25 } } }
        }
    }
}
