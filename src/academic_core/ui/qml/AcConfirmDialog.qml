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
    width: Math.min(400, parent ? parent.width - 40 : 400)
    height: 56 + 44 + head.implicitHeight + body.implicitHeight
    padding: 22
    header: AcText { id: head; text: root.title; font.pixelSize: 16; font.weight: Font.DemiBold; leftPadding: 22; rightPadding: 22; topPadding: 20; elide: Text.ElideRight }
    contentItem: Item { implicitHeight: body.implicitHeight; AcText { id: body; width: root.width - 44; color: Theme.secondary; wrapMode: Text.WordWrap } }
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
