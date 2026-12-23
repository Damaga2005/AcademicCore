// SPDX-License-Identifier: MIT
// Una cuenta hecha en papel: filas de casillas alineadas por la derecha, con rayas y el resultado resaltado.
import QtQuick

Column {
    id: root
    property var sheet: ({"title": "", "note": "", "rows": [], "chars": 1})
    readonly property int cell: Math.max(20, 10 + 8 * sheet.chars)
    readonly property int margin: Math.max(0, ...sheet.rows.map(r => r.label.length)) * 8 + 12
    spacing: 6
    AcText { text: root.sheet.title; font.pixelSize: 12; font.weight: Font.DemiBold; color: Theme.tertiary; Accessible.role: Accessible.Heading; Accessible.name: text }
    Flickable {
        width: parent.width
        height: grid.implicitHeight
        contentWidth: grid.implicitWidth
        clip: true
        interactive: contentWidth > width
        flickableDirection: Flickable.HorizontalFlick
        boundsBehavior: Flickable.StopAtBounds
        Column {
            id: grid
            Repeater {
                model: root.sheet.rows
                Item {
                    id: row
                    required property var modelData
                    objectName: "sheetRow"
                    implicitWidth: line.implicitWidth
                    implicitHeight: 24
                    Accessible.role: Accessible.StaticText
                    Accessible.name: (modelData.label + ": " + modelData.cells.map(c => c.t).join(" ")).trim()
                    Row {
                        id: line
                        MonoText { width: root.margin; height: 24; rightPadding: 12; horizontalAlignment: Text.AlignRight; verticalAlignment: Text.AlignVCenter; text: row.modelData.label; color: Theme.secondary }
                        Repeater {
                            model: row.modelData.cells
                            Rectangle {
                                id: box
                                required property var modelData
                                readonly property string tone: modelData.tone
                                readonly property bool full: modelData.t !== "" && ["good", "bad", "fill", "a", "b", "c"].includes(tone)
                                width: root.cell; height: 24
                                color: !full ? "transparent" : tone === "good" ? Theme.success_bg : tone === "bad" ? Theme.error_bg : tone === "b" ? Theme.warning_bg : tone === "c" ? Theme.idle_bg : Theme.accent_soft
                                MonoText {
                                    anchors.centerIn: parent
                                    text: box.modelData.t
                                    font.pixelSize: 13
                                    font.weight: ["", "dim", "c"].includes(box.tone) ? Font.Normal : Font.DemiBold
                                    color: box.tone === "good" ? Theme.success_ink : box.tone === "bad" ? Theme.error_ink : box.tone === "b" ? Theme.warning_ink : box.tone === "dim" ? Theme.secondary : ["hot", "fill", "a"].includes(box.tone) ? Theme.accent_text : Theme.ink
                                }
                            }
                        }
                    }
                    Rectangle { visible: row.modelData.rule; x: root.margin; width: parent.width - x; height: 1; color: Theme.border_control }
                }
            }
        }
    }
    AcText { visible: text !== ""; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.secondary; text: root.sheet.note }
}
