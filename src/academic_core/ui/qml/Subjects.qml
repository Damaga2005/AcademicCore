// SPDX-License-Identifier: MIT
// UI-4: portada de asignaturas. Datos de `plan` (qml_subjects.py); medidas de la maqueta (V.subjects).
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

PageFlick {
    id: root
    readonly property int cardColumns: width >= 1000 ? 4 : width >= 760 ? 3 : width >= 500 ? 2 : 1
    readonly property int boardColumns: width >= 620 ? 2 : 1
    readonly property var tones: ({ok: Theme.success_ink, accent: Theme.accent, bad: Theme.error_ink, mute: Theme.border_control})

    Component.onCompleted: plan.refresh()

    component Heading: Flow {
        width: parent.width
        property string text
        property string note
        spacing: 10
        AcText { id: title; text: parent.text; font.pixelSize: 15; font.weight: Font.Bold; Accessible.role: Accessible.Heading; Accessible.name: text }
        AcText { text: parent.note; width: Math.min(implicitWidth, parent.width); topPadding: 3; font.pixelSize: 12; color: Theme.tertiary; wrapMode: Text.WordWrap }
    }

    component Figure: Column {
        property string value
        property string of
        property string label
        Row {
            anchors.right: parent.right
            AcText { id: big; text: value; font.pixelSize: 18; font.weight: Font.Bold }
            AcText { visible: of !== ""; anchors.baseline: big.baseline; text: "/" + of; font.pixelSize: 12; color: Theme.tertiary }
        }
        AcText { anchors.right: parent.right; text: label; font.pixelSize: 12; color: Theme.tertiary }
    }

    // fila del tablero
    component SubjectRow: AbstractButton {
        id: line
        required property var modelData
        width: parent.width
        height: 32 - Theme.row_cut
        leftPadding: 10; rightPadding: 10
        text: modelData.name
        Accessible.name: modelData.name + ", " + modelData.state + ", " + modelData.ects + " ECTS" + (modelData.grade !== "—" ? ", nota " + modelData.grade : "")
        onClicked: nav.openSubject(modelData.id)
        Keys.onReturnPressed: clicked()
        HoverHandler { cursorShape: Qt.PointingHandCursor }
        ToolTip.visible: hovered && name.truncated
        ToolTip.delay: 500
        ToolTip.text: text
        contentItem: RowLayout {
            spacing: 10
            Rectangle { width: 7; height: 7; radius: 3.5; color: root.tones[line.modelData.tone] }
            AcText { id: name; Layout.fillWidth: true; text: line.text; font.pixelSize: 13; elide: Text.ElideRight }
            AcText { Layout.preferredWidth: 24; horizontalAlignment: Text.AlignRight; text: line.modelData.ects; font.pixelSize: 12; color: Theme.tertiary }
            AcText { Layout.preferredWidth: 56; horizontalAlignment: Text.AlignRight; text: line.modelData.side; font.pixelSize: 12; font.weight: line.modelData.tone === "accent" ? Font.Medium : Font.DemiBold; color: line.modelData.tone === "accent" ? Theme.accent_text : root.tones[line.modelData.tone] }
        }
        background: Rectangle { radius: 8; color: line.hovered ? Theme.ground : "transparent"; border.width: line.visualFocus ? 2 : 0; border.color: Theme.accent }
    }

    component Cell: AcText {
        required property int fixed
        visible: fixed > 0
        Layout.preferredWidth: fixed
        color: Theme.secondary
        elide: Text.ElideRight
    }

    // -- título
    RowLayout {
        width: parent.width
        ColumnLayout {
            spacing: 2
            AcText { Layout.fillWidth: true; text: "Asignaturas"; font.pixelSize: 26; font.weight: Font.Bold; Accessible.role: Accessible.Heading; Accessible.name: text }
            AcText { Layout.fillWidth: true; text: nav.course; color: Theme.secondary; elide: Text.ElideRight }
        }
        AcButton { objectName: "newSubject"; Layout.alignment: Qt.AlignBottom; text: "Nueva asignatura"; onClicked: form.start({}) }
    }
    Item { width: 1; height: 16 }

    AcText {
        visible: plan.errorMessage !== ""
        width: parent.width
        bottomPadding: 14
        wrapMode: Text.WordWrap
        color: Theme.error_ink
        text: plan.errorMessage + (plan.errorAction ? " " + plan.errorAction : "")
    }

    Item {
        objectName: "emptyPlan"
        visible: plan.count === 0 && plan.errorMessage === ""
        width: parent.width
        height: 150
        CardBack { anchors.fill: parent }
        Column {
            anchors.centerIn: parent
            spacing: 12
            AcText { anchors.horizontalCenter: parent.horizontalCenter; text: "Aún no hay asignaturas"; font.weight: Font.DemiBold }
            AcButton { anchors.horizontalCenter: parent.horizontalCenter; text: "Crear la primera"; kind: "primary"; onClicked: form.start({}) }
        }
    }

    // -- avance
    Item {
        objectName: "progressCard"
        visible: plan.count > 0
        width: parent.width
        height: visible ? progress.implicitHeight + 32 : 0
        CardBack { anchors.fill: parent }
        GridLayout {
            id: progress
            x: 22; y: 16
            width: parent.width - 44
            columns: root.width >= 620 ? 4 : 3
            columnSpacing: root.width >= 460 ? 36 : 14; rowSpacing: 14
            ColumnLayout {
                Layout.columnSpan: root.width >= 620 ? 1 : 3
                Layout.fillWidth: true
                spacing: 8
                RowLayout {
                    spacing: 8
                    AcText { id: done; text: plan.summary.done ?? ""; font.pixelSize: 22; font.weight: Font.Bold }
                    AcText { Layout.alignment: Qt.AlignBaseline; text: plan.summary.total ? "de " + plan.summary.total + " ECTS · " + plan.summary.percent + " %" : "ECTS superados"; color: Theme.tertiary }
                    AcLink { objectName: "setTotal"; Layout.alignment: Qt.AlignBaseline; size: 12; text: plan.summary.total ? "cambiar" : "indicar los ECTS del título"; Accessible.name: "Indicar los ECTS del título"; onClicked: total.start() }
                }
                Rectangle {
                    visible: (plan.summary.total ?? "") !== ""
                    Layout.fillWidth: true
                    height: 8; radius: 4
                    color: Theme.ground
                    border.width: Theme.contrast === "high" ? 1 : 0
                    border.color: Theme.hairline
                    Rectangle { width: parent.width * (plan.summary.doneShare ?? 0); height: 8; radius: 4; color: Theme.success_ink }
                    Rectangle { x: parent.width * (plan.summary.doneShare ?? 0); width: parent.width * (plan.summary.currentShare ?? 0); height: 8; color: Theme.accent }
                }
            }
            Figure { value: plan.summary.current ?? ""; label: "ECTS en curso" }
            Figure { value: plan.summary.optional ?? ""; of: plan.summary.optionalTotal ?? ""; label: "optativas" }
            Figure { value: plan.summary.mean ?? ""; label: "media" }
        }
    }
    Item { width: 1; height: plan.count > 0 ? 18 : 0 }

    // -- cursando ahora
    Column {
        objectName: "currentBlock"
        visible: plan.current.length > 0
        width: parent.width
        spacing: 10
        bottomPadding: 28
        Heading { text: "Cursando ahora"; note: plan.currentNote }
        GridLayout {
            width: parent.width
            columns: root.cardColumns
            columnSpacing: 12; rowSpacing: 12
            Repeater {
                model: plan.current
                AbstractButton {
                    id: card
                    required property var modelData
                    objectName: "currentCard"
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    Layout.preferredWidth: 1
                    leftPadding: 18; rightPadding: 18; topPadding: 15; bottomPadding: 15
                    text: modelData.name
                    Accessible.name: modelData.name + ", " + modelData.due + ", " + modelData.topics
                    onClicked: nav.openSubject(modelData.id)
                    Keys.onReturnPressed: clicked()
                    HoverHandler { cursorShape: Qt.PointingHandCursor }
                    background: CardBack { hot: card.hovered; focused: card.visualFocus }
                    contentItem: Column {
                        Row {
                            spacing: 6
                            Rectangle {
                                visible: card.modelData.quarter !== ""
                                width: q.implicitWidth + 12; height: q.implicitHeight + 2; radius: 5
                                color: Theme.ground
                                AcText { id: q; anchors.centerIn: parent; text: card.modelData.quarter; font.pixelSize: 12; font.weight: Font.Bold; color: Theme.secondary }
                            }
                            AcText { text: card.modelData.meta; font.pixelSize: 12; color: Theme.tertiary }
                        }
                        AcText {
                            width: parent.width
                            topPadding: 6; bottomPadding: 12
                            height: Math.max(implicitHeight, 56)
                            text: card.text; font.pixelSize: 14; font.weight: Font.DemiBold
                            wrapMode: Text.WordWrap; maximumLineCount: 3; elide: Text.ElideRight
                        }
                        AcProgressBar { width: parent.width; height: 5; value: card.modelData.share; Accessible.name: "Temas que llevas" }
                        RowLayout {
                            width: parent.width
                            height: 28
                            AcText { Layout.fillWidth: true; text: card.modelData.due; font.pixelSize: 12; color: card.modelData.busy ? Theme.ink : Theme.tertiary; elide: Text.ElideRight }
                            AcText { text: card.modelData.topics; font.pixelSize: 12; color: Theme.tertiary }
                        }
                        Rectangle { width: parent.width; height: 1; color: Theme.hairline }
                        AcLink { topPadding: 10; size: 12; text: "Biblioteca · " + card.modelData.docs; Accessible.name: "Biblioteca de " + card.text + ", " + card.modelData.docs + " documentos"; onClicked: nav.go("library:" + card.modelData.id) }
                    }
                }
            }
            Repeater { model: Math.max(0, root.cardColumns - plan.current.length); Item { Layout.fillWidth: true; Layout.preferredWidth: 1 } }
        }
    }

    // -- plan de estudios
    Column {
        objectName: "planBlock"
        visible: plan.count > 0
        width: parent.width
        spacing: 10
        Heading { text: "Plan de estudios"; note: plan.planNote }
        Flow {
            id: bar
            width: parent.width
            spacing: 8
            bottomPadding: 6
            TextField {
                id: search
                objectName: "planSearch"
                width: 180; height: 32
                leftPadding: 12
                text: plan.text
                placeholderText: "Buscar…"
                placeholderTextColor: Theme.tertiary
                color: Theme.ink
                selectionColor: Theme.accent_soft
                selectedTextColor: Theme.ink
                font.family: Theme.font
                font.pixelSize: 13
                Accessible.name: "Buscar en el plan de estudios"
                onTextEdited: plan.search(text)
                Keys.onEscapePressed: { clear(); plan.search("") }
                background: Rectangle { radius: 16; color: Theme.card; border.width: search.activeFocus ? 2 : 1; border.color: search.activeFocus ? Theme.accent : Theme.border_control }
            }
            Repeater {
                model: plan.filters
                AbstractButton {
                    id: chip
                    required property var modelData
                    readonly property bool on: modelData.summary !== ""
                    objectName: "filter_" + modelData.key
                    height: 32
                    leftPadding: 12; rightPadding: 12
                    text: on ? modelData.title + ": " + modelData.summary : modelData.title
                    onClicked: options.show(modelData, chip)
                    Keys.onReturnPressed: clicked()
                    HoverHandler { cursorShape: Qt.PointingHandCursor }
                    contentItem: AcText { text: chip.text + " ▾"; font.pixelSize: 13; color: chip.on ? Theme.accent_text : Theme.secondary; verticalAlignment: Text.AlignVCenter }
                    background: Rectangle { radius: 16; color: chip.on ? Theme.accent_soft : Theme.card; border.width: chip.visualFocus ? 2 : 1; border.color: chip.visualFocus || chip.on ? Theme.accent : Theme.hairline }
                }
            }
            AcButton { objectName: "clearFilters"; visible: plan.filtered; height: 32; kind: "ghost"; small: true; text: "Limpiar"; onClicked: plan.clearFilters() }
            Item {  // separa a la derecha cuando cabe
                readonly property real used: 180 + 8 + [...bar.children].filter(c => c.objectName.startsWith("filter_")).reduce((s, c) => s + c.width + 8, 0) + (plan.filtered ? 70 : 0)
                visible: used + tools.width + 16 < bar.width
                width: bar.width - used - tools.width - 9; height: 1
            }
            Flow {
                id: tools
                width: Math.min(bar.width, (plan.view === "board" ? 136 : 0) + 152 + views.implicitWidth)
                spacing: 8
                AcComboBox {
                    objectName: "groupBox"
                    visible: plan.view === "board"
                    width: 128; height: 32
                    model: plan.groups.map(g => g.name)
                    currentIndex: plan.groups.findIndex(g => g.on)
                    Accessible.name: "Agrupar"
                    onActivated: index => plan.setGroup(plan.groups[index].id)
                }
                AcComboBox {
                    objectName: "sortBox"
                    width: 144; height: 32
                    model: plan.sorts.map(g => g.name)
                    currentIndex: plan.sorts.findIndex(g => g.on)
                    Accessible.name: "Ordenar"
                    onActivated: index => plan.setSort(plan.sorts[index].id)
                }
                AcSegmented { id: views; objectName: "viewSwitch"; controlled: true; model: ["Tablero", "Tabla"]; currentIndex: plan.view === "table" ? 1 : 0; onPicked: index => plan.setView(index ? "table" : "board") }
            }
        }

        Item {
            objectName: "noMatches"
            visible: plan.shownCount === 0
            width: parent.width; height: 100
            CardBack { anchors.fill: parent }
            Row {
                anchors.centerIn: parent
                spacing: 8
                AcText { anchors.verticalCenter: parent.verticalCenter; text: "Ninguna asignatura cumple los filtros."; color: Theme.tertiary }
                AcButton { kind: "ghost"; small: true; text: "Quitar filtros"; onClicked: plan.clearFilters() }
            }
        }

        Repeater {
            model: plan.sections
            Column {
                id: section
                required property var modelData
                width: parent.width
                spacing: 8
                bottomPadding: 16
                Heading { text: section.modelData.title; note: section.modelData.note }
                GridLayout {
                    width: parent.width
                    columns: root.boardColumns
                    columnSpacing: 14; rowSpacing: 14
                    Repeater {
                        model: section.modelData.columns
                        Item {
                            id: column
                            required property var modelData
                            property bool opened: modelData.open
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            Layout.preferredWidth: 1
                            implicitHeight: list.implicitHeight + 16
                            CardBack { anchors.fill: parent; radius: 12 }
                            Column {
                                id: list
                                x: 6; y: 8
                                width: parent.width - 12
                                Row {
                                    visible: column.modelData.title !== ""
                                    leftPadding: 10; topPadding: 4; bottomPadding: 4
                                    spacing: 6
                                    AcText { id: quarter; text: column.modelData.title; font.pixelSize: 12; font.weight: Font.Bold; color: Theme.secondary }
                                    AcText { anchors.baseline: quarter.baseline; text: column.modelData.note; font.pixelSize: 10; color: Theme.tertiary }
                                }
                                Repeater { model: column.modelData.rows; SubjectRow {} }
                                AcText { visible: column.modelData.rows.length + column.modelData.options.length === 0; padding: 10; text: plan.filtered ? "Nada con estos filtros" : "Sin asignaturas"; font.pixelSize: 12; color: Theme.tertiary }
                                Rectangle { visible: column.modelData.options.length > 0; width: parent.width; height: 1; color: Theme.hairline }
                                AcLink { visible: column.modelData.options.length > 0; padding: 10; size: 12; color: Theme.tertiary; text: (column.opened ? "− " : "+ ") + column.modelData.optionsLabel; onClicked: column.opened = !column.opened }
                                Repeater { model: column.opened ? column.modelData.options : []; SubjectRow {} }
                            }
                        }
                    }
                }
            }
        }

        // -- tabla
        Item {
            objectName: "planTable"
            visible: plan.view === "table" && plan.shownCount > 0
            width: parent.width
            height: visible ? table.implicitHeight : 0
            readonly property var widths: root.width >= 760 ? [90, 0, 110, 110, 70, 120, 70] : root.width >= 520 ? [0, 0, 90, 0, 60, 110, 60] : [0, 0, 0, 0, 0, 100, 40]
            CardBack { anchors.fill: parent }
            Column {
                id: table
                width: parent.width
                Rectangle {
                    x: 1; y: 1; width: parent.width - 2; height: 34
                    topLeftRadius: 13; topRightRadius: 13
                    color: Theme.card_header
                    RowLayout {
                        anchors.fill: parent
                        anchors.leftMargin: 16; anchors.rightMargin: 16
                        spacing: 12
                        Repeater {
                            model: [["Código", ""], ["Asignatura", "nombre"], ["Curso · Q", "plan"], ["Tipo", ""], ["ECTS", "ects"], ["Estado", "estado"], ["Nota", "nota"]]
                            AbstractButton {
                                id: th
                                required property var modelData
                                required property int index
                                readonly property int fixed: table.parent.widths[index]
                                readonly property bool toRight: index === 4 || index === 6
                                visible: index === 1 || fixed > 0
                                Layout.fillWidth: index === 1
                                Layout.preferredWidth: index === 1 ? 1 : fixed
                                enabled: modelData[1] !== ""
                                text: modelData[0]
                                Accessible.name: enabled ? "Ordenar por " + text : text
                                onClicked: plan.setSort(modelData[1])
                                Keys.onReturnPressed: clicked()
                                contentItem: AcText { horizontalAlignment: th.toRight ? Text.AlignRight : Text.AlignLeft; text: th.text.toUpperCase() + (th.enabled && plan.sort === th.modelData[1] ? " ↓" : ""); font.pixelSize: 11; font.weight: Font.DemiBold; font.underline: th.visualFocus; color: th.enabled && plan.sort === th.modelData[1] ? Theme.ink : Theme.tertiary }
                            }
                        }
                    }
                }
                Repeater {
                    model: plan.table
                    AbstractButton {
                        id: tr
                        required property var modelData
                        objectName: "tableRow"
                        width: table.width
                        height: 44 - 2 * Theme.row_cut
                        text: modelData.name
                        Accessible.name: modelData.name + ", " + modelData.state
                        onClicked: nav.openSubject(modelData.id)
                        Keys.onReturnPressed: clicked()
                        HoverHandler { cursorShape: Qt.PointingHandCursor }
                        background: Item {
                            Rectangle { width: parent.width; height: 1; color: Theme.hairline }
                            Rectangle { anchors.fill: parent; anchors.margins: 2; radius: 8; color: tr.hovered ? Theme.ground : "transparent"; border.width: tr.visualFocus ? 2 : 0; border.color: Theme.accent }
                        }
                        contentItem: RowLayout {
                            spacing: 12
                            Cell { fixed: table.parent.widths[0]; text: tr.modelData.code; font.pixelSize: 13; color: Theme.tertiary }
                            AcText { Layout.fillWidth: true; Layout.preferredWidth: 1; text: tr.text; font.weight: Font.Medium; elide: Text.ElideRight }
                            Cell { fixed: table.parent.widths[2]; text: tr.modelData.place }
                            Cell { fixed: table.parent.widths[3]; text: tr.modelData.kind }
                            Cell { fixed: table.parent.widths[4]; text: tr.modelData.ects; horizontalAlignment: Text.AlignRight }
                            Item { Layout.preferredWidth: table.parent.widths[5]; implicitHeight: pill.implicitHeight; AcPill { id: pill; text: tr.modelData.state; tone: tr.modelData.tone } }
                            Cell { fixed: table.parent.widths[6]; text: tr.modelData.grade; color: Theme.ink; font.weight: Font.Bold; horizontalAlignment: Text.AlignRight }
                        }
                        leftPadding: 16; rightPadding: 16
                    }
                }
            }
        }
    }

    // el menú vive fuera de las pastillas: al filtrar se rehacen y se cerraría
    Popup {
        id: options
        objectName: "filterPopup"
        property string key
        readonly property var entries: plan.filters.find(f => f.key === key)?.options ?? []
        function show(filter, chip) {
            key = filter.key
            var at = chip.mapToItem(root.contentItem, 0, chip.height + 4)
            x = Math.min(at.x, root.width - width)
            y = at.y
            open()
        }
        width: 210
        padding: 6
        focus: true
        onOpened: contentItem.nextItemInFocusChain().forceActiveFocus(Qt.TabFocusReason)
        background: Rectangle { radius: 12; color: Theme.popover; border.color: Theme.hairline }
        contentItem: Column {
            Repeater {
                model: options.entries.length
                AcCheckBox {
                    id: choice
                    required property int index
                    readonly property var entry: options.entries[index] ?? ({})
                    width: 198; height: 30
                    leftPadding: 6
                    text: entry.label ?? ""
                    checked: entry.on ?? false
                    onToggled: { plan.toggle(options.key, entry.value); checked = Qt.binding(() => entry.on ?? false) }
                    AcText { anchors { right: parent.right; rightMargin: 8; verticalCenter: parent.verticalCenter } text: choice.entry.count ?? ""; font.pixelSize: 11; color: Theme.tertiary }
                }
            }
        }
    }

    AcFormDialog {
        id: total
        objectName: "totalDialog"
        function start() { plan.clearFormError(); credits.text = plan.summary.total ?? ""; open(); credits.focusInput() }
        title: "Créditos del título"
        error: plan.formError
        save: function() { return plan.setTotal(credits.text) }
        AcText { width: parent.width; text: "El total de ECTS del plan (240 en la mayoría de los grados). Sirve para el porcentaje y para saber cuántas optativas faltan."; color: Theme.secondary; wrapMode: Text.WordWrap }
        AcField { id: credits; objectName: "totalCredits"; width: parent.width; label: "ECTS del título" }
    }

    SubjectForm {
        id: form
        source: plan
        saveText: "Crear"
        save: function() {
            var id = plan.create(values())
            if (id === "") return false
            nav.openSubject(id)
            return true
        }
    }
}
