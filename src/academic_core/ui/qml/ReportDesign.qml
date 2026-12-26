// SPDX-License-Identifier: MIT
import QtQuick
import QtQuick.Controls.Basic

AcCard {
    id: root
    AcCardHead { width: parent.width; title: "Diseño"; size: 13; AcPill { visible: report.design.changed ?? false; text: "modificado"; tone: "warn" } }

    // la portada en pequeño: barras donde van los textos (colores del papel, no del tema)
    component Thumb: Rectangle {
        id: thumb
        property string cover
        property color tint
        readonly property var ink: report.choices.ink
        readonly property var bars: ({  // [izquierda, arriba, ancho, alto, 0 título · 1 texto · 2 gris]
            lliurament: [[.12, .10, .76, 3, 0], [.22, .30, .56, 8, 0], [.30, .44, .40, 4, 1], [.24, .56, .52, 1, 1], [.24, .72, .52, 1, 1], [.12, .84, .76, 8, 3]],
            centrado: [[.20, .34, .60, 7, 0], [.36, .56, .28, 3, 2], [.36, .63, .28, 3, 2]],
            subtitulo: [[.20, .34, .60, 7, 0], [.30, .48, .40, 4, 1], [.38, .62, .24, 3, 2]],
            cem: [[.20, .34, .60, 7, 0], [.30, .48, .40, 4, 1], [.34, .68, .32, 3, 2]],
            izquierda: [[0, 0, .05, 92, 0], [.16, .14, .40, 3, 0], [.16, .34, .62, 9, 1], [.16, .48, .44, 4, 2], [.16, .76, .30, 3, 2], [.16, .83, .30, 3, 2]]
        })[cover] ?? []
        height: 92
        radius: 4
        color: ink.paper
        border.color: Theme.hairline
        clip: true
        Repeater {
            model: thumb.bars
            Rectangle {
                required property var modelData
                x: modelData[0] * thumb.width; y: modelData[1] * thumb.height
                width: modelData[2] * thumb.width; height: modelData[3]
                color: modelData[4] === 0 ? thumb.tint : modelData[4] === 1 ? thumb.ink.text : modelData[4] === 2 ? thumb.ink.foot : thumb.ink.box
                border.width: modelData[4] === 3 ? 1 : 0; border.color: thumb.ink.box_line
            }
        }
    }

    Grid {
        id: grid
        width: parent.width
        columns: Math.max(2, Math.floor(width / 190))
        spacing: 10
        Repeater {
            model: report.designs.length
            AbstractButton {
                id: tile
                required property int index
                readonly property var item: report.designs[index] ?? ({})
                objectName: "design"
                width: (grid.width - 10 * (grid.columns - 1)) / grid.columns
                height: 158
                padding: 8
                text: item.name ?? ""
                Accessible.name: text + ". " + (item.origin ?? "")
                Accessible.checkable: true
                Accessible.checked: item.on ?? false
                onClicked: if (report.design.changed) { change.target = item.id; change.open() } else report.useDesign(item.id)
                Keys.onReturnPressed: clicked()
                contentItem: Column {
                    spacing: 2
                    Thumb { width: parent.width; cover: tile.item.cover ?? ""; tint: tile.item.color ?? "transparent" }
                    Item { width: 1; height: 2 }
                    AcText { width: parent.width - (tile.item.own ? 22 : 0); text: tile.text; font.pixelSize: 13; font.weight: Font.DemiBold; elide: Text.ElideRight }
                    AcText { width: parent.width; text: tile.item.origin ?? ""; font.pixelSize: 11; color: Theme.tertiary; wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight }
                }
                background: Rectangle {
                    radius: 10
                    color: tile.item.on ? Theme.accent_soft : Theme.card
                    border.width: tile.visualFocus || tile.item.on ? 2 : 1
                    border.color: tile.visualFocus || tile.item.on || tile.hovered ? Theme.accent : Theme.hairline
                }
                AcButton { objectName: "deleteDesign"; visible: tile.item.own ?? false; anchors { right: parent.right; bottom: parent.bottom; margins: 4 } small: true; kind: "ghost"; text: "✕"; Accessible.name: "Borrar el diseño " + tile.text; onClicked: { remove.target = tile.item.id; remove.name = tile.text; remove.open() } }
            }
        }
    }
    AcText { width: parent.width; text: report.design.note ?? ""; font.pixelSize: 12; color: Theme.tertiary; wrapMode: Text.WordWrap }
    Row {
        spacing: 10
        AcText { anchors.verticalCenter: parent.verticalCenter; text: "Idioma"; font.pixelSize: 13; color: Theme.secondary }
        AcSegmented { objectName: "lang"; small: true; model: ["Català", "Castellano"]; controlled: true; currentIndex: report.options.lang === "es" ? 1 : 0; onPicked: index => report.setLang(index ? "es" : "ca") }
    }
    Column {
        width: parent.width
        spacing: 8
        Repeater {
            model: [["cover", "Portada"], ["toc", "Índice"], ["toc2", "Subapartados en el índice"], ["box_on", "Recuadro «qué es firme y qué falta»"]]
            AcCheckBox {
                required property var modelData
                width: Math.min(implicitWidth, parent.width)
                objectName: "option_" + modelData[0]
                visible: modelData[0] !== "box_on" || report.style.cover === "lliurament"
                text: modelData[1]
                checked: report.options[modelData[0]] ?? false
                onToggled: report.setOption(modelData[0], checked)
            }
        }
    }

    AcConfirmDialog { id: change; objectName: "changeDesign"; property string target; title: "¿Cambiar de diseño?"; message: "Se pierden los cambios que has hecho en este. Si los quieres, guárdalo antes como diseño tuyo en «Personalizar diseño»."; acceptText: "Cambiar"; onAccepted: report.useDesign(target) }
    AcConfirmDialog { id: remove; objectName: "removeDesign"; property string target; property string name; title: "¿Borrar «" + name + "»?"; message: "Los informes que lo usan conservan su aspecto."; acceptText: "Borrar"; onAccepted: report.deleteDesign(target) }
}
