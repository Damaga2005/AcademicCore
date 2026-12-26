// SPDX-License-Identifier: MIT
// Las casillas u opciones de un ejercicio. `form` sale de `answer_form` (qml_exercises.py).
import QtQuick
import QtQuick.Controls.Basic

Column {
    id: root
    property var form: ({})
    property bool locked: false
    signal wrote(string name, string text)
    signal chose(int index)
    signal entered()
    spacing: 10
    AcText { objectName: "formNote"; visible: root.form.kind === "none"; width: parent.width; text: root.form.note ?? ""; color: Theme.secondary; wrapMode: Text.WordWrap }
    AcSegmented {
        objectName: "choice"
        visible: root.form.inline ?? false
        enabled: !root.locked
        controlled: true
        model: visible ? root.form.options.map(o => o.name) : []
        currentIndex: root.form.chosen && root.form.chosen.length ? root.form.chosen[0] : -1
        onPicked: index => root.chose(index)
    }
    Repeater {
        model: root.form.inline ? 0 : (root.form.options ?? []).length
        AcCheckBox {
            required property int index
            readonly property var option: root.form.options[index] ?? {name: "", on: false}
            objectName: "option"
            width: root.width
            enabled: !root.locked
            text: option.name
            checked: option.on
            onClicked: { root.chose(index); checked = Qt.binding(() => option.on) }
            contentItem: AcText { leftPadding: 26; text: parent.text; textFormat: Text.PlainText; wrapMode: Text.Wrap }
        }
    }
    Repeater {
        model: (root.form.fields ?? []).length
        Flow {
            id: slot
            required property int index
            readonly property var entry: root.form.fields[index] ?? {name: "", label: "", value: "", hint: ""}
            readonly property var good: root.form.marks ? root.form.marks[index] ?? null : null
            width: root.width
            spacing: 8
            AcText { width: Math.min(implicitWidth, slot.width); height: Math.max(34, implicitHeight); verticalAlignment: Text.AlignVCenter; text: slot.entry.label + " ="; textFormat: Text.PlainText; font.weight: Font.DemiBold; wrapMode: Text.Wrap }
            LiveField {
                objectName: "answer"
                width: Math.min(280, slot.width)
                enabled: !root.locked
                name: slot.entry.label
                value: slot.entry.value
                placeholderText: slot.entry.hint
                onTyped: text => root.wrote(slot.entry.name, text)
                Keys.onReturnPressed: root.entered()
            }
            AcText { objectName: "fieldMark"; visible: slot.good !== null; height: 34; verticalAlignment: Text.AlignVCenter; text: slot.good ? "✓" : "✗"; font.weight: Font.Bold; color: slot.good ? Theme.success_ink : Theme.error_ink; Accessible.name: slot.good ? "bien" : "mal" }
        }
    }
}
