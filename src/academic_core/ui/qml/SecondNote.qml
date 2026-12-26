// SPDX-License-Identifier: MIT
// Lo que dice la IA de este equipo al leer el mismo enunciado por su cuenta.
import QtQuick

Rectangle {
    id: root
    objectName: "physSecond"
    property var second                                     // physics.second o maths.second
    readonly property var v: second.view
    visible: v.text !== ""
    height: words.implicitHeight + 20
    radius: 8
    color: v.warn ? Theme.warning_bg : v.state === "same" ? Theme.accent_soft : Theme.inset
    Column {
        id: words
        x: 12; y: 10
        width: parent.width - 24
        spacing: 8
        AcText { objectName: "physSecondText"; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: root.v.warn ? Theme.warning_ink : Theme.ink; text: root.v.text; Accessible.role: Accessible.AlertMessage; Accessible.name: text }
        AcButton { objectName: "physSecondShow"; visible: root.v.other; small: true; text: "Ver la lectura de la IA"; onClicked: root.second.show() }
    }
}
