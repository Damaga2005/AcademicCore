// SPDX-License-Identifier: MIT
// Campo de una línea que avisa según se escribe (`typed`); el valor guardado no pisa lo que se está tecleando.
import QtQuick
import QtQuick.Controls.Basic

Column {
    id: root
    property string label
    property string name: label
    property string value
    property alias placeholderText: input.placeholderText
    property alias text: input.text
    property bool bold: false
    property bool compact: false
    signal typed(string text)
    function put() { input.text = value; input.cursorPosition = 0 }  // si no cabe, se ve el principio
    onValueChanged: if (!input.activeFocus) put()
    Component.onCompleted: put()
    spacing: 4
    AcText { visible: root.label !== ""; text: root.label; font.pixelSize: 12; color: Theme.tertiary }
    TextField {
        id: input
        width: root.width
        padding: root.compact ? 5 : 8
        color: Theme.ink
        placeholderTextColor: Theme.tertiary
        selectionColor: Theme.accent_soft
        selectedTextColor: Theme.ink
        font.family: Theme.font
        font.pixelSize: root.compact ? 12 : 13
        font.weight: root.bold ? Font.DemiBold : Font.Normal
        Accessible.name: root.name
        onTextEdited: root.typed(text)
        background: Rectangle { radius: root.compact ? 6 : 8; color: Theme.card; border.width: input.activeFocus ? 2 : 1; border.color: input.activeFocus ? Theme.accent : Theme.border_control }
    }
}
