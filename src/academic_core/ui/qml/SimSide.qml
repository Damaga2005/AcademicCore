// SPDX-License-Identifier: MIT
// Izquierda de «Simular y medir»: el circuito y qué se mide.
import QtQuick

Column {
    id: root
    spacing: 18
    AcCard {
        width: parent.width
        AcText { text: "Circuito"; font.pixelSize: 12; font.weight: Font.DemiBold; color: Theme.tertiary }
        SimSheet { objectName: "simSmall"; visible: sim.drawing.drawn; width: parent.width; most: 200; box: sim.drawing }
        MonoText { visible: !sim.drawing.drawn; width: parent.width; wrapMode: Text.WrapAnywhere; text: bench.circuit.text }
        AcText { objectName: "simName"; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.secondary; text: sim.view.name + " · se edita en Resolver" }
    }
    AcCard {
        width: parent.width
        AcText { text: "Sondas de tensión"; font.pixelSize: 12; font.weight: Font.DemiBold; color: Theme.tertiary }
        Flow { width: parent.width; spacing: 6; Repeater { model: sim.view.nodes; SimProbe { required property var modelData; probe: modelData } } }
        AcText { visible: sim.view.currents.length > 0; text: "Sondas de corriente"; font.pixelSize: 12; font.weight: Font.DemiBold; color: Theme.tertiary }
        Flow { width: parent.width; spacing: 6; Repeater { model: sim.view.currents; SimProbe { required property var modelData; probe: modelData } } }
        AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.tertiary; text: "Hasta cinco a la vez. La corriente, del primer nodo de la pieza al segundo." }
    }
}
