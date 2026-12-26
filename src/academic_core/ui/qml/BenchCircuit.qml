// SPDX-License-Identifier: MIT
// El circuito: dibujado, escrito como netlist o sacado de un enunciado.
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

AcCard {
    id: root
    readonly property var c: bench.circuit
    signal saving()
    component Note: Rectangle {
        property alias text: words.text
        property string tone: "warning"
        width: parent.width
        height: words.implicitHeight + 14
        radius: 8
        color: Theme[tone + "_bg"]
        AcText { id: words; x: 10; y: 7; width: parent.width - 20; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme[parent.tone + "_ink"]; Accessible.role: Accessible.AlertMessage; Accessible.name: text }
    }
    component Hint: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.tertiary; lineHeight: 1.2 }
    component Tool: AbstractButton {
        id: tool
        property bool on: false
        property string hint
        implicitHeight: 30
        implicitWidth: Math.max(30, face.implicitWidth + 14)
        Accessible.name: hint
        Accessible.checkable: true
        Accessible.checked: on
        Keys.onReturnPressed: clicked()
        ToolTip.visible: hovered; ToolTip.text: hint; ToolTip.delay: 400
        HoverHandler { cursorShape: Qt.PointingHandCursor }
        contentItem: AcText { id: face; text: tool.text; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter; font.pixelSize: 13; font.weight: Font.DemiBold; color: tool.on ? Theme.accent_text : tool.enabled ? Theme.secondary : Theme.tertiary }
        background: Rectangle { radius: 7; color: tool.on ? Theme.accent_soft : tool.hovered ? Theme.ground : Theme.card; border.width: tool.visualFocus ? 2 : 1; border.color: tool.on || tool.visualFocus ? Theme.accent : Theme.hairline }
    }

    Flow {
        width: parent.width
        spacing: 4
        AcSegmented { objectName: "benchTabs"; small: root.width < 420; model: ["Esquema", "Netlist", root.width < 340 ? "Enunciado" : "Desde el enunciado"]; controlled: true; currentIndex: root.c.tab; onPicked: index => bench.setTab(index) }
        AcButton { objectName: "original"; visible: root.c.canReset; kind: "ghost"; leftPadding: 9; rightPadding: 9; text: "↺ Volver al original"; onClicked: bench.original() }
        AcButton { objectName: "blank"; kind: "ghost"; leftPadding: 9; rightPadding: 9; text: "＋ Dibujar desde cero"; onClicked: bench.blank() }
        AcButton { objectName: "bring"; kind: "ghost"; leftPadding: 9; rightPadding: 9; text: "⇪ Subir archivo"; onClicked: bench.bring() }
        AcButton { id: file; objectName: "fileMenu"; kind: "ghost"; leftPadding: 9; rightPadding: 9; text: "Archivo ▾"; Accessible.name: "Archivo: guardar, abrir y exportar"; onClicked: menu.popup(file, 0, file.height + 4) }
        AcMenu {
            id: menu
            implicitWidth: 260
            MenuItem { text: "Guardar en un proyecto…"; enabled: bench.store.can && !root.c.empty; onTriggered: root.saving() }
            AcMenu {
                id: saved
                title: "Abrir guardado"
                implicitWidth: 300
                enabled: bench.store.circuits.length > 0
                Instantiator {
                    model: menu.visible ? bench.store.circuits : []
                    delegate: MenuItem { required property var modelData; text: modelData.name + " · " + modelData.project; onTriggered: bench.openSaved(modelData.project, modelData.name) }
                    onObjectAdded: (index, object) => saved.insertItem(index, object)
                    onObjectRemoved: (index, object) => saved.removeItem(object)
                }
            }
            MenuItem { text: "Copiar la netlist"; enabled: root.c.text !== ""; onTriggered: bench.copyText() }
            Instantiator {
                model: bench.exports
                delegate: MenuItem { required property var modelData; text: modelData.text; enabled: !root.c.empty; onTriggered: bench.export(modelData.id) }
                onObjectAdded: (index, object) => menu.addItem(object)
                onObjectRemoved: (index, object) => menu.removeItem(object)
            }
        }
    }
    AcText { objectName: "savedAs"; visible: root.c.saved !== ""; width: parent.width; text: "Guardado: " + root.c.saved; font.pixelSize: 12; color: Theme.tertiary; elide: Text.ElideRight }
    Note { objectName: "benchMessage"; visible: text !== ""; tone: "info"; text: root.c.message }
    Note { objectName: "benchProblem"; visible: root.c.problem !== ""; tone: "error"; text: "⚠ " + root.c.problem }
    Note { objectName: "benchWarnings"; visible: root.c.warnings.length > 0; text: "Revisión: " + root.c.warnings.join(" · ") }
    Repeater { model: root.c.notes; Note { required property string modelData; tone: "info"; text: "ⓘ " + modelData } }

    Column {
        visible: root.c.tab === 0
        width: parent.width
        spacing: 8
        Flow {
            width: parent.width
            spacing: 4
            Repeater { model: bench.tools; Tool { required property var modelData; objectName: "tool:" + modelData.id; text: modelData.text; hint: modelData.name; on: root.c.tool === modelData.id; onClicked: bench.setTool(modelData.id) } }
            Tool {
                id: more
                objectName: "tool:more"
                text: root.c.moreOn !== "" ? root.c.moreOn + " ▾" : "Más ▾"; hint: "Más componentes"; on: root.c.moreOn !== ""
                onClicked: others.popup(more, 0, more.height + 4)
                AcMenu {
                    id: others
                    implicitWidth: 340
                    Repeater { model: bench.more; MenuItem { required property var modelData; text: modelData.text; onTriggered: bench.setTool(modelData.id)
                        contentItem: AcText { text: parent.text; font.pixelSize: 13 } background: Rectangle { implicitHeight: 30; radius: 6; color: parent.highlighted ? Theme.accent_soft : "transparent" } } }
                }
            }
            LiveField { objectName: "nodeLabel"; visible: root.c.tool === "N"; width: 110; compact: true; name: "Nombre del nodo"; placeholderText: "nombre"; value: root.c.label; onTyped: text => bench.setLabel(text) }
            Tool { objectName: "undo"; text: "↶"; hint: "Deshacer (Ctrl+Z)"; enabled: root.c.canUndo; onClicked: bench.undo() }
            Tool { objectName: "redo"; text: "↷"; hint: "Rehacer (Ctrl+Y)"; enabled: root.c.canRedo; onClicked: bench.redo() }
        }
        BenchCanvas { objectName: "canvas"; width: parent.width }
        Hint { objectName: "toolHelp"; text: root.c.help }
        Flow {
            width: parent.width
            spacing: 18
            AcCheckBox { objectName: "showValues"; text: "Ver tensiones"; checked: root.c.values; onClicked: bench.showValues(checked) }
            AcCheckBox { objectName: "iec"; text: "Símbolos europeos (IEC)"; checked: root.c.iec; onClicked: bench.setIec(checked) }
        }
    }
    Column {
        visible: root.c.tab === 1
        width: parent.width
        spacing: 8
        CodeArea { objectName: "netlistArea"; width: parent.width; name: "Netlist"; value: root.c.text; onEdited: text => bench.setText(text) }
        Hint {
            textFormat: Text.StyledText
            text: "Una línea por elemento, como en SPICE: <code>R1 a b 2k</code> · <code>V1 a 0 12</code> · <code>V1 in 0 AC 1</code> · <code>I1 0 c 2m</code> (entra por c) · <code>O1 p n salida</code> (operacional ideal) · <code>D1 a k DMOD</code> · <code>Q1 c b e QN</code> con su <code>.model</code> · <code>S1 a b abierto cerrado</code> (cambia en t = 0) · <code>C1 a 0 1u IC=5</code>. Valores con prefijo: 4k7, 2.2u, 10m; mega es <code>meg</code>. Si solo cambias valores, el dibujo se conserva; si cambias conexiones, se vuelve a dibujar."
        }
    }
    Column {
        id: words
        visible: root.c.tab === 2
        width: parent.width
        spacing: 10
        readonly property var s: bench.statement
        NoteBox { id: statement; objectName: "statementText"; width: parent.width; label: "Enunciado"; lines: 4; value: words.s.text }
        AcText { text: "Conexiones, solo si hay figura: una línea por elemento; el valor puede venir del enunciado. Si el texto ya dice qué está en serie y qué en paralelo, déjalas vacías"; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.tertiary }
        CodeArea { id: wiring; objectName: "statementWiring"; width: parent.width; lines: 5; name: "Conexiones"; value: words.s.wiring }
        Flow {
            width: parent.width
            spacing: 8
            AcButton { objectName: "interpret"; kind: "primary"; text: "Interpretar y resolver"; onClicked: bench.interpret(statement.text, wiring.text) }
            AcButton { objectName: "loadPhoto"; text: "Foto del esquema…"; onClicked: bench.loadPhoto(statement.text) }
            AcButton { objectName: "pastePhoto"; kind: "ghost"; text: "Pegar captura"; onClicked: bench.pastePhoto(statement.text) }
        }
        Note { objectName: "statementError"; visible: words.s.error !== "" && !words.s.elsewhere.go; tone: "error"; text: "⚠ " + words.s.error }
        Note { objectName: "statementSecond"; visible: bench.second.view.text !== ""; tone: bench.second.view.warn ? "warning" : "info"; text: [bench.second.view.text, ...bench.second.view.taken].join("\n") }
        AcButton { objectName: "statementSecondOpen"; visible: bench.second.view.state === "read"; kind: "primary"; text: "Abrir la calculadora ›"; onClicked: bench.second.open() }
        ElsewhereNote { objectName: "statementElsewhere"; width: parent.width; place: words.s.elsewhere }
        Column {
            visible: (words.s.preview ?? "") !== ""
            width: parent.width
            spacing: 4
            AcText { text: "Componentes detectados en la foto"; font.pixelSize: 12; font.weight: Font.DemiBold; color: Theme.secondary }
            Image { objectName: "statementPhotoPreview"; width: Math.min(parent.width, 520); height: 240; fillMode: Image.PreserveAspectFit; smooth: true; source: words.s.preview ?? "" }
        }
        Column {
            visible: words.s.read.length > 0
            width: parent.width
            spacing: 3
            AcText { text: "Interpretación del enunciado (revísala)"; font.pixelSize: 12; font.weight: Font.DemiBold; color: Theme.secondary }
            Repeater { model: words.s.read; AcText { required property string modelData; objectName: "reading"; width: parent.width; wrapMode: Text.WordWrap; text: "· " + modelData; font.pixelSize: 13 } }
            AcText { topPadding: 6; text: "Conexiones usadas"; font.pixelSize: 12; font.weight: Font.DemiBold; color: Theme.secondary }
            MonoText { width: parent.width; wrapMode: Text.WrapAnywhere; text: words.s.netlist }
        }
    }
}
