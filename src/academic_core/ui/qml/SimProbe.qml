// SPDX-License-Identifier: MIT
// Sonda: V(nodo) o I(pieza), con el color de su curva.
import QtQuick
import QtQuick.Controls.Basic

AbstractButton {
    id: root
    property var probe: ({"id": "", "on": false, "index": -1})
    objectName: "probe:" + probe.id
    text: probe.id
    leftPadding: 10; rightPadding: 10; topPadding: 5; bottomPadding: 5
    Accessible.checkable: true
    Accessible.checked: probe.on
    onClicked: sim.toggleProbe(probe.id)
    Keys.onReturnPressed: clicked()
    HoverHandler { cursorShape: Qt.PointingHandCursor }
    contentItem: Row {
        spacing: 6
        Rectangle { visible: root.probe.on; anchors.verticalCenter: parent.verticalCenter; width: 9; height: 9; radius: 2; color: root.probe.on ? Theme.series[root.probe.index % Theme.series.length] : "transparent" }
        MonoText { text: root.text; color: root.probe.on ? Theme.ink : Theme.secondary; font.weight: root.probe.on ? Font.DemiBold : Font.Normal }
    }
    background: Rectangle {
        radius: height / 2
        color: root.probe.on || root.hovered ? Theme.ground : Theme.card
        border.width: root.visualFocus ? 2 : 1
        border.color: root.visualFocus ? Theme.accent : root.probe.on ? Theme.ink : Theme.hairline
    }
}
