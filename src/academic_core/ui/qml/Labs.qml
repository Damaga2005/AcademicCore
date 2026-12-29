// SPDX-License-Identifier: MIT
// UI-7: portada de laboratorios. Datos de `labs` (qml_labs.py); medidas de la maqueta (V.eng).
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

PageFlick {
    id: root
    readonly property int columns: width >= 900 ? 3 : width >= 560 ? 2 : 1
    readonly property int subjectColumns: width >= 1000 ? 4 : columns
    readonly property bool searching: labs.query !== ""

    Component.onCompleted: labs.refresh()

    component Heading: Row {
        property string text
        property string note
        spacing: 10
        AcText { id: title; text: parent.text; font.pixelSize: 15; font.weight: Font.Bold; Accessible.role: Accessible.Heading; Accessible.name: text }
        AcText { visible: text !== ""; text: parent.note; font.pixelSize: 12; color: Theme.tertiary; anchors.baseline: title.baseline }
    }

    component IconTile: Rectangle {
        property alias path: icon.path
        width: 36; height: 36; radius: 10
        color: Theme.accent_soft
        AcIcon { id: icon; anchors.centerIn: parent; size: 18; color: Theme.accent }
    }

    // tarjeta entera pulsable
    component LinkCard: AbstractButton {
        id: card
        property string route
        Layout.fillWidth: true
        Layout.fillHeight: true
        Layout.preferredWidth: 1  // columnas iguales
        leftPadding: 18; rightPadding: 18; topPadding: 15; bottomPadding: 15
        onClicked: nav.go(route)
        Keys.onReturnPressed: clicked()
        HoverHandler { cursorShape: Qt.PointingHandCursor }
        background: CardBack { hot: card.hovered; focused: card.visualFocus }
    }

    TextField {
        id: search
        objectName: "labSearch"
        width: parent.width
        leftPadding: 16; rightPadding: 16; topPadding: 13; bottomPadding: 13
        text: labs.query
        placeholderText: "Busca un laboratorio o una herramienta: integral, Bode, convolución, Thévenin…  (Enter)"
        placeholderTextColor: Theme.tertiary
        color: Theme.ink
        selectionColor: Theme.accent_soft
        selectedTextColor: Theme.ink
        font.family: Theme.font
        font.pixelSize: 15
        Accessible.name: "Buscar un laboratorio o una herramienta"
        onAccepted: labs.search(text)
        onTextEdited: if (text === "") labs.search("")
        Keys.onEscapePressed: { clear(); labs.search("") }
        background: CardBack { focused: search.activeFocus }
    }
    Item { width: 1; height: 20 }

    AcText {
        visible: labs.errorMessage !== ""
        width: parent.width
        bottomPadding: 14
        wrapMode: Text.WordWrap
        color: Theme.error_ink
        text: labs.errorMessage + (labs.errorAction ? " " + labs.errorAction : "")
    }

    // -- seguir donde lo dejaste
    Column {
        objectName: "recentBlock"
        visible: !root.searching && labs.recent.length > 0
        width: parent.width
        spacing: 10
        bottomPadding: 26
        Heading { text: "Seguir donde lo dejaste" }
        GridLayout {
            width: parent.width
            columns: root.columns
            columnSpacing: 12; rowSpacing: 12
            Repeater {
                model: labs.recent
                LinkCard {
                    id: recent
                    required property var modelData
                    route: modelData.route
                    text: modelData.name
                    Accessible.name: "Seguir con " + modelData.name + ", " + modelData.when
                    contentItem: RowLayout {
                        spacing: 12
                        IconTile { path: recent.modelData.icon }
                        ColumnLayout {
                            spacing: 0
                            AcText { Layout.fillWidth: true; text: recent.modelData.name; font.weight: Font.Medium; elide: Text.ElideRight }
                            AcText { Layout.fillWidth: true; text: recent.modelData.group; font.pixelSize: 12; color: Theme.tertiary; elide: Text.ElideRight }
                        }
                        AcText { text: recent.modelData.when; font.pixelSize: 12; color: Theme.tertiary }
                    }
                }
            }
            // huecos: con uno o dos recientes, las tarjetas no se estiran
            Repeater { model: Math.max(0, root.columns - labs.recent.length); Item { Layout.fillWidth: true; Layout.preferredWidth: 1 } }
        }
    }

    // -- para tus asignaturas
    Column {
        objectName: "subjectsBlock"
        visible: !root.searching && labs.subjects.length > 0
        width: parent.width
        spacing: 10
        bottomPadding: 26
        Heading { text: "Para tus asignaturas"; note: "las que cursas" }
        GridLayout {
            width: parent.width
            columns: root.subjectColumns
            columnSpacing: 12; rowSpacing: 12
            Repeater {
                model: labs.subjects
                Item {
                    id: subject
                    required property var modelData
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    Layout.preferredWidth: 1
                    implicitHeight: body.implicitHeight + 31
                    // borde superior de color que se afina en las esquinas, como en CSS
                    Rectangle { width: parent.width; height: 28; radius: 14; color: Theme.series[subject.modelData.series] }
                    CardBack { anchors.fill: parent; anchors.topMargin: 3 }
                    Column {
                        id: body
                        x: 16; y: 17
                        width: parent.width - 32
                        AcText { width: parent.width; bottomPadding: 6; text: subject.modelData.name; font.weight: Font.DemiBold; wrapMode: Text.WordWrap }
                        Repeater {
                            model: subject.modelData.links
                            AbstractButton {
                                id: tool
                                required property var modelData
                                width: body.width
                                height: 28
                                padding: 6
                                text: modelData.name
                                Accessible.name: modelData.name + ", " + modelData.where
                                onClicked: nav.go(modelData.route)
                                Keys.onReturnPressed: clicked()
                                HoverHandler { cursorShape: Qt.PointingHandCursor }
                                contentItem: RowLayout {
                                    spacing: 8
                                    AcIcon { size: 15; path: tool.modelData.icon; color: Theme.accent }
                                    AcText { id: toolName; Layout.fillWidth: true; text: tool.text; font.pixelSize: 13; font.weight: Font.Medium; elide: Text.ElideRight }
                                    // si no caben los dos, manda el nombre
                                    AcText { visible: toolName.implicitWidth + implicitWidth + 43 <= body.width; text: tool.modelData.where; font.pixelSize: 11; color: Theme.tertiary }
                                }
                                background: Rectangle {
                                    radius: 8
                                    color: tool.hovered ? Theme.ground : "transparent"
                                    border.width: tool.visualFocus ? 2 : 0
                                    border.color: Theme.accent
                                }
                            }
                        }
                        AcText { visible: subject.modelData.more > 0; padding: 4; leftPadding: 6; text: "+" + subject.modelData.more + " más"; font.pixelSize: 12; color: Theme.tertiary }
                        Row {
                            visible: subject.modelData.links.length === 0 || subject.modelData.assigned.length > 0
                            topPadding: 6; bottomPadding: 6
                            AcText { visible: subject.modelData.links.length === 0; text: "Sin herramientas asociadas · "; font.pixelSize: 12; color: Theme.tertiary }
                            AcLink {
                                size: 12
                                text: subject.modelData.links.length === 0 ? "asignar" : "cambiar"
                                Accessible.name: (subject.modelData.links.length === 0 ? "Asignar" : "Cambiar") + " herramientas a " + subject.modelData.name
                                onClicked: assign.start(subject.modelData.id, subject.modelData.name, subject.modelData.assigned)
                            }
                        }
                    }
                }
            }
            Repeater { model: Math.max(0, root.subjectColumns - labs.subjects.length); Item { Layout.fillWidth: true; Layout.preferredWidth: 1 } }
        }
    }

    // -- todos, o resultados
    Heading { text: root.searching ? "Resultados" : "Todos los laboratorios"; bottomPadding: 10 }
    AcText {
        objectName: "noResults"
        visible: root.searching && labs.tools.length === 0
        text: labs.busy ? "Buscando en las operaciones del motor…" : "Ninguna herramienta coincide."
        font.pixelSize: 13
        color: Theme.tertiary
    }
    GridLayout {
        width: parent.width
        columns: root.columns
        columnSpacing: 12; rowSpacing: 12
        Repeater {
            model: labs.tools
            LinkCard {
                id: lab
                required property var modelData
                route: modelData.route
                text: modelData.name
                Accessible.name: modelData.name
                Accessible.description: modelData.desc
                contentItem: Column {
                    spacing: 8
                    RowLayout {
                        width: parent.width
                        spacing: 10
                        IconTile { path: lab.modelData.icon }
                        ColumnLayout {
                            spacing: 0
                            AcText { Layout.fillWidth: true; text: lab.modelData.group; font.pixelSize: 12; color: Theme.tertiary; elide: Text.ElideRight }
                            AcText { Layout.fillWidth: true; text: lab.modelData.name; font.weight: Font.Medium; elide: Text.ElideRight }
                        }
                    }
                    AcText { width: parent.width; text: lab.modelData.desc; font.pixelSize: 12; color: Theme.tertiary; wrapMode: Text.WordWrap }
                    AcText { width: parent.width; visible: lab.modelData.match !== ""; text: "Coincide: " + lab.modelData.match; font.pixelSize: 12; color: Theme.accent_text; wrapMode: Text.WordWrap }
                }
            }
        }
        Repeater { model: Math.max(0, root.columns - labs.tools.length); Item { Layout.fillWidth: true; Layout.preferredWidth: 1 } }
    }

    Item { visible: !root.searching; width: 1; height: 18 }
    AbstractButton {
        id: examBanner
        objectName: "openExamSolver"
        visible: !root.searching
        width: parent.width
        leftPadding: 18; rightPadding: 18; topPadding: 14; bottomPadding: 14
        onClicked: nav.go("labs/exam")
        Keys.onReturnPressed: clicked()
        HoverHandler { cursorShape: Qt.PointingHandCursor }
        Accessible.name: "Resolver examen completo con apartados encadenados"
        background: CardBack { hot: examBanner.hovered; focused: examBanner.visualFocus }
        contentItem: RowLayout {
            spacing: 14
            IconTile { path: "M9 5H7a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V7a2 2 0 0 0-2-2h-2M9 5a2 2 0 0 1 2-2h2a2 2 0 0 1 2 2M9 12h6M9 16h4" }
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 2
                AcText { Layout.fillWidth: true; text: "Resolver examen completo (a, b, c…)"; font.pixelSize: 15; font.weight: Font.DemiBold; elide: Text.ElideRight }
                AcText { Layout.fillWidth: true; text: "Pega un enunciado entero: deduce cálculos previos, encadena apartados y muestra el paso a paso en los 6 laboratorios."; font.pixelSize: 12; color: Theme.secondary; wrapMode: Text.WordWrap }
            }
            AcText { text: "Abrir ›"; font.pixelSize: 13; font.weight: Font.Medium; color: Theme.accent }
        }
    }

    AssignTools { id: assign; onChosenTools: (id, tools) => labs.assign(id, tools) }
}
