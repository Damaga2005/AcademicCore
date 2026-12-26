// SPDX-License-Identifier: MIT
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

GridLayout {
    id: root
    columns: width >= 900 ? 2 : 1
    columnSpacing: 18; rowSpacing: 18

    ColumnLayout {
        Layout.fillWidth: true; Layout.preferredWidth: 3
        Layout.alignment: Qt.AlignTop
        spacing: 18
        AcCard {
            Layout.fillWidth: true
            AcCardHead { width: parent.width; title: "Contenidos"; AcLink { text: "editar en Resumen ›"; onClicked: nav.go("learn/subject/summary") } }
            AcText { visible: sheet.topics.length === 0; text: "Añade los temas de la guía en Resumen."; font.pixelSize: 13; color: Theme.tertiary }
            Repeater {
                model: sheet.topics
                Column {
                    id: topic
                    required property var modelData
                    width: parent.width
                    spacing: 4
                    Rectangle { visible: topic.modelData.number > 1; width: parent.width; height: 1; color: Theme.hairline }
                    AcText { width: parent.width; topPadding: topic.modelData.number > 1 ? 8 : 0; text: topic.modelData.number + " · " + topic.modelData.title; font.weight: Font.DemiBold; wrapMode: Text.WordWrap }
                    AcText { visible: text !== ""; width: parent.width; text: topic.modelData.description; font.pixelSize: 13; color: Theme.secondary; wrapMode: Text.WordWrap; lineHeight: 1.3 }
                }
            }
        }
        AcCard {
            visible: (sheet.info.description ?? "") !== ""
            Layout.fillWidth: true
            title: "Descripción"
            AcText { width: parent.width; text: sheet.info.description ?? ""; font.pixelSize: 13; wrapMode: Text.WordWrap; lineHeight: 1.3 }
        }
    }
    ColumnLayout {
        Layout.fillWidth: true; Layout.preferredWidth: 2
        Layout.alignment: Qt.AlignTop
        spacing: 18
        AcCard {
            Layout.fillWidth: true
            AcCardHead { width: parent.width; title: "Evaluación"; AcLink { text: sheet.grades.id ? "Ver notas ›" : "Definir ›"; onClicked: nav.go("learn/subject/grades") } }
            AcText { visible: !sheet.grades.id; text: "Sin definir."; font.pixelSize: 13; color: Theme.tertiary }
            Repeater {
                model: sheet.grades.parts ?? []
                RowLayout {
                    id: part
                    required property var modelData
                    width: parent.width
                    spacing: 12
                    AcText { Layout.fillWidth: true; text: part.modelData.name; font.weight: Font.Medium; elide: Text.ElideRight }
                    AcProgressBar { Layout.preferredWidth: 110; value: part.modelData.share; Accessible.name: "Peso de " + part.modelData.name }
                    AcText { Layout.preferredWidth: 48; horizontalAlignment: Text.AlignRight; text: part.modelData.weight + " %"; font.weight: Font.Bold }
                }
            }
        }
        AcCard {
            Layout.fillWidth: true
            title: "Datos"
            Repeater {
                model: sheet.facts
                RowLayout {
                    id: fact
                    required property var modelData
                    width: parent.width
                    AcText { Layout.preferredWidth: 122; Layout.alignment: Qt.AlignTop; text: fact.modelData.name; font.pixelSize: 12; color: Theme.tertiary }
                    AcText { Layout.fillWidth: true; text: fact.modelData.value; font.pixelSize: 13; font.weight: Font.Medium; wrapMode: Text.WordWrap }
                }
            }
        }
        AcCard {
            Layout.fillWidth: true
            title: "Documento de la guía"
            AcText { visible: sheet.guides.length === 0; width: parent.width; text: "No hay ninguna guía docente en la biblioteca de esta asignatura."; font.pixelSize: 13; color: Theme.tertiary; wrapMode: Text.WordWrap }
            Repeater { model: sheet.guides; AcText { required property string modelData; width: parent.width; text: modelData; font.pixelSize: 13; elide: Text.ElideMiddle } }
        }
    }
}
