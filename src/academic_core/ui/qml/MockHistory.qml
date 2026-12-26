// SPDX-License-Identifier: MIT
// Los simulacros hechos; los generados se repasan aquí mismo, los reales en la Biblioteca.
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Column {
    id: root
    readonly property bool wide: width >= 720
    AcText { topPadding: 22; bottomPadding: 10; text: "Historial"; font.pixelSize: 15; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
    Item {
        width: parent.width
        height: list.implicitHeight + 10
        CardBack { anchors.fill: parent }
        Column {
            id: list
            x: 1; y: 5
            width: parent.width - 2
            component Head: AcText { font.pixelSize: 12; font.weight: Font.DemiBold; color: Theme.tertiary; elide: Text.ElideRight }
            AcText { objectName: "noHistory"; visible: trials.history.length === 0; width: parent.width; padding: 14; text: "Aún no has hecho simulacros de esta asignatura."; color: Theme.tertiary; wrapMode: Text.WordWrap }
            RowLayout {
                visible: root.wide && trials.history.length > 0
                x: 16
                width: parent.width - 32
                height: 32
                spacing: 12
                Head { Layout.preferredWidth: 70; text: "Fecha" }
                Head { Layout.fillWidth: true; text: "Simulacro" }
                Head { Layout.preferredWidth: 50; horizontalAlignment: Text.AlignRight; text: "Nota" }
                Head { Layout.preferredWidth: 60; horizontalAlignment: Text.AlignRight; text: "Tiempo" }
                Head { Layout.preferredWidth: 130; text: "Por tema" }
                Item { Layout.preferredWidth: 60 }
            }
            Repeater {
                model: trials.history.length
                Column {
                    id: entry
                    required property int index
                    readonly property var trial: trials.history[index] ?? {id: "", made: false, day: "", title: "", mark: "", tone: "", time: "", open: false, topics: []}
                    width: list.width
                    Rectangle { visible: root.wide || entry.index > 0; x: 16; width: parent.width - 32; height: 1; color: Theme.hairline }
                    AbstractButton {
                        id: line
                        objectName: "trial"
                        width: parent.width
                        padding: 10 - Theme.row_cut; leftPadding: 16; rightPadding: 16
                        text: entry.trial.title
                        Accessible.name: "Revisar " + text + ", " + entry.trial.day + ", nota " + entry.trial.mark
                        onClicked: trials.review(entry.trial.id)
                        Keys.onReturnPressed: clicked()
                        HoverHandler { cursorShape: Qt.PointingHandCursor }
                        contentItem: GridLayout {
                            columns: root.wide ? 6 : 3
                            columnSpacing: 12; rowSpacing: 4
                            AcText { Layout.preferredWidth: root.wide ? 70 : 60; text: entry.trial.day; font.pixelSize: 13; color: Theme.secondary }
                            AcText { Layout.fillWidth: true; text: entry.trial.title; font.pixelSize: 13; elide: Text.ElideRight }
                            AcText { objectName: "trialMark"; Layout.preferredWidth: 50; horizontalAlignment: Text.AlignRight; text: entry.trial.mark; font.weight: Font.DemiBold; color: ({ok: Theme.success_ink, bad: Theme.error_ink})[entry.trial.tone] ?? Theme.ink }
                            AcText { Layout.preferredWidth: 60; horizontalAlignment: root.wide ? Text.AlignRight : Text.AlignLeft; text: entry.trial.time; font.pixelSize: 13; color: Theme.secondary }
                            Row {
                                Layout.preferredWidth: root.wide ? 130 : -1
                                spacing: 4
                                Repeater {
                                    model: entry.trial.topics
                                    Rectangle {
                                        id: square
                                        required property var modelData
                                        readonly property color tint: Theme.series[(modelData.number - 1) % Theme.series.length]
                                        width: 20; height: 20; radius: 5
                                        color: modelData.good ? tint : Qt.alpha(tint, 0.14)
                                        border.width: Theme.contrast === "high" ? 1 : 0
                                        border.color: Theme.ink
                                        Accessible.role: Accessible.StaticText
                                        Accessible.name: modelData.text
                                        AcText { anchors.centerIn: parent; text: square.modelData.number; font.pixelSize: 11; font.weight: Font.Bold; color: square.modelData.good ? Theme.card : square.tint }
                                    }
                                }
                            }
                            AcText { Layout.preferredWidth: 60; horizontalAlignment: Text.AlignRight; text: entry.trial.open ? "Cerrar" : "Revisar ›"; font.pixelSize: 12; color: Theme.tertiary }
                        }
                        background: Rectangle { color: line.hovered ? Theme.ground : "transparent"; border.width: line.visualFocus ? 2 : 0; border.color: Theme.accent }
                    }
                    Column {
                        visible: entry.trial.open
                        x: 16
                        width: parent.width - 32
                        spacing: 10
                        bottomPadding: 14
                        Repeater {
                            model: entry.trial.open ? trials.reviewed : []
                            Rectangle {
                                id: done
                                required property var modelData
                                objectName: "reviewed"
                                width: parent.width
                                height: inside.implicitHeight + 24
                                radius: 10
                                color: Theme.ground
                                component Part: AcText { width: inside.width; font.pixelSize: 13; textFormat: Text.PlainText; wrapMode: Text.Wrap }
                                Column {
                                    id: inside
                                    x: 14; y: 12
                                    width: parent.width - 28
                                    spacing: 6
                                    RowLayout { width: parent.width; AcText { Layout.fillWidth: true; text: done.modelData.title; font.weight: Font.DemiBold } AcTag { text: done.modelData.score; tone: done.modelData.good ? "ok" : "bad" } }
                                    Part { text: done.modelData.text }
                                    Part { text: "Tu respuesta: " + done.modelData.answer }
                                    Part { visible: done.modelData.note !== ""; text: done.modelData.note; color: Theme.secondary }
                                    Part { visible: done.modelData.solution.length > 0; text: "Solución:\n" + done.modelData.solution.join("\n"); color: Theme.secondary }
                                    AcLink { text: "Abrir el ejercicio ›"; onClicked: nav.go("exercise:" + done.modelData.key) }
                                }
                            }
                        }
                        AcButton { objectName: "removeMock"; small: true; text: "Quitar del historial"; onClicked: removing.open() }
                    }
                    AcConfirmDialog { id: removing; title: "Quitar el simulacro"; message: "Deja de contar en la evolución y en Dominio. Los ejercicios que contestaste siguen corregidos."; acceptText: "Quitar"; onAccepted: trials.removeMock(entry.trial.id) }
                }
            }
        }
    }
    AcText { visible: trials.history.length > 0; width: parent.width; topPadding: 10; text: "En «Por tema», color lleno: al menos la mitad de los puntos; claro: menos de la mitad."; font.pixelSize: 12; color: Theme.tertiary; wrapMode: Text.WordWrap }
}
