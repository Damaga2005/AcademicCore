// SPDX-License-Identifier: MIT
// UI-18: buscar o ir a (Ctrl+K). Datos de `finder` (qml_palette.py); medidas de la maqueta (nxPalOpen).
import QtQuick
import QtQuick.Controls.Basic

Popup {
    id: root
    objectName: "palette"
    parent: Overlay.overlay
    x: parent ? Math.round((parent.width - width) / 2) : 0
    y: parent ? Math.round(parent.height * 0.09) : 0
    width: parent ? Math.min(640, parent.width * 0.92) : 640
    padding: 0
    modal: true
    Overlay.modal: Rectangle { color: Theme.scrim }
    focus: true
    closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside
    readonly property bool wanted: finder.isOpen
    onWantedChanged: wanted ? open() : close()
    onAboutToShow: { input.text = ""; input.forceActiveFocus() }
    onClosed: finder.close()
    enter: Transition {
        NumberAnimation { property: "opacity"; from: 0; to: 1; duration: Theme.motion_fast; easing.type: Easing.OutCubic }
        NumberAnimation { property: "scale"; from: 0.98; to: 1; duration: Theme.motion_fast; easing.type: Easing.OutCubic }
    }
    function step(by) { if (list.count) list.currentIndex = (list.currentIndex + by + list.count) % list.count }
    function tinted(text) { return text.replace(/<b>/g, "<b><font color='" + Theme.accent_text + "'>").replace(/<\/b>/g, "</font></b>") }

    component Keycap: Rectangle {
        property alias text: label.text
        width: label.implicitWidth + 12; height: 18; radius: 5
        color: "transparent"; border.color: Theme.hairline
        AcText { id: label; anchors.centerIn: parent; font.pixelSize: 11; color: Theme.tertiary }
    }

    background: Item {
        Rectangle { anchors.fill: parent; anchors.topMargin: 6; anchors.bottomMargin: -6; radius: 14; color: Theme.shadow; visible: Theme.contrast !== "high" }
        Rectangle { anchors.fill: parent; radius: 14; color: Theme.card; border.color: Theme.hairline }
    }
    contentItem: Column {
        Shortcut { sequence: "Ctrl+K"; enabled: root.visible; onActivated: finder.toggle() }  // el del marco no llega aquí: el diálogo lo tapa
        Item {
            width: parent.width
            height: 52
            AcIcon { id: glass; x: 16; anchors.verticalCenter: parent.verticalCenter; size: 18; color: Theme.tertiary; path: '<circle cx="11" cy="11" r="7"/><path d="M20 20l-4-4"/>' }
            TextField {
                id: input
                objectName: "paletteInput"
                anchors { left: glass.right; leftMargin: 10; right: clipBtn.left; rightMargin: 8; verticalCenter: parent.verticalCenter }
                padding: 0
                placeholderText: root.width >= 600 ? "Buscar o ir a — asignaturas, exámenes, proyectos, errores, calculadoras…" : "Buscar o ir a…"
                placeholderTextColor: Theme.tertiary
                color: Theme.ink
                selectionColor: Theme.accent_soft; selectedTextColor: Theme.ink
                font.family: Theme.font; font.pixelSize: 15
                maximumLength: 200
                background: null
                Accessible.name: "Buscar o ir a"
                onTextEdited: { finder.search(text); list.currentIndex = 0; list.positionViewAtBeginning() }
                Connections { target: finder; function onChanged() { if (finder.query !== input.text) input.text = finder.query } }
                Keys.onDownPressed: root.step(1)
                Keys.onUpPressed: root.step(-1)
                Keys.onReturnPressed: finder.choose(list.currentIndex)
                Keys.onEnterPressed: finder.choose(list.currentIndex)
            }
            AcButton { id: clipBtn; objectName: "paletteClip"; anchors { right: ocrBtn.left; rightMargin: 4; verticalCenter: parent.verticalCenter } small: true; kind: "ghost"; text: "Pegar captura"; onClicked: finder.fromClipboard() }
            AcButton { id: ocrBtn; objectName: "palettePhoto"; anchors { right: esc.left; rightMargin: 8; verticalCenter: parent.verticalCenter } small: true; kind: "ghost"; text: "Foto / PDF"; onClicked: finder.fromPhoto() }
            Keycap { id: esc; anchors { right: parent.right; rightMargin: 16; verticalCenter: parent.verticalCenter } text: "Esc" }
            Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Theme.hairline }
        }
        AcText { objectName: "paletteError"; visible: finder.errorMessage !== ""; width: parent.width; leftPadding: 16; rightPadding: 16; topPadding: 10; text: finder.errorMessage; font.pixelSize: 13; color: Theme.error_ink; wrapMode: Text.WordWrap }
        AcText { objectName: "paletteOcrNote"; visible: (finder.ocrNote ?? "") !== ""; width: parent.width; leftPadding: 16; rightPadding: 16; topPadding: 8; text: "⚠ " + (finder.ocrNote ?? ""); font.pixelSize: 12; color: Theme.warning_ink; wrapMode: Text.WordWrap }
        ListView {
            id: list
            objectName: "paletteList"
            x: 6
            width: parent.width - 12
            height: Math.min(contentHeight + topMargin + bottomMargin, root.parent ? root.parent.height * 0.58 : 500)
            visible: count > 0
            topMargin: 6; bottomMargin: 6
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            cacheBuffer: 4000  // sin esto el alto de lo que no se ve es una estimación
            highlightMoveDuration: 0
            ScrollBar.vertical: ScrollBar {}
            Accessible.role: Accessible.List
            Accessible.name: "Resultados"
            model: finder.rows
            onModelChanged: currentIndex = 0
            delegate: Column {
                id: row
                required property var modelData
                required property int index
                width: ListView.view.width
                AcText { visible: row.modelData.head !== ""; leftPadding: 10; topPadding: 10; bottomPadding: 4; text: row.modelData.head; font.pixelSize: 11; font.weight: Font.DemiBold; font.capitalization: Font.AllUppercase; font.letterSpacing: 0.55; color: Theme.tertiary }
                AbstractButton {
                    id: line
                    objectName: "paletteRow"
                    width: row.width
                    leftPadding: 10; rightPadding: 10; topPadding: 8; bottomPadding: 8
                    focusPolicy: Qt.NoFocus
                    text: row.modelData.plain
                    Accessible.role: Accessible.ListItem
                    Accessible.name: text
                    Accessible.selected: row.ListView.isCurrentItem
                    onClicked: finder.choose(row.index)
                    HoverHandler { cursorShape: Qt.PointingHandCursor; onPointChanged: if (hovered) list.currentIndex = row.index }
                    contentItem: Item {
                        implicitHeight: words.implicitHeight
                        Column {
                            id: words
                            width: parent.width - kind.width - 10
                            AcText { objectName: "rowTitle"; width: parent.width; text: root.tinted(row.modelData.title); textFormat: Text.StyledText; elide: Text.ElideRight; maximumLineCount: 1 }
                            AcText { visible: text !== ""; width: parent.width; text: root.tinted(row.modelData.note); textFormat: Text.StyledText; font.pixelSize: 12; color: Theme.tertiary; elide: Text.ElideRight; maximumLineCount: 1 }
                        }
                        Rectangle {
                            id: kind
                            anchors { right: parent.right; verticalCenter: parent.verticalCenter }
                            width: name.implicitWidth + 16; height: name.implicitHeight + 4; radius: height / 2
                            color: Theme.ground
                            AcText { id: name; anchors.centerIn: parent; text: row.modelData.kind; font.pixelSize: 11; color: Theme.secondary }
                        }
                    }
                    background: Rectangle { radius: 9; color: row.ListView.isCurrentItem ? Theme.accent_soft : "transparent"; border.width: row.ListView.isCurrentItem && Theme.contrast === "high" ? 1 : 0; border.color: Theme.accent }
                }
            }
        }
        AcText { objectName: "paletteEmpty"; visible: list.count === 0; width: parent.width; leftPadding: 16; rightPadding: 16; topPadding: 22; bottomPadding: 22; text: "Sin resultados. Prueba con otra palabra."; font.pixelSize: 13; color: Theme.tertiary; wrapMode: Text.WordWrap; Accessible.role: Accessible.AlertMessage; Accessible.name: text }
        Item {
            width: parent.width
            height: 32
            Rectangle { width: parent.width; height: 1; color: Theme.hairline }
            AcText { x: 14; anchors.verticalCenter: parent.verticalCenter; text: "↑↓ elegir · Intro abrir · Esc cerrar"; font.pixelSize: 12; color: Theme.tertiary }
            AcText { objectName: "paletteCount"; anchors { right: parent.right; rightMargin: 14; verticalCenter: parent.verticalCenter } text: finder.count; font.pixelSize: 12; color: Theme.tertiary; Accessible.name: text }
        }
    }
}
