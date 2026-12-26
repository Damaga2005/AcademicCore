// SPDX-License-Identifier: MIT
// Datos medidos: la tabla del laboratorio y sus errores, la ley que siguen y la magnitud que se buscaba.
import QtQuick
import QtQuick.Layouts

GridLayout {
    id: root
    objectName: "physData"
    readonly property var v: physdata.view
    columns: width >= 940 ? 2 : 1
    columnSpacing: 18; rowSpacing: 18
    Component.onCompleted: physdata.start()
    Component.onDestruction: physdata.leave()
    component Words: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary }
    component Head: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 15; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
    component Typed: Column {
        id: typed
        property string label
        property string tag
        property string value
        property string hint
        signal said(string text)
        Layout.fillWidth: true
        spacing: 3
        AcText { width: parent.width; elide: Text.ElideRight; text: typed.label; font.pixelSize: 12; font.weight: Font.DemiBold }
        CommitField { objectName: typed.tag; width: parent.width; height: 34; name: typed.label; value: typed.value; placeholderText: typed.hint; onCommitted: text => typed.said(text) }
    }
    component Choice: Column {
        id: choice
        property string label
        property string tag
        property var texts: []
        property int now: 0
        signal chosen(int i)
        Layout.fillWidth: true
        spacing: 3
        AcText { text: choice.label; font.pixelSize: 12; font.weight: Font.DemiBold }
        AcComboBox { objectName: choice.tag; width: parent.width; model: choice.texts; currentIndex: choice.now; onModelChanged: currentIndex = Qt.binding(() => choice.now); Accessible.name: choice.label; onActivated: i => choice.chosen(i) }
    }
    Column {
        Layout.fillWidth: true; Layout.preferredWidth: 10; Layout.alignment: Qt.AlignTop
        spacing: 18
        AcCard {
            id: given
            width: parent.width
            readonly property real inside: width - 2 * Theme.card_x
            Head { width: given.inside; text: "Tus medidas" }
            Words { width: given.inside; text: "Una fila por medida. La primera lleva los nombres con su unidad: «L (m), T (s)». Una columna «± T» son los errores de T." }
            CodeArea { objectName: "dataText"; width: given.inside; lines: 10; height: Math.min(implicitHeight, 380); clip: true; name: "Medidas, una por línea"; value: root.v.text; onEdited: text => physdata.write(text) }
            Flow {
                width: given.inside
                spacing: 8
                AcButton { objectName: "dataImport"; text: "Importar CSV"; onClicked: physdata.browse() }
                AcButton { objectName: "dataTablePhoto"; text: "Tabla desde foto…"; onClicked: physdata.fromPhoto() }
                AcButton { objectName: "dataTableClip"; kind: "ghost"; text: "Pegar tabla"; onClicked: physdata.fromClipboard() }
                AcButton { objectName: "dataPhoto"; kind: "ghost"; text: "Desde gráfica"; onClicked: { mathgraph.show("photo"); maths.show("graph"); nav.go("learn/math") } }
            }
            Words { objectName: "dataRead"; width: given.inside; visible: root.v.read !== ""; font.pixelSize: 12; text: root.v.read + "." }
            Words { objectName: "dataTruth"; width: given.inside; visible: root.v.truth !== ""; font.pixelSize: 12; color: Theme.warning_ink; text: "Datos simulados, no medidos: " + root.v.truth + "." }
            AcButton { objectName: "dataBlank"; visible: root.v.truth !== ""; small: true; text: "Vaciar y poner las mías"; onClicked: physdata.blank() }
            WarnNote { objectName: "dataError"; visible: text !== ""; width: given.inside; text: root.v.error }
            Repeater {
                model: root.v.axes.length ? [0, 1] : []
                Column {
                    id: axis
                    required property int modelData
                    readonly property var a: root.v.axes[modelData] ?? ({ id: "x", title: "", column: 0, turn: "", error: "", unit: "" })
                    readonly property bool listed: a.error.startsWith("col:")
                    width: given.inside
                    spacing: 6
                    AcText { text: axis.a.title; font.pixelSize: 13; font.weight: Font.DemiBold; color: Theme.secondary }
                    GridLayout {
                        width: parent.width
                        columns: given.inside >= 420 ? 3 : 1
                        columnSpacing: 10; rowSpacing: 8
                        uniformCellWidths: true
                        Choice { label: "Columna"; tag: "dataColumn:" + axis.a.id; texts: root.v.columns; now: axis.a.column; onChosen: i => axis.modelData ? physdata.columns(root.v.x, i) : physdata.columns(i, root.v.y) }
                        Choice { label: "Usarla"; tag: "dataTurn:" + axis.a.id; texts: root.v.turns.map(t => t.text); now: root.v.turns.findIndex(t => t.id === axis.a.turn); onChosen: i => physdata.turn(axis.a.id, root.v.turns[i].id) }
                        Typed { label: "± de cada medida" + (axis.a.unit ? " (" + axis.a.unit + ")" : ""); tag: "dataErr:" + axis.a.id; value: axis.listed ? "" : axis.a.error; hint: axis.listed ? "de la columna «" + (root.v.columns[parseInt(axis.a.error.slice(4))] ?? "") + "»" : "0,01 o 2 %"; onSaid: text => physdata.error(axis.a.id, text) }
                    }
                }
            }
        }
        FoldCard {
            id: labs
            width: parent.width
            heading: "Prácticas de laboratorio"
            open: root.v.text.trim() === ""
            Words { width: labs.width - 2 * Theme.card_x; text: "Cada una trae su cabecera, sus ejes y datos simulados para ver cómo se analiza. Cámbialos por los tuyos." }
            Flow {
                width: labs.width - 2 * Theme.card_x
                spacing: 6
                Repeater { model: root.v.practices; ToggleChip { required property var modelData; objectName: "dataLab:" + modelData.id; limit: labs.width - 2 * Theme.card_x; text: modelData.text; onClicked: physdata.practice(modelData.id) } }
            }
        }
        AcCard {
            id: laws
            visible: root.v.ready
            width: parent.width
            readonly property real inside: width - 2 * Theme.card_x
            Head { width: laws.inside; text: "Qué ley siguen" }
            PickTable { objectName: "dataLaws"; width: laws.inside; heads: ["Ley", "Qué sería", root.v.score ?? ""]; shares: [12, 16, 6]; least: 120; rows: root.v.fits.map(f => f.cells); now: root.v.fits.findIndex(f => f.id === root.v.law); onChosen: i => physdata.choose(root.v.fits[i].id) }
            Words { width: laws.inside; font.pixelSize: 12; text: (root.v.score === "R²" ? "Van de mejor a peor, descontando que con más parámetros cualquiera ajusta mejor." : "Van de mejor a peor. Un χ²/ν cerca de 1 quiere decir que la ley explica los datos con tus errores.") + " Si no eliges, se toma la que tiene sentido con tus unidades." }
        }
    }
    Column {
        Layout.fillWidth: true; Layout.preferredWidth: 10; Layout.alignment: Qt.AlignTop
        spacing: 18
        AcCard {
            id: empty
            visible: !root.v.ready
            width: parent.width
            Words { objectName: "dataEmpty"; width: empty.width - 2 * Theme.card_x; text: root.v.working ? "Ajustando…" : root.v.few ? "Hacen falta al menos tres medidas distintas para buscar una ley." : "Pega tus medidas o abre una práctica. Aquí saldrá qué ley siguen y cuánto vale lo que buscabas, con su error." }
        }
        AcCard {
            id: result
            visible: root.v.ready
            width: parent.width
            readonly property real inside: width - 2 * Theme.card_x
            RowLayout {
                width: result.inside
                Head { Layout.fillWidth: true; text: root.v.title || root.v.lawName || "" }
                AcButton { id: copy; property bool done: false; objectName: "dataCopy"; Layout.alignment: Qt.AlignTop; small: true; text: done ? "Copiado" : "Copiar informe"; onClicked: { done = physdata.copy(); wait.restart() } Timer { id: wait; interval: 1600; onTriggered: copy.done = false } }
                NoteButton { source: "physdata"; Layout.alignment: Qt.AlignTop }
            }
            MathText { objectName: "dataFormula"; width: result.inside; tex: root.v.tex ?? ""; show: root.v.lawName ?? ""; size: 20 }
            Repeater {
                model: root.v.lines ?? []
                Column {
                    id: one
                    required property var modelData
                    required property int index
                    width: result.inside
                    spacing: 1
                    AcText { width: parent.width; wrapMode: Text.WordWrap; text: one.modelData.name; font.pixelSize: 12; color: Theme.secondary }
                    AcText { objectName: "dataLine"; width: parent.width; wrapMode: Text.WordWrap; text: one.modelData.value; font.pixelSize: one.index ? 15 : 20; font.weight: Font.DemiBold }
                }
            }
            Words { objectName: "dataCompared"; width: result.inside; visible: text !== ""; color: Theme.ink; text: root.v.compared ?? "" }
            GridLayout {
                width: result.inside
                visible: (root.v.wants ?? []).length > 0 || !!root.v.targetOf
                columns: result.inside >= 420 ? 2 : 1
                columnSpacing: 10; rowSpacing: 8
                uniformCellWidths: true
                Typed { visible: !!root.v.targetOf; label: "Valor aceptado" + (root.v.targetUnit ? " (" + root.v.targetUnit + ")" : ""); tag: "dataTarget"; value: root.v.target ?? ""; hint: "para comparar"; onSaid: text => physdata.aim(text) }
                Repeater { model: root.v.wants ?? []; Typed { required property var modelData; label: modelData.label + (modelData.unit ? " (" + modelData.unit + ")" : ""); tag: "dataKnown:" + modelData.id; value: modelData.value; hint: "si lo sabes"; onSaid: text => physdata.know(modelData.id, text) } }
            }
            Repeater {
                model: root.v.verdict ?? []
                Words { required property var modelData; objectName: "dataVerdict"; width: result.inside; text: (modelData.level === "ok" ? "✓ " : modelData.level === "warn" ? "≈ " : "✗ ") + modelData.text; color: modelData.level === "ok" ? Theme.ink : modelData.level === "warn" ? Theme.warning_ink : Theme.error_ink }
            }
            Words { width: result.inside; visible: text !== ""; text: root.v.note ?? "" }
            AcText { text: "Parámetros del ajuste"; font.pixelSize: 13; font.weight: Font.DemiBold; color: Theme.secondary }
            SimKpis { objectName: "dataParams"; width: result.inside; rows: root.v.params ?? [] }
            Words { width: result.inside; font.pixelSize: 12; text: "El ± es una incertidumbre típica: dos de cada tres veces el valor verdadero cae dentro." }
            AcButton { objectName: "dataMotion"; visible: root.v.motion; small: true; text: "Velocidad y aceleración entre medidas"; onClicked: physdata.motion() }
        }
        AcCard {
            id: figure
            visible: !!physdata.plot
            width: parent.width
            readonly property real inside: width - 2 * Theme.card_x
            Head { width: figure.inside; text: "Gráfica" }
            AcPlot { objectName: "dataPlot"; visible: !!physdata.plot; width: figure.inside; height: 300; figure: physdata.plot }
            Head { width: figure.inside; visible: !!physdata.rest; text: "Residuos" }
            Words { width: figure.inside; visible: !!physdata.rest; font.pixelSize: 12; text: "Lo que se separa cada medida de la ley. Si dibujan una forma, a la ley le falta algo." }
            AcPlot { objectName: "dataRest"; visible: !!physdata.rest; width: figure.inside; height: 200; figure: physdata.rest }
        }
    }
}
