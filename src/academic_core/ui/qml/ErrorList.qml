// SPDX-License-Identifier: MIT
// Los fallos del filtro, agrupados por concepto.
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Item {
    id: root
    objectName: "errorList"
    signal picked()
    implicitHeight: rows.implicitHeight + 10
    CardBack { anchors.fill: parent }
    Column {
        id: rows
        x: 1; y: 5
        width: parent.width - 2
        AcText { objectName: "none"; visible: notebook.groups.length === 0; width: parent.width; padding: 12; text: "Nada con estos filtros."; color: Theme.tertiary; wrapMode: Text.WordWrap }
        Repeater {
            model: notebook.groups.length
            Column {
                id: group
                required property int index
                readonly property var entry: notebook.groups[index] ?? {name: "", rows: []}
                width: rows.width
                RowLayout {
                    width: parent.width
                    AcText { Layout.fillWidth: true; leftPadding: 14; topPadding: 12; bottomPadding: 4; text: group.entry.name; font.pixelSize: 11; font.weight: Font.DemiBold; font.capitalization: Font.AllUppercase; font.letterSpacing: 0.55; color: Theme.tertiary; elide: Text.ElideRight; Accessible.role: Accessible.Heading; Accessible.name: text }
                    AcText { rightPadding: 14; topPadding: 12; bottomPadding: 4; text: group.entry.rows.length; font.pixelSize: 11; color: Theme.tertiary }
                }
                Repeater {
                    model: group.entry.rows.length
                    AbstractButton {
                        id: line
                        required property int index
                        readonly property var mistake: group.entry.rows[index] ?? {}
                        objectName: "errorRow"
                        width: group.width
                        padding: 10 - Theme.row_cut; leftPadding: 14; rightPadding: 14
                        text: mistake.ask ?? ""
                        Accessible.name: text + ", " + (mistake.state ?? "") + ", " + (mistake.type ?? "")
                        Accessible.checkable: true
                        Accessible.checked: mistake.active ?? false
                        onClicked: { notebook.open(mistake.key); root.picked() }
                        Keys.onReturnPressed: clicked()
                        HoverHandler { cursorShape: Qt.PointingHandCursor }
                        contentItem: RowLayout {
                            spacing: 8
                            ColumnLayout {
                                Layout.fillWidth: true; Layout.minimumWidth: 0; Layout.alignment: Qt.AlignTop
                                spacing: 3
                                AcText { Layout.fillWidth: true; text: line.text; font.pixelSize: 13; lineHeight: 1.2; wrapMode: Text.WordWrap; maximumLineCount: 3; elide: Text.ElideRight }
                                AcText { Layout.fillWidth: true; text: line.mistake.place ?? ""; font.pixelSize: 12; color: Theme.tertiary; elide: Text.ElideRight }
                            }
                            ColumnLayout {
                                Layout.alignment: Qt.AlignTop
                                spacing: 4
                                AcPill { Layout.alignment: Qt.AlignRight; text: line.mistake.state ?? ""; tone: line.mistake.tone ?? "" }
                                AcText { Layout.alignment: Qt.AlignRight; Layout.maximumWidth: 96; text: line.mistake.type ?? ""; font.pixelSize: 11; color: Theme.secondary; wrapMode: Text.WordWrap; horizontalAlignment: Text.AlignRight }
                            }
                        }
                        background: Rectangle {
                            color: line.mistake.active ? Theme.accent_soft : line.hovered ? Theme.ground : "transparent"
                            border.width: line.visualFocus ? 2 : Theme.contrast === "high" && line.mistake.active ? 1 : 0
                            border.color: line.visualFocus ? Theme.accent : Theme.ink
                            Rectangle { visible: line.mistake.active ?? false; width: 3; height: parent.height; color: Theme.accent }
                        }
                    }
                }
            }
        }
    }
}
