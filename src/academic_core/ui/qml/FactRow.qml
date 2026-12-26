// SPDX-License-Identifier: MIT
// Un nombre a la izquierda y su valor a la derecha; los dos bajan de línea antes que pisarse.
import QtQuick

Item {
    id: root
    property var fact: ["", ""]     // [nombre, valor]
    property int size: 14
    readonly property real gap: 12
    readonly property bool fits: tag.implicitWidth + value.implicitWidth + gap <= width
    width: parent.width
    height: Math.max(tag.height, value.height) + 6
    AcText { id: tag; width: root.fits ? implicitWidth : Math.min(implicitWidth, root.width * 0.48); wrapMode: Text.WordWrap; text: root.fact[0]; font.pixelSize: root.size; color: Theme.secondary }
    AcText { id: value; anchors.right: parent.right; width: Math.min(implicitWidth, root.width - tag.width - root.gap); wrapMode: Text.WordWrap; horizontalAlignment: Text.AlignRight; text: root.fact[1]; font.pixelSize: root.size; font.weight: Font.DemiBold }
}
