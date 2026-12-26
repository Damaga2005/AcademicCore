// SPDX-License-Identifier: MIT
// Un aviso dentro de una tarjeta: el lector de pantalla lo anuncia.
import QtQuick

Rectangle {
    property alias text: words.text
    width: parent.width
    height: words.implicitHeight + 20
    radius: 8
    color: Theme.warning_bg
    AcText { id: words; x: 12; y: 10; width: parent.width - 24; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.warning_ink; Accessible.role: Accessible.AlertMessage; Accessible.name: text }
}
