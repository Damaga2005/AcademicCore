// SPDX-License-Identifier: MIT
// El número de un tema, en su color.
import QtQuick

Rectangle {
    property int number
    readonly property color tint: Theme.series[Math.max(0, number - 1) % Theme.series.length]
    implicitWidth: 22; implicitHeight: 22
    radius: 6
    color: Qt.alpha(tint, 0.1)
    border.width: Theme.contrast === "high" ? 1 : 0
    border.color: tint
    AcText { anchors.centerIn: parent; text: parent.number; font.pixelSize: 12; font.weight: Font.Bold; color: Theme.contrast === "high" ? Theme.ink : parent.tint }
}
