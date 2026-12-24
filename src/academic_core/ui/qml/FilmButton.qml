// SPDX-License-Identifier: MIT
// «Guardar ▾» de un paso a paso: animación, vídeo, PDF o imágenes. `bridge` tiene `export(tipo)` (ui/step_film.py).
import QtQuick
import QtQuick.Controls.Basic

AcButton {
    id: root
    required property var bridge
    property string key: "film"
    objectName: key
    small: true
    text: "Guardar ▾"
    Accessible.name: "Guardar el paso a paso"
    onClicked: files.open()
    AcMenu {
        id: files
        y: root.height + 4
        implicitWidth: 230
        MenuItem { text: "Animación GIF"; onTriggered: root.bridge.export("gif") }
        MenuItem { text: "Vídeo MP4"; onTriggered: root.bridge.export("mp4") }
        MenuItem { text: "PDF, un paso por página"; onTriggered: root.bridge.export("pdf") }
        MenuItem { text: "Imágenes PNG, una por paso"; onTriggered: root.bridge.export("png") }
    }
}
