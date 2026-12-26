// SPDX-License-Identifier: MIT
import QtQuick
import QtQuick.Controls.Basic

Rectangle {
    id: root
    property var model: []
    property int currentIndex: 0  // -1: ninguna
    property var tones: []  // color del texto elegido, por posición
    property bool small: false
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
                leftPadding: root.small ? 9 : 13; rightPadding: leftPadding
                Accessible.checked: root.currentIndex === index
                onClicked: { if (!root.controlled) root.currentIndex = index; root.picked(index) }
                Keys.onReturnPressed: clicked()
                contentItem: AcText {
                    text: seg.text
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
