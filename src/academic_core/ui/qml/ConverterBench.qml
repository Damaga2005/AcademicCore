// SPDX-License-Identifier: MIT
// El convertidor DC-DC: datos a la izquierda; ondas y medidas a la derecha; debajo, piezas, pérdidas, diseño y lazo.
import QtQuick
import QtQuick.Layouts

AcCard {
    id: root
    readonly property var v: converter.view
    readonly property real inside: width - 2 * Theme.card_x
    component Words: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.secondary }
    component Head: AcText { font.pixelSize: 13; font.weight: Font.DemiBold; color: Theme.secondary; Accessible.role: Accessible.Heading; Accessible.name: text }
    component Part: Column { width: parent.width; spacing: 3 }
    Component.onCompleted: converter.start()
    Component.onDestruction: converter.leave()
    Flow {
        width: parent.width
        spacing: 6
        AcText { text: "Ejemplos"; height: 28; verticalAlignment: Text.AlignVCenter; font.pixelSize: 12; color: Theme.secondary }
        Repeater {
            model: root.v.examples
            ToggleChip { required property var modelData; objectName: "converterExample:" + modelData.id; limit: root.inside; text: modelData.text; on: root.v.example === modelData.id; onClicked: converter.example(modelData.id) }
        }
    }
    GridLayout {
        width: parent.width
        readonly property bool wide: width >= 760
        columns: wide ? 2 : 1
        columnSpacing: 22; rowSpacing: 14
        Column {
            Layout.alignment: Qt.AlignTop
            Layout.fillWidth: !parent.wide
            Layout.preferredWidth: parent.wide ? 290 : -1
            spacing: 12
            Part {
                Head { text: "Topología" }
                SimPick { key: "converterTop"; field: parent.width; rows: root.v.kinds; current: root.v.top; onPicked: id => converter.put("top", id) }
            }
            Part {
                Head { text: "Se fija" }
                SimPick { key: "converterAim"; field: parent.width; rows: root.v.aims; current: root.v.aim; onPicked: id => converter.put("aim", id) }
            }
            InputFlow { objectName: "converterFields"; width: parent.width; rows: root.v.main; onEdited: (name, text) => converter.put(name, text) }
            Part {
                visible: root.v.lossy
                Head { text: "Rectificador" }
                SimPick { key: "converterRect"; field: parent.width; rows: root.v.rectifiers; current: root.v.rect; onPicked: id => converter.put("rect", id) }
            }
            Part {
                visible: root.v.lossy
                spacing: 6
                Head { text: "Lo que no es ideal" }
                InputFlow { objectName: "converterLoss"; width: parent.width; rows: root.v.loss; onEdited: (name, text) => converter.put(name, text) }
            }
            Part {
                visible: root.v.lossy
                spacing: 6
                Head { text: "Conmutación y calor" }
                InputFlow { objectName: "converterSwitch"; width: parent.width; rows: root.v.switching; onEdited: (name, text) => converter.put(name, text) }
            }
            Words { visible: !root.v.lossy; text: "En Ćuk y SEPIC el motor tiene el circuito sin pérdidas y en conducción continua." }
        }
        Column {
            Layout.alignment: Qt.AlignTop
            Layout.fillWidth: true
            spacing: 10
            opacity: converter.busy ? 0.6 : 1
            WarnNote { objectName: "converterError"; visible: root.v.error !== ""; text: root.v.error }
            AcText { objectName: "converterWait"; visible: !root.v.ready && root.v.error === ""; text: "Calculando…"; font.pixelSize: 13; color: Theme.secondary }
            PickStrip { visible: root.v.ready; bar.small: true; bar.objectName: "converterPlots"; rows: root.v.plots; now: root.v.plot; onChosen: id => converter.show(id) }
            AcPlot { objectName: "converterPlot"; visible: !!converter.figure; width: parent.width; height: 340; figure: converter.figure }
            Words { visible: root.v.ready; text: root.v.about }
            NoteButton { visible: root.v.ready && root.v.error === ""; source: "converter" }
            SimKpis { objectName: "converterKpis"; visible: root.v.ready; width: parent.width; most: 4; rows: root.v.kpi }
            Repeater { model: root.v.notes; WarnNote { required property string modelData; objectName: "converterNote"; text: modelData } }
        }
    }
    Column {
        visible: root.v.ready
        width: parent.width
        spacing: 18
        Column {
            width: parent.width
            spacing: 8
            Head { text: "Lo que aguanta cada pieza" }
            SimGrid { objectName: "converterStress"; width: parent.width; heads: ["Pieza", "V máxima", "I de pico", "I media", "I eficaz"]; shares: [16, 9, 9, 9, 9]; least: 104; rows: root.v.stress }
            Words { text: "Al elegir en el catálogo, deja margen sobre la tensión: aquí no están los picos de las inductancias del montaje. La media del condensador de entrada la pone la fuente." }
        }
        Column {
            visible: root.v.losses.length > 0
            width: parent.width
            spacing: 6
            Head { text: "Dónde se pierde" }
            Repeater {
                model: root.v.losses
                Item {
                    id: loss
                    required property var modelData
                    objectName: "converterLossRow"
                    width: root.inside
                    height: told.height + 12
                    Accessible.role: Accessible.StaticText
                    Accessible.name: modelData.name + ": " + modelData.text + ", el " + Math.round(modelData.share * 100) + " %"
                    AcText { id: told; width: parent.width - much.width - 12; wrapMode: Text.WordWrap; font.pixelSize: 13; text: loss.modelData.name + "  ·  " + loss.modelData.note }
                    AcText { id: much; anchors.right: parent.right; font.pixelSize: 13; font.weight: Font.DemiBold; text: loss.modelData.text }
                    Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 5; radius: 2.5; color: Theme.ground }
                    Rectangle { anchors.bottom: parent.bottom; width: Math.max(2, parent.width * loss.modelData.share); height: 5; radius: 2.5; color: Theme.accent }
                }
            }
        }
        Column {
            width: parent.width
            spacing: 8
            Head { text: "Elegir L y C" }
            InputFlow { objectName: "converterGoal"; width: Math.min(parent.width, 480); rows: root.v.goal; onEdited: (name, text) => converter.put(name, text) }
            Repeater {
                model: root.v.design
                Item {
                    id: pick
                    required property var modelData
                    required property int index
                    width: root.inside
                    height: Math.max(what.height, use.visible ? use.height : 0) + 4
                    Column {
                        id: what
                        anchors.verticalCenter: parent.verticalCenter
                        width: parent.width - (use.visible ? use.width + 12 : 0)
                        AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 14; text: pick.modelData.name + " = " + pick.modelData.value }
                        Words { text: pick.modelData.note }
                    }
                    AcButton { id: use; objectName: "converterUse"; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; visible: pick.modelData.said !== ""; small: true; text: pick.modelData.said; onClicked: converter.use(pick.index) }
                }
            }
        }
        Column {
            width: parent.width
            spacing: 8
            Head { text: "Para cerrar el lazo" }
            Words { objectName: "converterWhy"; visible: root.v.why !== ""; text: root.v.why }
            SimKpis { objectName: "converterModel"; visible: root.v.model.length > 0; width: parent.width; rows: root.v.model }
            AcButton { objectName: "converterControl"; visible: root.v.model.length > 0; small: true; text: "Diseñar el compensador en Control"; onClicked: converter.toControl() }
            Words { visible: root.v.model.length > 0; text: "Es la planta sola, de D a V_o. El modulador y el divisor de la realimentación multiplican su ganancia: añádelos en C(s)." }
        }
        Words { visible: root.v.checked !== ""; text: root.v.checked }
    }
}
