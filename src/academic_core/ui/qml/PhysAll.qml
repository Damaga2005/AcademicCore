// SPDX-License-Identifier: MIT
// Todas las operaciones de Física, por temas, con un buscador.
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Column {
    id: root
    readonly property var c: physics.catalog
    readonly property int columns: width >= 900 ? 3 : width >= 560 ? 2 : 1
    property int only: -1
    spacing: 18
    onVisibleChanged: if (visible) { find.text = ""; only = -1; find.focusInput() }
    RowLayout {
        width: parent.width
        spacing: 10
        AcField { id: find; objectName: "physSearch"; Layout.fillWidth: true; placeholderText: "Buscar: lente, rozamiento, Carnot, solenoide…"; onEdited: { root.only = -1; physics.search(text) } onAccepted: physics.first() }
        AcButton { objectName: "physClose"; text: "Volver"; onClicked: physics.go("desk") }
    }
    Flow {
        visible: root.c.search.trim() === ""
        width: parent.width
        spacing: 6
        Repeater { model: root.c.blocks; ToggleChip { required property string modelData; required property int index; objectName: "physBlock:" + index; limit: root.width; text: modelData; on: root.only === index; onClicked: root.only = root.only === index ? -1 : index } }
    }
    AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.secondary; text: root.c.search.trim() === "" ? root.c.total + " operaciones. Elige un tema para ver solo las suyas." : root.c.count === 0 ? "Nada con «" + root.c.search.trim() + "»." : root.c.count === 1 ? "1 operación. Intro la abre." : root.c.count + " operaciones. Intro abre la primera." }
    Repeater {
        model: root.visible ? root.c.groups.filter(g => root.only < 0 || g.id === root.only) : []
        Column {
            id: group
            required property var modelData
            width: root.width
            spacing: 8
            AcText { width: parent.width; text: group.modelData.name; font.pixelSize: 15; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
            GridLayout {
                width: parent.width
                columns: root.columns
                columnSpacing: 10; rowSpacing: 10
                uniformCellWidths: true
                Repeater {
                    model: group.modelData.ops
                    AbstractButton {
                        id: card
                        required property var modelData
                        objectName: "physOp:" + modelData.id
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        padding: 12
                        text: modelData.name
                        Accessible.description: modelData.more
                        onClicked: physics.choose(modelData.id)
                        Keys.onReturnPressed: clicked()
                        HoverHandler { cursorShape: Qt.PointingHandCursor }
                        contentItem: Column {
                            spacing: 4
                            AcText { width: parent.width; wrapMode: Text.WordWrap; text: card.modelData.name; font.pixelSize: 13; font.weight: Font.DemiBold }
                            AcText { visible: text !== ""; width: parent.width; wrapMode: Text.WordWrap; text: card.modelData.more; font.pixelSize: 12; color: Theme.secondary }
                        }
                        background: Rectangle { radius: 12; color: card.hovered ? Theme.ground : Theme.card; border.width: card.visualFocus ? 2 : 1; border.color: card.visualFocus ? Theme.accent : Theme.hairline }
                    }
                }
            }
        }
    }
}
