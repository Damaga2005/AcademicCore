// SPDX-License-Identifier: MIT
// UI-16: cuaderno de errores. Datos de `notebook` (qml_errors.py); medidas de la maqueta (V.errors).
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

PageFlick {
    id: root
    readonly property bool roomy: width >= 760
    readonly property bool twoColumns: width >= 620
    readonly property bool threeColumns: width >= 1080

    Component.onCompleted: notebook.load()

    AcToast { id: toast }
    Connections { target: notebook; function onSaid(text) { toast.show(text) } }

    GridLayout {
        width: parent.width
        columns: root.roomy ? 2 : 1
        rowSpacing: 10; columnSpacing: 24
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 2
            AcText { Layout.fillWidth: true; text: "Cuaderno de errores"; font.pixelSize: 26; font.weight: Font.Bold; Accessible.role: Accessible.Heading; Accessible.name: text; wrapMode: Text.WordWrap }
            AcText { Layout.fillWidth: true; Layout.maximumWidth: 720; text: "Tus fallos corregidos, juntos: qué pusiste, qué era, en qué paso te separaste y cuándo repasarlo."; color: Theme.secondary; wrapMode: Text.WordWrap }
        }
        Row {
            Layout.alignment: root.roomy ? Qt.AlignRight | Qt.AlignBottom : Qt.AlignLeft
            spacing: 8
            AcButton { objectName: "toMastery"; text: "Dominio"; onClicked: nav.go("learn/mastery") }
            AcButton { objectName: "reviewToday"; text: "Repasar hoy · " + notebook.due; kind: "primary"; enabled: notebook.due > 0; onClicked: notebook.reviewToday() }
        }
    }
    Item { width: 1; height: 18 }

    AcCard {
        objectName: "empty"
        visible: notebook.total === 0
        width: parent.width
        AcText {
            width: parent.width; wrapMode: Text.WordWrap; color: Theme.secondary
            text: notebook.errorMessage !== "" ? notebook.errorMessage
                : "Todavía no hay fallos. Aquí aparecen solos cuando la app te corrige algo mal en Practicar o en los ejercicios de Circuitos, Lógica digital y Aeroespacial."
        }
        AcButton { text: "Ir a Practicar"; onClicked: nav.go("practice/exercises") }
    }

    GridLayout {
        visible: notebook.total > 0
        width: parent.width
        columns: root.roomy ? 4 : 2
        columnSpacing: 14; rowSpacing: 14
        Repeater {
            model: notebook.figures
            Item {
                id: figure
                required property var modelData
                objectName: "figure"
                Layout.fillWidth: true; Layout.preferredWidth: 1; Layout.fillHeight: true
                implicitHeight: values.implicitHeight + 36
                CardBack { anchors.fill: parent }
                Column {
                    id: values
                    x: 20; y: 18
                    width: parent.width - 40
                    AcText { width: parent.width; text: figure.modelData.label; font.pixelSize: 11; font.weight: Font.DemiBold; font.capitalization: Font.AllUppercase; font.letterSpacing: 0.55; color: Theme.tertiary; elide: Text.ElideRight }
                    AcText { text: figure.modelData.value; font.pixelSize: 28; font.weight: Font.DemiBold; topPadding: 4 }
                    AcText { width: parent.width; text: figure.modelData.note; font.pixelSize: 12; color: Theme.tertiary; wrapMode: Text.WordWrap }
                }
            }
        }
    }
    Item { visible: notebook.total > 0; width: 1; height: 18 }

    Flow {
        id: filters
        visible: notebook.total > 0
        width: parent.width
        spacing: 10
        OptionBox { objectName: "stateBox"; visible: root.width < 460; width: Math.min(230, filters.width); name: "Estado"; options: notebook.filters.map((f, i) => ({id: i, name: f})); value: notebook.filter; onChosen: id => notebook.setFilter(id) }
        AcSegmented { objectName: "stateFilter"; visible: root.width >= 460; controlled: true; model: notebook.filters; currentIndex: notebook.filter; onPicked: index => notebook.setFilter(index) }
        OptionBox { objectName: "subjectFilter"; width: Math.min(230, filters.width); name: "Asignatura"; options: notebook.subjects; value: notebook.subject; onChosen: id => notebook.setSubject(id) }
        OptionBox { objectName: "typeFilter"; width: Math.min(200, filters.width); name: "Tipo de error"; options: notebook.types; value: notebook.type; onChosen: id => notebook.setType(id) }
        AcText { objectName: "shown"; height: 34; verticalAlignment: Text.AlignVCenter; text: notebook.shownText; font.pixelSize: 12; color: Theme.tertiary }
    }
    Item { visible: notebook.total > 0; width: 1; height: 14 }

    GridLayout {
        id: body
        objectName: "body"
        visible: notebook.total > 0
        width: parent.width
        columns: root.threeColumns ? 3 : root.twoColumns ? 2 : 1
        columnSpacing: 18; rowSpacing: 18
        ErrorList {
            Layout.alignment: Qt.AlignTop
            Layout.fillWidth: true; Layout.minimumWidth: 0; Layout.preferredWidth: 100
            onPicked: if (!root.twoColumns) root.contentY = Math.min(detail.mapToItem(root.contentItem, 0, 0).y, root.contentHeight - root.height)
        }
        ErrorDetail {
            id: detail
            Layout.alignment: Qt.AlignTop
            Layout.fillWidth: true; Layout.minimumWidth: 0; Layout.preferredWidth: 130
        }
        GridLayout {
            Layout.alignment: Qt.AlignTop
            Layout.columnSpan: root.threeColumns || !root.twoColumns ? 1 : 2
            Layout.fillWidth: !root.threeColumns; Layout.preferredWidth: 270; Layout.minimumWidth: 0
            columns: root.twoColumns && !root.threeColumns ? 2 : 1
            columnSpacing: 18; rowSpacing: 18
            component Bars: AcCard {
                id: bars
                property string heading
                property var rows: []
                Layout.fillWidth: true; Layout.preferredWidth: 1; Layout.alignment: Qt.AlignTop
                AcText { width: parent.width; text: bars.heading; font.pixelSize: 11; font.weight: Font.DemiBold; font.capitalization: Font.AllUppercase; font.letterSpacing: 0.55; color: Theme.tertiary; Accessible.role: Accessible.Heading; Accessible.name: text }
                AcText { visible: bars.rows.length === 0; text: "Nada pendiente."; font.pixelSize: 13; color: Theme.tertiary }
                Repeater {
                    model: bars.rows
                    RowLayout {
                        id: bar
                        required property var modelData
                        objectName: "bar"
                        width: parent.width
                        spacing: 8
                        Accessible.role: Accessible.StaticText
                        Accessible.name: modelData.name + ": " + modelData.count
                        AcText { Layout.fillWidth: true; Layout.minimumWidth: 0; text: bar.modelData.name; font.pixelSize: 12; color: Theme.secondary; wrapMode: Text.WordWrap }
                        AcProgressBar { Layout.preferredWidth: 56; value: bar.modelData.share; Accessible.ignored: true }
                        AcText { Layout.preferredWidth: 14; text: bar.modelData.count; font.pixelSize: 12; font.weight: Font.DemiBold; horizontalAlignment: Text.AlignRight }
                    }
                }
            }
            Bars { heading: "Pendientes por tipo"; rows: notebook.byType }
            Bars { heading: "Pendientes por concepto"; rows: notebook.byConcept }
        }
    }

    Item { visible: notebook.oldText !== ""; width: 1; height: 18 }
    AcText { objectName: "old"; visible: text !== ""; width: parent.width; text: notebook.oldText; font.pixelSize: 12; color: Theme.tertiary; wrapMode: Text.WordWrap }
}
