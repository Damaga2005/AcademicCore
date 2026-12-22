// SPDX-License-Identifier: MIT
// Un archivo en la lista. Con `movable` se arrastra por ⋮⋮ (o con las flechas).
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

AbstractButton {
    id: root
    required property var file
    property bool movable: false
    signal dropped(string id)
    signal stepped(int by)
    function takeFocus() { grip.forceActiveFocus(Qt.TabFocusReason) }
    objectName: "libraryCard"
    leftPadding: movable ? 6 : 14; rightPadding: 14; topPadding: 12 - Theme.row_cut; bottomPadding: topPadding
    text: file.title
    Accessible.name: file.title + ", " + file.note + (file.tags.length ? ", " + file.tags.map(t => t.text).join(", ") : "") + (file.favourite ? ", favorito" : "")
    Keys.onReturnPressed: clicked()
    HoverHandler { cursorShape: Qt.PointingHandCursor }
    z: grab.active ? 5 : 0
    readonly property point shift: grab.active ? Qt.point(grab.activeTranslation.x, grab.activeTranslation.y) : Qt.point(0, 0)
    // lo que se arrastra tiene que moverse de sitio para avisar a las zonas donde soltar; la tarjeta, no
    Item { id: carried; x: 14 + root.shift.x; y: root.height / 2 + root.shift.y; width: 1; height: 1; Drag.active: grab.active; Drag.source: root }
    DropArea { id: over; enabled: root.movable && !grab.active; anchors.fill: parent; onDropped: event => { event.accept(); root.dropped(event.source.file.id) } }
    background: CardBack { transform: Translate { x: root.shift.x; y: root.shift.y } radius: 12; hot: root.hovered || root.file.on || over.containsDrag; focused: root.visualFocus }
    contentItem: RowLayout {
        transform: Translate { x: root.shift.x; y: root.shift.y }
        spacing: 12
        AbstractButton {
            id: grip
            visible: root.movable
            objectName: "grip"
            implicitWidth: 16; implicitHeight: 26
            Accessible.name: "Mover «" + root.text + "»: flechas arriba y abajo"
            Keys.onUpPressed: root.stepped(-1)
            Keys.onDownPressed: root.stepped(1)
            HoverHandler { cursorShape: Qt.OpenHandCursor }
            contentItem: AcText { text: "⋮⋮"; font.pixelSize: 12; color: Theme.tertiary; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
            background: Rectangle { radius: 4; color: "transparent"; border.width: grip.visualFocus ? 2 : 0; border.color: Theme.accent }
            DragHandler { id: grab; target: null; dragThreshold: 5; grabPermissions: PointerHandler.CanTakeOverFromItems; onActiveChanged: if (!active) carried.Drag.drop() }
        }
        Rectangle {
            implicitWidth: 36; implicitHeight: 36; radius: 10
            color: Theme.ground
            AcIcon { anchors.centerIn: parent; path: root.file.icon; color: Theme.series[root.file.series] }
        }
        ColumnLayout {
            Layout.fillWidth: true
            Layout.minimumWidth: 0
            spacing: 3
            AcText { Layout.fillWidth: true; text: root.text; textFormat: Text.PlainText; font.pixelSize: 14; font.weight: Font.Medium; elide: Text.ElideRight }
            AcText { visible: text !== ""; Layout.fillWidth: true; text: root.file.note; font.pixelSize: 12; color: Theme.tertiary; elide: Text.ElideRight }
            Flow {
                visible: root.file.tags.length > 0
                Layout.fillWidth: true
                spacing: 6
                Repeater { model: root.file.tags; AcTag { required property var modelData; text: modelData.text; tone: modelData.tone } }
            }
        }
        AcText { visible: root.file.favourite; text: "★"; color: Theme.warning_ink; Accessible.ignored: true }
    }
}
