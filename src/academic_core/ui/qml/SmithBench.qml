// SPDX-License-Identifier: MIT
// La carga, la línea y la adaptación: datos a la izquierda; carta, medidas y redes a la derecha.
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

AcCard {
    id: root
    readonly property var v: smith.view
    readonly property real inside: width - 2 * Theme.card_x
    component Words: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.secondary }
    component Head: AcText { font.pixelSize: 13; font.weight: Font.DemiBold; color: Theme.secondary; Accessible.role: Accessible.Heading; Accessible.name: text }
    Component.onCompleted: smith.start()
    Component.onDestruction: smith.leave()
    Flow {
        width: parent.width
        spacing: 6
        AcText { text: "Ejemplos"; height: 28; verticalAlignment: Text.AlignVCenter; font.pixelSize: 12; color: Theme.secondary }
        Repeater {
            model: root.v.examples
            ToggleChip { required property var modelData; objectName: "smithExample:" + modelData.id; limit: root.inside; text: modelData.text; on: root.v.example === modelData.id; onClicked: smith.example(modelData.id) }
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
            Column {
                width: parent.width
                spacing: 3
                Head { text: "La carga se da como" }
                SimPick { key: "smithWay"; field: parent.width; rows: root.v.ways; current: root.v.way; onPicked: id => smith.put("way", id) }
            }
            InputFlow { objectName: "smithFields"; width: parent.width; rows: root.v.fields; onEdited: (name, text) => smith.put(name, text) }
            Column {
                width: parent.width
                spacing: 3
                Head { text: "Adaptar con" }
                SimPick { key: "smithFamily"; field: parent.width; rows: root.v.families; current: root.v.family; onPicked: id => smith.put("family", id) }
            }
            Column {
                visible: root.v.family === "lc"
                width: parent.width
                spacing: 3
                Head { text: "Valores de las piezas" }
                SimPick { key: "smithSeries"; field: parent.width; rows: root.v.series; current: root.v.serie; onPicked: id => smith.put("series", id) }
            }
            Row {
                width: parent.width
                spacing: 10
                AcSwitch { id: moves; objectName: "smithReactive"; text: "La reactancia de la carga cambia con la frecuencia"; on: root.v.reactive; onClicked: smith.put("reactive", on ? "False" : "True") }
                AcText { width: parent.width - moves.width - 10; anchors.verticalCenter: parent.verticalCenter; wrapMode: Text.WordWrap; font.pixelSize: 12; text: "La reactancia de la carga cambia con f, como la de una bobina o un condensador en serie" }
            }
        }
        Column {
            id: right
            Layout.alignment: Qt.AlignTop
            Layout.fillWidth: true
            spacing: 10
            opacity: smith.busy ? 0.6 : 1
            WarnNote { objectName: "smithError"; visible: root.v.error !== ""; text: root.v.error }
            AcText { objectName: "smithWait"; visible: !root.v.ready && root.v.error === ""; text: "Calculando…"; font.pixelSize: 13; color: Theme.secondary }
            PickStrip { visible: root.v.ready; bar.small: true; bar.objectName: "smithPlots"; rows: root.v.plots; now: root.v.plot; onChosen: id => smith.show(id) }
            AcPlot { objectName: "smithPlot"; visible: !!smith.figure; width: parent.width; height: root.v.plot === "smith" ? Math.min(560, width + 60) : 340; figure: smith.figure; options: smith.options }
            Words { visible: root.v.ready; text: root.v.about }
            NoteButton { visible: root.v.ready && root.v.error === ""; source: "smith" }
            SimKpis { objectName: "smithKpis"; visible: root.v.ready; width: parent.width; most: 4; rows: root.v.kpi }
            Repeater { model: root.v.notes; WarnNote { required property string modelData; objectName: "smithNote"; text: modelData } }
        }
    }
    Column {
        visible: root.v.ready
        width: parent.width
        spacing: 8
        Head { text: "Redes que la adaptan" }
        Words { objectName: "smithWhy"; visible: root.v.why !== ""; text: root.v.why }
        Words { visible: root.v.solutions.length > 1; text: "Van junto a la carga y se escriben desde ella, la de más banda primero. Elige una para verla en la carta. Para adaptar al principio de la línea, escribe como carga la Z a la entrada." }
        Repeater {
            model: root.v.solutions.length
            AbstractButton {
                id: line
                required property int index
                readonly property var row: root.v.solutions[index] ?? ({"name": "", "band": "", "share": "", "swr": "", "dc": "", "on": false})
                objectName: "smithNet"
                width: root.inside
                height: told.height + 18
                Accessible.name: "Red " + (index + 1) + ": " + row.name + ". Banda: " + row.band + ". Continua: " + row.dc
                Accessible.checkable: true
                Accessible.checked: row.on
                onClicked: smith.put("pick", String(index))
                Keys.onReturnPressed: clicked()
                HoverHandler { cursorShape: Qt.PointingHandCursor }
                background: Rectangle { radius: 10; color: line.row.on ? Theme.ground : Theme.card; border.width: line.visualFocus ? 2 : 1; border.color: line.visualFocus || line.row.on ? Theme.accent : Theme.hairline }
                contentItem: Item {
                    Column {
                        id: told
                        x: 6
                        anchors.verticalCenter: parent.verticalCenter
                        width: parent.width - 12
                        spacing: 2
                        AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 14; font.weight: line.row.on ? Font.DemiBold : Font.Normal; text: (line.index + 1) + " · " + line.row.name }
                        AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.secondary; text: "Banda: " + line.row.band + (line.row.share !== "—" ? " (" + line.row.share + ")" : "") + " · ROE a f: " + line.row.swr + " · Continua: " + line.row.dc }
                    }
                }
            }
        }
        SimKpis { objectName: "smithPieces"; visible: root.v.pieces.length > 0; width: parent.width; rows: root.v.pieces.map((p, i) => ({"name": i ? "Después" : "Junto a la carga", "value": p.text, "note": p.note})) }
        AcButton { objectName: "smithBench"; visible: root.v.circuit; small: true; text: "Abrir en Resolver"; onClicked: smith.toBench() }
        Words { visible: root.v.checked !== ""; text: root.v.checked }
        FoldCard {
            objectName: "smithSteps"
            width: parent.width
            heading: "Paso a paso"
            Repeater {
                model: root.v.steps
                Column {
                    id: step
                    required property var modelData
                    width: root.inside - 2 * Theme.card_x
                    spacing: 2
                    AcText { text: step.modelData.title; font.pixelSize: 12; font.weight: Font.DemiBold }
                    MonoText { width: parent.width; wrapMode: Text.Wrap; text: step.modelData.text }
                }
            }
        }
    }
}
