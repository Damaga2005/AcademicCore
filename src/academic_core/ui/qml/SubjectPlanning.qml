// SPDX-License-Identifier: MIT
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Column {
    id: root
    property bool list: width < 760
    readonly property var busy: sheet.week.filter(d => d.events.length > 0)
    spacing: 14

    // fondo, borde y texto de cada tipo de evento
    readonly property var paints: ({clase: [Theme.idle_bg, Theme.border_control, Theme.secondary], tarea: [Theme.accent_soft, Theme.accent, Theme.ink],
                                    entrega: [Theme.warning_bg, Theme.warning_ink, Theme.ink], examen: [Theme.error_bg, Theme.error_ink, Theme.ink]})

    component Event: Item {
        id: event
        required property var modelData
        readonly property var paint: root.paints[modelData.family]
        width: parent.width
        height: label.implicitHeight + 12
        Rectangle { anchors.fill: parent; radius: 8; color: event.paint[1] }
        Rectangle { anchors.fill: parent; anchors.leftMargin: 3; radius: 8; color: event.paint[0] }
        AcText { id: label; x: 11; y: 6; width: parent.width - 18; text: event.modelData.text; font.pixelSize: 12; font.strikeout: event.modelData.done; color: event.paint[2]; wrapMode: Text.WordWrap }
    }

    Flow {
        width: parent.width
        spacing: 10
        AcButton { objectName: "previousWeek"; text: "‹"; Accessible.name: "Semana anterior"; onClicked: sheet.moveWeek(-1) }
        AcText { height: 34; verticalAlignment: Text.AlignVCenter; text: sheet.weekLabel; font.pixelSize: 16; font.weight: Font.Bold }
        AcText { height: 34; verticalAlignment: Text.AlignVCenter; text: sheet.weekNote; font.pixelSize: 13; color: Theme.tertiary }
        AcButton { objectName: "nextWeek"; text: "›"; Accessible.name: "Semana siguiente"; onClicked: sheet.moveWeek(1) }
        AcButton { visible: sheet.weekNote !== "esta semana"; kind: "ghost"; text: "Hoy"; onClicked: sheet.moveWeek(0) }
        AcLink { height: 34; verticalPadding: 9; text: "Mes, clases y festivos en Calendario ›"; onClicked: nav.go("calendar") }
        AcSegmented { objectName: "weekView"; controlled: true; model: ["Semana", "Lista"]; currentIndex: root.list ? 1 : 0; onPicked: index => root.list = index === 1 }
    }

    GridLayout {
        objectName: "weekGrid"
        visible: !root.list
        width: parent.width
        columns: 7
        columnSpacing: 8
        Repeater {
            model: sheet.week
            Item {
                id: day
                required property var modelData
                Layout.fillWidth: true; Layout.preferredWidth: 1; Layout.fillHeight: true
                implicitHeight: Math.max(150, events.implicitHeight + 20)
                CardBack { anchors.fill: parent; radius: 12; focused: day.modelData.today }
                Column {
                    id: events
                    x: 10; y: 10
                    width: parent.width - 20
                    spacing: 6
                    Column {
                        bottomPadding: 2
                        Row {
                            spacing: 6
                            AcText { text: day.modelData.name; font.pixelSize: 12; color: Theme.tertiary }
                            AcTag { text: day.modelData.tag.text; tone: day.modelData.tag.tone }
                        }
                        AcText { text: day.modelData.number; font.pixelSize: 18; font.weight: Font.DemiBold }
                    }
                    Repeater { model: day.modelData.events; Event {} }
                }
            }
        }
    }
    Column {
        objectName: "weekList"
        visible: root.list
        width: parent.width
        spacing: 12
        Repeater {
            model: root.busy
            AcCard {
                id: entry
                required property var modelData
                width: parent.width
                title: modelData.full + (modelData.today ? " · hoy" : "")
                Repeater { model: entry.modelData.events; Event {} }
            }
        }
    }
    AcText { objectName: "emptyWeek"; visible: root.busy.length === 0; text: "Nada apuntado esta semana para esta asignatura."; font.pixelSize: 13; color: Theme.tertiary }
}
