// SPDX-License-Identifier: MIT
import QtQuick
import QtQuick.Controls.Basic

Popup {
    id: root
    property alias text: label.text
    property int duration: 2500
    function show(message) { text = message; open(); timer.restart() }
    parent: Overlay.overlay
    x: parent ? (parent.width - width) / 2 : 0
    y: parent ? parent.height - height - 24 : 0
    padding: 10
    width: parent ? Math.min(implicitWidth, parent.width - 24) : implicitWidth
    closePolicy: Popup.NoAutoClose
    contentItem: AcText { id: label; color: Theme.success_ink; font.pixelSize: 13; font.weight: Font.DemiBold; wrapMode: Text.WordWrap; Accessible.role: Accessible.AlertMessage; Accessible.name: text }
    background: Rectangle { radius: 8; color: Theme.success_bg }
    Timer { id: timer; interval: root.duration; onTriggered: root.close() }
}
