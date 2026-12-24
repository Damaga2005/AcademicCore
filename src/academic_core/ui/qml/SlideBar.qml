// SPDX-License-Identifier: MIT
// `AcSegmented` que se desliza cuando no cabe. A diferencia de `PickStrip`, cambia solo, como el original.
import QtQuick

Flickable {
    id: root
    property alias model: tabs.model
    property alias currentIndex: tabs.currentIndex
    property string label
    width: Math.min(tabs.implicitWidth, parent ? parent.width : tabs.implicitWidth)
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
    onCurrentIndexChanged: Qt.callLater(reveal)
    onWidthChanged: Qt.callLater(reveal)
    onContentWidthChanged: Qt.callLater(reveal)
    AcSegmented { id: tabs; Accessible.name: root.label }
}
