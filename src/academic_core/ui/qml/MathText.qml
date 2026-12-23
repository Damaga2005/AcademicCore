// SPDX-License-Identifier: MIT
// Una fórmula del motor; si no se sabe dibujar, su texto.
import QtQuick
import AcademicCore 1.0

Item {
    id: root
    property string tex
    property string show
    property real size: 18
    property color color: Theme.ink
    property bool strong: false
    readonly property bool drawn: formula.valid
    implicitWidth: drawn ? formula.implicitWidth : words.implicitWidth
    implicitHeight: drawn ? formula.implicitHeight : words.implicitHeight
    Accessible.role: Accessible.StaticText
    Accessible.name: root.show || formula.spoken || root.tex
    Formula { id: formula; source: root.tex; pixelSize: root.size; room: root.width; color: root.color; visible: valid }
    AcText { id: words; visible: !formula.valid; width: root.width; wrapMode: Text.Wrap; text: root.show || root.tex; font.pixelSize: Math.min(root.size, root.strong ? 17 : 14); font.weight: root.strong ? Font.DemiBold : Font.Normal; color: root.color }
}
