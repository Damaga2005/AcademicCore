// SPDX-License-Identifier: MIT
// Un grupo de ajustes: rótulo, tarjeta con una fila por ajuste y nota.
import QtQuick

Column {
    id: root
    property string title
    property string note
    default property alias rows: list.data
    width: parent ? parent.width : 0
    AcText { width: parent.width - 8; x: 4; bottomPadding: 8; text: root.title; font.pixelSize: 11; font.weight: Font.DemiBold; font.capitalization: Font.AllUppercase; font.letterSpacing: 0.6; color: Theme.tertiary; wrapMode: Text.WordWrap; Accessible.role: Accessible.Heading; Accessible.name: text }
    Item {
        width: parent.width
        height: list.implicitHeight
        CardBack { anchors.fill: parent }
        Column { id: list; width: parent.width }
    }
    AcText { visible: root.note !== ""; x: 4; width: parent.width - 8; topPadding: 6; text: root.note; font.pixelSize: 12; color: Theme.tertiary; wrapMode: Text.WordWrap }
    Item { width: 1; height: 22 }
}
