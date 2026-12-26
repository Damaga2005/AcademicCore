// SPDX-License-Identifier: MIT
// «Esto es de otro laboratorio»: lo dice y lo abre allí con lo que se ha escrito.
import QtQuick

Flow {
    id: root
    property var place: ({})  // {lab, title, go}; sin ``go`` no se ve
    visible: !!place.go
    spacing: 10
    AcText { width: Math.min(implicitWidth, root.width); wrapMode: Text.WordWrap; topPadding: 4; font.pixelSize: 13; text: "Esto lo resuelve «" + (root.place.lab || "") + "»: " + (root.place.title || "") + "."; Accessible.role: Accessible.AlertMessage; Accessible.name: text }
    AcButton { objectName: "elsewhereOpen"; kind: "primary"; text: "Abrir allí ›"; Accessible.name: "Abrir en " + (root.place.lab || ""); onClicked: nav.go(root.place.go) }
}
