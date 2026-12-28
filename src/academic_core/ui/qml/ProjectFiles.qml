// SPDX-License-Identifier: MIT
// Banco de archivos del proyecto. Nada se ejecuta: se enseña la imagen, el texto o la página.
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Column {
    id: root
    spacing: 14
    property int opened: 0
    readonly property var file: board.files.find(f => f.id === opened) ?? null
    Connections {  // «ec. (3)» del informe: el enunciado por su página
        target: nav
        function onFileRequested(id, page) { board.filterFiles("", "", ""); root.opened = id; if (root.file) preview.start(page) }
    }

    component Thumb: Rectangle {
        id: thumb
        required property var file
        property int page: 0
        property bool full: false
        radius: 8
        color: Theme.ground
        clip: true
        Image {
            anchors.fill: parent; anchors.margins: 1
            visible: thumb.file.picture !== ""
            source: thumb.file.picture !== "" ? thumb.file.picture.replace(/\d+$/, thumb.page) : ""
            sourceSize: thumb.full ? Qt.size(1600, 1200) : Qt.size(560, 420)
            fillMode: Image.PreserveAspectFit
        }
        AcText {
            anchors.fill: parent; anchors.margins: 8
            visible: !thumb.full && thumb.file.text !== ""
            text: thumb.file.text.split("\n").slice(0, 9).join("\n")
            textFormat: Text.PlainText
            font.family: "monospace"; font.pixelSize: 10
            color: Theme.secondary
            clip: true
        }
        AcText { anchors.centerIn: parent; visible: thumb.file.picture === "" && thumb.file.text === ""; text: thumb.file.extension; font.pixelSize: 20; font.weight: Font.Bold; color: Theme.tertiary }
    }

    AbstractButton {
        id: zone
        objectName: "dropZone"
        width: parent.width
        padding: 18
        Accessible.name: "Añadir archivos"
        onClicked: board.chooseFiles()
        Keys.onReturnPressed: clicked()
        HoverHandler { cursorShape: Qt.PointingHandCursor }
        contentItem: ColumnLayout {
            spacing: 2
            AcText { Layout.fillWidth: true; text: "<b>Arrastra archivos aquí</b> o pulsa para elegir"; textFormat: Text.StyledText; color: Theme.secondary; wrapMode: Text.WordWrap }
            AcText { Layout.fillWidth: true; text: "Imágenes, capturas del osciloscopio, PDF, código y tablas CSV · máx. " + board.maxMb + " MB por archivo. Se guarda una copia."; font.pixelSize: 12; color: Theme.tertiary; wrapMode: Text.WordWrap }
        }
        background: Rectangle { radius: 14; color: drop.containsDrag || zone.hovered ? Theme.accent_soft : Theme.card; border.width: zone.visualFocus || drop.containsDrag ? 2 : 1; border.color: zone.visualFocus || drop.containsDrag || zone.hovered ? Theme.accent : Theme.border_control }
        DropArea { id: drop; anchors.fill: parent; onEntered: drag => drag.accepted = drag.hasUrls; onDropped: event => board.dropFiles(event.urls) }
    }

    Flow {
        visible: board.fileCount > 0
        width: parent.width
        spacing: 10
        AcSegmented { objectName: "fileKinds"; controlled: true; small: true; model: board.fileKinds.map(k => k.name); currentIndex: board.fileKinds.findIndex(k => k.id === board.fileKind); onPicked: index => board.filterFiles(board.fileKinds[index].id, board.fileTag, query.text) }
        OptionBox { visible: board.fileTags.length > 0; width: 180; name: "Etiqueta"; options: [{id: "", name: "Todas las etiquetas"}].concat(board.fileTags.map(t => ({id: t, name: t}))); value: board.fileTag; onChosen: id => board.filterFiles(board.fileKind, id, query.text) }
        AcField { id: query; objectName: "fileQuery"; width: 200; placeholderText: "Buscar archivo"; onEdited: board.filterFiles(board.fileKind, board.fileTag, text) }
        AcText { height: 34; verticalAlignment: Text.AlignVCenter; text: board.files.length + " de " + board.fileCount; font.pixelSize: 12; color: Theme.tertiary }
    }

    AcText { visible: board.fileCount > 0 && board.files.length === 0; text: "Ningún archivo con estos filtros."; color: Theme.tertiary }
    Column {
        width: parent.width
        spacing: 22
        Repeater {
            model: board.fileGroups
            Column {
                id: section
                required property var modelData
                width: parent.width
                spacing: 10
                RowLayout {
                    visible: section.modelData.name !== ""
                    width: parent.width
                    spacing: 8
                    AcText { text: section.modelData.name; font.pixelSize: 14; font.weight: Font.DemiBold; color: Theme.ink }
                    AcText { text: section.modelData.count + (section.modelData.count === 1 ? " archivo" : " archivos"); font.pixelSize: 12; color: Theme.tertiary }
                    Rectangle { Layout.fillWidth: true; height: 1; color: Theme.border_control; opacity: 0.35 }
                }
                Grid {
                    id: grid
                    width: parent.width
                    columns: Math.max(1, Math.floor((width + 14) / 214))
                    spacing: 14
                    Repeater {
                        model: section.modelData.files
                        AbstractButton {
                            id: tile
                            required property var modelData
                            objectName: "fileTile"
                            width: (grid.width - 14 * (grid.columns - 1)) / grid.columns
                            height: 214
                            padding: 8
                            text: modelData.name
                            Accessible.name: modelData.name + ", " + modelData.kindName + ", " + modelData.size
                            onClicked: { root.opened = modelData.id; preview.start() }
                            Keys.onReturnPressed: clicked()
                            HoverHandler { cursorShape: Qt.PointingHandCursor }
                            background: CardBack { radius: 12; hot: tile.hovered || tile.modelData.cover; focused: tile.visualFocus }
                            contentItem: ColumnLayout {
                                spacing: 2
                                Thumb { Layout.fillWidth: true; implicitHeight: 134; file: tile.modelData }
                                AcText { Layout.fillWidth: true; Layout.topMargin: 6; leftPadding: 4; text: tile.text; font.pixelSize: 13; font.weight: Font.Medium; elide: Text.ElideMiddle }
                                RowLayout {
                                    Layout.fillWidth: true; Layout.leftMargin: 4
                                    spacing: 6
                                    AcTag { text: tile.modelData.kindName; tone: tile.modelData.tone }
                                    AcText { Layout.fillWidth: true; text: tile.modelData.size + (tile.modelData.cover ? " · portada" : ""); font.pixelSize: 12; color: Theme.tertiary; elide: Text.ElideRight }
                                }
                                AcText { Layout.fillWidth: true; leftPadding: 4; text: tile.modelData.caption; font.pixelSize: 12; color: Theme.secondary; elide: Text.ElideRight }
                                Item { Layout.fillHeight: true }
                            }
                        }
                    }
                }
            }
        }
    }

    AcFormDialog {
        id: preview
        objectName: "filePreview"
        property int page: 0
        property int pages: 0
        width: Math.min(960, parent ? parent.width - 40 : 960)
        title: root.file ? root.file.name : ""
        cancelable: false
        saveText: "Cerrar"
        function start(at) { page = at ?? 0; pages = root.file.kind === "pdf" ? board.pages(root.file.id) : 0; open() }
        onAboutToHide: caption.forceActiveFocus()  // guarda lo escrito antes de cerrar
        Flow {
            id: sheet
            width: parent.width
            spacing: 18
            readonly property bool wide: width >= 640
            Column {
                width: sheet.wide ? sheet.width - 298 : sheet.width
                spacing: 8
                Thumb { visible: !!root.file && root.file.text === ""; width: parent.width; height: sheet.wide ? 420 : 240; full: true; page: preview.page; file: root.file ?? ({picture: "", text: "", extension: ""}) }
                Rectangle {
                    visible: !!root.file && root.file.text !== ""
                    width: parent.width; height: sheet.wide ? 420 : 240; radius: 8
                    color: Theme.ground
                    ScrollView {
                        anchors.fill: parent; anchors.margins: 4
                        TextArea { readOnly: true; textFormat: TextEdit.PlainText; text: root.file ? root.file.text : ""; font.family: "monospace"; font.pixelSize: 12; color: Theme.ink; selectionColor: Theme.accent_soft; selectedTextColor: Theme.ink; Accessible.name: "Contenido"; background: null }
                    }
                }
                AcText { visible: !!root.file && root.file.cut; text: "Solo el principio; para verlo entero, guarda una copia."; font.pixelSize: 12; color: Theme.tertiary }
                Row {
                    visible: preview.pages > 1
                    spacing: 8
                    AcButton { small: true; text: "‹"; Accessible.name: "Página anterior"; enabled: preview.page > 0; onClicked: preview.page-- }
                    AcText { height: 26; verticalAlignment: Text.AlignVCenter; text: (preview.page + 1) + " de " + preview.pages; font.pixelSize: 12 }
                    AcButton { small: true; text: "›"; Accessible.name: "Página siguiente"; enabled: preview.page < preview.pages - 1; onClicked: preview.page++ }
                }
            }
            Column {
                width: sheet.wide ? 280 : sheet.width
                spacing: 14
                Row {
                    spacing: 8
                    AcPill { text: root.file ? root.file.kindName : ""; tone: root.file ? root.file.tone : "mute" }
                    AcText { anchors.verticalCenter: parent.verticalCenter; text: root.file ? root.file.size + " · " + root.file.day : ""; font.pixelSize: 12; color: Theme.tertiary }
                }
                NoteBox { id: caption; objectName: "fileCaption"; width: parent.width; label: "Descripción"; value: root.file ? root.file.caption : ""; onCommitted: text => board.setCaption(root.opened, text) }
                Column {
                    width: parent.width
                    spacing: 6
                    AcText { text: "Etiquetas"; font.pixelSize: 12; color: Theme.tertiary }
                    Flow {
                        width: parent.width
                        spacing: 6
                        Repeater { model: root.file ? root.file.tags : []; AcButton { required property string modelData; small: true; text: modelData + "  ✕"; Accessible.name: "Quitar la etiqueta " + modelData; onClicked: board.tagFile(root.opened, modelData, false) } }
                    }
                    AcField { id: tag; objectName: "fileTag"; width: parent.width; placeholderText: "+ etiqueta (Intro)"; onAccepted: if (text.trim() && board.tagFile(root.opened, text, true)) text = "" }
                }
                Column {
                    width: parent.width
                    spacing: 8
                    AcButton { objectName: "fileCover"; visible: !!root.file && root.file.kind === "img"; width: parent.width; text: root.file && root.file.cover ? "Quitar de portada" : "Portada del proyecto"; onClicked: board.setCover(root.file.cover ? 0 : root.opened) }
                    AcButton { objectName: "fileReport"; visible: !!root.file && ["img", "code", "data"].includes(root.file.kind); width: parent.width; text: "Usar en el informe"; onClicked: { preview.close(); if (report.useFile(root.opened)) nav.go("reports") } }
                    AcButton { width: parent.width; text: "Guardar una copia…"; onClicked: board.saveFile(root.opened) }
                    AcButton { objectName: "fileRemove"; width: parent.width; kind: "ghost"; text: "Borrar…"; onClicked: remove.open() }
                }
            }
        }
    }
    AcConfirmDialog {
        id: remove
        title: "¿Borrar el archivo?"
        message: (root.file ? root.file.name : "") + "\nSe quita del proyecto. El original de tu disco no se toca."
        acceptText: "Borrar"
        onAccepted: { preview.close(); board.removeFile(root.opened) }
    }
}
