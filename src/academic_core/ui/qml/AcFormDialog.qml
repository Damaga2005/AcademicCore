// SPDX-License-Identifier: MIT
// Diálogo con formulario: «Guardar» llama a `save()` y solo se cierra si devuelve verdadero.
import QtQuick
import QtQuick.Controls.Basic

Dialog {
    id: root
    default property alias content: body.data
    property string saveText: "Guardar"
    property string error
    property bool cancelable: true  // sin nada que cancelar: un solo botón, e Intro no cierra
    property var save: function() { return true }
    property alias extra: left.data
    function submit() { if (save()) accept() }
    parent: Overlay.overlay
    anchors.centerIn: parent
    modal: true
    width: Math.min(520, parent ? parent.width - 40 : 520)
    height: Math.min(implicitHeight, parent ? parent.height - 40 : implicitHeight)
    padding: 22
    header: AcText { text: root.title; font.pixelSize: 16; font.weight: Font.DemiBold; leftPadding: 22; rightPadding: 22; topPadding: 20; wrapMode: Text.WordWrap }
    contentItem: Flickable {
        implicitHeight: body.implicitHeight
        contentHeight: body.implicitHeight
        contentWidth: width
        clip: contentHeight > height
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar {}
        Column {
            id: body
            width: parent.width
            spacing: 14
            Keys.onReturnPressed: if (root.cancelable) root.submit()
            Keys.onEnterPressed: if (root.cancelable) root.submit()
        }
    }
    footer: Column {
        AcText {
            objectName: "formError"
            visible: text !== ""
            x: 22
            width: parent.width - 44
            bottomPadding: 12
            text: root.error
            color: Theme.error_ink
            wrapMode: Text.WordWrap
            Accessible.role: Accessible.AlertMessage
            Accessible.name: text
        }
        Item {
            width: parent.width
            height: 56
            Row { id: left; x: 22; anchors.verticalCenter: actions.verticalCenter }
            Row {
                id: actions
                anchors.right: parent.right
                anchors.rightMargin: 22
                spacing: 8
                AcButton { visible: root.cancelable; text: "Cancelar"; onClicked: root.reject() }
                AcButton { objectName: "formSave"; text: root.saveText; kind: "primary"; onClicked: root.submit() }
            }
        }
    }
    background: Rectangle { radius: 16; color: Theme.card; border.color: Theme.hairline }
}
