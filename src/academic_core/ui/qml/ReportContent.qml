// SPDX-License-Identifier: MIT
// «Contenido»: las secciones del informe; la abierta se edita debajo de su nombre.
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

AcCard {
    id: root
    AcCardHead { width: parent.width; title: "Contenido"; size: 13; AcButton { objectName: "addSection"; small: true; text: "+ Sección"; onClicked: report.addSection("cus") } }

    component Mini: AcButton { small: true; kind: "ghost"; leftPadding: 6; rightPadding: 6 }

    Column {
        width: parent.width
        Repeater {
            model: report.sections.length
            Column {
                id: entry
                required property int index
                readonly property var item: report.sections[index] ?? ({})
                objectName: "section"
                width: parent.width
                Rectangle { visible: entry.index > 0; width: parent.width; height: 1; color: Theme.hairline }
                RowLayout {
                    width: parent.width
                    height: 38
                    spacing: 4
                    AcCheckBox { objectName: "sectionOn"; checked: entry.item.on ?? false; Accessible.name: "Incluir " + (entry.item.name ?? ""); onToggled: report.showSection(entry.item.id, checked); contentItem: Item { implicitWidth: 22 } }
                    AbstractButton {
                        id: title
                        objectName: "sectionName"
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        text: entry.item.name ?? ""
                        Accessible.name: "Editar " + text
                        Accessible.checkable: true
                        Accessible.checked: entry.item.open ?? false
                        onClicked: report.openSection(entry.item.id)
                        Keys.onReturnPressed: clicked()
                        contentItem: Item {
                            AcText { id: label; anchors.verticalCenter: parent.verticalCenter; width: Math.min(implicitWidth, parent.width - (note.visible ? note.implicitWidth + 8 : 0)); text: title.text; font.pixelSize: 13; font.weight: entry.item.open ? Font.DemiBold : Font.Normal; color: entry.item.open ? Theme.accent_text : Theme.ink; elide: Text.ElideRight }
                            AcText { id: note; visible: text !== ""; anchors.verticalCenter: parent.verticalCenter; x: label.width + 8; text: entry.item.note ?? ""; font.pixelSize: 12; color: Theme.tertiary }
                        }
                        background: Rectangle { radius: 6; color: title.hovered ? Theme.ground : "transparent"; border.width: title.visualFocus ? 2 : 0; border.color: Theme.accent }
                    }
                    Mini { objectName: "sectionUp"; text: "↑"; enabled: entry.index > 0; Accessible.name: "Subir " + title.text; onClicked: report.moveSection(entry.item.id, -1) }
                    Mini { text: "↓"; enabled: entry.index < report.sections.length - 1; Accessible.name: "Bajar " + title.text; onClicked: report.moveSection(entry.item.id, 1) }
                    Mini { objectName: "sectionRemove"; text: "✕"; Accessible.name: "Quitar " + title.text; onClicked: if (entry.item.kind === "cus" && !(entry.item.note ?? "").startsWith("0 ")) { remove.target = entry.item.id; remove.name = title.text; remove.open() } else report.removeSection(entry.item.id) }
                }
                Loader { width: parent.width; active: entry.item.open ?? false; visible: active; sourceComponent: ReportSection { item: entry.item } }
            }
        }
    }
    Flow {
        width: parent.width
        spacing: 6
        visible: report.addable.length > 0
        Repeater { model: report.addable; AcButton { required property var modelData; objectName: "add_" + modelData.id; small: true; kind: "ghost"; text: "+ " + modelData.name; onClicked: report.addSection(modelData.id) } }
    }
    AcConfirmDialog { id: remove; objectName: "removeSection"; property string target; property string name; title: "¿Quitar «" + name + "»?"; message: "Se borra lo que hayas escrito en la sección. Para que solo no salga en el informe, desmárcala."; acceptText: "Quitar"; onAccepted: report.removeSection(target) }
}
