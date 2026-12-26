// SPDX-License-Identifier: MIT
// UI-6: plan para hoy. Datos de `dayplan` (qml_mastery.py); medidas de la maqueta (V.plan).
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

PageFlick {
    id: root
    readonly property bool roomy: width >= 860

    Component.onCompleted: dayplan.refresh()

    AcToast { id: toast }
    Connections { target: dayplan; function onSaid(text) { toast.show(text) } }

    component Task: Item {
        id: task
        required property var entry
        property bool last: false
        readonly property bool tight: width < 520
        implicitHeight: line.implicitHeight + 20 - 2 * Theme.row_cut
        objectName: "task"
        RowLayout {
            id: line
            x: 18; y: 10 - Theme.row_cut
            width: parent.width - 36
            spacing: 10
            AcCheckBox { objectName: "tick"; enabled: !(task.entry.auto ?? false); checked: task.entry.done ?? false; Accessible.name: "Hecha: " + (task.entry.title ?? ""); onClicked: { dayplan.finish(task.entry.key, !task.entry.done); checked = Qt.binding(() => task.entry.done ?? false) } implicitWidth: 18; implicitHeight: 24; contentItem: Item {} }
            Rectangle { implicitWidth: 8; implicitHeight: 8; radius: 4; color: Theme.series[task.entry.series ?? 0] }
            ColumnLayout {
                Layout.fillWidth: true; Layout.minimumWidth: 0
                spacing: 2
                AcText { Layout.fillWidth: true; text: task.entry.title ?? ""; textFormat: Text.PlainText; font.strikeout: task.entry.done ?? false; color: task.entry.done ? Theme.tertiary : Theme.ink; wrapMode: Text.Wrap; maximumLineCount: 2; elide: Text.ElideRight }
                Flow {
                    Layout.fillWidth: true
                    spacing: 8
                    AcText { width: Math.min(implicitWidth, parent.width); text: task.entry.note ?? ""; font.pixelSize: 12; color: Theme.tertiary; elide: Text.ElideRight }
                    AcTag { visible: task.tight; text: task.entry.reason ?? ""; tone: task.entry.tone ?? "" }
                }
            }
            AcTag { visible: !task.tight; text: task.entry.reason ?? ""; tone: task.entry.tone ?? "" }
            AcButton { objectName: "act"; small: true; text: task.entry.action ?? ""; Accessible.name: text + ": " + (task.entry.title ?? ""); onClicked: nav.go(task.entry.route) }
        }
        Rectangle { visible: !task.last; x: 18; y: parent.height - 1; width: parent.width - 36; height: 1; color: Theme.hairline }
    }

    GridLayout {
        width: parent.width
        columns: root.width >= 620 ? 2 : 1
        rowSpacing: 10
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 2
            AcText { Layout.fillWidth: true; text: "Plan para hoy"; font.pixelSize: 26; font.weight: Font.Bold; Accessible.role: Accessible.Heading; Accessible.name: text }
            AcText { Layout.fillWidth: true; text: dayplan.date; color: Theme.secondary }
        }
        Row {
            spacing: 10
            AcText { anchors.verticalCenter: parent.verticalCenter; text: "Tengo"; font.pixelSize: 13; color: Theme.tertiary }
            AcSegmented { objectName: "time"; room: root.width - 52; controlled: true; model: dayplan.times; currentIndex: dayplan.timeIndex; onPicked: index => dayplan.setTime(index) }
        }
    }
    Item { width: 1; height: 16 }
    AcText { visible: dayplan.errorMessage !== ""; width: parent.width; bottomPadding: 12; text: dayplan.errorMessage + " " + dayplan.errorAction; color: Theme.error_ink; wrapMode: Text.WordWrap }

    GridLayout {
        width: parent.width
        columns: root.roomy ? 2 : 1
        columnSpacing: 20; rowSpacing: 16
        ColumnLayout {
            Layout.fillWidth: true; Layout.alignment: Qt.AlignTop
            spacing: 0
            Item {
                Layout.fillWidth: true
                implicitHeight: list.implicitHeight + 10
                CardBack { anchors.fill: parent }
                Column {
                    id: list
                    x: 1; y: 4
                    width: parent.width - 2
                    RowLayout {
                        x: 18
                        width: parent.width - 36
                        height: 44
                        spacing: 10
                        AcText { objectName: "planTitle"; text: dayplan.summary.title; font.weight: Font.DemiBold }
                        AcText { objectName: "planDone"; Layout.fillWidth: true; text: dayplan.summary.done; font.pixelSize: 12; color: Theme.tertiary; elide: Text.ElideRight }
                        AcProgressBar { Layout.preferredWidth: Math.min(220, list.width * 0.3); implicitHeight: 5; value: dayplan.summary.share; tint: Theme.success_ink; Accessible.name: "Hecho" }
                    }
                    AcText { objectName: "noTasks"; visible: dayplan.rows.length === 0; width: parent.width; padding: 18; topPadding: 6; text: dayplan.extraCount > 0 ? "Nada cabe en ese tiempo." : "Hoy no hay nada que hacer: ni entregas cerca, ni fallos o repasos pendientes."; color: Theme.tertiary; wrapMode: Text.WordWrap }
                    Repeater { model: dayplan.rows.length; Task { required property int index; width: list.width; entry: dayplan.rows[index] ?? {}; last: index === dayplan.rows.length - 1 } }
                }
            }
            RowLayout {
                visible: dayplan.extraCount > 0
                Layout.topMargin: 20; Layout.bottomMargin: 8
                spacing: 8
                AcText { text: "Si te sobra tiempo"; font.pixelSize: 15; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
                AcText { objectName: "extraCount"; text: dayplan.extraCount; font.pixelSize: 12; color: Theme.tertiary }
            }
            Item {
                visible: dayplan.extraCount > 0
                Layout.fillWidth: true
                implicitHeight: spare.implicitHeight + 8
                CardBack { anchors.fill: parent }
                Column { id: spare; x: 1; y: 4; width: parent.width - 2; Repeater { model: dayplan.extra.length; Task { required property int index; width: spare.width; entry: dayplan.extra[index] ?? {}; last: index === dayplan.extra.length - 1 } } }
            }
            AcButton { objectName: "allExtra"; visible: dayplan.extraCount > dayplan.extra.length; Layout.topMargin: 10; text: "Mostrar las " + dayplan.extraCount; onClicked: dayplan.showExtra() }
            AcText { Layout.fillWidth: true; Layout.topMargin: 12; text: "Orden: primero lo que vence antes, luego lo que has fallado y los temas flojos, y al final los repasos que tocan. Los minutos son orientativos."; font.pixelSize: 12; color: Theme.tertiary; wrapMode: Text.WordWrap }
        }
        ColumnLayout {
            Layout.fillWidth: !root.roomy
            Layout.preferredWidth: root.roomy ? 340 : -1
            Layout.alignment: Qt.AlignTop
            spacing: 16
            AcCard {
                Layout.fillWidth: true
                RowLayout { width: parent.width; AcText { Layout.fillWidth: true; text: "Lo que viene"; font.weight: Font.DemiBold } AcLink { objectName: "toCalendar"; text: "Calendario ›"; onClicked: nav.go("calendar") } }
                AcText { visible: dayplan.upcoming.length === 0; width: parent.width; text: "No hay nada con fecha."; font.pixelSize: 13; color: Theme.tertiary; wrapMode: Text.WordWrap }
                Repeater {
                    model: dayplan.upcoming
                    RowLayout {
                        id: soon
                        required property var modelData
                        objectName: "soon"
                        width: parent.width
                        spacing: 9
                        opacity: modelData.off ? 0.55 : 1
                        AcText { Layout.preferredWidth: 58; text: soon.modelData.day; font.pixelSize: 13; font.weight: soon.modelData.near ? Font.Bold : Font.Normal; color: soon.modelData.near ? Theme.error_ink : Theme.secondary }
                        Rectangle { implicitWidth: 8; implicitHeight: 8; radius: 4; color: Theme.series[soon.modelData.series] }
                        AcText { Layout.fillWidth: true; text: soon.modelData.title; font.pixelSize: 13; elide: Text.ElideRight }
                    }
                }
            }
            AcCard {
                Layout.fillWidth: true
                title: "Asignaturas en el plan"
                AcText { visible: dayplan.switches.length === 0; width: parent.width; text: "No tienes ninguna asignatura en curso."; font.pixelSize: 13; color: Theme.tertiary; wrapMode: Text.WordWrap }
                Repeater {
                    model: dayplan.switches.length
                    AbstractButton {
                        id: toggle
                        required property int index
                        readonly property var entry: dayplan.switches[index] ?? {id: "", name: "", on: true, minutes: ""}
                        objectName: "switch"
                        width: parent.width
                        topPadding: 3; bottomPadding: 3
                        text: entry.name
                        Accessible.role: Accessible.CheckBox
                        Accessible.checked: entry.on
                        Accessible.name: text + " en el plan"
                        onClicked: dayplan.switchSubject(entry.id, !entry.on)
                        Keys.onReturnPressed: clicked()
                        HoverHandler { cursorShape: Qt.PointingHandCursor }
                        contentItem: RowLayout {
                            spacing: 10
                            Rectangle {
                                implicitWidth: 30; implicitHeight: 18; radius: 9
                                color: toggle.entry.on ? Theme.accent : Theme.border_control
                                border.width: toggle.visualFocus ? 2 : 0
                                border.color: Theme.ink
                                Rectangle { x: toggle.entry.on ? 14 : 2; y: 2; width: 14; height: 14; radius: 7; color: Theme.card }
                            }
                            AcText { Layout.fillWidth: true; text: toggle.text; font.pixelSize: 13; color: toggle.entry.on ? Theme.ink : Theme.tertiary; elide: Text.ElideRight }
                            AcText { text: toggle.entry.minutes; font.pixelSize: 12; color: Theme.tertiary }
                        }
                    }
                }
                AcText { width: parent.width; text: "Desactiva una asignatura para dejarla fuera del plan."; font.pixelSize: 12; color: Theme.tertiary; wrapMode: Text.WordWrap }
            }
        }
    }
}
