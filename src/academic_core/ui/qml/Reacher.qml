// SPDX-License-Identifier: MIT
// Baja la página hasta un elemento, y sigue ahí mientras lo de arriba termina de calcularse y crece; si se mueve la página a mano, la deja.
import QtQuick

Timer {
    id: down
    property var page
    property var item
    property int left: 0
    property real last: -1
    interval: 60
    repeat: true
    function go(i) {
        for (var p = i.parent; p && (p.contentY === undefined || p.contentHeight === undefined); p = p.parent) {}
        if (!p) return
        page = p; item = i; left = 40; last = -1
        restart()
    }
    onTriggered: {
        if (!page || !item || --left < 0 || page.moving || last >= 0 && Math.abs(page.contentY - last) > 1) { stop(); return }
        page.contentY = last = Math.max(0, Math.min(page.contentHeight - page.height, item.mapToItem(page.contentItem, 0, 0).y - 8))
    }
}
