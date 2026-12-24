// SPDX-License-Identifier: MIT
// El espectrograma: tiempo hacia la derecha, frecuencia hacia arriba. Al pinchar o con las flechas se elige un instante.
import QtQuick

Item {
    id: root
    readonly property var v: ear.view
    readonly property real gutter: 62
    implicitHeight: 280
    activeFocusOnTab: true
    Accessible.role: Accessible.Slider
    Accessible.name: "Espectrograma: instante " + v.at
    Accessible.focusable: true
    Keys.onLeftPressed: ear.look(v.share - 0.01)
    Keys.onRightPressed: ear.look(v.share + 0.01)
    Repeater {
        model: root.v.freqs
        AcText { required property string modelData; required property int index; width: root.gutter - 8; horizontalAlignment: Text.AlignRight; elide: Text.ElideRight; y: frame.y + frame.height * (1 - index / 4) - height / 2; text: modelData; font.pixelSize: 11; color: Theme.secondary }
    }
    Repeater {
        model: root.v.times
        AcText { required property string modelData; required property int index; x: Math.min(root.width - width, frame.x + frame.width * index / 4 - width / 2); y: frame.y + frame.height + 5; text: modelData; font.pixelSize: 11; color: Theme.secondary }
    }
    Rectangle {
        id: frame
        x: root.gutter; y: 8
        width: root.width - x - 14; height: root.height - 34
        color: Theme.field
        border.width: root.activeFocus ? 2 : 1
        border.color: root.activeFocus ? Theme.accent : Theme.hairline
        Image {
            objectName: "earImage"
            anchors.fill: parent; anchors.margins: 1
            smooth: true
            source: ear.picture(Theme.card, Theme.accent, Theme.ink, root.v.stamp + Number(root.v.look.range))
        }
        Rectangle { x: root.v.share * (parent.width - width); width: 2; height: parent.height; color: Theme.error_ink }
        MouseArea {
            id: mouse
            anchors.fill: parent
            hoverEnabled: true
            preventStealing: true
            onPressed: m => { root.forceActiveFocus(); ear.look(m.x / width) }
            onPositionChanged: m => { if (pressed) ear.look(m.x / width) }
        }
        Rectangle {
            visible: mouse.containsMouse
            x: Math.min(parent.width - width - 4, mouse.mouseX + 12); y: Math.max(4, mouse.mouseY - height - 6)
            width: tip.implicitWidth + 12; height: tip.implicitHeight + 6
            radius: 4; color: Theme.card; border.color: Theme.hairline
            AcText { id: tip; anchors.centerIn: parent; font.pixelSize: 11; text: (root.v.from + (root.v.to - root.v.from) * mouse.mouseX / frame.width).toFixed(3).replace(".", ",") + " s · " + Math.round(root.v.top * (1 - mouse.mouseY / frame.height)) + " Hz" }
        }
    }
}
