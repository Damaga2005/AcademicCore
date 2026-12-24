// SPDX-License-Identifier: MIT
// Texto de varias líneas; `committed` al salir si ha cambiado, `edited` según se escribe.
import QtQuick
import QtQuick.Controls.Basic

Column {
    id: root
    property string label
    property string name: label
    property string value  // lo guardado
    property alias text: area.text
    property alias placeholderText: area.placeholderText
    property int lines: 3
    signal committed(string text)
    signal edited(string text)  // en cada cambio del teclado
    onValueChanged: if (!area.activeFocus) area.text = value
    Component.onCompleted: if (value) area.text = value
    Component.onDestruction: if (area.activeFocus && area.text !== value) committed(area.text)
    spacing: 4
    AcText { visible: root.label !== ""; text: root.label; font.pixelSize: 12; color: Theme.tertiary }
    TextArea {
        id: area
        width: root.width
        height: Math.max(implicitHeight, root.lines * 19 + 18)
        padding: 9
        wrapMode: TextArea.Wrap
        color: Theme.ink
        placeholderTextColor: Theme.tertiary
        selectionColor: Theme.accent_soft
        selectedTextColor: Theme.ink
        font.family: Theme.font
        font.pixelSize: 13
        KeyNavigation.priority: KeyNavigation.BeforeItem  // Tab pasa al siguiente campo
        KeyNavigation.tab: nextItemInFocusChain(true)
        KeyNavigation.backtab: nextItemInFocusChain(false)
        Accessible.name: root.name
        onTextChanged: if (activeFocus) root.edited(text)
        onActiveFocusChanged: if (!activeFocus && text !== root.value) root.committed(text)
        background: Rectangle { radius: 8; color: Theme.card; border.width: area.activeFocus ? 2 : 1; border.color: area.activeFocus ? Theme.accent : Theme.border_control }
    }
}
