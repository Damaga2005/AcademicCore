// SPDX-License-Identifier: MIT
// Resolutor unificado tipo examen: cálculos previos encadenados y apartados a) -> b) -> c) en los 6 laboratorios.
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

PageFlick {
    id: root
    objectName: "examSolverPage"
    spacing: 18
    readonly property real room: width - 14
    readonly property var v: examsolver.view

    Shortcut {
        sequence: "Ctrl+Return"
        onActivated: if (!root.v.busy) examsolver.solve(inputArea.text, root.v.domain)
    }
    Shortcut {
        sequence: "Ctrl+Shift+V"
        onActivated: if (!root.v.busy) examsolver.pasteClipboard()
    }
    Shortcut {
        sequence: "Ctrl+L"
        onActivated: if (!root.v.busy) examsolver.clear()
    }
    Shortcut {
        sequence: "Ctrl+E"
        onActivated: if (root.v.hasResult && !root.v.busy) examsolver.exportSolution("pdf")
    }
    Shortcut {
        sequence: "Ctrl+Shift+C"
        onActivated: if (root.v.hasResult && !root.v.busy) examsolver.copyCompactSummary()
    }

    Column {
        width: root.room
        spacing: 6
        AcText {
            width: parent.width
            wrapMode: Text.WordWrap
            text: "Resolver examen completo"
            font.pixelSize: 26
            font.weight: Font.DemiBold
            Accessible.role: Accessible.Heading
            Accessible.name: text
        }
        AcText {
            width: parent.width
            wrapMode: Text.WordWrap
            font.pixelSize: 13
            color: Theme.secondary
            text: "Pega un enunciado entero con uno o varios apartados a), b), c)… El motor deduce los cálculos previos necesarios, propaga los resultados entre apartados y te muestra el paso a paso completo."
        }
    }

    PickStrip {
        width: root.room
        bar.objectName: "examDomainStrip"
        bar.small: root.room < 720
        rows: root.v.domains
        now: root.v.domain
        onChosen: id => examsolver.setDomain(id)
    }

    // Ejemplos rápidos (uno por laboratorio)
    Flow {
        width: root.room
        spacing: 8
        Repeater {
            model: root.v.examples
            AcButton {
                required property var modelData
                required property int index
                objectName: "examExample_" + index
                small: true
                kind: "ghost"
                text: modelData.title
                onClicked: examsolver.useExample(index)
            }
        }
    }

    // Caja del enunciado (acepta arrastrar y soltar PDFs o capturas)
    Rectangle {
        width: root.room
        height: Math.max(124, inputArea.contentHeight + 28)
        radius: 12
        color: Theme.card
        border.width: dropArea.containsDrag ? 2 : 1
        border.color: dropArea.containsDrag || inputArea.activeFocus ? Theme.accent : Theme.hairline
        DropArea {
            id: dropArea
            anchors.fill: parent
            onDropped: drop => {
                if (drop.hasUrls && drop.urls.length > 0) {
                    examsolver.handleDropUrl(drop.urls[0].toString())
                }
            }
        }
        TextArea {
            id: inputArea
            objectName: "examStatementInput"
            anchors.fill: parent
            anchors.margins: 12
            wrapMode: TextEdit.Wrap
            text: root.v.text
            placeholderText: "Pega aquí el enunciado completo con sus apartados a), b), c)…"
            placeholderTextColor: Theme.tertiary
            color: Theme.ink
            selectionColor: Theme.accent_soft
            selectedTextColor: Theme.ink
            font.family: Theme.font
            font.pixelSize: 14
            Accessible.name: "Enunciado completo del examen"
            onTextChanged: if (text !== root.v.text) examsolver.setText(text)
        }
    }

    Flow {
        width: root.room
        spacing: 10
        AcButton {
            objectName: "examSolveButton"
            kind: "primary"
            enabled: !root.v.busy
            text: root.v.busy ? "Resolviendo…" : "Resolver examen"
            onClicked: examsolver.solve(inputArea.text, root.v.domain)
        }
        AcButton {
            objectName: "examOpenFileButton"
            kind: "ghost"
            enabled: !root.v.busy
            text: "Abrir PDF / imagen"
            onClicked: examsolver.pickAndSolveFile()
        }
        AcButton {
            objectName: "examPasteClipboardButton"
            kind: "ghost"
            enabled: !root.v.busy
            text: "Pegar captura"
            onClicked: examsolver.pasteClipboard()
        }
        AcButton {
            objectName: "examToggleEditorButton"
            kind: "ghost"
            enabled: !root.v.busy
            text: root.v.hasFigureEditor ? "Ocultar editor" : "Editor de figura"
            onClicked: examsolver.toggleFigureEditor()
        }
        AcButton {
            objectName: "examCopyLatexButton"
            visible: root.v.hasResult && !root.v.busy
            kind: "ghost"
            text: "Copiar LaTeX"
            onClicked: examsolver.copySolutionLatex()
        }
        AcButton {
            objectName: "examExportTexButton"
            visible: root.v.hasResult && !root.v.busy
            kind: "ghost"
            text: "Exportar .tex"
            onClicked: examsolver.exportSolution("tex")
        }
        AcButton {
            objectName: "examExportPdfButton"
            visible: root.v.hasResult && !root.v.busy
            kind: "ghost"
            text: "Exportar PDF"
            onClicked: examsolver.exportSolution("pdf")
        }
        AcButton {
            objectName: "examExportDocxButton"
            visible: root.v.hasResult && !root.v.busy
            kind: "ghost"
            text: "Exportar Word"
            onClicked: examsolver.exportSolution("docx")
        }
        AcButton {
            objectName: "examCopyMarkdownButton"
            visible: root.v.hasResult && !root.v.busy
            kind: "ghost"
            text: "Markdown"
            onClicked: examsolver.copySolutionMarkdown()
        }
        AcButton {
            objectName: "examCleanHeadersButton"
            kind: "ghost"
            enabled: !root.v.busy && root.v.text !== ""
            text: "Limpiar cabeceras"
            onClicked: examsolver.cleanStatementHeaders()
        }
        AcButton {
            objectName: "examLocalAiButton"
            kind: "ghost"
            enabled: !root.v.busy
            text: root.v.ollamaReady ? ("IA local: " + root.v.ollamaModel) : "Activar IA local"
            onClicked: examsolver.startLocalAI()
        }
        AcButton {
            objectName: "examClearButton"
            kind: "ghost"
            enabled: !root.v.busy && (root.v.text !== "" || root.v.hasResult)
            text: "Limpiar"
            onClicked: examsolver.clear()
        }
        Rectangle {
            objectName: "examSummaryPill"
            visible: root.v.hasResult && !root.v.busy
            radius: 999
            color: root.v.allSolved ? Theme.success_bg : Theme.warning_bg
            width: pillText.implicitWidth + 20
            height: 28
            AcText {
                id: pillText
                anchors.centerIn: parent
                font.pixelSize: 12
                font.weight: Font.Medium
                color: root.v.allSolved ? Theme.success_ink : Theme.warning_ink
                text: root.v.solvedCount + " / " + root.v.totalCount + " apartados · " + root.v.detectedDomain + (root.v.elapsedMs > 0 ? " · " + root.v.elapsedMs + " ms" : "")
            }
        }
    }

    // Guardar resolución directamente en Biblioteca (asignatura) o Proyecto
    Flow {
        objectName: "examArchiveBar"
        visible: root.v.hasResult && !root.v.busy && (root.v.subjects.length > 0 || root.v.projects.length > 0)
        width: root.room
        spacing: 8
        ComboBox {
            id: archiveSubjBox
            visible: root.v.subjects.length > 0
            model: root.v.subjects
            textRole: "name"
            implicitWidth: 180
        }
        AcButton {
            objectName: "examSaveLibraryButton"
            visible: root.v.subjects.length > 0
            small: true
            kind: "ghost"
            text: "Guardar en Biblioteca"
            onClicked: {
                if (archiveSubjBox.currentIndex >= 0 && archiveSubjBox.currentIndex < root.v.subjects.length)
                    examsolver.saveToSubject(root.v.subjects[archiveSubjBox.currentIndex].id, root.v.detectedDomain + "_examen")
            }
        }
        ComboBox {
            id: archiveProjBox
            visible: root.v.projects.length > 0
            model: root.v.projects
            textRole: "name"
            implicitWidth: 180
        }
        AcButton {
            objectName: "examSaveProjectButton"
            visible: root.v.projects.length > 0
            small: true
            kind: "ghost"
            text: "Guardar en Proyecto"
            onClicked: {
                if (archiveProjBox.currentIndex >= 0 && archiveProjBox.currentIndex < root.v.projects.length)
                    examsolver.saveToProject(root.v.projects[archiveProjBox.currentIndex].id, root.v.detectedDomain + "_examen")
            }
        }
    }

    // Herramientas rápidas de ingeniería y estudio (20 utilidades conectadas a exam_study_analytics)
    Rectangle {
        objectName: "examQuickToolsCard"
        width: root.room
        height: qtCol.implicitHeight + 20
        radius: 12
        color: Theme.card
        border.width: 1
        border.color: Theme.hairline
        property bool open: false
        Column {
            id: qtCol
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.margins: 10
            spacing: 8
            RowLayout {
                width: parent.width
                AcText {
                    Layout.fillWidth: true
                    text: "Herramientas rápidas de ingeniería y estudio (E12, fasores, dB, incertidumbre, IEEE-754, Hamming, nota final…)"
                    font.pixelSize: 12
                    font.weight: Font.Medium
                    color: Theme.secondary
                    elide: Text.ElideRight
                }
                AcButton {
                    objectName: "examToggleQuickTools"
                    small: true
                    kind: "ghost"
                    text: parent.parent.parent.open ? "Ocultar" : "Abrir"
                    onClicked: parent.parent.parent.open = !parent.parent.parent.open
                }
            }
            Flow {
                visible: parent.parent.open
                width: parent.width
                spacing: 8
                ComboBox {
                    id: qtBox
                    model: root.v.quickTools
                    textRole: "name"
                    implicitWidth: 190
                    onCurrentIndexChanged: {
                        if (currentIndex >= 0 && currentIndex < root.v.quickTools.length) {
                            qtArg1.text = root.v.quickTools[currentIndex].p1
                            qtArg2.text = root.v.quickTools[currentIndex].p2
                        }
                    }
                }
                TextField {
                    id: qtArg1
                    implicitWidth: 165
                    placeholderText: "Entrada 1"
                    font.pixelSize: 12
                    color: Theme.ink
                    placeholderTextColor: Theme.tertiary
                    background: Rectangle { radius: 6; color: Theme.inset; border.width: 1; border.color: Theme.hairline }
                }
                TextField {
                    id: qtArg2
                    implicitWidth: 145
                    placeholderText: "Entrada 2 (opc.)"
                    font.pixelSize: 12
                    color: Theme.ink
                    placeholderTextColor: Theme.tertiary
                    background: Rectangle { radius: 6; color: Theme.inset; border.width: 1; border.color: Theme.hairline }
                }
                AcButton {
                    objectName: "examRunQuickToolBtn"
                    small: true
                    kind: "primary"
                    text: "Calcular"
                    onClicked: {
                        if (qtBox.currentIndex >= 0 && qtBox.currentIndex < root.v.quickTools.length)
                            examsolver.runQuickTool(root.v.quickTools[qtBox.currentIndex].id, qtArg1.text, qtArg2.text)
                    }
                }
                AcText {
                    visible: root.v.quickToolResult !== ""
                    font.pixelSize: 12
                    font.weight: Font.DemiBold
                    color: Theme.ink
                    text: root.v.quickToolResult
                    height: 28
                    verticalAlignment: Text.AlignVCenter
                }
            }
        }
    }

    // Historial rápido de resoluciones recientes en esta sesión
    Flow {
        visible: root.v.recent.length > 0
        width: root.room
        spacing: 6
        AcText {
            text: "Recientes:"
            font.pixelSize: 12
            color: Theme.secondary
            height: 26
            verticalAlignment: Text.AlignVCenter
        }
        Repeater {
            model: root.v.recent
            AcButton {
                required property var modelData
                required property int index
                small: true
                kind: "ghost"
                text: modelData.title + " (" + modelData.solved + ")"
                onClicked: examsolver.restoreRecent(index)
            }
        }
    }

    // Visor de figura recortada (con zoom y overlay de nodos) + editor rápido guiado de netlist
    Rectangle {
        objectName: "examFigureEditorCard"
        visible: root.v.hasFigureEditor
        width: root.room
        height: figCol.implicitHeight + 28
        radius: 12
        color: Theme.card
        border.width: 1
        border.color: Theme.hairline
        Column {
            id: figCol
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.margins: 14
            spacing: 10
            Flow {
                width: parent.width
                spacing: 8
                AcText {
                    text: root.v.editorTitle
                    font.pixelSize: 13
                    font.weight: Font.DemiBold
                    color: Theme.ink
                    height: 28
                    verticalAlignment: Text.AlignVCenter
                }
                Rectangle {
                    visible: root.v.netlistStatus !== ""
                    radius: 999
                    color: root.v.netlistOk ? Theme.success_bg : Theme.warning_bg
                    width: netStatTxt.implicitWidth + 16
                    height: 26
                    AcText {
                        id: netStatTxt
                        anchors.centerIn: parent
                        font.pixelSize: 11
                        font.weight: Font.Medium
                        color: root.v.netlistOk ? Theme.success_ink : Theme.warning_ink
                        text: root.v.netlistStatus
                    }
                }
                Repeater {
                    model: root.v.figureCrops.length > 1 ? root.v.figureCrops.length : 0
                    AcButton {
                        required property int index
                        small: true
                        kind: index === root.v.activeCropIndex ? "primary" : "ghost"
                        text: "Fig. " + (index + 1)
                        onClicked: examsolver.selectCrop(index)
                    }
                }
                AcButton {
                    visible: root.v.hasOverlay
                    small: true
                    kind: root.v.showOverlay ? "primary" : "ghost"
                    text: root.v.showOverlay ? "Nodos: ON" : "Original"
                    onClicked: examsolver.toggleOverlay()
                }
                AcButton {
                    visible: root.v.activeCropUrl !== ""
                    small: true
                    kind: "ghost"
                    text: "−"
                    onClicked: examsolver.zoomOut()
                }
                AcButton {
                    visible: root.v.activeCropUrl !== ""
                    small: true
                    kind: "ghost"
                    text: root.v.zoomLabel
                    onClicked: examsolver.resetZoom()
                }
                AcButton {
                    visible: root.v.activeCropUrl !== ""
                    small: true
                    kind: "ghost"
                    text: "+"
                    onClicked: examsolver.zoomIn()
                }
                AcButton {
                    visible: root.v.activeCropUrl !== ""
                    small: true
                    kind: "ghost"
                    text: "↻ 90°"
                    onClicked: examsolver.rotateFigure()
                }
            }
            GridLayout {
                width: parent.width
                columns: root.room < 720 ? 1 : 2
                columnSpacing: 14
                rowSpacing: 10
                Rectangle {
                    visible: root.v.activeCropUrl !== ""
                    Layout.fillWidth: true
                    Layout.preferredHeight: 230
                    radius: 8
                    color: Theme.inset
                    border.width: 1
                    border.color: Theme.hairline
                    clip: true
                    Flickable {
                        anchors.fill: parent
                        anchors.margins: 6
                        contentWidth: Math.max(width, width * root.v.zoom)
                        contentHeight: Math.max(height, height * root.v.zoom)
                        boundsBehavior: Flickable.StopAtBounds
                        Image {
                            width: parent.contentWidth
                            height: parent.contentHeight
                            source: root.v.activeCropUrl
                            rotation: root.v.rotation
                            fillMode: Image.PreserveAspectFit
                            asynchronous: true
                            Behavior on rotation { NumberAnimation { duration: 160; easing.type: Easing.OutCubic } }
                            MouseArea {
                                anchors.fill: parent
                                onDoubleClicked: examsolver.toggleDoubleZoom()
                                onWheel: wheel => {
                                    if (wheel.angleDelta.y > 0) examsolver.zoomIn()
                                    else if (wheel.angleDelta.y < 0) examsolver.zoomOut()
                                }
                            }
                        }
                    }
                }
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 8
                    Flow {
                        Layout.fillWidth: true
                        spacing: 6
                        Repeater {
                            model: root.v.editorChips
                            AcButton {
                                required property var modelData
                                small: true
                                kind: "ghost"
                                text: modelData.label
                                onClicked: examsolver.insertNetlistSnippet(modelData.id)
                            }
                        }
                        AcButton {
                            visible: root.v.canUndoNetlist
                            small: true
                            kind: "ghost"
                            text: "Deshacer"
                            onClicked: examsolver.undoNetlist()
                        }
                        AcButton {
                            visible: root.v.canRedoNetlist
                            small: true
                            kind: "ghost"
                            text: "Rehacer"
                            onClicked: examsolver.redoNetlist()
                        }
                        AcButton {
                            visible: root.v.netlist !== "" && (root.v.domain === "circuits" || root.v.domain === "auto")
                            small: true
                            kind: "ghost"
                            text: "Ordenar"
                            onClicked: examsolver.formatNetlist()
                        }
                        AcButton {
                            visible: root.v.netlist !== ""
                            small: true
                            kind: "ghost"
                            text: "Copiar"
                            onClicked: examsolver.copyNetlist()
                        }
                    }
                    Rectangle {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 132
                        radius: 8
                        color: Theme.inset
                        border.width: 1
                        border.color: netArea.activeFocus ? Theme.accent : Theme.hairline
                        TextArea {
                            id: netArea
                            objectName: "examNetlistInput"
                            anchors.fill: parent
                            anchors.margins: 8
                            wrapMode: TextEdit.Wrap
                            text: root.v.netlist
                            placeholderText: root.v.editorPlaceholder
                            placeholderTextColor: Theme.tertiary
                            color: Theme.ink
                            font.family: Theme.font
                            font.pixelSize: 12
                            onTextChanged: if (text !== root.v.netlist) examsolver.setNetlist(text)
                        }
                    }
                    Flow {
                        Layout.fillWidth: true
                        spacing: 6
                        AcButton {
                            objectName: "examReSolveNetlistButton"
                            small: true
                            kind: "primary"
                            enabled: !root.v.busy && root.v.netlistOk
                            text: "Re-resolver"
                            onClicked: examsolver.reSolveWithNetlist()
                        }
                        Repeater {
                            model: root.v.editorAsks
                            AcButton {
                                required property var modelData
                                small: true
                                kind: "ghost"
                                enabled: !root.v.busy && root.v.netlistOk
                                text: modelData.label
                                onClicked: examsolver.reSolveWithAsk(modelData.ask)
                            }
                        }
                    }
                }
            }
        }
    }

    Rectangle {
        visible: root.v.error !== ""
        width: root.room
        height: errTxt.implicitHeight + 20
        radius: 10
        color: Theme.error_bg
        AcText {
            id: errTxt
            x: 14; y: 10
            width: parent.width - 28
            wrapMode: Text.WordWrap
            font.pixelSize: 13
            color: Theme.error_ink
            text: root.v.error
        }
    }

    // Resultados por apartado (con cálculos previos y traza paso a paso)
    Repeater {
        model: root.v.parts
        Rectangle {
            id: partCard
            required property var modelData
            required property int index
            objectName: "examPartCard_" + index
            width: root.room
            height: partCol.implicitHeight + 32
            radius: 12
            color: Theme.card
            border.width: 1
            border.color: Theme.hairline

            Column {
                id: partCol
                x: 16; y: 16
                width: parent.width - 32
                spacing: 12

                RowLayout {
                    width: parent.width
                    spacing: 10
                    AcText {
                        text: partCard.modelData.heading
                        font.pixelSize: 16
                        font.weight: Font.DemiBold
                        Accessible.role: Accessible.Heading
                        Accessible.name: text
                    }
                    Rectangle {
                        radius: 999
                        color: partCard.modelData.solved ? Theme.success_bg : Theme.error_bg
                        implicitWidth: stLabel.implicitWidth + 16
                        implicitHeight: 22
                        AcText {
                            id: stLabel
                            anchors.centerIn: parent
                            font.pixelSize: 11
                            font.weight: Font.Medium
                            color: partCard.modelData.solved ? Theme.success_ink : Theme.error_ink
                            text: partCard.modelData.solved ? "Resuelto" : "Sin resolver"
                        }
                    }
                    Item { Layout.fillWidth: true }
                }

                AcText {
                    width: parent.width
                    wrapMode: Text.WordWrap
                    font.pixelSize: 13
                    color: Theme.secondary
                    text: partCard.modelData.asks
                }

                // Datos heredados de apartados anteriores
                Rectangle {
                    visible: partCard.modelData.inherited.length > 0
                    width: parent.width
                    height: inhTxt.implicitHeight + 14
                    radius: 8
                    color: Theme.accent_soft
                    AcText {
                        id: inhTxt
                        x: 10; y: 7
                        width: parent.width - 20
                        wrapMode: Text.WordWrap
                        font.pixelSize: 12
                        color: Theme.accent
                        text: "Heredado de apartados previos: " + partCard.modelData.inherited.join(" · ")
                    }
                }

                // Resumen verificado
                AcText {
                    visible: partCard.modelData.solved && partCard.modelData.summary !== ""
                    width: parent.width
                    wrapMode: Text.WordWrap
                    font.pixelSize: 14
                    font.weight: Font.DemiBold
                    color: Theme.ink
                    text: partCard.modelData.summary
                }

                // Comprobar mi respuesta (con conversión automática de unidades SI: 4 mA == 0.004 A)
                Flow {
                    visible: partCard.modelData.solved && partCard.modelData.values.length > 0
                    width: parent.width
                    spacing: 8
                    property string checkMsg: ""
                    property bool checkOk: false
                    id: checkRow
                    TextField {
                        id: userAnsInput
                        implicitWidth: 170
                        placeholderText: "Tu resultado (ej. 4 mA)"
                        font.pixelSize: 12
                        color: Theme.ink
                        placeholderTextColor: Theme.tertiary
                        background: Rectangle {
                            radius: 6
                            color: Theme.inset
                            border.width: 1
                            border.color: parent.activeFocus ? Theme.accent : Theme.hairline
                        }
                        onAccepted: {
                            var r = examsolver.checkUserAnswer(partCard.index, userAnsInput.text)
                            checkRow.checkOk = !!r.ok
                            checkRow.checkMsg = r.message || ""
                        }
                    }
                    AcButton {
                        small: true
                        kind: "ghost"
                        text: "Comprobar"
                        onClicked: {
                            var r = examsolver.checkUserAnswer(partCard.index, userAnsInput.text)
                            checkRow.checkOk = !!r.ok
                            checkRow.checkMsg = r.message || ""
                        }
                    }
                    AcText {
                        visible: checkRow.checkMsg !== ""
                        font.pixelSize: 12
                        font.weight: Font.Medium
                        color: checkRow.checkOk ? Theme.success_ink : Theme.error_ink
                        text: checkRow.checkMsg
                        height: 28
                        verticalAlignment: Text.AlignVCenter
                    }
                }

                // Error fail-closed si el apartado no se pudo resolver
                Rectangle {
                    visible: !partCard.modelData.solved && partCard.modelData.error !== ""
                    width: parent.width
                    height: pErr.implicitHeight + 16
                    radius: 8
                    color: Theme.error_bg
                    AcText {
                        id: pErr
                        x: 10; y: 8
                        width: parent.width - 20
                        wrapMode: Text.WordWrap
                        font.pixelSize: 12
                        color: Theme.error_ink
                        text: partCard.modelData.error
                    }
                }

                // Paso a paso (destacando cálculos previos)
                Column {
                    visible: partCard.modelData.steps.length > 0
                    width: parent.width
                    spacing: 8
                    AcText {
                        text: "Paso a paso"
                        font.pixelSize: 12
                        font.weight: Font.DemiBold
                        color: Theme.secondary
                    }
                    Repeater {
                        model: partCard.modelData.steps
                        Rectangle {
                            required property var modelData
                            required property int index
                            width: partCol.width
                            height: stepCol.implicitHeight + 16
                            radius: 8
                            color: Theme.inset
                            Column {
                                id: stepCol
                                x: 12; y: 8
                                width: parent.width - 24
                                spacing: 3
                                RowLayout {
                                    width: parent.width
                                    spacing: 8
                                    AcText {
                                        Layout.fillWidth: true
                                        wrapMode: Text.WordWrap
                                        font.pixelSize: 12
                                        font.weight: Font.DemiBold
                                        text: (index + 1) + ". " + modelData.title
                                    }
                                    Rectangle {
                                        visible: modelData.isPre
                                        radius: 6
                                        color: Theme.accent_soft
                                        implicitWidth: preLbl.implicitWidth + 12
                                        implicitHeight: 20
                                        AcText {
                                            id: preLbl
                                            anchors.centerIn: parent
                                            font.pixelSize: 10
                                            font.weight: Font.Medium
                                            color: Theme.accent
                                            text: "Cálculo previo"
                                        }
                                    }
                                }
                                AcText {
                                    visible: modelData.formula !== ""
                                    width: parent.width
                                    wrapMode: Text.WordWrap
                                    font.pixelSize: 12
                                    color: Theme.secondary
                                    text: modelData.formula
                                }
                                AcText {
                                    visible: modelData.substitution !== ""
                                    width: parent.width
                                    wrapMode: Text.WordWrap
                                    font.pixelSize: 12
                                    color: Theme.tertiary
                                    text: modelData.substitution
                                }
                                AcText {
                                    visible: modelData.result !== ""
                                    width: parent.width
                                    wrapMode: Text.WordWrap
                                    font.pixelSize: 13
                                    font.weight: Font.Medium
                                    color: Theme.ink
                                    text: "→ " + modelData.result
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
