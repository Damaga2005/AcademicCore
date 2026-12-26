// SPDX-License-Identifier: MIT
// Fecha escrita (18/12/2026) o elegida en un mes.
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Item {
    id: root
    property alias label: field.label
    property alias text: field.text
    readonly property var names: ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
    implicitWidth: 220
    implicitHeight: field.implicitHeight
    AcField { id: field; width: root.width; placeholderText: "18/12/2026" }
    AcButton {
        anchors { right: parent.right; bottom: parent.bottom; margins: 4 }
        small: true; kind: "ghost"
        text: "▾"
        Accessible.name: "Elegir en el calendario"
        onClicked: {
            var now = new Date()
            grid.year = now.getFullYear()
            grid.month = now.getMonth()
            popup.open()
        }
    }
    Popup {
        id: popup
        y: root.height + 4
        padding: 12
        width: 260
        background: Rectangle { radius: 10; color: Theme.popover; border.color: Theme.hairline }
        contentItem: ColumnLayout {
            RowLayout {
                AcButton { small: true; kind: "ghost"; text: "‹"; Accessible.name: "Mes anterior"; onClicked: { if (grid.month === 0) { grid.year -= 1; grid.month = 11 } else grid.month -= 1 } }
                AcText { Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter; text: root.names[grid.month] + " " + grid.year; font.weight: Font.DemiBold }
                AcButton { small: true; kind: "ghost"; text: "›"; Accessible.name: "Mes siguiente"; onClicked: { if (grid.month === 11) { grid.year += 1; grid.month = 0 } else grid.month += 1 } }
            }
            Row {
                Repeater { model: ["L", "M", "X", "J", "V", "S", "D"]; AcText { required property string modelData; width: 236 / 7; horizontalAlignment: Text.AlignHCenter; text: modelData; font.pixelSize: 11; color: Theme.tertiary } }
            }
            MonthGrid {
                id: grid
                Layout.fillWidth: true
                locale: Qt.locale("es_ES")
                padding: 0; spacing: 0
                delegate: AbstractButton {
                    id: cell
                    required property var model
                    enabled: model.month === grid.month
                    opacity: enabled ? 1 : 0
                    implicitHeight: 28
                    text: model.day
                    Accessible.name: model.day + " de " + root.names[model.month]
                    onClicked: { field.text = model.day + "/" + (model.month + 1) + "/" + model.year; popup.close() }
                    Keys.onReturnPressed: clicked()
                    contentItem: AcText { text: cell.text; font.pixelSize: 12; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter; color: cell.model.today ? Theme.accent_text : Theme.ink; font.weight: cell.model.today ? Font.Bold : Font.Normal }
                    background: Rectangle { radius: 6; color: cell.hovered ? Theme.accent_soft : "transparent"; border.width: cell.visualFocus ? 2 : 0; border.color: Theme.accent }
                }
            }
        }
    }
}
