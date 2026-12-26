// SPDX-License-Identifier: MIT
// Cuánto tarda el circuito del logigrama con los tiempos de cada tipo de puerta, salida por salida.
import QtQuick
import QtQuick.Layouts
import AcademicCore 1.0

AcCard {
    id: root
    objectName: "logicDelay"
    readonly property var v: logicdelay.view
    readonly property real inside: width - 2 * Theme.card_x
    readonly property bool slim: inside < 420
    component Words: AcText { width: root.inside; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary }
    RowLayout {
        width: root.inside
        spacing: 10
        AcText { Layout.fillWidth: true; wrapMode: Text.WordWrap; font.pixelSize: 15; font.weight: Font.DemiBold; text: "Cuánto tarda"; Accessible.role: Accessible.Heading; Accessible.name: text }
        AcButton { objectName: "delayShow"; small: true; text: root.v.on ? "Ocultar" : "Calcular"; onClicked: logicdelay.show(!root.v.on) }
    }
    Words { text: root.v.on ? "Tiempo de cada tipo de puerta, en ns. En blanco, 1. El mínimo solo hace falta para saber cuánto aguanta lo viejo." : "Con los tiempos de cada puerta: lo que tarda cada salida, y si ese camino se recorre de verdad." }
    Column {
        visible: root.v.on
        width: root.inside
        spacing: 12
        Column {
            id: times
            readonly property real cell: root.slim ? 54 : 84
            spacing: 6
            Row { spacing: 10; Item { width: 70; height: 1 } Repeater { model: ["Máximo", "Mínimo"]; AcText { required property string modelData; width: times.cell; font.pixelSize: 12; color: Theme.secondary; text: modelData } } }
            Repeater {
                model: root.v.kinds.length
                Row {
                    id: line
                    required property int index
                    readonly property var k: root.v.kinds[index] ?? ({ id: "", name: "", most: "", least: "" })
                    spacing: 10
                    AcText { width: 70; anchors.verticalCenter: parent.verticalCenter; font.pixelSize: 13; text: line.k.name }
                    CommitField { objectName: "delayMost:" + line.k.id; width: times.cell; name: line.k.name + ", máximo"; placeholderText: "1"; value: line.k.most; onCommitted: text => logicdelay.put(line.k.id, false, text) }
                    CommitField { objectName: "delayLeast:" + line.k.id; width: times.cell; name: line.k.name + ", mínimo"; value: line.k.least; onCommitted: text => logicdelay.put(line.k.id, true, text) }
                }
            }
        }
        WarnNote { objectName: "delayWrong"; visible: root.v.wrong !== ""; width: root.inside; text: root.v.wrong }
        PickTable { objectName: "delayRows"; visible: root.v.rows.length > 0; width: root.inside; least: 40; heads: root.slim ? ["", "Largo", "Real", "Corto"] : ["Salida", "Camino largo", "De verdad", "Camino corto"]; shares: [7, 10, 9, 10]; rows: root.v.rows; onChosen: i => logicdelay.mark(i) }
        Words { visible: root.v.rows.length > 0; font.pixelSize: 12; text: "Pulsa una salida para marcar su camino más largo en el dibujo." }
        Repeater { model: root.v.notes; Words { required property string modelData; objectName: "delayNote"; color: Theme.ink; text: modelData } }
        Repeater { model: root.v.steps; MonoText { required property string modelData; objectName: "delayStep"; width: root.inside; wrapMode: Text.WordWrap; font.pixelSize: 13; text: modelData } }
        NoteButton { visible: root.v.rows.length > 0; source: "logicdelay" }
    }
}
