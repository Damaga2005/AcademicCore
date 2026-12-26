// SPDX-License-Identifier: MIT
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Column {
    id: root
    readonly property bool slim: width < 340  // el estado va bajo el nombre
    signal newActivity()
    readonly property bool wide: width >= 760
    spacing: 14

    AcSegmented { objectName: "activityFilter"; room: root.width; controlled: true; model: sheet.activityCounts; currentIndex: sheet.activityFilter; onPicked: index => sheet.filterActivities(index) }

    Item {
        width: parent.width
        height: table.implicitHeight
        CardBack { anchors.fill: parent }
        Column {
            id: table
            width: parent.width
            Rectangle {
                x: 1; y: 1; width: parent.width - 2; height: 34
                topLeftRadius: 13; topRightRadius: 13
                color: Theme.card_header
                RowLayout {
                    anchors.fill: parent; anchors.leftMargin: 16; anchors.rightMargin: 16
                    spacing: 12
                    component Head: AcText { font.pixelSize: 11; font.weight: Font.DemiBold; color: Theme.tertiary }
                    Item { implicitWidth: 18 }
                    Head { Layout.fillWidth: true; text: "ACTIVIDAD" }
                    Head { visible: root.wide; Layout.preferredWidth: 110; text: "TIPO" }
                    Head { Layout.preferredWidth: 80; text: "FECHA" }
                    Head { visible: !root.slim; Layout.preferredWidth: 100; text: "ESTADO" }
                    Head { visible: root.wide; Layout.preferredWidth: 60; horizontalAlignment: Text.AlignRight; text: "PESO" }
                    Head { visible: root.wide; Layout.preferredWidth: 50; horizontalAlignment: Text.AlignRight; text: "NOTA" }
                    Item { implicitWidth: 20 }
                }
            }
            AcText { objectName: "noActivities"; visible: sheet.activities.length === 0; padding: 18; text: "Nada aquí."; color: Theme.tertiary }
            Repeater {
                model: sheet.activities
                Item {
                    id: line
                    required property var modelData
                    objectName: "activityRow"
                    width: table.width
                    height: 44 - 2 * Theme.row_cut
                    Rectangle { width: parent.width; height: 1; color: Theme.hairline }
                    RowLayout {
                        anchors.fill: parent; anchors.leftMargin: 16; anchors.rightMargin: 16
                        spacing: 12
                        Item {
                            implicitWidth: 18; implicitHeight: 18
                            AcCheckBox {
                                objectName: "finish"
                                visible: line.modelData.canFinish
                                checked: !line.modelData.pending
                                Accessible.name: "Hecha: " + line.modelData.title
                                onToggled: sheet.finish(line.modelData.id, checked)
                            }
                        }
                        ColumnLayout {
                            Layout.fillWidth: true; Layout.minimumWidth: 60
                            spacing: 0
                            AcText { Layout.fillWidth: true; text: line.modelData.title; font.weight: Font.Medium; elide: Text.ElideRight }
                            AcText { visible: root.slim; Layout.fillWidth: true; text: line.modelData.state; font.pixelSize: 11; color: Theme.tertiary; elide: Text.ElideRight }
                        }
                        AcText { visible: root.wide; Layout.preferredWidth: 110; text: line.modelData.label; color: Theme.secondary; elide: Text.ElideRight }
                        AcText { Layout.preferredWidth: 80; text: line.modelData.day; color: Theme.secondary; elide: Text.ElideRight }
                        Item { visible: !root.slim; Layout.preferredWidth: 100; implicitHeight: pill.implicitHeight; AcPill { id: pill; text: line.modelData.state; tone: line.modelData.tone } }
                        AcText { visible: root.wide; Layout.preferredWidth: 60; horizontalAlignment: Text.AlignRight; text: line.modelData.weight; color: Theme.secondary }
                        AcText { visible: root.wide; Layout.preferredWidth: 50; horizontalAlignment: Text.AlignRight; text: line.modelData.score; font.weight: Font.Bold }
                        AcLink { objectName: "openProject"; visible: line.modelData.project !== ""; Layout.preferredWidth: 20; text: "›"; Accessible.name: "Abrir el proyecto: " + line.modelData.title; onClicked: nav.openProject(line.modelData.project) }
                        AcLink { visible: line.modelData.project === ""; Layout.preferredWidth: 20; color: Theme.tertiary; text: "×"; Accessible.name: "Eliminar " + line.modelData.title; onClicked: remove.ask(line.modelData) }
                    }
                }
            }
        }
    }

    AcConfirmDialog {
        id: remove
        objectName: "removeActivity"
        property var target: ({})
        function ask(activity) { target = activity; open() }
        title: "¿Eliminar la actividad?"
        message: (target.title ?? "") + ". También desaparece del calendario."
        acceptText: "Eliminar"
        onAccepted: sheet.removeActivity(target.source, target.id)
    }
}
