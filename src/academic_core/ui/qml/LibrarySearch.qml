// SPDX-License-Identifier: MIT
// Buscador de la Biblioteca y lo encontrado, por página.
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Column {
    id: root
    spacing: 12
    readonly property string inside: nav.current === "library/subject" ? shelf.subject.name ?? "" : ""
    onInsideChanged: input.text = shelf.query

    TextField {
        id: input
        objectName: "query"
        width: parent.width
        padding: 13; leftPadding: 16
        placeholderText: root.inside !== "" ? "Buscar dentro de los archivos de " + root.inside + "…  (Intro)" : "Busca dentro de todos tus exámenes, apuntes y ejercicios…  (Intro)"
        color: Theme.ink; placeholderTextColor: Theme.tertiary
        selectionColor: Theme.accent_soft; selectedTextColor: Theme.ink
        font.family: Theme.font; font.pixelSize: 15
        Accessible.name: "Buscar en la Biblioteca"
        Keys.onReturnPressed: shelf.search(text)
        Keys.onEscapePressed: { text = ""; shelf.search("") }
        background: CardBack { radius: 12; focused: input.activeFocus }
    }
    RowLayout {
        visible: shelf.query !== ""
        width: parent.width
        spacing: 10
        AcText { objectName: "found"; text: shelf.results.length + (shelf.results.length === 1 ? " resultado" : " resultados"); font.weight: Font.DemiBold }
        AcText { Layout.fillWidth: true; text: "para «" + shelf.query + "»"; textFormat: Text.PlainText; font.pixelSize: 12; color: Theme.tertiary; elide: Text.ElideRight }
        AcLink { objectName: "clearSearch"; text: "× limpiar"; onClicked: { input.text = ""; shelf.search("") } }
    }
    Item {
        visible: shelf.query !== ""
        width: parent.width
        height: rows.implicitHeight + 8
        CardBack { anchors.fill: parent }
        Column {
            id: rows
            y: 4
            width: parent.width
            AcText { visible: shelf.results.length === 0; padding: 16; width: parent.width; text: "Nada. Prueba con otra palabra. Dentro de los PDF escaneados no se puede buscar: no llevan texto."; color: Theme.tertiary; wrapMode: Text.WordWrap }
            Repeater {
                model: shelf.query !== "" ? shelf.results : []
                AbstractButton {
                    id: hit
                    required property var modelData
                    required property int index
                    objectName: "hit"
                    width: rows.width
                    leftPadding: 18; rightPadding: 18; topPadding: 9; bottomPadding: 9
                    text: modelData.title
                    Accessible.name: modelData.title + ", " + modelData.text
                    onClicked: shelf.open(modelData.subject, modelData.id, modelData.page)
                    Keys.onReturnPressed: clicked()
                    HoverHandler { cursorShape: Qt.PointingHandCursor }
                    contentItem: RowLayout {
                        spacing: 12
                        AcIcon { path: hit.modelData.icon; color: Theme.series[hit.modelData.series] }
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 1
                            AcText { Layout.fillWidth: true; text: hit.text + (hit.modelData.subjectName ? " · " + hit.modelData.subjectName : ""); textFormat: Text.PlainText; font.weight: Font.Medium; elide: Text.ElideRight }
                            AcText { Layout.fillWidth: true; text: hit.modelData.rich; textFormat: Text.StyledText; font.pixelSize: 12; color: Theme.tertiary; elide: Text.ElideRight }
                        }
                        AcTag { text: hit.modelData.topic ? "tema " + hit.modelData.topic : ""; tone: "accent" }
                    }
                    background: Rectangle {
                        color: hit.hovered ? Theme.ground : "transparent"
                        border.width: hit.visualFocus ? 2 : 0; border.color: Theme.accent
                        Rectangle { visible: hit.index > 0; width: parent.width; height: 1; color: Theme.hairline }
                    }
                }
            }
        }
    }
    Item { width: 1; height: 1 }
}
