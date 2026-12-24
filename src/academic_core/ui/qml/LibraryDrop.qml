// SPDX-License-Identifier: MIT
import QtQuick
import QtQuick.Controls.Basic

AbstractButton {
    id: root
    objectName: "libraryDrop"
    padding: 16
    Accessible.name: "Importar archivos o fotos"
    onClicked: shelf.chooseFiles()
    Keys.onReturnPressed: clicked()
    HoverHandler { cursorShape: Qt.PointingHandCursor }
    contentItem: AcText { text: shelf.busy ? "Leyendo los archivos…" : "Suelta aquí PDF, fotos o carpetas, o pulsa para elegir. Se guarda una copia."; font.pixelSize: 13; color: Theme.secondary; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap }
    background: Rectangle { radius: 12; color: drop.containsDrag || root.hovered ? Theme.accent_soft : "transparent"; border.width: root.visualFocus || drop.containsDrag ? 2 : 1; border.color: root.visualFocus || drop.containsDrag || root.hovered ? Theme.accent : Theme.border_control }
    DropArea { id: drop; anchors.fill: parent; onEntered: drag => drag.accepted = drag.hasUrls; onDropped: event => shelf.dropFiles(event.urls) }
}
