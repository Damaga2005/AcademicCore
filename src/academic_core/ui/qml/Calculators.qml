// SPDX-License-Identifier: MIT
// UI-12, «Calculadoras»: todas las del motor, por pantallas y con buscador.
import QtQuick

PageFlick {
    id: root
    objectName: "calculatorsPage"
    spacing: 14
    readonly property real room: width - 14
    Column {
        width: root.room
        spacing: 4
        AcText { text: "Calculadoras"; font.pixelSize: 26; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
        AcText { objectName: "calculatorsAbout"; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary; text: "Las " + kit.catalog.count + " calculadoras, cada una con un ejemplo que puedes cambiar: resultado, pasos, convención y hasta dónde vale. Para un circuito entero, «Resolver»." }
    }
    Flow {
        width: root.room
        spacing: 6
        Repeater {
            model: kit.catalog.shelves.length  // por posición: al elegir no se pierde el foco
            ToggleChip {
                required property int index
                readonly property var item: kit.catalog.shelves[index] ?? ({"id": "", "text": "", "count": 0})
                objectName: "shelf:" + item.id
                text: item.text + "  " + item.count
                on: kit.catalog.shelf === item.id
                onClicked: kit.show(item.id)
            }
        }
    }
    ToolDesk { id: desk; titled: false; width: root.room; area: "calculators"; onReach: item => Qt.callLater(() => { root.contentY = Math.max(0, Math.min(root.contentHeight - root.height, desk.y + item.mapToItem(desk, 0, 0).y - 8)) }) }
    MoreTools { width: root.room; area: "engineering/calculators" }
}
