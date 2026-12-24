// SPDX-License-Identifier: MIT
// Escribir un documento: el texto en Markdown a un lado y las páginas al otro; en estrecho, uno cada vez.
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Item {
    id: root
    readonly property bool wide: width >= 900
    property int side: 0   // en estrecho: 0 escribir, 1 ver

    // Encierra lo elegido entre dos marcas, o las pone con una palabra de ejemplo elegida.
    function wrap(before, after, sample) {
        var from = area.selectionStart, to = area.selectionEnd, inside = area.text.slice(from, to) || sample
        put(from, to, before + inside + after, from + before.length, inside.length)
    }
    // Un bloque en su propio párrafo, detrás del que se está escribiendo.
    function block(text, sample) {
        var at = area.text.indexOf("\n\n", area.cursorPosition)
        if (at < 0) at = area.text.length
        var gap = at === 0 ? "" : "\n\n"
        put(at, at, gap + text, at + gap.length + text.indexOf(sample), sample.length)
    }
    function put(from, to, text, select, length) {
        area.forceActiveFocus()
        if (to > from) area.remove(from, to)
        area.insert(from, text)
        area.select(select, select + length)
    }

    Shortcut { sequences: [StandardKey.Save]; onActivated: desk.save() }
    Shortcut { sequences: [StandardKey.Bold]; onActivated: root.wrap("**", "**", "negrita") }
    Shortcut { sequences: [StandardKey.Italic]; onActivated: root.wrap("*", "*", "cursiva") }

    Column {
        id: head
        width: parent.width
        spacing: 10
        Flow {
            width: parent.width
            spacing: 8
            AcButton { objectName: "backToDocuments"; text: "‹ Documentos"; onClicked: desk.close() }
            AcButton { objectName: "saveDocument"; text: "Guardar versión"; kind: "primary"; onClicked: desk.save() }
            AcButton {
                id: out
                objectName: "exportDocument"
                text: "Exportar"
                onClicked: formats.popup(out, 0, out.height + 4)
                AcMenu {
                    id: formats
                    Repeater {
                        model: desk.formats
                        MenuItem {
                            required property var modelData
                            objectName: "format_" + modelData.id
                            text: modelData.name
                            contentItem: AcText { text: parent.text; font.pixelSize: 13 }
                            background: Rectangle { implicitHeight: 30; implicitWidth: 190; radius: 6; color: parent.highlighted ? Theme.accent_soft : "transparent" }
                            onTriggered: desk.export(modelData.id)
                        }
                    }
                }
            }
            AcButton { objectName: "showVersions"; text: "Versiones"; onClicked: past.open() }
            AcText { objectName: "documentStatus"; height: 34; verticalAlignment: Text.AlignVCenter; text: desk.status; font.pixelSize: 12; color: Theme.tertiary; Accessible.role: Accessible.StaticText; Accessible.name: text }
        }
        Flow {
            id: names
            width: parent.width
            spacing: 10
            AcField {
                id: title
                objectName: "documentTitle"
                width: root.wide ? Math.min(460, names.width - 270) : Math.min(460, names.width)
                label: "Título"
                text: desk.title
                onEdited: desk.typeTitle(text)
                Connections { target: desk; function onLoaded() { title.text = desk.title } }
            }
            OptionBox { objectName: "documentSubject"; width: Math.min(260, names.width); label: "Asignatura"; options: desk.subjects; value: desk.subject; onChosen: id => desk.setSubject(id) }
        }
        AcSegmented { objectName: "writeOrSee"; visible: !root.wide; model: ["Escribir", "Ver"]; controlled: true; currentIndex: root.side; onPicked: index => { desk.flush(); root.side = index } }
    }

    ColumnLayout {
        id: left
        visible: root.wide || root.side === 0
        anchors { left: parent.left; top: head.bottom; bottom: parent.bottom; topMargin: 12; bottomMargin: 16 }
        width: root.wide ? Math.round((parent.width - 16) / 2) : parent.width
        spacing: 8
        Flow {
            Layout.fillWidth: true
            spacing: 6
            AcButton { small: true; text: "Título"; onClicked: root.block("## Título", "Título") }
            AcButton { objectName: "putBold"; small: true; text: "Negrita"; onClicked: root.wrap("**", "**", "negrita") }
            AcButton { small: true; text: "Cursiva"; onClicked: root.wrap("*", "*", "cursiva") }
            AcButton { small: true; text: "Lista"; onClicked: root.block("- uno\n- dos", "uno") }
            AcButton { objectName: "putFormula"; small: true; text: "Fórmula"; onClicked: root.block("$$\\frac{a}{b}$$", "\\frac{a}{b}") }
            AcButton { objectName: "putTable"; small: true; text: "Tabla"; onClicked: root.block("| Magnitud | Valor |\n| --- | --- |\n| a | 1 |", "Magnitud") }
            AcButton { small: true; text: "Código"; onClicked: root.block("```\ncódigo\n```", "código") }
            AcButton { small: true; text: "Imagen"; onClicked: { var t = desk.pickPicture(); if (t) root.block(t, "") } }
            AcButton { small: true; kind: "ghost"; text: "Cómo se escribe"; onClicked: help.open() }
        }
        Rectangle {
            Layout.fillWidth: true; Layout.fillHeight: true
            radius: 12
            color: Theme.card
            border.width: area.activeFocus ? 2 : 1
            border.color: area.activeFocus ? Theme.accent : Theme.border_control
            Flickable {
                id: scroll
                anchors.fill: parent; anchors.margins: 2
                clip: true
                boundsBehavior: Flickable.StopAtBounds
                ScrollBar.vertical: ScrollBar {}
                TextArea.flickable: TextArea {
                    id: area
                    objectName: "documentText"
                    padding: 14
                    textFormat: TextEdit.PlainText
                    wrapMode: TextArea.Wrap
                    selectByMouse: true
                    color: Theme.ink
                    selectionColor: Theme.accent_soft
                    selectedTextColor: Theme.ink
                    placeholderText: "Escribe aquí. Una línea en blanco separa los párrafos."
                    placeholderTextColor: Theme.tertiary
                    font.family: "monospace"
                    font.pixelSize: 13
                    KeyNavigation.priority: KeyNavigation.BeforeItem
                    KeyNavigation.tab: nextItemInFocusChain(true)
                    KeyNavigation.backtab: nextItemInFocusChain(false)
                    Accessible.name: "Texto del documento"
                    background: null
                    property bool quiet: false
                    function read() { quiet = true; text = desk.text; quiet = false; cursorPosition = 0 }
                    Component.onCompleted: read()
                    onTextChanged: if (!quiet) desk.type(text)
                    Connections { target: desk; function onLoaded() { area.read() } }
                }
            }
        }
        Repeater {
            model: desk.problems
            AcText { required property string modelData; objectName: "documentProblem"; Layout.fillWidth: true; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.warning_ink; text: modelData }
        }
    }

    Item {
        visible: root.wide || root.side === 1
        anchors { right: parent.right; top: head.bottom; bottom: parent.bottom; topMargin: 12; bottomMargin: 16 }
        width: root.wide ? parent.width - left.width - 16 : parent.width
        AcText { id: pages; objectName: "documentPages"; text: desk.pageCount + (desk.pageCount === 1 ? " página" : " páginas") + ", como en el PDF"; font.pixelSize: 12; color: Theme.tertiary; height: 26; verticalAlignment: Text.AlignVCenter }
        PageSheets {
            anchors { left: parent.left; right: parent.right; top: pages.bottom; bottom: parent.bottom; topMargin: 8 }
            pages: desk.pageCount
            rev: desk.rev
            address: "image://desk/"
            name: "Páginas del documento"
        }
    }

    AcFormDialog {
        id: help
        title: "Cómo se escribe"
        cancelable: false
        saveText: "Entendido"
        Repeater {
            model: [["# Título, ## Apartado, ### Subapartado", "Títulos, al principio de la línea"], ["**negrita**   *cursiva*   `código`", "Dentro del texto"],
                    ["- punto   ·   1. número", "Listas. Con dos espacios delante, dentro de la de arriba"], ["$x^2$   ·   $$\\int_0^1 x\\,dx$$", "Fórmula en la línea, y en la suya, en LaTeX"],
                    ["[texto](https://…)", "Enlace"], ["> texto", "Cita o aviso"]]
            Column {
                required property var modelData
                width: parent.width
                spacing: 2
                MonoText { width: parent.width; wrapMode: Text.Wrap; text: modelData[0] }
                AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.secondary; text: modelData[1] }
            }
        }
    }

    AcFormDialog {
        id: past
        objectName: "versionsDialog"
        title: "Versiones"
        cancelable: false
        saveText: "Cerrar"
        function back(number) { close(); desk.restore(number) }   // al cerrar desaparece el botón que lo pide
        AcText { width: parent.width; wrapMode: Text.WordWrap; color: Theme.secondary; text: "Recuperar una pone su texto en el editor. Lo que tengas sin guardar se guarda antes como versión." }
        Repeater {
            model: past.opened ? desk.versions : []
            RowLayout {
                required property var modelData
                width: parent.width
                AcText { Layout.fillWidth: true; wrapMode: Text.WordWrap; text: "Versión " + modelData.number + " · " + modelData.when + (modelData.current ? " · la última" : "") }
                AcButton { objectName: "restoreVersion"; small: true; text: "Recuperar"; Accessible.name: "Recuperar la versión " + modelData.number; onClicked: past.back(modelData.number) }
            }
        }
    }
}
