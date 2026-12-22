// SPDX-License-Identifier: MIT
// Un paso de la resolución: qué se hace, las ecuaciones, por qué y qué se ha comprobado.
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Column {
    id: root
    property var step
    property int number
    property bool others: false
    topPadding: 10; bottomPadding: 10
    readonly property var tone: ({"RESULT": ["success_bg", "success_ink"], "VERIFY": ["success_bg", "success_ink"], "CHECK_ASSUMPTION": ["success_bg", "success_ink"], "FORMULATE": ["accent_soft", "accent_text"],
                                  "SOLVE": ["accent_soft", "accent_text"], "ASSUME": ["warning_bg", "warning_ink"], "BACKTRACK": ["warning_bg", "warning_ink"]})[step.tone] ?? ["idle_bg", "idle_ink"]
    component Why: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; font.italic: true; color: Theme.tertiary }
    RowLayout {
        width: parent.width
        spacing: 10
        Rectangle { Layout.alignment: Qt.AlignTop; width: 22; height: 22; radius: 11; color: Theme.accent_soft; AcText { anchors.centerIn: parent; text: root.number; font.pixelSize: 11; font.weight: Font.Bold; color: Theme.accent_text } }
        Column {
            Layout.fillWidth: true
            spacing: 6
            Flow {
                width: parent.width
                spacing: 8
                Rectangle { width: phase.implicitWidth + 14; height: 20; radius: 5; color: Theme[root.tone[0]]; AcText { id: phase; anchors.centerIn: parent; text: root.step.phase.toUpperCase(); font.pixelSize: 10; font.weight: Font.Bold; color: Theme[root.tone[1]] } }
                AcText { width: Math.min(implicitWidth, parent.width); wrapMode: Text.WordWrap; text: root.step.rule; font.pixelSize: 13; font.weight: Font.DemiBold }
                AcText { visible: text !== ""; height: 18; verticalAlignment: Text.AlignVCenter; text: root.step.method; font.pixelSize: 11; color: Theme.tertiary }
            }
            Repeater { model: root.step.assume; Why { required property string modelData; text: "Hipótesis: " + modelData } }
            Rectangle {
                visible: root.step.lines.length > 0
                width: parent.width
                height: equations.implicitHeight + 14
                radius: 8
                color: Theme.ground
                border.color: Theme.hairline
                Column { id: equations; x: 10; y: 7; width: parent.width - 20; spacing: 4; Repeater { model: root.step.lines; MonoText { required property string modelData; width: parent.width; text: modelData; wrapMode: Text.Wrap } } }
            }
            Why { visible: text !== ""; text: root.step.why }
            Flow {
                visible: root.step.checks.length > 0
                width: parent.width
                spacing: 6
                Repeater { model: root.step.checks; AcTag { required property var modelData; limit: root.width - 40; tone: modelData.ok ? "ok" : "bad"; text: (modelData.ok ? "✓ " : "✗ ") + modelData.text } }
            }
            Why { visible: text !== ""; text: root.step.check }
            AcLink { objectName: "whyNot"; visible: root.step.whyNot.length > 0; size: 12; text: (root.others ? "▾ " : "▸ ") + "Por qué no otros métodos"; onClicked: root.others = !root.others }
            Repeater { model: root.others ? root.step.whyNot : []; AcText { required property string modelData; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.secondary; text: "· " + modelData } }
        }
    }
    Rectangle { width: parent.width; height: 1; y: parent.height - 1; color: Theme.hairline }
}
