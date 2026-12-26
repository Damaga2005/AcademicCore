// SPDX-License-Identifier: MIT
// UI-12, «Laboratorio virtual»: el circuito de Resolver montado con piezas y aparatos reales.
import QtQuick
import QtQuick.Layouts

PageFlick {
    id: root
    objectName: "labPage"
    spacing: 16
    readonly property real room: width - 14
    readonly property var v: lab.view
    readonly property bool wide: room >= 900
    property string tip: "red"  // la punta que se mueve al pulsar en el esquema
    Component.onCompleted: lab.start()
    Component.onDestruction: lab.leave()
    component Alert: Rectangle {
        property alias text: words.text
        property bool bad: false
        height: words.implicitHeight + 20
        radius: 8
        color: bad ? Theme.error_bg : Theme.warning_bg
        AcText { id: words; x: 12; y: 10; width: parent.width - 24; wrapMode: Text.WordWrap; font.pixelSize: 13; color: parent.bad ? Theme.error_ink : Theme.warning_ink; Accessible.role: Accessible.AlertMessage; Accessible.name: text }
    }
    GridLayout {
        width: root.room
        columns: width >= 860 ? 2 : 1
        columnSpacing: 16; rowSpacing: 10
        Column {
            Layout.fillWidth: true
            spacing: 4
            AcText { text: "Laboratorio virtual"; font.pixelSize: 26; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
            AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary; text: root.v.name + ", montado con piezas de verdad: mide y compara con lo que sale en el papel." }
        }
        Flow {
            Layout.alignment: Qt.AlignTop
            Layout.fillWidth: parent.columns === 1
            Layout.preferredWidth: parent.columns === 1 ? -1 : 560
            Layout.maximumWidth: parent.columns === 1 ? Number.POSITIVE_INFINITY : 560
            layoutDirection: parent.columns === 1 ? Qt.LeftToRight : Qt.RightToLeft
            spacing: 8
            AcButton { objectName: "record"; kind: "primary"; text: "Anotar lectura"; enabled: lab.meter.ready && !lab.meter.error; onClicked: lab.record() }
            AcButton { objectName: "repeat"; text: "Repetir la última"; enabled: lab.notebook.count > 0; onClicked: lab.repeat() }
            AcButton { objectName: "saveSession"; text: "Guardar sesión"; onClicked: lab.save() }
            AcButton { objectName: "openSession"; text: "Abrir…"; onClicked: lab.open() }
            NoteButton { source: "lab"; small: false; enabled: root.v.error === "" && (lab.notebook.count > 0 || lab.meter.ready && !lab.meter.error) }
            AcButton { objectName: "back"; text: "‹ Resolver"; onClicked: nav.go("engineering/circuits") }
        }
    }
    Flow {
        width: root.room
        spacing: 6
        AcText { height: 28; verticalAlignment: Text.AlignVCenter; text: "Circuito"; font.pixelSize: 12; color: Theme.secondary; rightPadding: 4 }
        ToggleChip { objectName: "own"; visible: root.v.example === ""; text: root.v.name + " (de Resolver)"; on: true }
        Repeater { model: lab.examples; ToggleChip { required property var modelData; objectName: "example:" + modelData.id; text: modelData.text; on: root.v.example === modelData.id; onClicked: lab.example(modelData.id) } }
    }
    Alert { objectName: "labError"; visible: root.v.error !== ""; width: root.room; bad: true; text: root.v.error }
    Repeater { model: root.v.notes; Alert { required property string modelData; objectName: "labNote"; width: root.room; text: modelData } }
    Alert { objectName: "labMessage"; visible: root.v.message !== ""; width: root.room; text: root.v.message }
    GridLayout {
        width: root.room
        columns: root.wide ? 2 : 1
        columnSpacing: 18; rowSpacing: 18
        Column {
            Layout.fillWidth: true
            Layout.alignment: Qt.AlignTop
            spacing: 18
            LabScope { width: parent.width }
            Loader { width: parent.width; active: root.wide; visible: active; sourceComponent: LabNotes {} }
        }
        Column {
            Layout.alignment: Qt.AlignTop
            Layout.fillWidth: parent.columns === 1
            Layout.preferredWidth: parent.columns === 1 ? -1 : 380
            Layout.maximumWidth: parent.columns === 1 ? Number.POSITIVE_INFINITY : 380
            spacing: 18
            LabMeter { width: parent.width }
            AcCard {
                visible: lab.drawing.drawn
                width: parent.width
                AcCardHead { width: parent.width; title: "Dónde está cada punta" }
                SimSheet {
                    id: sheet
                    objectName: "labSheet"
                    width: parent.width
                    most: 300
                    box: lab.drawing
                    readonly property var paper: children[0]
                    TapHandler { onTapped: point => { const p = sheet.paper; lab.touch((point.position.x - p.x - p.ox) / p.k, (point.position.y - p.y - p.oy) / p.k, root.tip) } }
                }
                AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.secondary; text: lab.meter.current && root.tip !== "one" && root.tip !== "two" ? "Pulsa una pieza para ponerle el amperímetro en serie." : "Pulsa un nodo del esquema para llevar ahí la punta:" }
                Flow {
                    width: parent.width
                    spacing: 6
                    Repeater { model: [["red", "Roja"], ["black", "Negra"], ["one", "CH1"], ["two", "CH2"]]; ToggleChip { required property var modelData; objectName: "tip:" + modelData[0]; text: modelData[1]; on: root.tip === modelData[0]; onClicked: root.tip = modelData[0] } }
                }
            }
            LabSetup { width: parent.width }
            LabFault { width: parent.width }
            Loader { width: parent.width; active: !root.wide; visible: active; sourceComponent: LabNotes {} }
        }
    }
    MoreTools { width: root.room; area: "engineering/lab" }
}
