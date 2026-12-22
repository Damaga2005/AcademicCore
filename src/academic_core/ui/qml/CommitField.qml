// SPDX-License-Identifier: MIT
// Campo que se da por bueno con Intro o al salir; si no se acepta, vuelve a lo que había.
import QtQuick
import QtQuick.Controls.Basic

TextField {
    id: root
    property string value
    property string name
    property bool mono: false
    signal committed(string text)
    function finish() {
        if (text === value) return
        committed(text)
        text = value
    }
    onValueChanged: text = value
    Component.onCompleted: text = value
    onEditingFinished: finish()
    Keys.onEscapePressed: event => { event.accepted = text !== value; text = value }
    padding: 7
    color: Theme.ink
    placeholderTextColor: Theme.tertiary
    selectionColor: Theme.accent_soft
    selectedTextColor: Theme.ink
    font.family: mono ? "monospace" : Theme.font
    font.pixelSize: 13
    Accessible.name: name
    background: Rectangle { radius: 8; color: Theme.card; border.width: root.activeFocus ? 2 : 1; border.color: root.activeFocus ? Theme.accent : Theme.border_control }
}
