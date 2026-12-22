// SPDX-License-Identifier: MIT
// Mes: actividades y tipo de cada día. Con un pincel elegido, pulsar un día lo marca. En Inicio (`plain`) solo se mira.
import QtQuick
import QtQuick.Controls.Basic

Column {
    id: root
    signal picked(var item)
    signal dayPicked(string iso)
    property var source: agenda
    property bool plain: false
    readonly property real cell: width / 7
    readonly property bool roomy: width >= 560
    spacing: 0

    Flow {
        visible: !root.plain
        width: parent.width
        spacing: 10
        bottomPadding: 10
        AcText { height: 28; verticalAlignment: Text.AlignVCenter; text: "Marcar días:"; font.pixelSize: 13; color: Theme.secondary }
        AcSegmented { objectName: "brush"; small: true; controlled: true; model: ["No", "A", "B", "Borrar"]; currentIndex: [-1, 1, 2, 0].indexOf(root.source.brush); onPicked: index => root.source.setBrush([-1, 1, 2, 0][index]) }
        AcText { visible: root.source.brush >= 0; height: 28; verticalAlignment: Text.AlignVCenter; text: "Pulsa cada día para " + (root.source.brush ? "marcarlo" : "borrar su marca"); font.pixelSize: 12; color: Theme.tertiary }
    }
    Row {
        Repeater { model: ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]; AcText { required property string modelData; width: root.cell; leftPadding: 7; bottomPadding: 6; text: modelData.toUpperCase(); font.pixelSize: 11; font.weight: Font.DemiBold; color: Theme.tertiary } }
    }
    Grid {
        columns: 7
        Repeater {
            model: root.source.days
            AbstractButton {
                id: day
                required property var modelData
                required property int index
                readonly property var entries: modelData.allday.concat(modelData.timed.filter(i => i.source !== "class")).filter(i => i.id !== "")
                objectName: "monthDay"
                width: root.cell; height: root.roomy ? 92 : 64
                enabled: !root.plain || modelData.month
                text: modelData.full
                Accessible.name: modelData.full + (modelData.tag.text ? ", " + modelData.tag.text : "") + (modelData.holiday ? ", " + modelData.holiday : "") + ", " + entries.length + " actividades"
                onClicked: root.plain ? root.dayPicked(modelData.iso) : root.source.pressDay(modelData.iso)
                Keys.onReturnPressed: clicked()
                background: Rectangle {
                    color: !day.modelData.month ? Theme.card_header : "transparent"
                    Rectangle { anchors.fill: parent; visible: day.modelData.kind !== "" && day.modelData.month; color: day.modelData.kind === "no_lectivo" ? Theme.success_bg : Theme.error_bg; opacity: 0.4 }
                    Rectangle { width: parent.width; height: 1; color: Theme.hairline }
                    Rectangle { visible: day.index % 7 > 0; width: 1; height: parent.height; color: Theme.hairline }
                    Rectangle { anchors.fill: parent; anchors.margins: 1; radius: 4; color: "transparent"; border.width: day.visualFocus ? 2 : day.hovered ? 1 : 0; border.color: Theme.accent }
                }
                contentItem: Item {
                    clip: true
                    visible: day.enabled
                    Rectangle {
                        x: root.roomy ? 5 : 1; y: 5; width: 22; height: 22; radius: 11
                        color: day.modelData.today ? Theme.accent : "transparent"
                        AcText { anchors.centerIn: parent; text: day.modelData.number; font.pixelSize: 12; font.weight: day.modelData.today || day.modelData.kind === "festivo" ? Font.Bold : Font.Normal
                            color: day.modelData.today ? Theme.accent_ink : day.modelData.kind === "festivo" ? Theme.error_ink : day.modelData.month ? Theme.secondary : Theme.tertiary }
                    }
                    AcTag { visible: text !== "" && day.modelData.kind !== "festivo"; anchors.right: parent.right; anchors.rightMargin: root.roomy ? 6 : 2; y: 7; text: day.modelData.tag.text; tone: day.modelData.tag.tone }
                    Column {
                        x: 5; y: 30
                        width: parent.width - 9
                        spacing: 2
                        AcText { objectName: "follows"; visible: root.roomy && day.modelData.follows !== "" && day.entries.length < 3; width: parent.width; text: day.modelData.follows.charAt(0).toUpperCase() + day.modelData.follows.slice(1); font.pixelSize: 11; font.weight: Font.DemiBold; elide: Text.ElideRight; color: Theme.error_ink }
                        AcText { visible: root.roomy && day.modelData.holiday !== "" && day.entries.length < 3; width: parent.width; text: day.modelData.holiday; font.pixelSize: 11; elide: Text.ElideRight; color: day.modelData.kind === "no_lectivo" ? Theme.success_ink : Theme.error_ink }
                        Repeater {
                            model: root.roomy ? day.entries.slice(0, day.entries.length > 3 ? 2 : 3) : []
                            Rectangle {
                                id: entry
                                required property var modelData
                                width: parent.width; height: 18; radius: 5
                                color: Theme.series[modelData.series]
                                Rectangle { anchors.fill: parent; anchors.leftMargin: 3; radius: 5; color: Theme.card }
                                Rectangle { anchors.fill: parent; anchors.leftMargin: 3; radius: 5; color: entry.color; opacity: Theme.contrast === "high" ? 0 : 0.13 }
                                AcText { x: 7; width: parent.width - 9; anchors.verticalCenter: parent.verticalCenter; text: (entry.modelData.family === "examen" ? "★ " : "") + entry.modelData.title; font.pixelSize: 11; font.strikeout: entry.modelData.state === "hecha"; elide: Text.ElideRight; color: entry.modelData.state === "hecha" ? Theme.tertiary : Theme.ink }
                                TapHandler { gesturePolicy: TapHandler.ReleaseWithinBounds; enabled: !root.plain && root.source.brush < 0; onTapped: root.picked(entry.modelData) }
                            }
                        }
                        AcText { visible: day.entries.length > (root.roomy ? 3 : 0); text: root.roomy ? "+" + (day.entries.length - 2) + " más" : "● " + day.entries.length; font.pixelSize: 11; color: Theme.accent_text }
                    }
                }
            }
        }
    }
}
