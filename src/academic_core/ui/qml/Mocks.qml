// SPDX-License-Identifier: MIT
// UI-6: simulacros. Datos de `trials` (qml_mocks.py); medidas de la maqueta (V.sessions).
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

PageFlick {
    id: root
    readonly property bool running: trials.run.items !== undefined
    readonly property bool roomy: width >= 820
    onRunningChanged: contentY = 0

    Component.onCompleted: trials.refresh()

    AcToast { id: toast }
    Connections { target: trials; function onSaid(text) { toast.show(text) } }
    component Label: AcText { font.pixelSize: 12; font.weight: Font.DemiBold; color: Theme.secondary }

    MockRun { visible: root.running; width: parent.width }

    Column {
        visible: !root.running
        width: parent.width
        AcText { width: parent.width; text: "Exámenes"; font.pixelSize: 26; font.weight: Font.Bold; Accessible.role: Accessible.Heading; Accessible.name: text }
        Item { width: 1; height: 16 }
        AcText { visible: trials.errorMessage !== ""; width: parent.width; bottomPadding: 12; text: trials.errorMessage + " " + trials.errorAction; color: Theme.error_ink; wrapMode: Text.WordWrap }
        SubjectChips { width: parent.width; source: trials }
        Item { width: 1; height: 16 }
        AcCard {
            objectName: "noSubjects"
            visible: trials.subject === ""
            width: parent.width
            AcText { width: parent.width; text: "No tienes ninguna asignatura en curso."; font.pixelSize: 15; font.weight: Font.DemiBold; wrapMode: Text.WordWrap }
            AcButton { text: "Ver asignaturas"; onClicked: nav.go("learn/subjects") }
        }

        GridLayout {
            visible: trials.subject !== ""
            width: parent.width
            columns: root.roomy ? 2 : 1
            columnSpacing: 20; rowSpacing: 16
            AcCard {
                Layout.fillWidth: true; Layout.preferredWidth: 1; Layout.alignment: Qt.AlignTop
                GridLayout {
                    width: parent.width
                    columns: width >= 340 ? 2 : 1
                    AcText { Layout.fillWidth: true; text: "Nuevo simulacro"; font.pixelSize: 15; font.weight: Font.DemiBold }
                    AcSegmented { objectName: "mode"; controlled: true; model: ["Examen real", "Generado"]; currentIndex: trials.mode; onPicked: index => trials.setMode(index) }
                }
                Column {
                    visible: trials.mode === 0
                    width: parent.width
                    spacing: 2
                    AcText { objectName: "noExams"; visible: trials.examCount === 0; width: parent.width; text: "No hay exámenes de " + trials.subjectName + " en la Biblioteca."; color: Theme.secondary; wrapMode: Text.WordWrap }
                    Repeater {
                        model: trials.exams.length
                        AbstractButton {
                            id: exam
                            required property int index
                            readonly property var entry: trials.exams[index] ?? {id: "", name: "", on: false, old: false, tag: "", tone: ""}
                            objectName: "exam"
                            width: parent.width
                            padding: 9; leftPadding: 12; rightPadding: 12
                            text: entry.name
                            Accessible.role: Accessible.RadioButton
                            Accessible.name: text + ", " + entry.tag
                            Accessible.checked: entry.on
                            onClicked: trials.pickExam(entry.id)
                            Keys.onReturnPressed: clicked()
                            HoverHandler { cursorShape: Qt.PointingHandCursor }
                            contentItem: RowLayout {
                                spacing: 10
                                Rectangle { implicitWidth: 16; implicitHeight: 16; radius: 8; color: Theme.card; border.width: exam.entry.on ? 5 : 1.5; border.color: exam.entry.on ? Theme.accent : Theme.border_control }
                                AcText { Layout.fillWidth: true; text: exam.text; elide: Text.ElideRight }
                                AcTag { visible: exam.entry.old; text: "formato antiguo" }
                                AcTag { text: exam.entry.tag; tone: exam.entry.tone }
                            }
                            background: Rectangle { radius: 9; color: exam.entry.on ? Theme.accent_soft : exam.hovered ? Theme.ground : "transparent"; border.width: exam.visualFocus ? 2 : Theme.contrast === "high" && exam.entry.on ? 1 : 0; border.color: exam.visualFocus ? Theme.accent : Theme.ink }
                        }
                    }
                    Flow {
                        width: parent.width
                        topPadding: 6
                        spacing: 6
                        AcText { visible: trials.examCount > 0; text: trials.examCount + (trials.examCount === 1 ? " examen" : " exámenes") + " en la Biblioteca ·"; font.pixelSize: 12; color: Theme.tertiary }
                        AcLink { objectName: "allExams"; size: 12; text: trials.examCount > 0 ? "ver todos" : "Abrir la Biblioteca"; onClicked: nav.go("library:" + trials.subject) }
                    }
                }
                Column {
                    visible: trials.mode === 1
                    width: parent.width
                    spacing: 10
                    AcText { objectName: "noPool"; visible: trials.topics.length === 0; width: parent.width; text: "Para generar simulacros hacen falta ejercicios con tema en " + trials.subjectName + ". Mientras tanto, usa un examen real."; color: Theme.secondary; wrapMode: Text.WordWrap }
                    Label { visible: trials.topics.length > 0; text: "Temas" }
                    Flow {
                        width: parent.width
                        spacing: 8
                        Repeater { model: trials.topics.length; ToggleChip { required property int index; readonly property var topic: trials.topics[index] ?? {id: "", name: "", on: false}; objectName: "topicChip"; limit: Math.min(240, parent.width); text: topic.name; on: topic.on; onClicked: trials.toggleTopic(topic.id) } }
                    }
                    Flow {
                        visible: trials.topics.length > 0
                        width: parent.width
                        spacing: 24
                        Column { spacing: 6; Label { text: "Ejercicios" } AcSegmented { objectName: "count"; controlled: true; model: trials.counts; currentIndex: trials.countIndex; onPicked: index => trials.setCount(index) } }
                        Column { width: Math.min(220, parent.width); spacing: 6; Label { text: "Elegidos" } AcText { width: parent.width; topPadding: 6; text: "primero los que no tienes acertados"; font.pixelSize: 12; color: Theme.tertiary; wrapMode: Text.WordWrap } }
                    }
                }
                Rectangle { width: parent.width; height: 1; color: Theme.hairline }
                Flow {
                    width: parent.width
                    spacing: 10
                    AcText { height: 34; verticalAlignment: Text.AlignVCenter; text: "Duración"; font.pixelSize: 12; color: Theme.tertiary }
                    AcSegmented { objectName: "duration"; controlled: true; model: trials.durations; currentIndex: trials.durationIndex; onPicked: index => trials.setDuration(index) }
                    AcButton { objectName: "startMock"; text: "▶ Empezar simulacro"; kind: "primary"; enabled: trials.canStart; onClicked: trials.start() }
                }
            }
            AcCard {
                Layout.fillWidth: true; Layout.preferredWidth: 1; Layout.alignment: Qt.AlignTop
                AcCardHead { width: parent.width; title: "Tu evolución"; note: trials.trialCount + (trials.trialCount === 1 ? " simulacro" : " simulacros") + " · nota sobre 10" }
                AcText { objectName: "noChart"; visible: trials.evolution.length < 2; width: parent.width; text: "Haz al menos dos simulacros con nota para ver la evolución."; font.pixelSize: 13; color: Theme.tertiary; wrapMode: Text.WordWrap }
                MarkChart { objectName: "chart"; visible: trials.evolution.length >= 2; width: parent.width; points: visible ? trials.evolution : [] }
                Flow { visible: trials.byTopic.length > 0; width: parent.width; spacing: 6; Label { text: "Por tema" } AcText { text: "puntos obtenidos sobre los posibles"; font.pixelSize: 12; color: Theme.tertiary } }
                Repeater {
                    model: trials.byTopic
                    RowLayout {
                        id: bar
                        required property var modelData
                        objectName: "topicShare"
                        width: parent.width
                        spacing: 10
                        Accessible.role: Accessible.StaticText
                        Accessible.name: modelData.title + ": " + modelData.text
                        TopicNumber { number: bar.modelData.number }
                        AcText { Layout.preferredWidth: bar.width * 0.42; text: bar.modelData.title; font.pixelSize: 13; elide: Text.ElideRight }
                        AcProgressBar { Layout.fillWidth: true; Layout.minimumWidth: 30; implicitHeight: 6; value: bar.modelData.share; tint: Theme.series[(bar.modelData.number - 1) % Theme.series.length]; Accessible.ignored: true }
                        AcText { Layout.preferredWidth: 38; horizontalAlignment: Text.AlignRight; text: bar.modelData.text; font.pixelSize: 12; font.weight: Font.DemiBold }
                    }
                }
                Rectangle {
                    visible: trials.weak.title !== undefined
                    width: parent.width
                    height: weakText.implicitHeight + 18
                    radius: 8
                    color: Theme.accent_soft
                    border.width: Theme.contrast === "high" ? 1 : 0
                    border.color: Theme.accent
                    Column {
                        id: weakText
                        x: 12; y: 9
                        width: parent.width - 24
                        spacing: 2
                        AcText { width: parent.width; text: "Flojo · " + (trials.weak.title ?? ""); font.pixelSize: 13; wrapMode: Text.WordWrap }
                        AcLink { objectName: "practiseWeak"; text: "practicar este tema ›"; onClicked: nav.go(trials.weak.route) }
                    }
                }
            }
        }

        MockHistory { visible: trials.subject !== ""; width: parent.width }
    }
}
