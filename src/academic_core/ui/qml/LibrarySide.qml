// SPDX-License-Identifier: MIT
// Lateral del visor.
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

PageFlick {
    id: root
    objectName: "viewerSide"
    required property var file
    readonly property bool solved: file.solution ?? false
    readonly property bool inside_: file.answers ?? false
    readonly property string side: file.side ?? ""
    leftMargin: 16; topMargin: 16
    contentWidth: width - 32
    component Note: AcText { width: parent.width; font.pixelSize: 12; color: Theme.tertiary; wrapMode: Text.WordWrap }
    component Rule: Rectangle { width: parent.width; height: 1; color: Theme.hairline }

    Column {
        width: root.width - 32
        spacing: 12
        AcSegmented { objectName: "sides"; small: true; controlled: true; model: (root.file.sides ?? []).map(s => s.name); currentIndex: (root.file.sides ?? []).findIndex(s => s.id === root.side); onPicked: index => shelf.setSide(root.file.sides[index].id) }

        // -- apartados
        Column {
            visible: root.side === "parts"
            width: parent.width
            spacing: 10
            Note { visible: shelf.questions.length === 0; text: "Divide el examen en apartados para puntuarlo, saber qué tema cae y corregir los que tengan un número como solución oficial." }
            Repeater {
                model: root.side === "parts" ? shelf.questions.length : 0
                Rectangle {
                    id: part
                    required property int index
                    readonly property var q: shelf.questions[index] ?? ({number: "", text: "", points: "", page: 0, topic: 0, topicName: "", official: "", checkable: false, answer: "", route: "", tool: "", result: "", tone: ""})
                    property bool open: false
                    objectName: "part"
                    width: parent.width
                    height: inside.implicitHeight + 20
                    radius: 9
                    color: "transparent"
                    border.color: Theme.hairline
                    Column {
                        id: inside
                        x: 12; y: 10
                        width: parent.width - 24
                        spacing: 7
                        RowLayout {
                            width: parent.width
                            spacing: 8
                            AcText { text: "Ej. " + part.q.number; font.weight: Font.DemiBold }
                            AcText { visible: part.q.points !== ""; text: part.q.points + " p"; font.pixelSize: 12; color: Theme.tertiary }
                            AcTag { text: part.q.topic ? "tema " + part.q.topic : ""; tone: "accent" }
                            Item { Layout.fillWidth: true }
                            AcLink { objectName: "editPart"; size: 12; text: "Editar"; Accessible.name: "Editar el apartado " + part.q.number; onClicked: form.start(part.index) }
                        }
                        AcText { visible: text !== ""; width: parent.width; text: part.q.text; textFormat: Text.PlainText; font.pixelSize: 13; wrapMode: Text.Wrap; maximumLineCount: 6; elide: Text.ElideRight }
                        Flow {
                            visible: part.q.route !== "" || part.q.official !== "" || part.q.text !== ""
                            width: parent.width
                            spacing: 10
                            AcButton { objectName: "partLab"; visible: part.q.route !== ""; small: true; kind: "primary"; text: part.q.tool + " ›"; Accessible.name: "Abrir " + part.q.tool; onClicked: { const to = part.q.route; shelf.close(); nav.go(to) } }
                            AcButton { objectName: "sendPartToLab"; visible: part.q.route === "" && part.q.text !== ""; small: true; text: "Al laboratorio ›"; Accessible.name: "Enviar el apartado " + part.q.number + " al laboratorio"; onClicked: { const hit = shelf.sendPartToLab(part.q.text); if (hit && hit.route) shelf.close() } }
                            AcLink { objectName: "solvePartStepByStep"; visible: part.q.text !== "" && typeof examsolver !== "undefined"; size: 12; topPadding: 4; text: "Paso a paso ›"; onClicked: { const txt = part.q.text; shelf.close(); nav.go("labs/exam"); examsolver.solve(txt, "auto") } }
                            AcLink { objectName: "showOfficial"; visible: part.q.official !== ""; size: 12; topPadding: 4; text: (part.open ? "ocultar" : "ver") + " solución oficial"; onClicked: part.open = !part.open }
                        }
                        Rectangle {
                            visible: part.open
                            width: parent.width; height: official.implicitHeight + 12; radius: 7
                            color: Theme.success_bg
                            AcText { id: official; objectName: "official"; x: 8; y: 6; width: parent.width - 16; text: part.q.official; textFormat: Text.PlainText; font.pixelSize: 12; color: Theme.success_ink; wrapMode: Text.Wrap }
                        }
                        RowLayout {
                            visible: part.q.checkable
                            width: parent.width
                            spacing: 8
                            LiveField { objectName: "partAnswer"; Layout.fillWidth: true; compact: true; name: "Tu respuesta al apartado " + part.q.number; placeholderText: "Tu respuesta, con su unidad"; value: part.q.answer; onTyped: text => shelf.write(part.q.number, text); Keys.onReturnPressed: shelf.check(part.q.number) }
                            AcButton { objectName: "partCheck"; small: true; text: "Corregir"; Accessible.name: "Corregir el apartado " + part.q.number; onClicked: shelf.check(part.q.number) }
                        }
                        AcText { objectName: "partResult"; visible: text !== ""; width: parent.width; text: part.q.result; font.pixelSize: 12; color: part.q.tone === "ok" ? Theme.success_ink : part.q.tone === "bad" ? Theme.error_ink : Theme.warning_ink; wrapMode: Text.WordWrap; Accessible.role: Accessible.AlertMessage; Accessible.name: text }
                    }
                }
            }
            Flow {
                width: parent.width
                spacing: 8
                AcButton { objectName: "addPart"; small: true; text: "+ Apartado"; onClicked: form.start(-1) }
                AcButton { objectName: "readParts"; visible: shelf.questions.length === 0; small: true; text: "Buscarlos en el PDF"; onClicked: { const found = shelf.readQuestions(); if (found) { proposal.message = found; proposal.open() } } }
                AcButton {
                    objectName: "solveWholeExam"
                    visible: shelf.questions.length > 0 && typeof examsolver !== "undefined"
                    small: true
                    kind: "primary"
                    text: "Resolver examen completo ›"
                    onClicked: {
                        const lines = shelf.questions.map((q, i) => (q.number ? q.number + ") " : String.fromCharCode(97 + i) + ") ") + (q.text || ""))
                        const full = lines.join("\n")
                        shelf.close()
                        nav.go("labs/exam")
                        examsolver.solve(full, "auto")
                    }
                }
            }
        }

        // -- solución
        Column {
            visible: root.side === "solution"
            width: parent.width
            spacing: 12
            AcText { objectName: "solutionState"; width: parent.width; font.weight: Font.DemiBold; wrapMode: Text.WordWrap
                text: root.file.solution ? (root.file.shown === "solution" ? "Estás viendo la solución" : "Solución tapada") : root.file.answers ? "Este archivo ya lleva la solución dentro" : "Este examen no tiene solución" }
            Note { visible: root.solved && root.file.shown !== "solution"; text: "Inténtalo primero. Si la abres, queda apuntado en tu intento." }
            Rectangle { visible: root.solved && (root.file.mate ?? false); width: parent.width; height: warn.implicitHeight + 16; radius: 8; color: Theme.warning_bg; AcText { id: warn; x: 10; y: 8; width: parent.width - 20; text: "Solución de un compañero: revisa las erratas."; font.pixelSize: 12; color: Theme.warning_ink; wrapMode: Text.WordWrap } }
            AcButton { objectName: "showSolution"; visible: root.solved; text: root.file.shown === "solution" ? "Volver al enunciado" : "Mostrar solución"; onClicked: shelf.showDocument(root.file.shown === "solution" ? "file" : "solution") }
            AcCheckBox { objectName: "mate"; visible: root.solved; width: parent.width; text: "Es de un compañero, no la oficial"; checked: root.file.mate ?? false; onClicked: { shelf.linkSolution(root.file.solutionId, checked); checked = Qt.binding(() => root.file.mate ?? false) } }
            AcLink { objectName: "unlink"; visible: root.solved; size: 12; text: "Desenlazar la solución"; onClicked: shelf.linkSolution("", false) }
            Note { visible: !root.solved && !root.inside_; text: (root.file.candidates ?? []).length ? "Si ya la has importado, enlázala:" : "Impórtala y se enlazará sola si el nombre dice de qué examen es." }
            OptionBox { id: candidate; objectName: "candidate"; visible: !root.solved && (root.file.candidates ?? []).length > 0; width: parent.width; name: "Archivo con la solución"; options: [{id: "", name: "Elegir archivo…"}].concat(root.file.candidates ?? []); value: ""; onChosen: id => { if (id) shelf.linkSolution(id, false) } }
        }

        // -- nota
        Column {
            visible: root.side === "mark"
            width: parent.width
            spacing: 10
            Note { visible: shelf.questions.length === 0; text: "Añade antes los apartados, con lo que vale cada uno." }
            Repeater {
                model: root.side === "mark" ? shelf.questions.length : 0
                RowLayout {
                    id: line
                    required property int index
                    readonly property var q: shelf.questions[index] ?? ({number: "", topic: 0, score: "", points: ""})
                    width: parent.width
                    spacing: 8
                    AcText { text: "Ej. " + line.q.number; font.weight: Font.DemiBold }
                    AcTag { text: line.q.topic ? "tema " + line.q.topic : ""; tone: "accent" }
                    Item { Layout.fillWidth: true }
                    LiveField { objectName: "score"; Layout.preferredWidth: 60; compact: true; name: "Puntos del apartado " + line.q.number; placeholderText: "—"; value: line.q.score; onTyped: text => shelf.score(line.q.number, text) }
                    AcText { Layout.preferredWidth: 44; text: line.q.points !== "" ? "/ " + line.q.points : ""; font.pixelSize: 12; color: Theme.tertiary }
                }
            }
            Rule { visible: shelf.questions.length > 0 }
            RowLayout { visible: shelf.questions.length > 0; width: parent.width; AcText { Layout.fillWidth: true; text: "Total"; font.weight: Font.DemiBold } AcText { objectName: "total"; text: shelf.total; font.pixelSize: 20; font.weight: Font.Bold } }
            AcButton { objectName: "saveMark"; visible: shelf.questions.length > 0; width: parent.width; kind: "primary"; text: "Guardar nota"; onClicked: shelf.saveMark() }
            AcText { visible: (root.file.attempts ?? []).length > 0; topPadding: 8; text: "Tus intentos"; font.weight: Font.DemiBold }
            Repeater {
                model: root.side === "mark" ? root.file.attempts ?? [] : []
                RowLayout {
                    id: past
                    required property var modelData
                    objectName: "attempt"
                    width: parent.width
                    spacing: 8
                    AcText { text: past.modelData.mark; font.weight: Font.DemiBold }
                    AcText { Layout.fillWidth: true; text: past.modelData.note; font.pixelSize: 12; color: Theme.tertiary; wrapMode: Text.WordWrap }
                    AcLink { text: "✕"; color: Theme.tertiary; Accessible.name: "Borrar el intento con nota " + past.modelData.mark; onClicked: { forget.which = past.modelData.id; forget.open() } }
                }
            }
        }

        // -- herramientas
        Column {
            visible: root.side === "tools"
            width: parent.width
            spacing: 6
            LibraryTools { width: parent.width; tools: root.file.tools ?? [] }
            Note { text: "Se abre el laboratorio; los datos del enunciado los pones tú." }
        }

        // -- erratas y notas
        Column {
            visible: root.side === "errata"
            width: parent.width
            spacing: 10
            Note { visible: (root.file.errata ?? []).length === 0; text: "Sin erratas apuntadas." }
            Repeater {
                model: root.side === "errata" ? root.file.errata ?? [] : []
                RowLayout {
                    id: err
                    required property var modelData
                    required property int index
                    objectName: "erratum"
                    width: parent.width
                    Column { Layout.fillWidth: true; AcText { width: parent.width; text: err.modelData.text; textFormat: Text.PlainText; font.pixelSize: 13; wrapMode: Text.Wrap } AcText { text: err.modelData.day; font.pixelSize: 12; color: Theme.tertiary } }
                    AcLink { text: "✕"; color: Theme.tertiary; Accessible.name: "Quitar la errata"; onClicked: shelf.removeErratum(err.index) }
                }
            }
            NoteBox { id: erratum; objectName: "newErratum"; width: parent.width; name: "Errata"; placeholderText: "p. ej. Ej. 3b: falta un factor 2 en la solución" }
            AcButton { objectName: "addErratum"; text: "Apuntar errata"; enabled: erratum.text.trim() !== ""; onClicked: if (shelf.addErratum(erratum.text)) erratum.text = "" }
        }
        NoteBox { objectName: "fileNotes"; visible: root.side === "notes"; width: parent.width; lines: 10; name: "Tus notas"; placeholderText: "Tus notas sobre este archivo…"; value: root.file.notes ?? ""; onCommitted: text => shelf.saveNotes(text) }

        // -- anotaciones por página sobre el PDF
        Column {
            objectName: "pdfAnnotations"
            visible: root.side === "notes" || root.side === "errata"
            width: parent.width
            spacing: 8
            Rule {}
            AcText { text: "Anotaciones sobre el PDF"; font.weight: Font.DemiBold }
            Note { visible: shelf.pdfAnnotations.length === 0; text: "Añade comentarios vinculados a un número de página." }
            Repeater {
                model: (root.side === "notes" || root.side === "errata") ? shelf.pdfAnnotations : []
                RowLayout {
                    id: ann
                    required property var modelData
                    objectName: "pdfAnnotationRow"
                    width: parent.width
                    spacing: 8
                    AcTag { text: "p. " + ann.modelData.page; tone: "accent" }
                    AcText { Layout.fillWidth: true; text: ann.modelData.text; textFormat: Text.PlainText; font.pixelSize: 13; wrapMode: Text.Wrap }
                    AcLink { text: "✕"; color: Theme.tertiary; Accessible.name: "Borrar anotación"; onClicked: shelf.deleteAnnotation(ann.modelData.id) }
                }
            }
            RowLayout {
                width: parent.width
                spacing: 6
                AcField { id: annPage; objectName: "annPage"; Layout.preferredWidth: 56; text: "1"; placeholderText: "Pág."; Accessible.name: "Página de la anotación" }
                AcField { id: annText; objectName: "annText"; Layout.fillWidth: true; placeholderText: "Anotación en esta página…"; Accessible.name: "Texto de la anotación"; onAccepted: if (annText.text.trim() !== "" && shelf.addAnnotation(parseInt(annPage.text) || 1, annText.text)) annText.text = "" }
                AcButton { objectName: "addAnn"; small: true; text: "Anotar"; enabled: annText.text.trim() !== ""; onClicked: if (shelf.addAnnotation(parseInt(annPage.text) || 1, annText.text)) annText.text = "" }
            }
        }
    }

    AcConfirmDialog { id: proposal; objectName: "partsFound"; title: "¿Añadir estos apartados?"; acceptText: "Añadir"; onAccepted: shelf.keepQuestions() }
    AcConfirmDialog { id: forget; property int which: 0; title: "¿Borrar el intento?"; message: "Se borra su nota. No se puede deshacer."; acceptText: "Borrar"; onAccepted: shelf.removeAttempt(which) }
    AcFormDialog {
        id: form
        objectName: "partForm"
        property int index: -1
        property string topicId: ""
        property string toolId: ""
        title: index < 0 ? "Nuevo apartado" : "Apartado " + number.text
        error: opened ? shelf.formError : ""
        function start(n) {
            shelf.clearFormError()
            index = n
            const v = n < 0 ? {number: "", text: "", points: "", topic: "", page: "", tool: "", official: "", margin: "1"} : shelf.questions[n].form
            number.text = v.number; points.text = v.points; page.text = v.page; words.text = v.text; answer.text = v.official; margin.text = v.margin
            topicId = v.topic; toolId = v.tool
            open()
            number.focusInput()
        }
        save: () => shelf.saveQuestion(index, {number: number.text, text: words.text, points: points.text, topic: topicId, page: page.text, tool: toolId, official: answer.text, margin: margin.text})
        extra: AcLink { objectName: "removePart"; visible: form.index >= 0; text: "Quitar"; color: Theme.secondary; onClicked: { form.close(); shelf.removeQuestion(form.index) } }
        Flow {
            width: parent.width
            spacing: 12
            AcField { id: number; objectName: "partNumber"; width: 90; label: "Número"; placeholderText: "1.2" }
            AcField { id: points; objectName: "partPoints"; width: 90; label: "Puntos" }
            AcField { id: page; width: 90; label: "Página" }
        }
        NoteBox { id: words; objectName: "partText"; width: parent.width; label: "Qué pide" }
        OptionBox { objectName: "partTopic"; width: parent.width; label: "Tema"; options: shelf.topics; value: form.topicId; onChosen: id => form.topicId = id }
        OptionBox { width: parent.width; label: "Laboratorio"; options: shelf.tools; value: form.toolId; onChosen: id => form.toolId = id }
        AcField { id: answer; objectName: "partOfficial"; width: parent.width; label: "Solución oficial"; placeholderText: "p. ej. 4,5 V" }
        AcField { id: margin; width: 150; label: "Margen aceptado (%)" }
        Note { text: "Si la solución es un solo número con su unidad, el apartado se puede corregir aquí y lo que falles va al Cuaderno de errores." }
    }
}
