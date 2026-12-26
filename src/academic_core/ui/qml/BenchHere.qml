// SPDX-License-Identifier: MIT
// «En este punto»: la pieza o los nodos elegidos, sus valores, sus datos y qué se puede calcular ahí.
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

AcCard {
    id: root
    readonly property var h: bench.here
    AcText { text: root.h.head ?? "En este punto"; font.pixelSize: 12; font.weight: Font.DemiBold; color: Theme.tertiary }
    AcText {
        visible: root.h.what === ""
        width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary; lineHeight: 1.25
        text: "Pulsa un nodo (cable o pin) o un componente para ver su tensión, corriente y potencia, y calcular con pasos lo que quieras de ese punto. Al pasar el ratón ves el valor sin pulsar."
    }
    Column {
        visible: root.h.what !== ""
        width: parent.width
        spacing: 10
        AcText { objectName: "hereTitle"; width: parent.width; text: root.h.title ?? ""; font.pixelSize: 16; font.weight: Font.DemiBold; wrapMode: Text.WordWrap; Accessible.role: Accessible.Heading; Accessible.name: text }
        AcText { visible: text !== ""; width: parent.width; text: root.h.note ?? ""; font.pixelSize: 12; color: Theme.tertiary; wrapMode: Text.WordWrap }
        Flow {
            width: parent.width
            spacing: 8
            Repeater {
                model: root.h.big ?? []
                Rectangle {
                    required property var modelData
                    objectName: "bigValue"
                    width: Math.max(what.implicitWidth, amount.implicitWidth) + 20
                    height: 48
                    radius: 8
                    color: Theme.ground
                    AcText { id: what; x: 10; y: 6; text: parent.modelData.label; font.pixelSize: 11; color: Theme.tertiary }
                    AcText { id: amount; x: 10; y: 22; text: parent.modelData.value; font.pixelSize: 16; font.weight: Font.DemiBold }
                }
            }
        }
        AcText { objectName: "hereMore"; visible: text !== ""; width: parent.width; text: root.h.more ?? ""; font.pixelSize: 12; color: Theme.secondary; wrapMode: Text.WordWrap }
        Column {
            visible: root.h.what === "part"
            width: parent.width
            spacing: 6
            component Line: RowLayout { property alias label: tag.text; width: parent.width; spacing: 8; AcText { id: tag; Layout.preferredWidth: 126; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.secondary } }
            Line {
                label: "Nombre"
                CommitField { objectName: "partName"; Layout.fillWidth: true; name: "Nombre"; value: root.h.ref ?? ""; onCommitted: text => bench.rename(text) }
            }
            Repeater {
                model: (root.h.fields ?? []).length  // por posición: al guardar no se pierde el foco
                Line {
                    id: line
                    required property int index
                    readonly property var modelData: root.h.fields?.[index] ?? {"key": "", "label": "", "value": "", "unit": "", "hint": "", "options": []}
                    label: modelData.label
                    CommitField {
                        visible: line.modelData.options.length === 0
                        objectName: "field:" + line.modelData.key
                        Layout.fillWidth: true
                        placeholderText: line.modelData.hint
                        name: line.modelData.label
                        value: line.modelData.value
                        onCommitted: text => bench.setField(line.modelData.key, text)
                    }
                    AcText { visible: line.modelData.unit !== ""; text: line.modelData.unit; font.pixelSize: 12; color: Theme.tertiary }
                    AcSegmented { visible: line.modelData.options.length > 0; objectName: "switch:" + line.modelData.key; small: true; controlled: true; model: line.modelData.options; currentIndex: line.modelData.options.indexOf(line.modelData.value); onPicked: index => bench.setField(line.modelData.key, line.modelData.options[index]) }
                }
            }
            Flow {
                width: parent.width
                spacing: 6
                AcButton { objectName: "turnPart"; small: true; text: "Girar"; ToolTip.visible: hovered; ToolTip.text: "Ctrl+R en el dibujo"; onClicked: bench.turn() }
                AcButton { objectName: "flipPart"; small: true; text: root.h.two ? "Invertir" : "Reflejar"; onClicked: bench.flip() }
                AcButton { objectName: "copyPart"; small: true; text: "Duplicar"; ToolTip.visible: hovered; ToolTip.text: "Ctrl+D en el dibujo"; onClicked: bench.duplicate() }
                AcButton { objectName: "dropPart"; small: true; text: "Quitar"; ToolTip.visible: hovered; ToolTip.text: "Supr en el dibujo"; onClicked: bench.remove() }
            }
        }
        AcText { visible: (root.h.chips ?? []).length > 0; text: "Calcular con pasos"; font.pixelSize: 12; font.weight: Font.DemiBold; color: Theme.tertiary }
        Flow {
            width: parent.width
            spacing: 6
            Repeater { model: (root.h.chips ?? []).length; AskChip { required property int index; readonly property var modelData: root.h.chips?.[index] ?? {"ask": "", "on": false}; objectName: "hereAsk"; text: modelData.ask; on: modelData.on; onClicked: bench.wants(modelData.ask) } }
        }
        AcText { visible: text !== ""; width: parent.width; text: root.h.hint ?? ""; font.pixelSize: 12; color: Theme.tertiary; wrapMode: Text.WordWrap }
    }
}
