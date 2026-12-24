// SPDX-License-Identifier: MIT
// Elegir las herramientas de una asignatura (portada de laboratorios y ficha).
import QtQuick
import QtQuick.Controls.Basic

AcFormDialog {
    id: root
    objectName: "assignDialog"
    property string subjectId
    property var chosen: []
    signal chosenTools(string subjectId, var tools)
    function start(id, name, assigned) {
        subjectId = id
        title = name
        chosen = assigned.slice()
        open()
    }
    save: function() { chosenTools(subjectId, chosen); return true }
    AcText { width: parent.width; text: "Elige las herramientas que quieres ver en esta asignatura."; color: Theme.secondary; wrapMode: Text.WordWrap }
    Grid {
        columns: 2
        columnSpacing: 18; rowSpacing: 10
        Repeater {
            model: labs.choices
            AcCheckBox {
                required property var modelData
                width: (root.availableWidth - 18) / 2
                text: modelData.name
                checked: root.chosen.indexOf(modelData.id) >= 0
                onToggled: root.chosen = checked ? root.chosen.concat(modelData.id) : root.chosen.filter(id => id !== modelData.id)
            }
        }
    }
}
