// SPDX-License-Identifier: MIT
import QtQuick
import QtQuick.Controls.Basic

Item {
    id: root
    property var model: []
    property int currentIndex: 0
    property bool controlled: false  // `currentIndex` enlazado: solo avisa, no lo pisa
    signal picked(int index)
    implicitWidth: row.implicitWidth
    implicitHeight: row.implicitHeight + 1
    Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Theme.hairline }
    Row {
        id: row
        spacing: 22
        Repeater {
            model: root.model
            AbstractButton {
                id: tab
                required property int index
                required property string modelData
                readonly property bool current: root.currentIndex === index
                text: modelData
                topPadding: 4; bottomPadding: 10
                onClicked: { if (!root.controlled) root.currentIndex = index; root.picked(index) }
                Keys.onReturnPressed: clicked()
                contentItem: AcText {
                    text: tab.text
                    color: tab.current ? Theme.ink : Theme.secondary
                    font.weight: tab.current ? Font.DemiBold : Font.Medium
                    font.underline: tab.visualFocus
                }
                background: Item {
                    Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 2; color: Theme.accent; visible: tab.current }
                }
            }
        }
    }
}
