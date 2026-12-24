// SPDX-License-Identifier: MIT
import QtQuick
import QtQuick.Controls.Basic

Column {
    id: root
    property string label
    property string name            // lo que lee el lector de pantalla si no hay etiqueta
    property alias text: input.text
    property alias placeholderText: input.placeholderText
    signal accepted()
    signal edited()
    function focusInput() { input.forceActiveFocus(); input.selectAll() }
    spacing: 4
    AcText { visible: root.label; width: input.width; wrapMode: Text.WordWrap; text: root.label; font.pixelSize: 12; color: Theme.tertiary }
    TextField {
        id: input
        width: root.width > 0 ? root.width : 220
        color: Theme.ink
        placeholderTextColor: Theme.tertiary
        selectionColor: Theme.accent_soft
        selectedTextColor: Theme.ink
        font.family: Theme.font
        font.pixelSize: 13
        padding: 8
        Accessible.name: root.name || root.label || root.placeholderText
        onTextEdited: root.edited()
        Keys.onReturnPressed: event => { root.accepted(); event.accepted = false }  // en un diálogo, además guarda
        background: Rectangle {
            radius: 8
            color: Theme.card
            border.width: input.activeFocus ? 2 : 1
            border.color: input.activeFocus ? Theme.accent : Theme.border_control
        }
    }
}
