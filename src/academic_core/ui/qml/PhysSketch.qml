// SPDX-License-Identifier: MIT
// El dibujo de un problema. Los trazos llegan de `application/physics_sketches.py`; aquí, los colores.
import QtQuick
import AcademicCore 1.0

SketchItem {
    id: root
    property var drawing: null
    sketch: drawing
    family: Theme.font
    colors: ({ "body": Theme.ink, "ground": Theme.secondary, "soft": Theme.secondary, "weight": Theme.series[1], "normal": Theme.series[0], "friction": Theme.series[3], "force": Theme.series[2], "speed": Theme.series[4], "ray": Theme.series[1], "plus": Theme.series[3], "minus": Theme.series[0], "fill": Theme.ground, "card": Theme.card, "ink": Theme.ink })
    Accessible.role: Accessible.Graphic
    Accessible.name: "Dibujo del problema"
    Accessible.description: summary
}
