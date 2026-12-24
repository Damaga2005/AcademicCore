// SPDX-License-Identifier: MIT
// Visor: el documento por páginas y, al lado, apartados, solución, nota, herramientas y erratas.
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Popup {
    id: root
    objectName: "libraryViewer"
    readonly property var file: shelf.viewer
    readonly property bool some: file.id !== undefined
    readonly property bool sided: parent ? parent.width >= 916 : true
    property bool panel: false  // en estrecho: el documento o el lateral
    parent: Overlay.overlay
    x: sided ? 28 : 0; y: x
    width: parent ? parent.width - 2 * x : 0
    height: parent ? parent.height - 2 * y : 0
    modal: true; focus: true
    padding: 0
    closePolicy: Popup.CloseOnEscape
    background: Rectangle { radius: root.sided ? 14 : 0; color: Theme.card; border.color: Theme.hairline }
    onClosed: if (some) shelf.close()
    onSomeChanged: { if (some) { panel = false; open() } else close() }
    Component.onCompleted: if (some) open()
    Timer { interval: 1000; repeat: true; running: root.file.running ?? false; onTriggered: shelf.tick() }

    contentItem: ColumnLayout {
        spacing: 0
        Flow {
            Layout.fillWidth: true; Layout.margins: 14; Layout.leftMargin: 18; Layout.rightMargin: 18
            spacing: 10
            Column {
                width: Math.min(parent.width, Math.max(titleText.implicitWidth, lineText.implicitWidth))
                AcText { id: titleText; objectName: "viewerTitle"; width: Math.min(implicitWidth, root.width - 36); text: root.file.title ?? ""; textFormat: Text.PlainText; font.pixelSize: 16; font.weight: Font.DemiBold; elide: Text.ElideRight }
                AcText { id: lineText; width: Math.min(implicitWidth, root.width - 36); text: root.file.line ?? ""; font.pixelSize: 12; color: Theme.tertiary; elide: Text.ElideRight }
            }
            Row {
                visible: root.file.exam ?? false
                spacing: 8
                AcText { objectName: "remaining"; visible: root.file.running ?? false; height: 34; verticalAlignment: Text.AlignVCenter; text: "⏱ " + shelf.remaining; font.pixelSize: 15; font.weight: Font.DemiBold }
                OptionBox { visible: !root.file.running; width: 90; name: "Duración"; options: shelf.durations; value: root.file.minutes ?? 120; onChosen: id => shelf.setMinutes(id) }
                AcButton { objectName: "startMock"; visible: !root.file.running; text: "▶ Simulacro"; onClicked: { root.panel = false; shelf.startMock() } }
                AcButton { objectName: "endMock"; visible: root.file.running ?? false; text: "Terminar"; onClicked: { root.panel = true; shelf.endMock() } }
            }
            AcButton { objectName: "viewerFavourite"; text: root.file.favourite ? "★ Favorito" : "☆ Favorito"; onClicked: shelf.favourite(root.file.subject, root.file.id) }
            AcButton { objectName: "togglePanel"; visible: !root.sided; text: root.panel ? "Ver el documento" : "Apartados y notas"; onClicked: root.panel = !root.panel }
            AcButton { objectName: "viewerClose"; kind: "ghost"; text: "Cerrar"; onClicked: root.close() }
        }
        Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: Theme.hairline }
        RowLayout {
            Layout.fillWidth: true; Layout.fillHeight: true
            spacing: 0
            Rectangle {
                visible: root.sided || !root.panel
                Layout.fillWidth: true; Layout.fillHeight: true
                color: Theme.ground
                readonly property var doc: root.file.document ?? ({pages: [], text: "", note: ""})
                id: paper
                ListView {
                    id: pages
                    objectName: "pages"
                    anchors.fill: parent
                    visible: paper.doc.pages.length > 0
                    clip: true
                    topMargin: 16; bottomMargin: 16; spacing: 12
                    boundsBehavior: Flickable.StopAtBounds
                    model: paper.doc.pages.length
                    ScrollBar.vertical: ScrollBar {}
                    readonly property string key: (root.file.id ?? "") + (root.file.shown ?? "")
                    onKeyChanged: Qt.callLater(goTo)
                    onCountChanged: Qt.callLater(goTo)
                    function goTo() { if (count > 0) positionViewAtIndex(Math.min(count, root.file.startPage ?? 1) - 1, ListView.Beginning) }
                    onMovementEnded: { const n = indexAt(width / 2, contentY + height / 3); if (n >= 0) shelf.seen(n + 1) }
                    activeFocusOnTab: true
                    Accessible.name: "Páginas del documento"
                    Keys.onPressed: event => {
                        const step = {[Qt.Key_PageDown]: height * 0.9, [Qt.Key_Space]: height * 0.9, [Qt.Key_PageUp]: -height * 0.9, [Qt.Key_Down]: 60, [Qt.Key_Up]: -60}[event.key]
                        if (step === undefined) return
                        contentY = Math.max(originY - topMargin, Math.min(contentY + step, originY + contentHeight + bottomMargin - height))
                        const n = indexAt(width / 2, contentY + height / 3)
                        if (n >= 0) shelf.seen(n + 1)
                        event.accepted = true
                    }
                    delegate: Item {
                        id: sheet
                        required property int index
                        readonly property var page: paper.doc.pages[index] ?? ({source: "", ratio: 1.4})
                        width: pages.width
                        height: picture.height
                        Image {
                            id: picture
                            objectName: "page"
                            anchors.horizontalCenter: parent.horizontalCenter
                            width: Math.min(860, parent.width - 32)
                            height: width * sheet.page.ratio
                            sourceSize: Qt.size(1400, Math.ceil(1400 * sheet.page.ratio))
                            source: sheet.page.source
                            Accessible.role: Accessible.Graphic
                            Accessible.name: "Página " + (sheet.index + 1)
                        }
                    }
                }
                ScrollView {
                    visible: paper.doc.text !== ""
                    anchors.fill: parent; anchors.margins: 14
                    TextArea { objectName: "plain"; readOnly: true; textFormat: TextEdit.PlainText; text: paper.doc.text; wrapMode: TextArea.Wrap; font.family: "monospace"; font.pixelSize: 12; color: Theme.ink; selectionColor: Theme.accent_soft; selectedTextColor: Theme.ink; Accessible.name: "Contenido"; background: null }
                }
                Column {
                    visible: paper.doc.note !== ""
                    anchors.centerIn: parent
                    width: parent.width - 40
                    spacing: 12
                    AcText { width: parent.width; horizontalAlignment: Text.AlignHCenter; text: paper.doc.note; color: Theme.secondary; wrapMode: Text.WordWrap }
                    AcButton { anchors.horizontalCenter: parent.horizontalCenter; text: "Guardar una copia…"; onClicked: shelf.saveCopy(root.file.subject, root.file.id) }
                }
            }
            Rectangle { visible: root.sided; Layout.fillHeight: true; implicitWidth: 1; color: Theme.hairline }
            LibrarySide {
                visible: root.sided || root.panel
                Layout.fillWidth: !root.sided; Layout.preferredWidth: root.sided ? 380 : -1; Layout.fillHeight: true
                file: root.file
            }
        }
    }
}
