// SPDX-License-Identifier: MIT
// UI-12, «Simular y medir»: el circuito de Resolver en el banco, con sondas y seis análisis.
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

PageFlick {
    id: root
    objectName: "simPage"
    spacing: 16
    readonly property real room: width - 14
    readonly property var v: sim.view
    Component.onCompleted: sim.start()
    Component.onDestruction: sim.leave()
    Connections { target: sim; function onSaid(text) { nav.message(text) } }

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
        columns: width >= 620 ? 2 : 1
        columnSpacing: 16; rowSpacing: 10
        Column {
            Layout.fillWidth: true
            spacing: 4
            AcText { text: "Simular y medir"; font.pixelSize: 26; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
            AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary; text: "El mismo circuito de «Resolver»: punto de trabajo, barridos, respuesta en frecuencia, transitorio y tolerancias, con sondas de tensión y de corriente." }
        }
        AcButton { objectName: "back"; Layout.alignment: Qt.AlignTop; text: "‹ Resolver"; onClicked: nav.go("engineering/circuits") }
    }
    GridLayout {
        width: root.room
        columns: width >= 860 ? 2 : 1
        columnSpacing: 18; rowSpacing: 18
        SimSide { Layout.alignment: Qt.AlignTop; Layout.fillWidth: parent.columns === 1; Layout.preferredWidth: parent.columns === 1 ? -1 : 280; Layout.maximumWidth: parent.columns === 1 ? Number.POSITIVE_INFINITY : 280 }
        Column {
            id: main
            Layout.fillWidth: true
            Layout.alignment: Qt.AlignTop
            spacing: 14
            Flickable {
                id: strip
                // en estrecho no caben todos: el elegido queda a la vista
                function reveal() { contentX = Math.max(0, Math.min(contentWidth - width, tabs.currentIndex / tabs.model.length * contentWidth - 40)) }
                onWidthChanged: reveal()
                onContentWidthChanged: reveal()
                width: parent.width
                height: tabs.implicitHeight
                contentWidth: tabs.implicitWidth
                clip: true
                interactive: contentWidth > width
                flickableDirection: Flickable.HorizontalFlick
                AcSegmented { id: tabs; objectName: "simTabs"; room: strip.width >= 700 ? strip.width : 0; controlled: true; model: sim.kinds.map(k => k.text); currentIndex: sim.kinds.findIndex(k => k.id === root.v.kind); onCurrentIndexChanged: strip.reveal(); onPicked: index => sim.setKind(sim.kinds[index].id) }
            }
            Flow {
                width: parent.width
                spacing: 8
                AcButton { objectName: "export"; small: true; text: "Guardar datos (CSV)"; enabled: root.v.ready && !sim.busy && root.v.error === ""; onClicked: sim.export() }
                NoteButton { visible: root.v.ready && !sim.busy && root.v.error === ""; source: "sim" }
                AcButton { objectName: "bring"; visible: root.v.canMeasure; small: true; text: "Añadir medidas del laboratorio"; onClicked: sim.bring() }
                AcButton { objectName: "dropMeasured"; visible: root.v.measured.length > 0; small: true; text: "Quitar medidas"; onClicked: sim.dropMeasured() }
                AcButton { objectName: "usual"; visible: root.v.touched; small: true; text: "Valores propuestos"; onClicked: sim.usual() }
                AcButton { objectName: "stop"; visible: sim.busy; small: true; text: "Parar"; onClicked: sim.cancel() }
                AcText { visible: sim.busy; height: 26; verticalAlignment: Text.AlignVCenter; text: "Calculando…"; font.pixelSize: 12; color: Theme.secondary }
            }
            Alert { objectName: "simError"; visible: root.v.error !== ""; width: parent.width; bad: true; text: root.v.error }
            Alert { objectName: "simMessage"; visible: root.v.message !== ""; width: parent.width; text: root.v.message }
            Loader {
                id: pane
                objectName: "simPane"
                width: parent.width
                active: root.v.ready
                opacity: sim.busy ? 0.6 : 1
                source: ({"op": "SimPoint.qml", "dc": "SimSweep.qml", "ac": "SimBode.qml", "tr": "SimScope.qml", "mc": "SimSpread.qml", "par": "SimFamily.qml", "gate": "SimGate.qml"})[root.v.kind]
            }
            Column {
                visible: root.v.error === ""
                width: parent.width
                spacing: 4
                AcText { objectName: "checked"; visible: root.v.checked !== ""; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.success_ink; text: "✓ " + root.v.checked }
                Repeater { model: root.v.notes; AcText { required property string modelData; objectName: "simNote"; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.secondary; text: modelData } }
            }
        }
    }
    MoreTools { width: root.room; area: "engineering/analysis" }
}
