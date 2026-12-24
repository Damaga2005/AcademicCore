// SPDX-License-Identifier: MIT
import QtQuick
import QtQuick.Controls.Basic

Menu {
    id: root
    padding: 4
    implicitWidth: 200
    delegate: MenuItem {
        id: entry
        contentItem: AcText { text: entry.text; font.pixelSize: 13; opacity: entry.enabled ? 1 : 0.45 }
        background: Rectangle { implicitHeight: 30; radius: 6; color: entry.highlighted ? Theme.accent_soft : "transparent" }
    }
    background: Rectangle { implicitWidth: 200; radius: 10; color: Theme.popover; border.color: Theme.hairline }
}
