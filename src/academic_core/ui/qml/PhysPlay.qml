// SPDX-License-Identifier: MIT
// Jugar con los datos: qué pasa si cambia uno, cuánto tiene que valer para un resultado, y qué error arrastran las medidas.
import QtQuick
import QtQuick.Layouts

FoldCard {
    id: root
    objectName: "physPlay"
    heading: "Jugar con los datos"
    readonly property var v: physplay.view
    readonly property real room: width - 2 * Theme.card_x
    onOpenChanged: physplay.open(open)
    component Words: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary }
    component Choice: Column {
        id: choice
        property string label
        property string tag
        property var rows: []
        property string now
        signal chosen(string id)
        Layout.fillWidth: true
        spacing: 3
        AcText { text: choice.label; font.pixelSize: 12; font.weight: Font.DemiBold }
        AcComboBox {
            objectName: choice.tag
            width: parent.width
            model: choice.rows.map(r => r.text)
            currentIndex: choice.rows.findIndex(r => r.id === choice.now)
            onModelChanged: currentIndex = Qt.binding(() => choice.rows.findIndex(r => r.id === choice.now))
            Accessible.name: choice.label
            onActivated: index => choice.chosen(choice.rows[index].id)
        }
    }
    component Typed: Column {
        id: typed
        property string label
        property string tag
        property string key
        property string value
        property string hint
        Layout.fillWidth: true
        spacing: 3
        AcText { width: parent.width; elide: Text.ElideRight; text: typed.label; font.pixelSize: 12; font.weight: Font.DemiBold }
        CommitField { objectName: typed.tag; width: parent.width; height: 34; name: typed.label; value: typed.value; placeholderText: typed.hint; onCommitted: text => physplay.write(typed.key, text) }
    }
    PickStrip { width: root.room; bar.objectName: "physModes"; bar.small: true; rows: root.v.modes; now: root.v.mode; onChosen: id => physplay.pick(id) }
    GridLayout {
        visible: root.v.mode !== "spread"
        width: root.room
        columns: root.room >= 640 ? 4 : root.room >= 330 ? 2 : 1
        columnSpacing: 10; rowSpacing: 10
        uniformCellWidths: true
        Choice { label: root.v.mode === "seek" ? "Hallar" : "Mover"; tag: "physMove"; rows: root.v.movers; now: root.v.path ?? ""; onChosen: id => physplay.pickPath(id) }
        Choice { visible: root.v.mode === "seek"; label: "Para que"; tag: "physGoalOf"; rows: root.v.results; now: root.v.result ?? ""; onChosen: id => physplay.pickResult(id) }
        Typed { visible: root.v.mode === "seek"; label: "valga" + (root.v.resultUnit ? " (" + root.v.resultUnit + ")" : ""); tag: "physTarget"; key: "target"; value: root.v.target ?? ""; hint: root.v.now ? "ahora " + root.v.now : "" }
        Typed { visible: root.v.mode === "sweep"; label: "Desde" + (root.v.unit ? " (" + root.v.unit + ")" : ""); tag: "physLo"; key: "lo"; value: root.v.lo ?? "" }
        Typed { visible: root.v.mode === "sweep"; label: "Hasta" + (root.v.unit ? " (" + root.v.unit + ")" : ""); tag: "physHi"; key: "hi"; value: root.v.hi ?? "" }
        Choice { visible: root.v.mode === "sweep"; label: "Ver"; tag: "physSee"; rows: root.v.results; now: root.v.result ?? ""; onChosen: id => physplay.pickResult(id) }
    }
    WarnNote { objectName: "physPlayError"; visible: text !== ""; width: root.room; text: root.v.error }
    AcPlot { objectName: "physSweep"; visible: root.v.mode === "sweep" && !!physplay.plot; width: root.room; height: root.room > 600 ? 320 : 260; figure: physplay.plot }
    Words { visible: root.v.mode === "sweep" && (root.v.still ?? false); text: "Ese dato no cambia ningún resultado en este tramo." }
    Repeater {
        model: root.v.mode === "seek" ? root.v.answers ?? [] : []
        RowLayout {
            id: answer
            required property var modelData
            width: root.room
            spacing: 10
            AcText { objectName: "physAnswer"; Layout.fillWidth: true; wrapMode: Text.WordWrap; font.pixelSize: 17; font.weight: Font.DemiBold; text: answer.modelData.text }
            AcButton { objectName: "physUse:" + answer.modelData.i; small: true; text: "Usarlo"; onClicked: physplay.use(answer.modelData.i) }
        }
    }
    Words { objectName: "physNote"; visible: text !== ""; text: root.v.note ?? "" }
    Words { visible: root.v.mode === "spread"; text: "Pon el error de lo que has medido, en su unidad o en tanto por ciento («0,1» o «2 %»). Los que dejes en blanco se toman como exactos." }
    GridLayout {
        visible: root.v.mode === "spread"
        width: root.room
        columns: root.room >= 760 ? 4 : root.room >= 520 ? 3 : root.room >= 330 ? 2 : 1
        columnSpacing: 10; rowSpacing: 10
        uniformCellWidths: true
        Repeater {
            model: root.v.mode === "spread" ? root.v.errors.map(e => e.path) : []
            Typed { required property string modelData; readonly property var e: root.v.errors.find(x => x.path === modelData) ?? ({ text: "", value: "", error: "" }); label: "± " + e.text; tag: "physError:" + modelData.slice(1); key: modelData; value: e.error; hint: e.value }
        }
    }
    PickTable { objectName: "physSpread"; visible: root.v.mode === "spread" && rows.length > 0; width: root.room; choosable: false; heads: ["Resultado", "Valor", "Error", "De dónde viene"]; shares: [13, 11, 6, 20]; least: 150; rows: root.v.table ?? [] }
    Words { visible: root.v.mode === "spread" && (root.v.table ?? []).length > 0; font.pixelSize: 12; text: "Los errores se suman en cuadratura: vale si las medidas son independientes y los errores, pequeños." }
}
