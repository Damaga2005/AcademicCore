// SPDX-License-Identifier: MIT
// Icono de trazo de la maqueta (rejilla de 24), teñido con un color del tema.
import QtQuick

Item {
    id: root
    property string path
    property color color: Theme.secondary
    property int size: 18
    implicitWidth: size
    implicitHeight: size
    Image {
        anchors.fill: parent
        sourceSize: Qt.size(root.size * 2, root.size * 2)
        source: "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke-width='1.8' stroke-linecap='round' stroke-linejoin='round' stroke='"
                + encodeURIComponent(root.color.toString()) + "'>" + root.path.replace(/"/g, "'") + "</svg>"
    }
}
