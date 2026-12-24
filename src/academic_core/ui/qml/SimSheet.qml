// SPDX-License-Identifier: MIT
// El esquema de solo lectura: el mismo dibujo de Resolver, ajustado al ancho.
import QtQuick

Rectangle {
    id: root
    property var box
    property real most: 420
    implicitHeight: Math.max(90, Math.min(most, box.h * Math.min(1.25, (width - 12) / box.w) + 12))
    radius: 10
    color: Theme.card
    border.color: Theme.hairline
    Accessible.role: Accessible.Graphic
    Accessible.name: "Esquema del circuito"
    Accessible.description: bench.circuit.text
    Schematic {
        x: 6; y: 6
        width: root.width - 12; height: root.height - 12
        drawing: root.box
        k: Math.min(1.25, width / root.box.w, height / root.box.h)
        ox: (width - root.box.w * k) / 2 - root.box.x * k
        oy: (height - root.box.h * k) / 2 - root.box.y * k
    }
}
