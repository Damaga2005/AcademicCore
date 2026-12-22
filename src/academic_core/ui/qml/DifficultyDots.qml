// SPDX-License-Identifier: MIT
// Dificultad en tres puntos; no se enseña si no consta.
import QtQuick

Row {
    property int level
    visible: level > 0
    spacing: 3
    Accessible.role: Accessible.StaticText
    Accessible.name: "Dificultad: " + (["", "fácil", "media", "difícil"][level] ?? "")
    Repeater { model: 3; Rectangle { required property int index; width: 6; height: 6; radius: 3; color: index < parent.level ? Theme.secondary : "transparent"; border.width: 1; border.color: index < parent.level ? Theme.secondary : Theme.border_control } }
}
