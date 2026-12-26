// SPDX-License-Identifier: MIT
import QtQuick
import QtQuick.Controls.Basic

ComboBox {
    id: root
    font.family: Theme.font
    font.pixelSize: 13
    implicitWidth: 220
    implicitHeight: 34
    contentItem: AcText {
        leftPadding: 10
        text: root.displayText
        font: root.font
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
    }
    indicator: AcText { x: root.width - width - 10; anchors.verticalCenter: parent.verticalCenter; text: "▾"; color: Theme.tertiary }
    background: Rectangle {
        radius: 8
        color: Theme.card
        border.width: root.visualFocus ? 2 : 1
        border.color: root.visualFocus ? Theme.accent : Theme.border_control
    }
    delegate: ItemDelegate {
        id: option
        required property int index
        required property string modelData
        width: root.width - 8
        highlighted: root.highlightedIndex === index
        contentItem: AcText { text: option.modelData; font.pixelSize: 13 }
        background: Rectangle { radius: 6; color: option.highlighted ? Theme.accent_soft : "transparent" }
    }
    popup: Popup {
        y: root.height + 2
        width: root.width
        padding: 4
        implicitHeight: Math.min(contentItem.implicitHeight + 8, 320)
        contentItem: ListView { clip: true; implicitHeight: contentHeight; model: root.delegateModel }
        background: Rectangle { radius: 10; color: Theme.popover; border.color: Theme.hairline }
    }
}
