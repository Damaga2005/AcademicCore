// SPDX-License-Identifier: MIT
// Etiqueta pequeña y cuadrada: tipo de día (A, B, NL).
import QtQuick

Rectangle {
    property alias text: label.text
    property string tone
    readonly property var pair: ({warn: [Theme.warning_bg, Theme.warning_ink], accent: [Theme.accent_soft, Theme.accent_text],
                                  ok: [Theme.success_bg, Theme.success_ink], bad: [Theme.error_bg, Theme.error_ink]})[tone] ?? [Theme.ground, Theme.secondary]
    visible: text !== ""
    implicitWidth: label.implicitWidth + 12
    implicitHeight: label.implicitHeight + 3
    radius: 5
    color: pair[0]
    border.width: Theme.contrast === "high" ? 1 : 0
    border.color: pair[1]
    AcText { id: label; anchors.centerIn: parent; font.pixelSize: 10; font.weight: Font.Bold; color: parent.pair[1] }
}
