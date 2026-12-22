// SPDX-License-Identifier: MIT
// UI-21: barra lateral, columna de secciones, barra superior, migas e historial.
import QtQuick
import QtQuick.Controls.Basic

Rectangle {
    id: shell
    default property alias content: page.data
    color: Theme.ground

    Shortcut { sequence: "Ctrl+K"; onActivated: nav.searchRequested() }
    Shortcut { sequences: [StandardKey.Back]; onActivated: nav.back() }
    Shortcut { sequences: [StandardKey.Forward]; onActivated: nav.forward() }

    AcToast { id: toast; objectName: "toast" }
    Connections { target: nav; function onMessage(text) { toast.show(text) } }

    component RailItem: AbstractButton {
        id: item
        required property var modelData
        width: 66
        topPadding: 8; bottomPadding: 7
        text: modelData.label
        Accessible.name: modelData.label
        onClicked: nav.go(modelData.key)
        Keys.onReturnPressed: clicked()
        readonly property color tint: modelData.active ? Theme.accent_text : Theme.secondary
        contentItem: Column {
            spacing: 4
            Image {
                anchors.horizontalCenter: parent.horizontalCenter
                width: 20; height: 20
                sourceSize: Qt.size(40, 40)
                source: "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke-width='1.7' stroke-linecap='round' stroke-linejoin='round' stroke='"
                        + encodeURIComponent(item.tint.toString()) + "'>" + item.modelData.icon.replace(/"/g, "'") + "</svg>"
            }
            AcText {
                width: parent.width
                horizontalAlignment: Text.AlignHCenter
                text: item.text
                color: item.tint
                font.pixelSize: item.text.length > 11 ? 10 : 11
                font.weight: item.modelData.active ? Font.DemiBold : Font.Normal
            }
        }
        background: Rectangle {
            radius: 10
            color: item.modelData.active ? Theme.accent_soft : item.hovered ? Theme.ground : "transparent"
            border.width: item.visualFocus ? 2 : 0
            border.color: Theme.accent
        }
    }

    Rectangle {
        id: rail
        width: 72
        height: parent.height
        color: Theme.card
        Column {
            y: 14
            anchors.horizontalCenter: parent.horizontalCenter
            spacing: 4
            Rectangle {
                anchors.horizontalCenter: parent.horizontalCenter
                width: 36; height: 36; radius: 10
                color: Theme.accent
                AcText { anchors.centerIn: parent; text: "A"; color: Theme.accent_ink; font.weight: Font.Bold }
            }
            Item { width: 1; height: 12 }
            Repeater { model: nav.rail.slice(0, -1); RailItem {} }
        }
        Column {
            anchors.bottom: parent.bottom
            anchors.bottomMargin: 14
            anchors.horizontalCenter: parent.horizontalCenter
            Repeater { model: nav.rail.slice(-1); RailItem {} }
        }
        Rectangle { anchors.right: parent.right; width: 1; height: parent.height; color: Theme.hairline }
    }

    Rectangle {
        id: sub
        anchors.left: rail.right
        // en ventana estrecha se oculta: las migas siguen diciendo dónde se está
        visible: nav.sections.length > 0 && shell.width >= 900
        width: visible ? 224 : 0
        height: parent.height
        color: Theme.card_header
        Column {
            x: 12; y: 22
            width: parent.width - 24
            spacing: 2
            // bloque de la asignatura abierta, solo en sus secciones
            Rectangle {
                objectName: "subjectBlock"
                visible: nav.subjectName !== "" && nav.rail[2].active
                width: parent.width
                height: visible ? subjectText.implicitHeight + 20 : 0
                radius: 12
                color: Theme.card
                border.color: Theme.hairline
                Column {
                    id: subjectText
                    x: 12; y: 10
                    width: parent.width - 24
                    AcText { width: parent.width; text: nav.subjectName; font.pixelSize: 13; font.weight: Font.DemiBold; wrapMode: Text.WordWrap }
                    AcText { visible: text !== ""; text: nav.subjectDetail; font.pixelSize: 12; color: Theme.tertiary }
                }
            }
            Item { width: 1; height: nav.subjectName !== "" && nav.rail[2].active ? 16 : 0 }
            Repeater {
                model: nav.sections
                AbstractButton {
                    id: section
                    required property var modelData
                    width: parent.width
                    padding: 7
                    leftPadding: 10
                    text: modelData.label
                    onClicked: nav.go(modelData.id)
                    Keys.onReturnPressed: clicked()
                    contentItem: AcText {
                        text: section.text
                        color: section.modelData.active ? Theme.ink : Theme.secondary
                        font.weight: section.modelData.active ? Font.DemiBold : Font.Normal
                    }
                    background: Rectangle {
                        radius: 8
                        color: section.modelData.active || section.hovered ? Theme.card : "transparent"
                        border.width: section.visualFocus ? 2 : section.modelData.active ? 1 : 0
                        border.color: section.visualFocus ? Theme.accent : Theme.hairline
                    }
                }
            }
        }
        Rectangle { anchors.right: parent.right; width: 1; height: parent.height; color: Theme.hairline }
    }

    Item {
        anchors.left: sub.right
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.bottom: parent.bottom
        anchors.margins: 20
        anchors.leftMargin: 32
        anchors.rightMargin: 32

        Item {
            id: top
            width: parent.width
            height: 34
            Row {
                anchors.verticalCenter: parent.verticalCenter
                spacing: 6
                AcButton { objectName: "back"; text: "‹"; kind: "ghost"; small: true; enabled: nav.canBack; Accessible.name: "Atrás"; onClicked: nav.back() }
                AcButton { objectName: "forward"; text: "›"; kind: "ghost"; small: true; enabled: nav.canForward; Accessible.name: "Adelante"; onClicked: nav.forward() }
                Repeater {
                    model: nav.crumbs
                    Row {
                        id: crumb
                        required property var modelData
                        required property int index
                        anchors.verticalCenter: parent.verticalCenter
                        spacing: 6
                        AcText { visible: crumb.index > 0; text: "/"; color: Theme.tertiary; font.pixelSize: 13 }
                        AbstractButton {
                            id: link
                            text: crumb.modelData.text
                            enabled: crumb.modelData.id !== ""
                            onClicked: nav.go(crumb.modelData.id)
                            Keys.onReturnPressed: clicked()
                            contentItem: AcText {
                                text: link.text
                                color: Theme.tertiary
                                font.pixelSize: 13
                                font.underline: link.visualFocus || (link.enabled && link.hovered)
                            }
                        }
                    }
                }
            }
            Row {
                anchors.right: parent.right
                spacing: 10
                AcButton {
                    objectName: "search"
                    width: shell.width >= 1100 ? 320 : 170
                    text: shell.width >= 1100 ? "Buscar o ejecutar un comando…   Ctrl K" : "Buscar…   Ctrl K"
                    Accessible.name: "Buscar"
                    onClicked: nav.searchRequested()
                }
                AcPill { visible: nav.course !== "" && shell.width >= 1100; text: nav.course; anchors.verticalCenter: parent.verticalCenter }
            }
        }
        Item {
            id: page
            anchors.top: top.bottom
            anchors.topMargin: 18
            anchors.bottom: parent.bottom
            width: parent.width
            AcText { id: heading; text: nav.title; font.pixelSize: 26; font.weight: Font.DemiBold }
            // pantallas ya pasadas a QML, por ruta; las demás solo tienen título
            Loader {
                objectName: "screen"
                anchors.top: heading.bottom
                anchors.topMargin: 12
                anchors.bottom: parent.bottom
                width: parent.width
                source: nav.current === "engineering/aerospace" ? "Aero.qml" : ""
            }
        }
    }
}
