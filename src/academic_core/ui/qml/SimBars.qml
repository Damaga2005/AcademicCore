// SPDX-License-Identifier: MIT
// Histograma de Monte Carlo con el nominal y los límites pedidos.
import QtQuick

Item {
    id: root
    property var bins: []
    property real nominal: 0
    property var limits: []
    property var ends: []  // rótulos de los extremos y el centro
    readonly property real lo: bins.length ? bins[0][0] : 0
    readonly property real hi: bins.length ? bins[bins.length - 1][1] : 1
    readonly property int peak: Math.max(1, ...bins.map(b => b[2]))
    readonly property real floor: height - 26
    function at(v) { return hi > lo ? (v - lo) / (hi - lo) * width : width / 2 }
    implicitHeight: 220
    Accessible.role: Accessible.Chart
    Accessible.name: "Histograma"
    Accessible.description: bins.length + " intervalos; el más frecuente tiene " + peak + " muestras"
    Repeater {
        model: root.bins
        Rectangle {
            required property var modelData
            required property int index
            objectName: "simBar"
            x: index * root.width / root.bins.length + 1
            width: root.width / root.bins.length - 2
            height: modelData[2] / root.peak * (root.floor - 22)
            y: root.floor - height
            radius: 2
            color: Theme.series[0]
            opacity: 0.65
        }
    }
    Rectangle { y: root.floor; width: parent.width; height: 1; color: Theme.border_control }
    component Mark: Item {
        property real v
        property string label
        property color tint
        visible: v >= root.lo && v <= root.hi
        x: root.at(v)
        Column { spacing: 3; Repeater { model: Math.floor(root.floor / 7); Rectangle { width: 1.5; height: 4; color: tint } } }
        AcText { x: parent.x + implicitWidth + 8 > root.width ? -implicitWidth - 5 : 5; y: 0; text: label; font.pixelSize: 11; color: tint }
    }
    Repeater { model: root.limits; Mark { required property real modelData; v: modelData; label: "límite"; tint: Theme.warning_ink } }
    Mark { v: root.nominal; label: "nominal"; tint: Theme.error_ink }
    Repeater {
        model: root.ends
        AcText { required property string modelData; required property int index; y: root.floor + 7; x: index === 0 ? 0 : index === 1 ? (root.width - width) / 2 : root.width - width; text: modelData; font.pixelSize: 11; color: Theme.secondary }
    }
}
