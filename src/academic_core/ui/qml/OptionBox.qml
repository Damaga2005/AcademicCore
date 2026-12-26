// SPDX-License-Identifier: MIT
// Desplegable de `{id, name}` con el valor enlazado: solo avisa (`chosen`) y no lo pisa.
import QtQuick

Column {
    id: root
    property string label
    property string name: label  // para el lector de pantalla, si no hay rótulo a la vista
    property var options: []
    property var value: ""
    signal chosen(var id)
    spacing: 4
    AcText { visible: root.label !== ""; text: root.label; font.pixelSize: 12; color: Theme.tertiary }
    AcComboBox {
        id: box
        width: root.width > 0 ? root.width : implicitWidth
        model: root.options.map(o => o.name)
        Accessible.name: root.name
        readonly property int wanted: root.options.findIndex(o => o.id === root.value)
        onWantedChanged: currentIndex = wanted
        onModelChanged: currentIndex = wanted
        Component.onCompleted: currentIndex = wanted
        onActivated: index => { var id = root.options[index].id; currentIndex = Qt.binding(() => wanted); root.chosen(id) }
    }
}
