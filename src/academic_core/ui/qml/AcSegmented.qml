// SPDX-License-Identifier: MIT
import QtQuick
import QtQuick.Controls.Basic

Rectangle {
    id: root
    property var model: []
    property int currentIndex: 0  // -1: ninguna
    property var tones: []  // color del texto elegido, por posición
    property bool small: false
    property real room: 0  // si se dice, no pasa de ese ancho: quita aire a los lados y, si aún no cabe, recorta los nombres
    readonly property real words: { let all = 0; for (let i = 0; i < parts.count; i++) all += parts.itemAt(i)?.contentItem.implicitWidth ?? 0; return all }
    readonly property real gaps: 6 + row.spacing * Math.max(0, parts.count - 1)
    readonly property real air: small ? 9 : 13
    readonly property bool tight: room > 0 && words + gaps + parts.count * air * 2 > room
    readonly property real squeeze: tight ? Math.min(1, (room - gaps - parts.count * 8 - 1) / Math.max(1, words)) : 1
    property bool controlled: false  // `currentIndex` enlazado: solo avisa, no lo pisa
    signal picked(int index)
    function spot(i) { const b = parts.itemAt(i); return b ? [row.x + b.x, b.width] : [0, 0] }   // dónde cae una opción
    implicitWidth: row.implicitWidth + 6
    implicitHeight: row.implicitHeight + 6
    radius: 10
    color: Theme.ground
    border.color: Theme.hairline
    Row {
        id: row
        anchors.centerIn: parent
        spacing: 3
        Repeater {
            id: parts
            model: root.model
            AbstractButton {
                id: seg
                required property int index
                required property string modelData
                text: modelData
                padding: root.small ? 3 : 6
                leftPadding: root.tight ? 4 : root.air; rightPadding: leftPadding
                width: root.squeeze < 1 ? contentItem.implicitWidth * root.squeeze + 8 : implicitWidth
                Accessible.checked: root.currentIndex === index
                onClicked: { if (!root.controlled) root.currentIndex = index; root.picked(index) }
                Keys.onReturnPressed: clicked()
                contentItem: AcText {
                    text: seg.text
                    elide: Text.ElideRight
                    font.pixelSize: root.small ? 12 : 13
                    font.weight: root.currentIndex === seg.index ? Font.DemiBold : Font.Normal
                    color: root.currentIndex === seg.index ? root.tones[seg.index] ?? Theme.ink : Theme.secondary
                }
                background: Rectangle {
                    radius: 8
                    color: root.currentIndex === seg.index ? Theme.card : "transparent"
                    border.width: seg.visualFocus ? 2 : Theme.contrast === "high" && root.currentIndex === seg.index ? 1 : 0
                    border.color: seg.visualFocus ? Theme.accent : Theme.ink
                }
            }
        }
    }
}
