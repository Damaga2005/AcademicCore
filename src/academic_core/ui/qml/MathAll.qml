// SPDX-License-Identifier: MIT
// Todas las operaciones, por bloques, con un buscador.
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Column {
    id: root
    readonly property var c: maths.catalog
    readonly property int columns: width >= 900 ? 3 : width >= 560 ? 2 : 1
    spacing: 18
    onVisibleChanged: if (visible) { find.text = ""; find.focusInput() }
    RowLayout {
        width: parent.width
        spacing: 10
        AcField { id: find; objectName: "mathSearch"; Layout.fillWidth: true; placeholderText: "Buscar: derivada, matriz, Poisson, Laplace…"; onEdited: maths.search(text); onAccepted: maths.first() }
        AcButton { objectName: "mathClose"; text: "Volver"; onClicked: maths.show("desk") }
    }
    AcText { width: parent.width; font.pixelSize: 12; color: Theme.secondary; text: root.c.search.trim() === "" ? root.c.total + " operaciones" : root.c.count === 0 ? "Nada con «" + root.c.search.trim() + "»." : root.c.count === 1 ? "1 operación. Intro la abre." : root.c.count + " operaciones. Intro abre la primera." }
    Repeater {
        model: root.visible ? root.c.groups : []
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
                        objectName: "mathOp:" + modelData.id
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        padding: 14
                        text: modelData.name
                        Accessible.description: modelData.more
                        onClicked: maths.choose(modelData.id)
                        Keys.onReturnPressed: clicked()
                        HoverHandler { cursorShape: Qt.PointingHandCursor }
                        contentItem: Column {
                            spacing: 6
                            AcText { width: parent.width; wrapMode: Text.WordWrap; text: card.modelData.name; font.pixelSize: 14; font.weight: Font.DemiBold }
                            MathText { visible: drawn; width: parent.width; height: Math.min(implicitHeight, 70); clip: true; tex: card.modelData.tex; size: 16; color: Theme.secondary }
                            AcText { visible: text !== ""; width: parent.width; wrapMode: Text.WordWrap; text: card.modelData.more; font.pixelSize: 12; color: Theme.secondary }
                        }
                        background: Rectangle { radius: 12; color: card.hovered ? Theme.ground : Theme.card; border.width: card.visualFocus ? 2 : 1; border.color: card.visualFocus ? Theme.accent : Theme.hairline }
                    }
                }
            }
        }
    }
}
