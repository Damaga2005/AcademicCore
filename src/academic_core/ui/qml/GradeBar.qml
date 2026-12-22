// SPDX-License-Identifier: MIT
// Barra 0–10: obtenido (verde), perdido (rojo) y lo que queda.
import QtQuick

Rectangle {
    property real obtained: 0
    property real lost: 0
    radius: height / 2
    color: Theme.ground
    border.width: Theme.contrast === "high" ? 1 : 0
    border.color: Theme.hairline
    Rectangle { width: parent.width * parent.obtained; height: parent.height; radius: parent.radius; color: Theme.success_ink }
    Rectangle { x: parent.width * parent.obtained; width: parent.width * parent.lost; height: parent.height; color: Theme.error_ink; opacity: Theme.contrast === "high" ? 1 : 0.35 }
}
