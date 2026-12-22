// SPDX-License-Identifier: MIT
// Netlist que se escribe: avisa (`edited`) un momento después de dejar de teclear, o al salir.
import QtQuick
import QtQuick.Controls.Basic

Rectangle {
    id: root
    property string value
    property string name
    property int lines: 10
    property alias text: area.text
    signal edited(string text)
    function flush() { if (wait.running) { wait.stop(); root.edited(area.text) } }
    onValueChanged: if (!area.activeFocus && area.text !== value) area.text = value
    Component.onCompleted: area.text = value
    Component.onDestruction: flush()
    implicitHeight: Math.max(area.implicitHeight, lines * 19 + 20)
    radius: 10
    color: Theme.card
    border.width: area.activeFocus ? 2 : 1
    border.color: area.activeFocus ? Theme.accent : Theme.border_control
    Timer { id: wait; interval: 700; onTriggered: root.edited(area.text) }
    TextArea {
        id: area
        anchors.fill: parent
        padding: 10
        textFormat: TextEdit.PlainText
        wrapMode: TextArea.WrapAtWordBoundaryOrAnywhere
        selectByMouse: true
        color: Theme.ink
        selectionColor: Theme.accent_soft
        selectedTextColor: Theme.ink
        font.family: "monospace"
        font.pixelSize: 13
        KeyNavigation.priority: KeyNavigation.BeforeItem
        KeyNavigation.tab: nextItemInFocusChain(true)
        KeyNavigation.backtab: nextItemInFocusChain(false)
        Accessible.name: root.name
        onTextChanged: if (activeFocus) wait.restart()
        onActiveFocusChanged: if (!activeFocus) { root.flush(); if (text !== root.value) text = root.value }
        background: null
    }
}
