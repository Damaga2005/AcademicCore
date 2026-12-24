// SPDX-License-Identifier: MIT
// La gráfica del resultado, plana o en el espacio.
import QtQuick

AcCard {
    id: root
    readonly property var v: maths.view
    readonly property real inside: width - 2 * Theme.card_x
    AcCardHead { width: root.inside; title: "Gráfica" }
    AcPlot { objectName: "mathPlot"; visible: !!root.v.plot; width: root.inside; height: root.inside > 600 ? 340 : 280; figure: maths.plot; options: maths.marks }
    AcScene3D { objectName: "mathSpace"; visible: !!root.v.space; width: root.inside; height: 380; figure: maths.space }
    AcText { visible: text !== ""; width: root.inside; wrapMode: Text.WordWrap; text: root.v.about ?? ""; font.pixelSize: 12; color: Theme.secondary }
}
