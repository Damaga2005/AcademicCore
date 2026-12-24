// SPDX-License-Identifier: MIT
// Un selector que se desliza cuando no cabe. `rows` son {id, text}; no cambia solo: avisa con `chosen`.
import QtQuick

Flickable {
    id: root
    property alias bar: tabs
    property var rows: []
    property string now
    signal chosen(string id)
    width: parent.width
    height: tabs.implicitHeight
    contentWidth: tabs.implicitWidth
    clip: true
    interactive: contentWidth > width
    flickableDirection: Flickable.HorizontalFlick
    function reveal() {   // la elegida, a la vista
        if (typeof tabs?.spot !== "function") return     // se está cerrando la pantalla
        const [x, w] = tabs.spot(tabs.currentIndex)
        contentX = Math.max(0, Math.min(Math.max(0, contentWidth - width), w ? x + w / 2 - width / 2 : 0))
    }
    onNowChanged: Qt.callLater(reveal)
    onWidthChanged: Qt.callLater(reveal)
    onContentWidthChanged: Qt.callLater(reveal)
    AcSegmented { id: tabs; controlled: true; model: root.rows.map(m => m.text); currentIndex: root.rows.findIndex(m => m.id === root.now); onPicked: index => root.chosen(root.rows[index].id) }
}
