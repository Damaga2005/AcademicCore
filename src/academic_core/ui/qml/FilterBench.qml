// SPDX-License-Identifier: MIT
// El diseñador de filtros: lo que se pide a la izquierda; respuesta, cumplimiento y etapas a la derecha.
import QtQuick
import QtQuick.Layouts

AcCard {
    id: root
    readonly property var v: filters.view
    readonly property real inside: width - 2 * Theme.card_x
    component Words: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.secondary }
    component Label: AcText { font.pixelSize: 13; font.weight: Font.DemiBold; color: Theme.secondary; Accessible.role: Accessible.Heading; Accessible.name: text }
    component Note: Rectangle {
        property alias text: words.text
        width: parent.width
        height: words.implicitHeight + 20
        radius: 8
        color: Theme.warning_bg
        AcText { id: words; x: 12; y: 10; width: parent.width - 24; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.warning_ink; Accessible.role: Accessible.AlertMessage; Accessible.name: text }
    }
    component Strip: Flickable {
        id: strip
        property alias bar: tabs
        property var rows: []
        property string now
        signal chosen(string id)
        width: parent.width
        height: tabs.implicitHeight
        contentWidth: tabs.implicitWidth
        clip: true
        interactive: contentWidth > width
        flickableDirection: Flickable.HorizontalFlick
        AcSegmented { id: tabs; controlled: true; model: strip.rows.map(m => m.text); currentIndex: strip.rows.findIndex(m => m.id === strip.now); onPicked: index => strip.chosen(strip.rows[index].id) }
    }
    Component.onCompleted: filters.start()
    Component.onDestruction: filters.leave()
    AcText { text: "Diseñar un filtro"; font.pixelSize: 17; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
    Strip { bar.objectName: "filterModes"; rows: filters.modes; now: root.v.mode; onChosen: id => filters.setMode(id) }
    GridLayout {
        width: parent.width
        readonly property bool wide: width >= 760
        columns: wide ? 2 : 1
        columnSpacing: 22; rowSpacing: 14
        Column {
            Layout.alignment: Qt.AlignTop
            Layout.fillWidth: !parent.wide
            Layout.preferredWidth: parent.wide ? 270 : -1
            spacing: 12
            Column {
                width: parent.width
                spacing: 3
                AcText { text: "Aproximación"; font.pixelSize: 12; font.weight: Font.DemiBold }
                SimPick { key: "kind"; field: parent.width; rows: root.v.kinds; current: root.v.kind; onPicked: id => filters.put("tipo", id) }
                Words { text: root.v.about }
            }
            Grid {
                width: parent.width
                columns: Math.max(1, Math.floor((width + 14) / 132))
                columnSpacing: 14; rowSpacing: 10
                Repeater {
                    model: root.v.fields.length
                    ToolInput {
                        required property int index
                        width: Math.floor((parent.width - 14 * (parent.columns - 1)) / parent.columns)
                        item: root.v.fields[index] ?? ({"name": "", "symbol": "", "unit": "", "note": "", "kind": "text", "value": "", "options": [], "usual": "", "needed": true})
                        onCommitted: text => filters.put(item.name, text)
                    }
                }
            }
            Flow {
                width: parent.width
                spacing: 6
                AcButton { objectName: "filterReset"; visible: root.v.touched; small: true; text: "↺ Ejemplo"; onClicked: filters.reset() }
                AcButton { objectName: "filterBench"; visible: root.v.circuit; small: true; text: "Abrir en Resolver"; onClicked: filters.toBench() }
            }
        }
        Column {
            Layout.alignment: Qt.AlignTop
            Layout.fillWidth: true
            spacing: 10
            opacity: filters.busy && root.v.working === "" ? 0.6 : 1
            Note { objectName: "filterError"; visible: root.v.error !== ""; text: root.v.error }
            AcText { objectName: "filterWait"; visible: !root.v.ready && root.v.error === ""; text: "Diseñando el filtro…"; font.pixelSize: 13; color: Theme.secondary }
            Strip { visible: root.v.ready; bar.small: true; bar.objectName: "filterPlots"; rows: root.v.plots; now: root.v.plot; onChosen: id => filters.show(id) }
            AcPlot { objectName: "filterPlot"; visible: !!filters.figure; width: parent.width; height: 320; figure: filters.figure }
            Repeater { model: root.v.notes; Note { required property string modelData; objectName: "filterNote"; text: modelData } }
            SimKpis { visible: root.v.ready; width: parent.width; rows: root.v.kpi }
            Column {
                visible: root.v.meets.length > 0
                width: parent.width
                spacing: 4
                Label { text: "¿Cumple lo pedido?" }
                SimGrid { objectName: "filterMeets"; width: parent.width; heads: ["Circuito", "Máx. al pasar", "Pico", "Mín. al rechazar", "Cumple"]; rows: root.v.meets; shares: [16, 9, 8, 11, 6] }
                Words { text: "Atenuaciones respecto de ganancia 1. El pico es lo que sube de ahí en la banda de paso; no cuenta como fallo. Medido en 40 puntos por banda y en sus bordes. Con el op-amp real, hasta diez veces más allá de ellos." }
            }
        }
    }
    Column {
        visible: root.v.ready
        width: parent.width
        spacing: 16
        Repeater {
            model: root.v.stages
            Column {
                id: stage
                required property var modelData
                objectName: "filterStage"
                width: root.inside
                spacing: 3
                Label { width: parent.width; elide: Text.ElideRight; text: stage.modelData.title }
                Words { text: stage.modelData.note }
                SimGrid { width: parent.width; heads: stage.modelData.heads; rows: stage.modelData.rows; shares: heads.map(() => 10) }
            }
        }
        Repeater { model: root.v.tips; Words { required property string modelData; objectName: "filterTip"; text: modelData } }
        Words { visible: root.v.stages.length > 0; text: "S de f_0 y S de Q: cuánto cambian, en %, por cada 1 % que cambie la pieza." }
        Flow {
            width: parent.width
            spacing: 8
            AcButton { objectName: "filterCompare"; small: true; enabled: !filters.busy; text: root.v.working === "compare" ? "Comparando…" : "Comparar las cinco aproximaciones"; onClicked: filters.ask("compare") }
            AcButton { objectName: "filterBatch"; visible: root.v.mode !== "paso_todo"; small: true; enabled: !filters.busy; text: root.v.working === "batch" ? "Montando…" : "Montar 200 unidades con tolerancias"; onClicked: filters.ask("batch") }
        }
        Column {
            objectName: "filterCompared"
            visible: root.v.compared.length > 0
            width: parent.width
            spacing: 4
            Label { text: "Lo mismo con cada aproximación" }
            SimGrid { width: parent.width; heads: ["Aproximación", "Orden", "Etapas", "Q máximo", "GBW", "Rechazo", "Sobreimpulso", "Establec."]; rows: root.v.compared }
            Repeater { model: root.v.misfits; Words { required property string modelData; text: modelData } }
        }
        Column {
            objectName: "filterYield"
            visible: root.v.batch.kpi.length > 0 || root.v.batch.error !== ""
            width: parent.width
            spacing: 6
            Label { text: "200 unidades montadas" }
            Note { visible: root.v.batch.error !== ""; text: root.v.batch.error }
            SimKpis { visible: root.v.batch.kpi.length > 0; width: parent.width; rows: root.v.batch.kpi }
            Words { text: root.v.batch.note + " En la gráfica del módulo, las líneas de puntos son la mejor y la peor." }
        }
        FoldCard {
            objectName: "filterChecks"
            width: parent.width
            heading: "Comprobaciones del diseño · " + root.v.passed + " de " + root.v.checks.length
            Repeater {
                model: root.v.checks
                Column {
                    id: check
                    required property var modelData
                    width: root.inside - 2 * Theme.card_x
                    spacing: 2
                    AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; text: (check.modelData.ok ? "✓ " : "✗ ") + check.modelData.text; color: check.modelData.ok ? Theme.ink : Theme.warning_ink }
                    Words { text: check.modelData.detail; wrapMode: Text.Wrap }
                }
            }
        }
    }
}
