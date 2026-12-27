// SPDX-License-Identifier: MIT
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Column {
    id: root
    readonly property var g: sheet.grades
    readonly property bool defined: !!g.id
    readonly property bool wide: width >= 900
    property string focusId  // al guardar se rehacen las filas: a cuál vuelve el foco
    property string pendingId: ""
    property string pendingText: ""
    function flushPending() {
        if (pendingId !== "") {
            const id = pendingId, txt = pendingText
            pendingId = ""; pendingText = ""
            sheet.setScore(id, txt)
        }
    }
    readonly property var tests: (g.parts ?? []).reduce((all, p) => all.concat(p.tests), [])
    spacing: 18

    /// «Registrar nota»: a la primera sin nota, o a definir la evaluación
    function focusFirst() {
        if (!defined) { editor.start(true); return }
        focusId = ""
        focusId = (tests.find(t => t.score === "") ?? tests[0] ?? {id: ""}).id
    }

    /// Enter: guarda y pasa a la siguiente
    function record(test, text) {
        focusId = tests[tests.findIndex(t => t.id === test.id) + 1]?.id ?? test.id
        if (text === test.score || sheet.setScore(test.id, text)) return true
        focusId = test.id
        return false
    }

    component MarkField: TextField {
        id: field
        required property var test
        property bool done: false
        implicitWidth: 64
        text: test.score
        placeholderText: "—"
        placeholderTextColor: Theme.tertiary
        horizontalAlignment: Text.AlignRight
        color: Theme.ink
        selectionColor: Theme.accent_soft
        selectedTextColor: Theme.ink
        font.family: Theme.font
        font.pixelSize: 13
        font.weight: Font.Bold
        padding: 6
        Accessible.name: "Nota de " + test.name
        readonly property bool wanted: root.focusId !== "" && root.focusId === test.id
        onWantedChanged: if (wanted) { forceActiveFocus(); selectAll() }
        Component.onCompleted: if (wanted) { forceActiveFocus(); selectAll() }
        // guardar rehace las filas y destruye este campo: siempre es lo último que hace
        Keys.onReturnPressed: {
            done = true
            root.pendingId = ""; root.pendingText = ""
            if (!root.record(test, text)) done = false
        }
        Keys.onEscapePressed: { text = test.score; root.pendingId = ""; root.pendingText = "" }
        onTextEdited: { root.pendingId = test.id; root.pendingText = text }
        onActiveFocusChanged: {
            if (activeFocus) root.focusId = test.id
            else if (!done && text !== test.score) { root.pendingId = ""; root.pendingText = ""; Qt.callLater(sheet.setScore, test.id, text) }
        }
        background: Rectangle { radius: 8; color: Theme.card; border.width: field.activeFocus ? 2 : 1; border.color: field.activeFocus ? Theme.accent : Theme.border_control }
    }

    AcCard {
        objectName: "noScheme"
        visible: !root.defined
        width: parent.width
        AcText { text: "¿Cómo se evalúa esta asignatura?"; font.pixelSize: 15; font.weight: Font.DemiBold }
        AcText { width: parent.width; text: "Copia de la guía docente las partes y sus pesos (por ejemplo: control 30 %, 4 prácticas 10 %, final 60 %). Con eso la app te dice cómo vas y qué nota necesitas."; color: Theme.secondary; wrapMode: Text.WordWrap }
        AcButton { objectName: "defineScheme"; text: "Definir la evaluación"; kind: "primary"; onClicked: editor.start(true) }
    }

    AcText { visible: text !== "" && !editor.opened; width: parent.width; text: sheet.formError; color: Theme.error_ink; wrapMode: Text.WordWrap; Accessible.role: Accessible.AlertMessage; Accessible.name: text }

    RowLayout {
        visible: root.defined
        width: parent.width
        AcSegmented {
            objectName: "schemes"
            controlled: true
            visible: (root.g.schemes ?? []).length > 1
            model: (root.g.schemes ?? []).map(s => s.name + (s.applied ? " ✓" : ""))
            currentIndex: (root.g.schemes ?? []).findIndex(s => s.on)
            onPicked: index => sheet.showScheme(root.g.schemes[index].id)
        }
        AcText { visible: (root.g.schemes ?? []).length > 1; text: "✓ la que más te favorece"; font.pixelSize: 12; color: Theme.tertiary }
        Item { Layout.fillWidth: true }
        Flow {
            Layout.preferredWidth: root.wide ? edit.implicitWidth + more.implicitWidth + 16 : root.width
            Layout.maximumWidth: root.width
            spacing: 16
            AcLink { id: edit; objectName: "editScheme"; text: "Editar partes y pesos"; onClicked: editor.start(false) }
            AcLink { id: more; text: "+ Otra forma de evaluar"; onClicked: editor.start(true) }
        }
    }

    GridLayout {
        visible: root.defined
        width: parent.width
        columns: root.wide ? 2 : 1
        columnSpacing: 18; rowSpacing: 18
        Item {
            Layout.fillWidth: true; Layout.preferredWidth: 3; Layout.fillHeight: true
            implicitHeight: table.implicitHeight + 6
            CardBack { anchors.fill: parent }
            Column {
                id: table
                width: parent.width
                Rectangle {
                    x: 1; y: 1; width: parent.width - 2; height: 34
                    topLeftRadius: 13; topRightRadius: 13
                    color: Theme.card_header
                    RowLayout {
                        anchors.fill: parent; anchors.leftMargin: 16; anchors.rightMargin: 16
                        spacing: 12
                        component Head: AcText { font.pixelSize: 11; font.weight: Font.DemiBold; color: Theme.tertiary; horizontalAlignment: Text.AlignRight }
                        Head { Layout.fillWidth: true; horizontalAlignment: Text.AlignLeft; text: "PARTE" }
                        Head { Layout.preferredWidth: 50; text: "PESO" }
                        Head { visible: table.width >= 560; Layout.preferredWidth: 160; horizontalAlignment: Text.AlignLeft; text: "PROGRESO" }
                        Head { Layout.preferredWidth: 64; text: "NOTA" }
                        Head { visible: table.width >= 400; Layout.preferredWidth: 80; text: "APORTA" }
                    }
                }
                Repeater {
                    model: root.g.parts ?? []
                    Column {
                        id: part
                        required property var modelData
                        required property int index
                        width: table.width
                        Rectangle { visible: part.index > 0; width: parent.width; height: 1; color: Theme.hairline }
                        RowLayout {
                            x: 16
                            width: parent.width - 32
                            height: 42 - 2 * Theme.row_cut
                            spacing: 12
                            AcText { Layout.fillWidth: true; Layout.minimumWidth: 60; text: part.modelData.name; font.weight: Font.Medium; elide: Text.ElideRight }
                            AcText { Layout.preferredWidth: 50; horizontalAlignment: Text.AlignRight; text: part.modelData.weight + " %" }
                            AcProgressBar { visible: table.width >= 560; Layout.preferredWidth: 160; value: part.modelData.progress; Accessible.name: "Evaluado de " + part.modelData.name }
                            Item {
                                Layout.preferredWidth: 64; implicitHeight: 30
                                AcText { visible: part.modelData.block; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; text: part.modelData.mean; font.weight: Font.Bold }
                                Repeater { model: part.modelData.block ? [] : part.modelData.tests; MarkField { required property var modelData; test: modelData } }
                            }
                            AcText { visible: table.width >= 400; Layout.preferredWidth: 80; horizontalAlignment: Text.AlignRight; text: part.modelData.points + " / " + part.modelData.max; color: Theme.secondary }
                        }
                        Repeater {
                            model: part.modelData.block ? part.modelData.tests : []
                            RowLayout {
                                id: test
                                required property var modelData
                                x: 32
                                width: part.width - 48
                                height: 36
                                spacing: 12
                                AcText { Layout.fillWidth: true; text: test.modelData.name; font.pixelSize: 13; color: Theme.secondary; elide: Text.ElideRight }
                                MarkField { test: test.modelData }
                                Item { visible: table.width >= 400; Layout.preferredWidth: 80 }
                            }
                        }
                    }
                }
            }
        }
        ColumnLayout {
            Layout.fillWidth: true; Layout.preferredWidth: 2
            Layout.alignment: Qt.AlignTop
            spacing: 18
            AcCard {
                Layout.fillWidth: true
                AcText { text: "NOTA ACUMULADA"; font.pixelSize: 11; font.weight: Font.DemiBold; color: Theme.tertiary }
                Row {
                    spacing: 6
                    AcText { id: total; objectName: "obtained"; text: root.g.obtained ?? ""; font.pixelSize: 40; font.weight: Font.Bold }
                    AcText { anchors.baseline: total.baseline; text: "/ " + root.g.evaluated + " evaluados"; color: Theme.tertiary }
                }
                AcText { width: parent.width; text: root.g.started ? "Media sobre lo evaluado: <b>" + root.g.mean + "</b> · quedan " + root.g.pending + " por evaluar" : "Aún no hay notas."; textFormat: Text.StyledText; font.pixelSize: 13; color: Theme.secondary; wrapMode: Text.WordWrap }
                GradeBar { width: parent.width; height: 12; obtained: root.g.obtainedShare ?? 0; lost: root.g.lostShare ?? 0; Accessible.name: "Obtenido " + root.g.obtained + ", perdido " + root.g.lost }
                Flow {
                    width: parent.width
                    spacing: 18
                    AcText { text: "■ Obtenido " + root.g.obtained; font.pixelSize: 12; color: Theme.success_ink }
                    AcText { text: "■ Perdido " + root.g.lost; font.pixelSize: 12; color: Theme.error_ink }
                    AcText { text: "□ Por evaluar " + root.g.pending; font.pixelSize: 12; color: Theme.tertiary }
                }
            }
            AcCard {
                Layout.fillWidth: true
                AcText { text: root.g.final ? "NOTA FINAL" : "¿QUÉ NECESITO PARA APROBAR?"; font.pixelSize: 11; font.weight: Font.DemiBold; color: Theme.tertiary }
                AcText {
                    objectName: "neededSentence"
                    width: parent.width
                    font.pixelSize: 15
                    wrapMode: Text.WordWrap
                    textFormat: Text.StyledText
                    text: root.g.final ? "<b>" + root.g.final + "</b>, puesta a mano: manda sobre estas partes."
                        : (root.g.neededNote ?? "").startsWith("de media") ? "Con un <b>" + root.g.needed + "</b> de media en lo que queda llegas al <b>5</b>."
                        : (root.g.neededNote ?? "").charAt(0).toUpperCase() + (root.g.neededNote ?? "").slice(1) + "."
                }
                AcText { visible: !root.g.final && (root.g.left ?? "") !== ""; width: parent.width; text: "Queda: " + root.g.left + "."; font.pixelSize: 13; color: Theme.secondary; wrapMode: Text.WordWrap }
                Repeater { model: root.g.warnings ?? []; AcText { required property string modelData; width: parent.width; text: modelData; font.pixelSize: 12; color: Theme.warning_ink; wrapMode: Text.WordWrap } }
            }
        }
    }

    AcCard {
        objectName: "goals"
        visible: root.defined && (root.g.goals ?? []).length > 0 && !root.g.final
        width: parent.width
        AcCardHead { width: parent.width; title: "¿Y si quiero más nota?"; note: "de media en todo lo que queda" }
        Flow {
            width: parent.width
            spacing: 10
            Repeater {
                model: root.g.goals ?? []
                Rectangle {
                    id: goal
                    required property var modelData
                    objectName: "goal"
                    width: Math.min(150, (parent.width - 10) / 2); height: goalText.implicitHeight + 20
                    radius: 10
                    color: Theme.ground
                    Accessible.role: Accessible.StaticText
                    Accessible.name: modelData.name + ": " + modelData.needed + " " + modelData.note
                    Column {
                        id: goalText
                        x: 12; y: 10
                        width: parent.width - 24
                        spacing: 3
                        AcText { text: goal.modelData.name + (goal.modelData.mark < 10 ? " (" + goal.modelData.mark + ")" : ""); font.pixelSize: 11; color: Theme.secondary }
                        AcText { text: goal.modelData.needed; font.pixelSize: 20; font.weight: Font.DemiBold; color: goal.modelData.reachable ? Theme.ink : Theme.tertiary }
                        AcText { width: parent.width; text: goal.modelData.note; font.pixelSize: 11; color: Theme.secondary; wrapMode: Text.WordWrap }
                    }
                }
            }
        }
    }

    AcCard {
        id: guess
        objectName: "guess"
        readonly property var v: root.g.guess ?? ({})
        visible: root.defined && (v.rows ?? []).length > 0 && !root.g.final
        width: parent.width
        AcCardHead { width: parent.width; title: "¿Y si saco…?"; note: "para hacer cuentas; no se guarda" }
        Flow {
            width: parent.width
            spacing: 12
            Repeater { model: guess.v.rows ?? []; Column {
                    id: one
                    required property var modelData
                    width: Math.min(120, (parent.width - 12) / 2)
                    spacing: 4
                    AcText { width: parent.width; text: one.modelData.name; font.pixelSize: 12; color: Theme.secondary; elide: Text.ElideRight }
                    CommitField { objectName: "guess:" + one.modelData.name; width: parent.width; height: 34; name: "Nota supuesta de " + one.modelData.name; value: one.modelData.mark; onCommitted: text => sheet.suppose(one.modelData.id, text) }
                }
            }
        }
        AcText { visible: text !== ""; width: parent.width; text: guess.v.error ?? ""; color: Theme.error_ink; wrapMode: Text.WordWrap; Accessible.role: Accessible.AlertMessage; Accessible.name: text }
        AcText { objectName: "guessed"; visible: text !== ""; width: parent.width; text: guess.v.text ?? ""; font.pixelSize: 15; color: guess.v.good ? Theme.success_ink : Theme.warning_ink; wrapMode: Text.WordWrap }
        Repeater { model: guess.v.low ?? []; AcText { required property string modelData; width: guess.width - 40; text: modelData; font.pixelSize: 12; color: Theme.warning_ink; wrapMode: Text.WordWrap } }
    }

    FoldCard {
        objectName: "gradeFormulaCard"
        width: parent.width
        heading: "Fórmula de nota personalizada (máx / mín)"
        AcText { width: parent.width; text: "Por ejemplo: máx(0.4*P1 + 0.6*EF, EF) o mín(10, 0.3*Lab + 0.7*EF)."; font.pixelSize: 12; color: Theme.tertiary; wrapMode: Text.WordWrap }
        RowLayout {
            width: parent.width
            spacing: 8
            AcField { id: formulaInput; objectName: "gradeFormulaInput"; Layout.fillWidth: true; text: sheet.gradeFormula; placeholderText: "máx(0.4*P1 + 0.6*EF, EF)"; Accessible.name: "Fórmula de nota con máx o mín"; onAccepted: sheet.setGradeFormula(formulaInput.text) }
            AcButton { objectName: "saveGradeFormula"; small: true; text: "Guardar"; onClicked: sheet.setGradeFormula(formulaInput.text) }
        }
    }

    AcCard {
        objectName: "notebook"
        visible: sheet.notebook.length > 0
        width: parent.width
        AcCardHead { width: parent.width; title: "Notas del cuaderno"; note: "apuntadas en la ventana clásica; no entran en estas cuentas" }
        Repeater {
            model: sheet.notebook
            RowLayout {
                id: note
                required property var modelData
                width: parent.width
                AcText { Layout.fillWidth: true; text: note.modelData.name; elide: Text.ElideRight }
                AcText { text: "peso " + note.modelData.weight; font.pixelSize: 12; color: Theme.tertiary }
                AcText { Layout.preferredWidth: 60; horizontalAlignment: Text.AlignRight; text: note.modelData.value; font.weight: Font.Bold }
            }
        }
    }

    AcFormDialog {
        id: editor
        objectName: "schemeDialog"
        property string schemeId
        property var parts: []
        function start(fresh) {
            sheet.clearFormError()
            schemeId = fresh ? "" : root.g.id
            schemeName.text = fresh ? (root.defined ? "Evaluación " + (root.g.schemes.length + 1) : "Evaluación") : root.g.name
            parts = fresh ? [{id: "", name: "", weight: "", count: "1", min_grade: ""}, {id: "", name: "Examen final", weight: "", count: "1", min_grade: ""}]
                          : root.g.parts.map(p => ({id: p.id, name: p.plain, weight: p.weight, count: String(p.count), min_grade: p.minimum}))
            open()
        }
        /// los campos escriben aquí sin rehacer las filas
        function put(index, key, value) { parts[index][key] = value; sum.refresh() }
        width: Math.min(640, parent ? parent.width - 40 : 640)
        title: schemeId ? "Partes y pesos" : "Nueva evaluación"
        error: sheet.formError
        save: function() { return sheet.saveParts(schemeId, schemeName.text, parts) }
        extra: AcLink { visible: editor.schemeId !== ""; text: "Eliminar"; color: Theme.error_ink; onClicked: { editor.close(); drop.open() } }
        AcField { id: schemeName; width: parent.width; label: "Nombre" }
        Column {
            width: parent.width
            spacing: 8
            RowLayout {
                width: parent.width
                spacing: 8
                component Small: AcText { font.pixelSize: 12; color: Theme.tertiary }
                Small { Layout.fillWidth: true; text: "Parte" }
                Small { Layout.preferredWidth: 70; text: "Peso %" }
                Small { Layout.preferredWidth: 70; text: "Pruebas" }
                Small { Layout.preferredWidth: 80; text: "Mínimo" }
                Item { implicitWidth: 16 }
            }
            Repeater {
                model: editor.parts.length
                RowLayout {
                    id: row
                    required property int index
                    width: parent.width
                    spacing: 8
                    AcField { objectName: "partName"; Layout.fillWidth: true; text: editor.parts[row.index]?.name ?? ""; placeholderText: "Control, laboratorio…"; onEdited: editor.put(row.index, "name", text) }
                    AcField { objectName: "partWeight"; Layout.preferredWidth: 70; text: editor.parts[row.index]?.weight ?? ""; onEdited: editor.put(row.index, "weight", text) }
                    AcField { objectName: "partCount"; Layout.preferredWidth: 70; text: editor.parts[row.index]?.count ?? ""; onEdited: editor.put(row.index, "count", text) }
                    AcField { Layout.preferredWidth: 80; text: editor.parts[row.index]?.min_grade ?? ""; placeholderText: "—"; onEdited: editor.put(row.index, "min_grade", text) }
                    AcLink { Layout.preferredWidth: 16; color: Theme.tertiary; text: "×"; Accessible.name: "Quitar la parte " + (editor.parts[row.index]?.name ?? ""); onClicked: editor.parts = editor.parts.filter((p, i) => i !== row.index) }
                }
            }
        }
        RowLayout {
            width: parent.width
            AcLink { objectName: "addPart"; text: "+ Añadir parte"; onClicked: editor.parts = editor.parts.concat([{id: "", name: "", weight: "", count: "1", min_grade: ""}]) }
            Item { Layout.fillWidth: true }
            AcText {
                id: sum
                objectName: "weightSum"
                property real weights: 0
                function refresh() { weights = editor.parts.reduce((s, p) => s + (parseFloat(String(p.weight).replace(",", ".")) || 0), 0) }
                Connections { target: editor; function onPartsChanged() { sum.refresh() } }
                text: "Suma: " + String(Math.round(weights * 100) / 100).replace(".", ",") + " %"
                color: Math.abs(weights - 100) < 0.005 ? Theme.success_ink : Theme.warning_ink
                font.weight: Font.DemiBold
            }
        }
        AcText { width: parent.width; text: "«Pruebas»: cuántas notas iguales forman la parte (4 prácticas, por ejemplo). «Mínimo»: nota por debajo de la cual se suspende; solo en partes de una prueba."; font.pixelSize: 12; color: Theme.tertiary; wrapMode: Text.WordWrap }
    }

    AcConfirmDialog {
        id: drop
        title: "¿Eliminar esta evaluación?"
        message: "Se borran sus partes y las notas que tengas puestas en ellas."
        acceptText: "Eliminar"
        onAccepted: sheet.removeScheme(root.g.id)
    }
}
