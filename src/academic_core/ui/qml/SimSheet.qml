// SPDX-License-Identifier: MIT
// El esquema de solo lectura: el mismo dibujo de Resolver, ajustado al ancho.
import QtQuick

Rectangle {
    id: root
    property var box
    readonly property var shown: box ?? ({x: 0, y: 0, w: 1, h: 1, items: []})  // al salir de la pantalla puede no haber ya dibujo
    property real most: 420
    property string said: shown.said ?? bench.circuit.text
    implicitHeight: Math.max(90, Math.min(most, shown.h * Math.min(1.25, (width - 12) / shown.w) + 12))
    radius: 10
    color: Theme.card
    border.color: Theme.hairline
    Accessible.role: Accessible.Graphic
    Accessible.name: "Esquema del circuito"
    Accessible.description: said
    Schematic {
        x: 6; y: 6
        width: root.width - 12; height: root.height - 12
        drawing: root.shown
        k: Math.min(1.25, width / root.shown.w, height / root.shown.h)
        ox: (width - root.shown.w * k) / 2 - root.shown.x * k
        oy: (height - root.shown.h * k) / 2 - root.shown.y * k
    }
}
