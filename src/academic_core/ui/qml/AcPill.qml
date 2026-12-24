// SPDX-License-Identifier: MIT
import QtQuick
import QtQuick.Controls.Basic

Rectangle {
    property alias text: label.text
    property string tone: "mute"  // mute | ok | warn | bad | accent
    implicitWidth: label.implicitWidth + 18
    implicitHeight: label.implicitHeight + 6
    radius: height / 2
    color: ({ok: Theme.success_bg, warn: Theme.warning_bg, bad: Theme.error_bg, accent: Theme.accent_soft})[tone] ?? Theme.idle_bg
    border.width: Theme.contrast === "high" ? 1 : 0
    border.color: label.color
    AcText {
        id: label
        anchors.centerIn: parent
        font.pixelSize: 12
        font.weight: Font.DemiBold
        color: ({ok: Theme.success_ink, warn: Theme.warning_ink, bad: Theme.error_ink, accent: Theme.accent_text})[parent.tone] ?? Theme.idle_ink
    }
}
