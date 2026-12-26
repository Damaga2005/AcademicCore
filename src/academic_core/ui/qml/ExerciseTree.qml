// SPDX-License-Identifier: MIT
// Temas y conceptos de la asignatura, con cuántos ejercicios hay de cada uno.
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Item {
    id: root
    implicitHeight: list.implicitHeight + 16
    CardBack { anchors.fill: parent }
    component Dot: Rectangle {
        property string tone
        implicitWidth: 9; implicitHeight: 9; radius: 4.5
        color: ({ok: Theme.success_ink, bad: Theme.error_ink, "new": Theme.accent_soft})[tone] ?? "transparent"
        border.width: tone === "none" || tone === "new" ? 1 : 0
        border.color: tone === "new" ? Theme.accent : Theme.border_control
    }
    component Entry: AbstractButton {
        id: entry
        property bool on: false
        property string side
        property bool strong: true
        width: list.width
        topPadding: 7; bottomPadding: 7; rightPadding: 12
        Accessible.checkable: true
        Accessible.checked: on
        Accessible.name: text + ", " + side
        Keys.onReturnPressed: clicked()
        HoverHandler { cursorShape: Qt.PointingHandCursor }
        background: Rectangle { color: entry.on ? Theme.accent_soft : entry.hovered ? Theme.ground : "transparent"; border.width: entry.visualFocus ? 2 : Theme.contrast === "high" && entry.on ? 1 : 0; border.color: entry.visualFocus ? Theme.accent : Theme.ink }
    }
    Column {
        id: list
        x: 1; y: 8
        width: parent.width - 2
        Entry {
            objectName: "allTopics"
            leftPadding: 14
            text: "Todos los temas"; side: drill.total
            on: drill.tree.every(t => !t.on && t.concepts.every(c => !c.on))
            onClicked: drill.pick("", "")
            contentItem: RowLayout { AcText { Layout.fillWidth: true; text: "Todos los temas"; font.pixelSize: 13; font.weight: Font.DemiBold } AcText { text: drill.total; font.pixelSize: 12; color: Theme.tertiary } }
        }
        Repeater {
            model: drill.tree.length
            Column {
                id: branch
                required property int index
                readonly property var topic: drill.tree[index] ?? {id: "", number: 0, title: "", count: 0, open: false, on: false, concepts: []}
                width: list.width
                Item {
                    width: parent.width
                    height: head.height
                    Entry {
                        id: head
                        objectName: "topic"
                        leftPadding: 34
                        text: branch.topic.title; side: branch.topic.count
                        on: branch.topic.on
                        onClicked: drill.pick(branch.topic.id, "")
                        contentItem: RowLayout {
                            spacing: 8
                            TopicNumber { visible: branch.topic.number > 0; number: branch.topic.number }
                            AcText { Layout.fillWidth: true; text: head.text; font.pixelSize: 13; font.weight: Font.DemiBold; wrapMode: Text.WordWrap; maximumLineCount: 3; elide: Text.ElideRight }
                            AcText { text: branch.topic.count; font.pixelSize: 12; color: Theme.tertiary }
                        }
                    }
                    AbstractButton {
                        id: caret
                        objectName: "fold"
                        visible: branch.topic.concepts.length > 0
                        x: 6; anchors.verticalCenter: parent.verticalCenter
                        width: 26; height: 26
                        text: (branch.topic.open ? "Plegar " : "Desplegar ") + branch.topic.title
                        Accessible.name: text
                        onClicked: drill.fold(branch.topic.id)
                        Keys.onReturnPressed: clicked()
                        contentItem: AcText { text: branch.topic.open ? "▾" : "▸"; color: Theme.tertiary; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
                        background: Rectangle { radius: 6; color: "transparent"; border.width: caret.visualFocus ? 2 : 0; border.color: Theme.accent }
                    }
                }
                Repeater {
                    model: branch.topic.open ? branch.topic.concepts.length : 0
                    Entry {
                        id: leaf
                        required property int index
                        readonly property var concept: branch.topic.concepts[index] ?? {name: "", count: 0, tone: "none", on: false}
                        objectName: "concept"
                        leftPadding: 44
                        text: concept.name; side: concept.count
                        on: concept.on
                        onClicked: drill.pick(branch.topic.id, concept.name)
                        contentItem: RowLayout {
                            spacing: 8
                            Dot { tone: leaf.concept.tone }
                            AcText { Layout.fillWidth: true; text: leaf.text; font.pixelSize: 13; color: leaf.on ? Theme.ink : Theme.secondary; wrapMode: Text.WordWrap }
                            AcText { text: leaf.concept.count > 0 ? leaf.concept.count : "—"; font.pixelSize: 12; color: Theme.tertiary }
                        }
                    }
                }
            }
        }
        Flow {
            width: parent.width
            leftPadding: 14; rightPadding: 14; topPadding: 10; bottomPadding: 4
            spacing: 12
            Repeater {
                model: [["ok", "acertado"], ["bad", "fallado"], ["new", "sin hacer"], ["none", "sin ejercicios"]]
                Row { required property var modelData; spacing: 5; Dot { anchors.verticalCenter: parent.verticalCenter; tone: parent.modelData[0] } AcText { text: parent.modelData[1]; font.pixelSize: 12; color: Theme.tertiary } }
            }
        }
    }
}
