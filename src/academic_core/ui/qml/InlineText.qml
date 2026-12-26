// SPDX-License-Identifier: MIT
// Texto que se cambia en el sitio: pulsar o Intro lo abre; Intro o salir guarda, Esc lo deja.
import QtQuick
import QtQuick.Controls.Basic

Item {
    id: root
    property string text
    property string name: "Editar: " + text
    property bool struck: false
    property bool editing: false
    signal committed(string text)
    implicitHeight: editing ? input.implicitHeight : shown.implicitHeight + 4
    implicitWidth: 120
    function finish(keep) {
        if (!editing) return
        editing = false
        if (keep && input.text.trim() !== root.text) committed(input.text)
    }
    AbstractButton {
        id: view
        anchors.fill: parent
        visible: !root.editing
        text: root.text
        Accessible.name: root.name
        onClicked: { input.text = root.text; root.editing = true; input.forceActiveFocus() }
        Keys.onReturnPressed: clicked()
        HoverHandler { cursorShape: Qt.IBeamCursor }
        contentItem: AcText {
            id: shown
            text: root.text
            font.pixelSize: 13
            font.strikeout: root.struck
            color: root.struck ? Theme.tertiary : Theme.ink
            wrapMode: Text.Wrap
            verticalAlignment: Text.AlignVCenter
        }
        background: Rectangle { radius: 4; color: "transparent"; border.width: view.visualFocus ? 2 : 0; border.color: Theme.accent }
    }
    TextField {
        id: input
        visible: root.editing
        width: root.width
        padding: 4
        color: Theme.ink
        selectionColor: Theme.accent_soft
        selectedTextColor: Theme.ink
        font.family: Theme.font
        font.pixelSize: 13
        Accessible.name: root.name
        Keys.onReturnPressed: { root.finish(true); view.forceActiveFocus() }
        Keys.onEscapePressed: { root.finish(false); view.forceActiveFocus() }
        onActiveFocusChanged: if (!activeFocus) root.finish(true)
        background: Rectangle { radius: 4; color: Theme.card; border.width: 2; border.color: Theme.accent }
    }
}
