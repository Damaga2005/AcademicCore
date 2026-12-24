// SPDX-License-Identifier: MIT
// Fecha escrita (18/12/2026) o elegida en un mes: flechas para el día, Av Pág y Re Pág para el mes, Intro para tomarlo.
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Item {
    id: root
    property alias label: field.label
    property alias text: field.text
    readonly property var names: ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
    property date at: new Date()                             // el día señalado en el mes abierto
    function written() {
        var m = /^\s*(\d{1,2})\/(\d{1,2})\/(\d{4})\s*$/.exec(field.text)
        var d = m ? new Date(+m[3], +m[2] - 1, +m[1]) : new Date()
        return m && d.getMonth() !== +m[2] - 1 ? new Date() : d         // 31/02/2026 no es un día
    }
    function look(day) {
        at = day
        grid.year = day.getFullYear()
        grid.month = day.getMonth()
        Qt.callLater(function() { var c = Array.from(grid.contentItem.children).find(i => i.on === true); if (c && popup.opened) c.forceActiveFocus(Qt.TabFocusReason) })
    }
    function turn(by) { look(new Date(at.getFullYear(), at.getMonth() + by, Math.min(at.getDate(), new Date(at.getFullYear(), at.getMonth() + by + 1, 0).getDate()))) }
    function move(by) { look(new Date(at.getFullYear(), at.getMonth(), at.getDate() + by)) }
    implicitWidth: 220
    implicitHeight: field.implicitHeight
    AcField { id: field; width: root.width; name: label || "Fecha"; placeholderText: "18/12/2026" }
    AcButton {
        anchors { right: parent.right; bottom: parent.bottom; margins: 4 }
        small: true; kind: "ghost"
        text: "▾"
        Accessible.name: "Elegir en el calendario"
        objectName: "datePick"
        onClicked: { root.look(root.written()); popup.open() }
    }
    Popup {
        id: popup
        y: root.height + 4
        objectName: "datePopup"
        padding: 12
        width: 260
        focus: true
        onOpened: root.look(root.at)
        background: Rectangle { radius: 10; color: Theme.popover; border.color: Theme.hairline }
        contentItem: ColumnLayout {
            RowLayout {
                AcButton { small: true; kind: "ghost"; text: "‹"; Accessible.name: "Mes anterior"; onClicked: root.turn(-1) }
                AcText { Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter; text: root.names[grid.month] + " " + grid.year; font.weight: Font.DemiBold }
                AcButton { small: true; kind: "ghost"; text: "›"; Accessible.name: "Mes siguiente"; onClicked: root.turn(1) }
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
                    readonly property bool on: enabled && model.day === root.at.getDate()
                    enabled: model.month === grid.month
                    focusPolicy: on ? Qt.StrongFocus : Qt.ClickFocus
                    opacity: enabled ? 1 : 0
                    implicitHeight: 28
                    text: model.day
                    Accessible.name: model.day + " de " + root.names[model.month]
                    onClicked: { field.text = model.day + "/" + (model.month + 1) + "/" + model.year; popup.close() }
                    Keys.onReturnPressed: clicked()
                    Keys.onEnterPressed: clicked()
                    Keys.onLeftPressed: root.move(-1)
                    Keys.onRightPressed: root.move(1)
                    Keys.onUpPressed: root.move(-7)
                    Keys.onDownPressed: root.move(7)
                    Keys.onPressed: event => { if (event.key === Qt.Key_PageUp || event.key === Qt.Key_PageDown) { root.turn(event.key === Qt.Key_PageUp ? -1 : 1); event.accepted = true } }
                    contentItem: AcText { text: cell.text; font.pixelSize: 12; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter; color: cell.model.today ? Theme.accent_text : Theme.ink; font.weight: cell.model.today ? Font.Bold : Font.Normal }
                    background: Rectangle { radius: 6; color: cell.hovered || cell.on ? Theme.accent_soft : "transparent"; border.width: cell.visualFocus ? 2 : 0; border.color: Theme.accent }
                }
            }
        }
    }
}
