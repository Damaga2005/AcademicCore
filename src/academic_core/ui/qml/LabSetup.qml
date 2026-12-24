// SPDX-License-Identifier: MIT
// Montaje: el generador, las piezas de la caja y lo que añaden los aparatos.
import QtQuick

AcCard {
    id: root
    readonly property var v: lab.view
    component Switch: Row {
        id: line
        property string key
        property string label
        property bool on
        width: root.width - 2 * Theme.card_x
        spacing: 8
        AcSwitch { objectName: "switch:" + line.key; text: line.label; on: line.on; onClicked: lab.setSetup(line.key, line.on ? "" : "1") }
        AcText { width: parent.width - 44; wrapMode: Text.WordWrap; font.pixelSize: 13; text: line.label }
    }
    component Label: AcText { font.pixelSize: 12; font.weight: Font.DemiBold; color: Theme.tertiary }
    AcCardHead { width: parent.width; title: "Montaje"; note: "El circuito de Resolver no cambia" }
    Label { visible: root.v.signals.length > 0; text: "Generador y fuentes" }
    SimSignals { objectName: "labSignals"; width: parent.width; rows: root.v.signals; onEdited: (ref, key, value) => lab.setSignal(ref, key, value) }
    Switch { key: "rout"; label: "El generador de señal tiene 50 Ω"; on: root.v.rout }
    Label { text: "Piezas" }
    Switch { key: "exact"; label: "Piezas exactas, sin tolerancia"; on: root.v.exact }
    Flow {
        visible: !root.v.exact
        width: parent.width
        spacing: 12
        Repeater { model: ["R", "C", "L"].filter(k => root.v.kinds.includes(k)); SimInput { required property string modelData; key: "tolerance:" + modelData; label: modelData + " ±"; unit: "%"; field: 50; value: root.v.tolerance[modelData]; onCommitted: text => lab.setSetup(modelData, text) } }
        AcButton { objectName: "another"; small: true; text: "Coger otras piezas"; Accessible.description: "Juego de piezas número " + root.v.parts; onClicked: lab.another() }
    }
    SimInput { key: "watts"; label: "Resistencias de"; unit: "W"; field: 60; value: root.v.watts; onCommitted: text => lab.setSetup("watts", text) }
    Label { text: "Aparatos" }
    Switch { key: "load"; label: "Reales: el voltímetro tiene 10 MΩ, el amperímetro 0,1 Ω y las sondas también cargan"; on: root.v.load }
    Column {
        objectName: "boardState"
        visible: lab.board.supplies.length + lab.board.hot.length > 0
        width: parent.width
        spacing: 6
        Label { text: "Lo que dan las fuentes de tensión" }
        Repeater { model: lab.board.supplies; AcText { required property var modelData; width: root.width - 2 * Theme.card_x; wrapMode: Text.WordWrap; font.pixelSize: 13; text: modelData.ref + ": " + modelData.text } }
        Repeater {
            model: lab.board.hot
            Rectangle {
                required property var modelData
                objectName: "hot"
                width: root.width - 2 * Theme.card_x; height: burn.implicitHeight + 16
                radius: 8; color: Theme.error_bg
                AcText { id: burn; x: 10; y: 8; width: parent.width - 20; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.error_ink; text: parent.modelData.text }
            }
        }
    }
}
