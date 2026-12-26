// SPDX-License-Identifier: MIT
// Estado de un ejercicio: ✓, ✗, ↻ o un círculo vacío.
import QtQuick

Rectangle {
    property string sign
    property string tone
    property int size: 22
    readonly property var pair: ({ok: [Theme.success_bg, Theme.success_ink], bad: [Theme.error_bg, Theme.error_ink], warn: [Theme.warning_bg, Theme.warning_ink]})[tone] ?? ["transparent", Theme.border_control]
    implicitWidth: size; implicitHeight: size
    radius: size / 2
    color: pair[0]
    border.width: tone === "" ? 1.5 : Theme.contrast === "high" ? 1 : 0
    border.color: pair[1]
    AcText { anchors.centerIn: parent; text: parent.sign; font.pixelSize: parent.size * 0.55; font.weight: Font.Bold; color: parent.pair[1] }
}
