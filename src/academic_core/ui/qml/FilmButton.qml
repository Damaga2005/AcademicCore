// SPDX-License-Identifier: MIT
// «Guardar ▾» de un paso a paso: animación, vídeo, PDF o imágenes. `bridge` tiene `export(tipo)` (ui/step_film.py); con `source`, `export(source, tipo)` (ui/qml_films.py).
import QtQuick
import QtQuick.Controls.Basic

AcButton {
    id: root
    required property var bridge
    property string key: "film"
    property string source: ""
    function send(kind) { if (source === "") bridge.export(kind); else bridge.export(source, kind) }
    objectName: key
    small: true
    text: "Guardar ▾"
    Accessible.name: "Guardar el paso a paso"
    onClicked: files.open()
    AcMenu {
        id: files
        y: root.height + 4
        implicitWidth: 230
        MenuItem { text: "Animación GIF"; onTriggered: root.send("gif") }
        MenuItem { text: "Vídeo MP4"; onTriggered: root.send("mp4") }
        MenuItem { text: "PDF, un paso por página"; onTriggered: root.send("pdf") }
        MenuItem { text: "Imágenes PNG, una por paso"; onTriggered: root.send("png") }
    }
}
