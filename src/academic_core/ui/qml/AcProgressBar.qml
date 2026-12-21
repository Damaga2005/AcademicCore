// SPDX-License-Identifier: MIT
import QtQuick
import QtQuick.Controls.Basic

ProgressBar {
    id: root
    implicitWidth: 220
    implicitHeight: 8
    padding: 0
    background: Rectangle { radius: 4; color: Theme.contrast === "high" ? Theme.hairline : Theme.ground }
    contentItem: Item {
        Rectangle { width: root.visualPosition * parent.width; height: parent.height; radius: 4; color: Theme.accent }
    }
}
