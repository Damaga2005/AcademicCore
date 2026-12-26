// SPDX-License-Identifier: MIT
// Página que se desplaza; lo enfocado con el teclado queda siempre a la vista.
import QtQuick
import QtQuick.Controls.Basic

Flickable {
    id: root
    default property alias content: page.data
    property alias spacing: page.spacing
    clip: true
    contentWidth: width
    contentHeight: page.implicitHeight + 40
    boundsBehavior: Flickable.StopAtBounds
    maximumFlickVelocity: 2600
    flickDeceleration: 3200
    ScrollBar.vertical: ScrollBar {}
    readonly property Item focused: Window.activeFocusItem
    onFocusedChanged: {
        for (var p = focused; p && p !== page; p = p.parent) {}
        if (!p) return
        var y = focused.mapToItem(page, 0, 0).y
        if (y < contentY) contentY = Math.max(0, y - 8)
        else if (y + focused.height > contentY + height) contentY = Math.min(y + focused.height + 8 - height, contentHeight - height)
    }
    Column { id: page; width: root.width }
}
