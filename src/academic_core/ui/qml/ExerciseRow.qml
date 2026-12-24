// SPDX-License-Identifier: MIT
// Una fila de la lista de ejercicios.
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

AbstractButton {
    id: root
    required property var exercise
    property bool last: false
    readonly property bool tight: width < 460
    objectName: "exercise"
    padding: 10 - Theme.row_cut; leftPadding: 16; rightPadding: 16
    text: exercise.title ?? ""
    Accessible.name: text + ", " + (exercise.state ?? "") + ", " + (exercise.note ?? "") + ", " + (exercise.origin ?? "")
    onClicked: drill.open(exercise.key)
    Keys.onReturnPressed: clicked()
    HoverHandler { cursorShape: Qt.PointingHandCursor }
    contentItem: RowLayout {
        spacing: 12
        StateMark { sign: root.exercise.sign ?? ""; tone: root.exercise.tone ?? "" }
        ColumnLayout {
            Layout.fillWidth: true; Layout.minimumWidth: 0
            spacing: 2
            AcText { Layout.fillWidth: true; text: root.text; textFormat: Text.PlainText; font.weight: Font.Medium; elide: Text.ElideRight }
            AcText { Layout.fillWidth: true; text: (root.exercise.note ?? "") + (root.tight ? " · " + (root.exercise.origin ?? "") : ""); font.pixelSize: 12; color: Theme.tertiary; elide: Text.ElideRight }
        }
        AcTag { visible: !root.tight; text: root.exercise.origin ?? ""; tone: root.exercise.exam ? "accent" : "" }
        DifficultyDots { visible: level > 0 && !root.tight; level: root.exercise.level ?? 0 }
        AcText { text: "›"; color: Theme.tertiary }
    }
    background: Rectangle {
        color: root.hovered ? Theme.ground : "transparent"
        border.width: root.visualFocus ? 2 : 0
        border.color: Theme.accent
        Rectangle { visible: !root.last; x: 16; y: parent.height - 1; width: parent.width - 32; height: 1; color: Theme.hairline }
    }
}
