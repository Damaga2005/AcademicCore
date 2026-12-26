// SPDX-License-Identifier: MIT
// Cabecera de tarjeta de la maqueta: título, nota gris y enlaces a la derecha.
import QtQuick
import QtQuick.Layouts

RowLayout {
    id: root
    property string title
    property string note
    property int size: 15
    default property alias links: right.data
    spacing: 10
    AcText { id: label; text: root.title; font.pixelSize: root.size; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
    AcText { Layout.fillWidth: true; Layout.alignment: Qt.AlignBaseline; text: root.note; font.pixelSize: 12; color: Theme.tertiary; elide: Text.ElideRight }
    Row { id: right; spacing: 14 }
}
