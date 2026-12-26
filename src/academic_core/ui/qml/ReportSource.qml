// SPDX-License-Identifier: MIT
// «De dónde»: el proyecto y su circuito, para el paso a paso y el netlist.
import QtQuick

AcCard {
    title: "De dónde"
    OptionBox { objectName: "sourceProject"; width: parent.width; label: "Proyecto"; options: report.projects; value: report.projectId; onChosen: id => report.chooseProject(id) }
    OptionBox { objectName: "sourceCircuit"; visible: report.circuit >= 0; width: parent.width; label: "Circuito"; options: report.spiceCircuits; value: report.circuit; onChosen: id => report.chooseCircuit(id) }
    AcText { objectName: "noCircuit"; visible: report.circuit < 0; width: parent.width; text: "Este proyecto no tiene circuitos de Circuitos. Los de Lógica digital se exportan desde su laboratorio."; font.pixelSize: 13; color: Theme.secondary; wrapMode: Text.WordWrap }
    AcButton { visible: report.circuit < 0; small: true; text: "Añadir circuitos al proyecto"; onClicked: report.goProject("circuits") }
}
