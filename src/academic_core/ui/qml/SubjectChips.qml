// SPDX-License-Identifier: MIT
// Las asignaturas en curso, con la elegida en negro. `source`: puente con `subjects` y `setSubject`.
import QtQuick
import QtQuick.Controls.Basic

Flow {
    id: root
    required property var source
    spacing: 8
    Repeater {
        model: root.source.subjects.length
        AbstractButton {
            id: chip
            required property int index
            readonly property var subject: root.source.subjects[index] ?? {id: "", name: "", series: 0, on: false}
            objectName: "subjectChip"
            text: subject.name
            leftPadding: 12; rightPadding: 12; topPadding: 6; bottomPadding: 6
            Accessible.checkable: true
            Accessible.checked: subject.on
            onClicked: root.source.setSubject(subject.id)
            Keys.onReturnPressed: clicked()
            HoverHandler { cursorShape: Qt.PointingHandCursor }
            contentItem: Row {
                spacing: 7
                Rectangle { anchors.verticalCenter: parent.verticalCenter; width: 8; height: 8; radius: 4; color: Theme.series[chip.subject.series] }
                AcText { width: Math.min(implicitWidth, root.width - 40); text: chip.text; font.pixelSize: 13; font.weight: chip.subject.on ? Font.DemiBold : Font.Normal; color: chip.subject.on ? Theme.card : Theme.ink; elide: Text.ElideRight }
            }
            background: Rectangle {
                radius: height / 2
                color: chip.subject.on ? Theme.ink : chip.hovered ? Theme.ground : Theme.card
                border.width: chip.visualFocus ? 2 : 1
                border.color: chip.visualFocus ? Theme.accent : chip.subject.on ? Theme.ink : Theme.hairline
            }
        }
    }
}
