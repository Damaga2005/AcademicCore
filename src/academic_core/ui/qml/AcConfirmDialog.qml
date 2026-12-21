// SPDX-License-Identifier: MIT
import QtQuick
import QtQuick.Controls.Basic

Dialog {
    id: root
    property alias message: body.text
    property string acceptText: "Aceptar"
    property string rejectText: "Cancelar"
    parent: Overlay.overlay
    anchors.centerIn: parent
    modal: true
    width: 400
    padding: 22
    header: AcText { text: root.title; font.pixelSize: 16; font.weight: Font.DemiBold; leftPadding: 22; topPadding: 20 }
    contentItem: AcText { id: body; color: Theme.secondary; wrapMode: Text.WordWrap }
    footer: Item {
        implicitHeight: 56
        Row {
            anchors.right: parent.right
            anchors.rightMargin: 22
            spacing: 8
            AcButton { text: root.rejectText; onClicked: root.reject() }
            AcButton { text: root.acceptText; kind: "primary"; onClicked: root.accept() }
        }
    }
    background: Rectangle { radius: 16; color: Theme.card; border.color: Theme.hairline }
}
