// SPDX-License-Identifier: MIT
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

SplitPage {
    id: root
    objectName: "reportNetlist"
    readonly property var n: report.netlist

    component Hint: AcText { width: parent.width; font.pixelSize: 12; color: Theme.tertiary; wrapMode: Text.WordWrap }

    controls: Column {
        spacing: 18
        ReportSource { width: parent.width }
        AcCard {
            visible: report.circuit >= 0
            width: parent.width
            title: "Variante del netlist"
            AcSegmented { objectName: "variant"; small: true; model: ["ngspice", "LTspice", "PSpice"]; controlled: true; currentIndex: report.variant; onPicked: index => report.setVariant(index) }
            Hint { text: "Este netlist concreto no se ha contrastado con el simulador." }
        }
        AcCard {
            visible: report.circuit >= 0
            width: parent.width
            title: "Lista de materiales"
            Hint { text: "Piezas agrupadas por tipo, valor y unidad, con sus referencias. En el CSV, las referencias van separadas por «;»." }
        }
    }
    result: PageFlick {
        id: outcome
        spacing: 18
        AcText { objectName: "netError"; visible: text !== ""; width: parent.width - 12; text: root.n.error; color: Theme.error_ink; wrapMode: Text.WordWrap }
        GridLayout {
            visible: report.circuit >= 0
            width: parent.width - 12
            columns: outcome.width >= 660 ? 2 : 1
            columnSpacing: 18; rowSpacing: 18
            AcCard {
                Layout.fillWidth: true; Layout.preferredWidth: 1; Layout.alignment: Qt.AlignTop
                visible: root.n.text !== ""
                AcCardHead { width: parent.width; title: "Netlist · " + ["ngspice", "LTspice", "PSpice"][report.variant]; AcButton { objectName: "saveCir"; small: true; text: "Descargar .cir"; onClicked: report.saveNetlist(false) } }
                Rectangle {
                    width: parent.width
                    height: code.implicitHeight + 8
                    radius: 8
                    color: Theme.ground
                    border.color: Theme.hairline
                    TextArea { id: code; objectName: "netlist"; x: 4; y: 4; width: parent.width - 8; readOnly: true; textFormat: TextEdit.PlainText; text: root.n.text; font.family: "monospace"; font.pixelSize: 12; color: Theme.ink; wrapMode: TextArea.WrapAtWordBoundaryOrAnywhere; selectByMouse: true; selectionColor: Theme.accent_soft; selectedTextColor: Theme.ink; Accessible.name: "Netlist"; background: null }
                }
                Repeater { model: root.n.warnings; AcText { required property string modelData; objectName: "netWarning"; width: parent.width; text: "⚠ " + modelData; font.pixelSize: 12; color: Theme.warning_ink; wrapMode: Text.WordWrap } }
                Hint { visible: root.n.warnings.length === 0; text: "Sin avisos del traductor." }
            }
            AcCard {
                Layout.fillWidth: true; Layout.preferredWidth: 1; Layout.alignment: Qt.AlignTop
                AcCardHead { width: parent.width; title: "Materiales"; AcButton { objectName: "saveBom"; small: true; text: "Descargar .csv"; onClicked: report.saveNetlist(true) } }
                component Line: RowLayout {
                    id: line
                    property var cells: []
                    property bool head: false
                    width: parent.width
                    spacing: 8
                    Repeater {
                        model: line.cells
                        AcText { required property var modelData; required property int index; Layout.preferredWidth: [40, 60, 54, 44, 80][index]; Layout.fillWidth: index === 4; text: modelData; horizontalAlignment: index === 1 || index === 3 ? Text.AlignRight : Text.AlignLeft; font.pixelSize: line.head ? 12 : 13; color: line.head ? Theme.tertiary : Theme.ink; wrapMode: Text.WordWrap }
                    }
                }
                Line { head: true; cells: ["Tipo", "Valor", "Unidad", "Cant.", "Referencias"] }
                Repeater {
                    model: root.n.rows
                    Column {
                        id: item
                        required property var modelData
                        objectName: "bomRow"
                        width: parent.width
                        spacing: 6
                        Rectangle { width: parent.width; height: 1; color: Theme.hairline }
                        Line { cells: [item.modelData.kind, item.modelData.value, item.modelData.unit, item.modelData.count, item.modelData.refs] }
                    }
                }
            }
        }
    }
}
