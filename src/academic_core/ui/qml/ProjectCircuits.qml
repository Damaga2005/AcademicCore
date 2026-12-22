// SPDX-License-Identifier: MIT
// Circuitos del proyecto (los de sus proyectos de laboratorio) con su historial de versiones.
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Column {
    id: root
    spacing: 18

    AcCard {
        width: parent.width
        AcCardHead { width: parent.width; title: "De los laboratorios"; AcLink { objectName: "linkLab"; visible: board.freeLabs.length > 0; text: "+ Añadir"; onClicked: { lab.currentIndex = 0; pick.open() } } }
        AcText {
            visible: board.ownLabs.length === 0
            width: parent.width; wrapMode: Text.WordWrap; color: Theme.secondary
            text: board.freeLabs.length > 0 ? "Este proyecto aún no tiene circuitos. Elige qué proyectos de Circuitos o de Lógica digital son de este."
                                           : "Este proyecto aún no tiene circuitos. Guárdalos en un proyecto desde Circuitos o Lógica digital y añádelo aquí."
        }
        Flow {
            visible: board.ownLabs.length > 0
            width: parent.width
            spacing: 8
            Repeater { model: board.ownLabs; AcButton { required property var modelData; objectName: "ownLab"; small: true; width: Math.min(implicitWidth, parent.width); text: modelData.text + "  ✕"; Accessible.name: "Quitar de este proyecto: " + modelData.text; onClicked: board.unlinkLab(modelData.lab, modelData.name) } }
        }
        AcText { visible: board.ownLabs.length > 0 && board.circuits.length === 0; text: "Sin circuitos guardados todavía."; font.pixelSize: 12; color: Theme.tertiary }
    }

    Repeater {
        model: board.circuits
        AcCard {
            id: card
            required property var modelData
            objectName: "circuitCard"
            width: root.width
            Flow {
                width: parent.width
                spacing: 10
                AcText { width: Math.min(implicitWidth, parent.width); text: card.modelData.name; font.pixelSize: 15; font.weight: Font.DemiBold; wrapMode: Text.WrapAnywhere; Accessible.role: Accessible.Heading; Accessible.name: text }
                AcPill { objectName: "circuitBadge"; text: card.modelData.badge; tone: card.modelData.unsaved ? "warn" : "mute" }
                AcText { height: 22; verticalAlignment: Text.AlignVCenter; text: card.modelData.lab + " · " + card.modelData.note; font.pixelSize: 12; color: Theme.tertiary }
                AcButton { objectName: "openCircuit"; small: true; visible: card.modelData.solve !== ""; text: "Abrir en Resolver"; Accessible.name: "Abrir en Resolver: " + card.modelData.name; onClicked: nav.go(card.modelData.solve) }
                AcButton { objectName: "transformCircuit"; small: true; visible: card.modelData.turn !== ""; text: "Transformar"; Accessible.name: "Transformar: " + card.modelData.name; onClicked: nav.go(card.modelData.turn) }
                AcButton { objectName: "saveVersion"; small: true; visible: card.modelData.unsaved; text: "Guardar versión…"; onClicked: { label.text = ""; keep.index = card.modelData.index; keep.open(); label.focusInput() } }
            }
            GridLayout {
                id: halves
                width: parent.width
                readonly property bool wide: width >= 700
                columns: wide ? 2 : 1
                columnSpacing: 20; rowSpacing: 16
                Rectangle {
                    Layout.fillWidth: true; Layout.preferredWidth: 11; Layout.alignment: Qt.AlignTop
                    implicitHeight: 300
                    radius: 10
                    color: Theme.card
                    border.color: Theme.hairline
                    Image {
                        objectName: "schematic"
                        anchors.fill: parent; anchors.margins: 8
                        source: card.modelData.picture
                        sourceSize: Qt.size(1000, 568)
                        fillMode: Image.PreserveAspectFit
                        mipmap: true
                        Accessible.role: Accessible.Graphic
                        Accessible.name: "Esquema de " + card.modelData.name + ", " + card.modelData.note
                    }
                }
                Column {
                    Layout.fillWidth: true; Layout.preferredWidth: 10; Layout.alignment: Qt.AlignTop
                    AcText { text: "Historial de versiones"; font.pixelSize: 13; font.weight: Font.DemiBold; color: Theme.secondary; bottomPadding: 6 }
                    AcText { visible: card.modelData.versions.length === 0; width: parent.width; text: "Aún no hay versiones guardadas."; font.pixelSize: 12; color: Theme.tertiary; wrapMode: Text.WordWrap }
                    Repeater {
                        model: card.modelData.versions
                        Item {
                            id: row
                            required property var modelData
                            required property int index
                            objectName: "version"
                            width: parent.width
                            height: line.implicitHeight + 14
                            Rectangle { visible: row.index > 0; width: parent.width; height: 1; color: Theme.hairline }
                            RowLayout {
                                id: line
                                anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter }
                                spacing: 10
                                AcText { Layout.preferredWidth: Math.max(26, implicitWidth); text: "v" + row.modelData.number; font.pixelSize: 13; font.weight: Font.DemiBold; color: Theme.secondary }
                                ColumnLayout {
                                    Layout.fillWidth: true
                                    spacing: 0
                                    AcText { Layout.fillWidth: true; text: row.modelData.label; font.pixelSize: 13; wrapMode: Text.WordWrap }
                                    AcText { Layout.fillWidth: true; text: row.modelData.note; font.pixelSize: 12; color: Theme.tertiary; elide: Text.ElideRight }
                                }
                                AcPill { visible: row.modelData.current; text: "actual"; tone: "ok" }
                                AcLink { objectName: "compareVersion"; visible: !row.modelData.current; text: "Comparar"; Accessible.name: "Comparar la v" + row.modelData.number + " con la de ahora"; onClicked: board.compare(card.modelData.index, row.modelData.number, card.modelData.options[card.modelData.options.length - 1].id) }
                                AcLink { objectName: "restoreVersion"; visible: !row.modelData.current; text: "Hacer actual"; Accessible.name: "Hacer actual la v" + row.modelData.number; onClicked: { back.index = card.modelData.index; back.number = row.modelData.number; back.open() } }
                            }
                        }
                    }
                    Item { width: 1; height: 12 }
                    Rectangle {
                        visible: card.modelData.options.length > 1
                        width: parent.width
                        height: diff.implicitHeight + 24
                        radius: 10
                        color: Theme.ground
                        Column {
                            id: diff
                            x: 12; y: 12
                            width: parent.width - 24
                            spacing: 8
                            AcText { text: "Qué cambia"; font.pixelSize: 13; font.weight: Font.DemiBold; color: Theme.secondary }
                            Flow {
                                width: parent.width
                                spacing: 8
                                OptionBox { width: 118; name: "Desde"; options: card.modelData.options; value: card.modelData.a; onChosen: id => board.compare(card.modelData.index, id, card.modelData.b) }
                                AcText { height: 34; verticalAlignment: Text.AlignVCenter; text: "→" }
                                OptionBox { width: 118; name: "Hasta"; options: card.modelData.options; value: card.modelData.b; onChosen: id => board.compare(card.modelData.index, card.modelData.a, id) }
                            }
                            AcText { objectName: "noChanges"; visible: card.modelData.changes.length === 0; width: parent.width; text: "Sin cambios entre esas dos versiones."; font.pixelSize: 12; color: Theme.tertiary; wrapMode: Text.WordWrap }
                            Repeater {
                                model: card.modelData.changes
                                Rectangle {
                                    required property var modelData
                                    objectName: "change"
                                    width: parent.width
                                    height: what.implicitHeight + 6
                                    radius: 5
                                    color: ({"+": Theme.success_bg, "-": Theme.error_bg})[modelData.op] ?? Theme.card
                                    AcText { id: what; x: 8; y: 3; width: parent.width - 16; text: ({"+": "+ ", "-": "− "}[parent.modelData.op] ?? "") + parent.modelData.text; font.family: "monospace"; font.pixelSize: 12; wrapMode: Text.WrapAnywhere; color: ({"+": Theme.success_ink, "-": Theme.error_ink})[parent.modelData.op] ?? Theme.ink }
                                }
                            }
                        }
                    }
                }
            }
        }
    }

    AcFormDialog {
        id: pick
        objectName: "labDialog"
        title: "Añadir del laboratorio"
        saveText: "Añadir"
        save: function() { var it = board.freeLabs[lab.currentIndex]; return board.linkLab(it.lab, it.name) }
        AcText { width: parent.width; text: "Sus circuitos, versiones y adjuntos se verán aquí. No se copia nada: siguen en su laboratorio, y cada uno es de un solo proyecto."; color: Theme.secondary; wrapMode: Text.WordWrap }
        AcComboBox { id: lab; width: parent.width; model: board.freeLabs.map(l => l.text); Accessible.name: "Proyecto del laboratorio" }
    }
    AcFormDialog {
        id: keep
        property int index: 0
        title: "Guardar versión"
        save: function() { return board.saveVersion(index, label.text) }
        AcField { id: label; objectName: "versionLabel"; width: parent.width; label: "Etiqueta (opcional)"; placeholderText: "p. ej. f_c ≈ 160 Hz" }
    }
    AcConfirmDialog {
        id: back
        objectName: "restoreDialog"
        property int index: 0
        property int number: 0
        title: "¿Volver a la v" + number + "?"
        message: "El circuito pasa a ser como en la v" + number + ", guardado como versión nueva. Lo que hay ahora no se pierde: queda en el historial."
        acceptText: "Hacer actual"
        onAccepted: board.restoreVersion(index, number)
    }
}
