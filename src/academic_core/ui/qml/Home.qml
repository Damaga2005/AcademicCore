// SPDX-License-Identifier: MIT
// UI-2: Inicio. Datos de `home` (qml_home.py); medidas de la maqueta (V.home).
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

PageFlick {
    id: root
    readonly property bool wide: width >= 1000
    readonly property bool pair: width >= 700
    function openCalendar(view, iso, setup) { agenda.prepare(view, iso, setup); nav.go("calendar") }

    Component.onCompleted: home.refresh()

    component IconTile: Rectangle {
        property alias path: icon.path
        property int side: 36
        implicitWidth: side; implicitHeight: side
        radius: side > 40 ? 12 : 10
        color: Theme.accent_soft
        AcIcon { id: icon; anchors.centerIn: parent; size: parent.side / 2; color: Theme.accent }
    }

    component HoverRow: AbstractButton {
        id: hover
        padding: 0; topPadding: 9 - Theme.row_cut; bottomPadding: topPadding
        Keys.onReturnPressed: clicked()
        HoverHandler { cursorShape: Qt.PointingHandCursor }
        background: Item {
            Rectangle { width: parent.width; height: 1; color: Theme.hairline }
            Rectangle { anchors { fill: parent; leftMargin: -8; rightMargin: -8; topMargin: 1 } radius: 8; color: hover.hovered ? Theme.ground : "transparent"; border.width: hover.visualFocus ? 2 : 0; border.color: Theme.accent }
        }
    }

    // -- saludo
    AcText { objectName: "greeting"; width: parent.width; text: home.greeting; font.pixelSize: 26; font.weight: Font.Bold; wrapMode: Text.Wrap; Accessible.role: Accessible.Heading; Accessible.name: text }
    Flow {
        width: parent.width
        topPadding: 2
        spacing: 12
        AcText { objectName: "summary"; width: Math.min(implicitWidth, parent.width); text: home.summary; color: Theme.secondary; wrapMode: Text.WordWrap }
        AcLink { objectName: "rename"; text: home.name === "" ? "Poner mi nombre" : "Cambiar el nombre"; size: 12; topPadding: 2; onClicked: rename.start() }
    }
    Item { width: 1; height: 16 }
    AcText {
        readonly property string trouble: home.errorMessage || home.month.errorMessage
        visible: trouble !== ""
        width: parent.width
        bottomPadding: 14
        wrapMode: Text.WordWrap
        color: Theme.error_ink
        text: trouble + (home.errorAction ? " " + home.errorAction : "")
    }

    // -- continuar
    GridLayout {
        objectName: "going"
        width: parent.width
        columns: root.pair && home.going.length > 1 ? 2 : 1
        columnSpacing: 18; rowSpacing: 12
        Repeater {
            model: home.going.length > 0 ? home.going
                 : [home.empty ? {key: "learn/subjects", title: "Crea tu primera asignatura", detail: "Con ella aparecen aquí sus entregas, sus exámenes y sus clases", go: "Añadir asignatura"}
                               : {key: "learn/subjects", title: "Nada que continuar todavía", detail: "Abre una asignatura, un archivo o un laboratorio y podrás seguir desde aquí", go: "Ver asignaturas"}]
            Item {
                id: going
                required property var modelData
                required property int index
                Layout.fillWidth: true
                Layout.preferredWidth: 1
                implicitHeight: line.implicitHeight + 28
                CardBack { anchors.fill: parent }
                GridLayout {
                    id: line
                    x: 16; y: 14
                    width: parent.width - 32
                    columns: width >= 330 ? 3 : 2
                    columnSpacing: 14; rowSpacing: 10
                    IconTile { side: 44; path: going.modelData.icon ?? nav.rail.find(r => r.key === "subjects").icon }
                    Column {
                        Layout.fillWidth: true
                        AcText { width: parent.width; text: going.modelData.title; font.pixelSize: 15; font.weight: Font.DemiBold; elide: Text.ElideRight }
                        AcText { width: parent.width; topPadding: 1; text: [going.modelData.detail, going.modelData.ago].filter(x => x).join(" · "); font.pixelSize: 12; color: Theme.tertiary; wrapMode: going.modelData.go ? Text.WordWrap : Text.NoWrap; elide: Text.ElideRight }
                    }
                    AcButton {
                        objectName: "continue"
                        Layout.columnSpan: line.columns === 2 ? 2 : 1
                        kind: going.index ? "normal" : "primary"
                        text: going.modelData.go ?? "Continuar →"
                        Accessible.name: going.modelData.go ?? "Continuar con " + going.modelData.title
                        onClicked: nav.go(going.modelData.key)
                    }
                }
            }
        }
    }
    Item { width: 1; height: 18 }

    GridLayout {
        width: parent.width
        columns: root.wide ? 2 : 1
        columnSpacing: 18; rowSpacing: 18

        // -- mes
        Item {
            objectName: "monthCard"
            Layout.fillWidth: true
            Layout.alignment: Qt.AlignTop
            implicitHeight: main.implicitHeight + 28
            CardBack { anchors.fill: parent }
            Column {
                id: main
                x: 18; y: 16
                width: parent.width - 36
                spacing: 12
                Flow {
                    id: bar
                    width: parent.width
                    spacing: 8
                    AcButton { objectName: "previous"; small: true; height: 32; text: "‹"; Accessible.name: "Mes anterior"; onClicked: home.moveMonth(-1) }
                    AcText { objectName: "monthTitle"; height: 32; verticalAlignment: Text.AlignVCenter; text: home.month.title; font.pixelSize: 17; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
                    AcButton { objectName: "next"; small: true; height: 32; text: "›"; Accessible.name: "Mes siguiente"; onClicked: home.moveMonth(1) }
                    AcButton { objectName: "today"; small: true; height: 32; kind: "ghost"; text: "Hoy"; enabled: !home.month.atToday; onClicked: home.moveMonth(0) }
                    AbstractButton {
                        id: course
                        objectName: "course"
                        height: 32
                        topPadding: 3; bottomPadding: 3
                        text: (home.course.text ?? "") + (home.course.ok ? " · Actualizar" : " · Poner")
                        Accessible.name: "Calendario académico: " + text
                        onClicked: root.openCalendar("month", "", 0)
                        Keys.onReturnPressed: clicked()
                        HoverHandler { cursorShape: Qt.PointingHandCursor }
                        background: Item { Rectangle { anchors { fill: parent; topMargin: 3; bottomMargin: 3 } radius: height / 2; color: Theme.ground; border.width: course.visualFocus ? 2 : Theme.contrast === "high" ? 1 : 0; border.color: course.visualFocus ? Theme.accent : Theme.hairline } }
                        leftPadding: 10; rightPadding: 10
                        contentItem: Row {
                            spacing: 6
                            Rectangle { anchors.verticalCenter: parent.verticalCenter; width: 7; height: 7; radius: 4; color: home.course.ok ? Theme.success_ink : Theme.warning_ink }
                            AcText { anchors.verticalCenter: parent.verticalCenter; text: bar.width < 260 ? (home.course.text ?? "").split(" · ").pop() : home.course.text ?? ""; font.pixelSize: 12; color: Theme.secondary }
                            AcText { anchors.verticalCenter: parent.verticalCenter; text: home.course.ok ? "Actualizar" : "Poner"; font.pixelSize: 12; font.weight: Font.DemiBold; color: Theme.accent_text }
                        }
                    }
                    Item {
                        readonly property real used: [...bar.children].filter(c => c !== this && c.visible).reduce((s, c) => s + c.width + 8, 0)
                        width: Math.max(0, bar.width - used - 1); height: 1
                    }
                    AcButton { objectName: "openCalendar"; small: true; height: 32; kind: "ghost"; text: "Abrir calendario →"; onClicked: root.openCalendar("month", "", -1) }
                }
                CalendarMonth { objectName: "month"; width: parent.width; source: home.month; plain: true; onDayPicked: iso => root.openCalendar("day", iso, -1) }
                Flow {
                    objectName: "legend"
                    width: parent.width
                    spacing: 14
                    Repeater {
                        model: home.legend
                        Row {
                            id: key
                            required property var modelData
                            spacing: 5
                            Rectangle { anchors.verticalCenter: parent.verticalCenter; width: 9; height: 9; radius: 3; color: Theme.series[key.modelData.series] }
                            AcText { width: Math.min(implicitWidth, main.width - 14); text: key.modelData.name; font.pixelSize: 11; color: Theme.secondary; elide: Text.ElideRight }
                        }
                    }
                    AcText { text: "★ examen"; font.pixelSize: 11; color: Theme.tertiary }
                    AcText { text: "<s>tachado</s> = hecho"; textFormat: Text.StyledText; font.pixelSize: 11; color: Theme.tertiary }
                    AcText { text: "● festivo"; font.pixelSize: 11; color: Theme.error_ink }
                    Row {
                        spacing: 4
                        AcTag { text: "A"; tone: "warn" }
                        AcTag { text: "B"; tone: "accent" }
                        AcText { text: "día A/B"; font.pixelSize: 11; color: Theme.tertiary }
                    }
                    Row { spacing: 4; AcTag { text: "NL"; tone: "ok" } AcText { text: "no lectivo"; font.pixelSize: 11; color: Theme.tertiary } }
                }
            }
        }

        // -- próximas y errores que tocan
        ColumnLayout {
            Layout.preferredWidth: root.wide ? 300 : root.width
            Layout.maximumWidth: root.wide ? 300 : root.width
            Layout.alignment: Qt.AlignTop
            spacing: 18
            AcCard {
                objectName: "upcomingCard"
                Layout.fillWidth: true
                RowLayout {
                    width: parent.width
                    AcText { Layout.fillWidth: true; text: "Próximas"; font.pixelSize: 15; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
                    AcPill { objectName: "pendingCount"; text: home.pending + (home.pending === 1 ? " pendiente" : " pendientes") }
                }
                AcText { objectName: "nothing"; visible: home.upcoming.length === 0; width: parent.width; wrapMode: Text.WordWrap; color: Theme.tertiary; text: "Nada pendiente. Las entregas y los exámenes que añadas aparecen aquí." }
                Column {
                    width: parent.width
                    Repeater {
                        model: home.upcoming
                        HoverRow {
                            id: row
                            required property var modelData
                            objectName: "upcomingRow"
                            width: parent.width
                            text: modelData.title
                            Accessible.name: modelData.day + ", " + text + ", " + modelData.note
                            onClicked: root.openCalendar("day", modelData.iso, -1)
                            readonly property color ink: modelData.kind === "activity" ? Theme.ink : modelData.kind === "no_lectivo" ? Theme.success_ink : Theme.error_ink
                            contentItem: RowLayout {
                                spacing: 12
                                AcPill { Layout.alignment: Qt.AlignTop; Layout.minimumWidth: 66; text: row.modelData.day; tone: row.modelData.tone }
                                Column {
                                    Layout.fillWidth: true
                                    AcText { width: parent.width; text: row.text; font.pixelSize: 13; font.weight: row.modelData.exam ? Font.Bold : Font.Medium; color: row.ink; wrapMode: Text.Wrap; maximumLineCount: 2; elide: Text.ElideRight }
                                    RowLayout {
                                        width: parent.width
                                        spacing: 5
                                        Rectangle { visible: row.modelData.series >= 0; Layout.preferredWidth: 7; Layout.preferredHeight: 7; radius: 2; color: Theme.series[Math.max(0, row.modelData.series)] }
                                        AcText { Layout.fillWidth: true; text: row.modelData.note; font.pixelSize: 12; color: Theme.tertiary; wrapMode: Text.WordWrap }
                                    }
                                }
                            }
                        }
                    }
                }
                AcLink { objectName: "seeAll"; text: "Ver todas →"; color: Theme.secondary; onClicked: root.openCalendar("list", "", -1) }
            }
            AcCard {
                objectName: "errorsDue"
                visible: home.errors > 0
                Layout.fillWidth: true
                AcText { width: parent.width; text: home.errors === 1 ? "1 error para repasar hoy" : home.errors + " errores para repasar hoy"; font.weight: Font.DemiBold; wrapMode: Text.WordWrap }
                AcLink { objectName: "review"; text: "Abrir el cuaderno de errores →"; onClicked: nav.go("errors") }
            }
        }

        // -- herramientas
        AcCard {
            Layout.fillWidth: true
            Layout.alignment: Qt.AlignTop
            title: "Herramientas"
            GridLayout {
                id: tools
                width: parent.width
                columns: width >= 700 ? 4 : width >= 260 ? 2 : 1
                columnSpacing: 14; rowSpacing: 14
                Repeater {
                    model: home.tools
                    AbstractButton {
                        id: tool
                        required property var modelData
                        objectName: "tool"
                        Layout.fillWidth: true
                        Layout.preferredWidth: 1
                        padding: 14
                        text: modelData.name
                        Accessible.name: text + (modelData.note ? ", " + modelData.note : "")
                        onClicked: nav.go(modelData.route)
                        Keys.onReturnPressed: clicked()
                        HoverHandler { cursorShape: Qt.PointingHandCursor }
                        background: Rectangle { radius: 12; color: Theme.ground; border.width: tool.visualFocus ? 2 : tool.hovered || Theme.contrast === "high" ? 1 : 0; border.color: tool.visualFocus || tool.hovered ? Theme.accent : Theme.hairline }
                        contentItem: Column {
                            IconTile { color: Theme.card; path: tool.modelData.icon }
                            AcText { width: parent.width; topPadding: 10; text: tool.text; font.weight: Font.DemiBold; elide: Text.ElideRight }
                            AcText { width: parent.width; text: tool.modelData.note || " "; font.pixelSize: 12; color: Theme.tertiary; elide: Text.ElideRight }
                        }
                    }
                }
            }
        }

        // -- reciente
        AcCard {
            Layout.preferredWidth: root.wide ? 300 : root.width
            Layout.maximumWidth: root.wide ? 300 : root.width
            Layout.alignment: Qt.AlignTop
            title: "Reciente"
            AcText { visible: home.recent.length === 0; width: parent.width; wrapMode: Text.WordWrap; color: Theme.tertiary; text: home.going.length ? "No hay nada más reciente." : "Aún no has abierto nada." }
            Column {
                width: parent.width
                Repeater {
                    model: home.recent
                    HoverRow {
                        id: recent
                        required property var modelData
                        objectName: "recentRow"
                        width: parent.width
                        text: modelData.title
                        Accessible.name: text + ", " + modelData.detail + ", " + modelData.ago
                        onClicked: nav.go(modelData.key)
                        contentItem: RowLayout {
                            spacing: 12
                            IconTile { side: 32; path: recent.modelData.icon }
                            Column {
                                Layout.fillWidth: true
                                AcText { width: parent.width; text: recent.text; font.pixelSize: 13; font.weight: Font.Medium; elide: Text.ElideRight }
                                AcText { width: parent.width; text: recent.modelData.detail; font.pixelSize: 12; color: Theme.tertiary; elide: Text.ElideRight }
                            }
                            AcText { text: recent.modelData.ago.replace("hace ", ""); font.pixelSize: 12; color: Theme.tertiary }
                        }
                    }
                }
            }
        }
    }
    AcText { width: parent.width; topPadding: 14; text: "Sin conexión · tus datos se quedan en este equipo"; font.pixelSize: 12; color: Theme.tertiary; wrapMode: Text.WordWrap }

    AcFormDialog {
        id: rename
        objectName: "renameDialog"
        function start() { called.put(); open() }
        width: Math.min(380, parent ? parent.width - 40 : 380)
        title: "¿Cómo te llamas?"
        error: home.formError
        property string typed: home.name
        onOpened: { typed = home.name; called.nextItemInFocusChain().forceActiveFocus() }
        save: function() { home.setName(typed); return home.formError === "" }
        LiveField { id: called; objectName: "nameField"; width: parent.width; name: "Tu nombre"; value: home.name; placeholderText: "Solo para el saludo; vacío, sin nombre"; onTyped: text => rename.typed = text }
    }
}
