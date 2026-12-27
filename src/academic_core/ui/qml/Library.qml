// SPDX-License-Identifier: MIT
// UI-5: Biblioteca. Datos de `shelf` (qml_library.py); medidas de la maqueta (V.library, libView).
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

PageFlick {
    id: root
    readonly property string place: nav.current
    readonly property bool wide: width >= 860

    Component.onCompleted: shelf.load()
    onPlaceChanged: contentY = 0

    AcToast { id: toast }
    Connections { target: shelf; function onSaid(text) { toast.show(text) } }

    component Heading: Row {
        property string text
        property int series: -1
        spacing: 10
        Rectangle { visible: parent.series >= 0; anchors.verticalCenter: parent.verticalCenter; width: 12; height: 12; radius: 6; color: Theme.series[Math.max(0, parent.series)] }
        AcText { width: Math.min(implicitWidth, parent.width - (parent.series >= 0 ? 22 : 0)); text: parent.text; font.pixelSize: 26; font.weight: Font.Bold; wrapMode: Text.WordWrap; Accessible.role: Accessible.Heading; Accessible.name: text }
    }
    component Part: RowLayout {
        property string text
        property string note
        width: parent.width
        spacing: 10
        AcText { text: parent.text; font.pixelSize: 15; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
        AcText { Layout.fillWidth: true; text: parent.note; font.pixelSize: 12; color: Theme.tertiary; elide: Text.ElideRight }
    }
    component Tile: AbstractButton {
        id: tile
        objectName: "tile"
        Layout.fillWidth: true; Layout.preferredWidth: 1; Layout.fillHeight: true
        leftPadding: 18; rightPadding: 18; topPadding: 15; bottomPadding: 15
        Accessible.name: text
        Keys.onReturnPressed: clicked()
        HoverHandler { cursorShape: Qt.PointingHandCursor }
        background: CardBack { hot: tile.hovered; focused: tile.visualFocus }
    }

    GridLayout {
        width: parent.width
        columns: root.wide ? 2 : 1
        rowSpacing: 10; columnSpacing: 24
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 4
            Heading { Layout.fillWidth: true; text: root.place === "library/subject" ? shelf.subject.name ?? "Elige una asignatura" : nav.title; series: root.place === "library/subject" ? shelf.subject.series ?? -1 : -1 }
            AcText {
                Layout.fillWidth: true
                visible: text !== ""
                text: root.place === "library/subject" ? shelf.subject.line ?? "" : root.place === "library/year" ? "Todas sus asignaturas, con sus archivos" : root.place === "library/saved" ? "Lo que más usas, a mano" : ""
                font.pixelSize: 12; color: Theme.tertiary; wrapMode: Text.WordWrap
            }
            AcLink { objectName: "toSheet"; visible: root.place === "library/subject" && shelf.subject.id !== undefined; size: 12; text: "Ficha de la asignatura ›"; onClicked: nav.openSubject(shelf.subject.id) }
            Row {
                objectName: "folderColorPicker"
                visible: root.place === "library/subject" && shelf.subject.id !== undefined
                spacing: 6
                AcText { anchors.verticalCenter: parent.verticalCenter; text: "Color de carpeta:"; font.pixelSize: 12; color: Theme.tertiary }
                Repeater {
                    model: ["#2563eb", "#059669", "#d97706", "#dc2626", "#7c3aed", "#0891b2", "#db2777", "#475569"]
                    AbstractButton {
                        id: swatch
                        required property string modelData
                        width: 18; height: 18
                        Accessible.name: "Color de carpeta " + modelData
                        onClicked: shelf.setFolderColor(shelf.subject.id, modelData)
                        HoverHandler { cursorShape: Qt.PointingHandCursor }
                        background: Rectangle {
                            radius: 9
                            color: swatch.modelData
                            border.width: swatch.hovered || swatch.visualFocus ? 2 : 1
                            border.color: swatch.hovered || swatch.visualFocus ? Theme.ink : Theme.hairline
                        }
                    }
                }
            }
        }
        AcButton { objectName: "import"; visible: root.place !== "library/saved"; Layout.alignment: root.wide ? Qt.AlignRight | Qt.AlignTop : Qt.AlignLeft; kind: "primary"; text: root.place === "library/subject" ? "Importar" : "Importar archivos"; enabled: shelf.subjects.length > 0; onClicked: shelf.startImport() }
    }
    Item { width: 1; height: 16 }

    LibrarySearch { visible: root.place === "learn/library" || root.place === "library/subject"; width: parent.width }

    // -- portada
    Column {
        visible: root.place === "learn/library"
        width: parent.width
        spacing: 10
        AcCard {
            objectName: "noSubjects"
            visible: shelf.subjects.length === 0
            width: parent.width
            AcText { width: parent.width; text: shelf.errorMessage !== "" ? shelf.errorMessage : "La Biblioteca guarda los archivos por asignatura. Añade antes una en Asignaturas."; color: Theme.secondary; wrapMode: Text.WordWrap }
            AcButton { text: "Ir a Asignaturas"; onClicked: nav.go("learn/subjects") }
        }
        Part { visible: shelf.studying.length > 0; text: "Cursando"; note: shelf.studying.length + (shelf.studying.length === 1 ? " asignatura" : " asignaturas") + ". Suelta archivos en una carpeta para guardarlos." }
        Flow {
            width: parent.width
            spacing: 28; leftPadding: 14; rightPadding: 14            // lo que sobresale el abanico
            Repeater {
                model: shelf.studying.length              // por posición: al guardar no se rehacen, y se ve el visto
                AcFolderCard {
                    id: mine
                    required property int index
                    readonly property var modelData: shelf.studying[index] ?? ({id: "", name: "", note: ""})
                    objectName: "studying"
                    z: open ? 1 : 0
                    text: modelData.name
                    note: modelData.note
                    sheets: shelf.sheets[modelData.id] ?? []
                    dye: shelf.dyes[modelData.id]
                    takesFiles: !shelf.busy
                    taking: shelf.busy && shelf.dropTarget === modelData.id
                    onFilesDropped: urls => shelf.dropInto(modelData.id, urls)
                    onClicked: nav.go("library:" + modelData.id)
                    Connections { target: shelf; function onReceived(id) { if (id === mine.modelData.id) mine.confirm() } }
                }
            }
        }
        Item { visible: shelf.years.length > 0; width: 1; height: 8 }
        Part { visible: shelf.years.length > 0; text: "Toda la carrera"; note: "por curso" }
        GridLayout {
            width: parent.width
            columns: root.width >= 1000 ? 4 : root.width >= 620 ? 2 : 1
            columnSpacing: 12; rowSpacing: 12
            Repeater {
                model: shelf.years
                Tile {
                    id: year
                    required property var modelData
                    objectName: "year"
                    text: modelData.name + ", " + modelData.note
                    onClicked: nav.go("year:" + modelData.year)
                    contentItem: ColumnLayout {
                        spacing: 5
                        AcText { Layout.fillWidth: true; text: year.modelData.name; font.pixelSize: 15; font.weight: Font.DemiBold }
                        AcText { Layout.fillWidth: true; text: year.modelData.note; font.pixelSize: 12; color: Theme.tertiary; wrapMode: Text.WordWrap }
                        AcText { Layout.fillWidth: true; text: year.modelData.states; font.pixelSize: 12; color: Theme.tertiary; wrapMode: Text.WordWrap }
                    }
                }
            }
        }
    }

    // -- un curso
    Column {
        visible: root.place === "library/year"
        width: parent.width
        spacing: 8
        Repeater {
            model: root.place === "library/year" ? shelf.yearGroups : []
            Column {
                id: quarter
                required property var modelData
                width: parent.width
                spacing: 8
                Part { text: quarter.modelData.name; note: quarter.modelData.rows.length }
                Item {
                    width: parent.width
                    height: rows.implicitHeight + 8
                    CardBack { anchors.fill: parent }
                    Column {
                        id: rows
                        y: 4
                        width: parent.width
                        Repeater {
                            model: quarter.modelData.rows
                            AbstractButton {
                                id: line
                                required property var modelData
                                required property int index
                                objectName: "yearRow"
                                width: rows.width
                                leftPadding: 18; rightPadding: 18; topPadding: 11 - Theme.row_cut; bottomPadding: topPadding
                                text: modelData.name
                                Accessible.name: modelData.name + ", " + modelData.state + ", " + modelData.counts.map(c => c.n + " " + c.name).join(", ")
                                onClicked: nav.go("library:" + modelData.id)
                                Keys.onReturnPressed: clicked()
                                HoverHandler { cursorShape: Qt.PointingHandCursor }
                                contentItem: RowLayout {
                                    spacing: 12
                                    Rectangle { width: 8; height: 8; radius: 4; color: Theme.series[line.modelData.series] }
                                    AcText { Layout.fillWidth: true; Layout.minimumWidth: 0; text: line.text; elide: Text.ElideRight }
                                    AcPill { text: line.modelData.state; tone: line.modelData.tone }
                                    Repeater { model: root.width >= 760 ? line.modelData.counts : []; AcText { required property var modelData; Layout.preferredWidth: 88; horizontalAlignment: Text.AlignRight; text: modelData.n + " " + modelData.name; font.pixelSize: 12; color: Theme.secondary } }
                                    AcText { text: "›"; color: Theme.tertiary }
                                }
                                background: Rectangle {
                                    color: line.hovered ? Theme.ground : "transparent"
                                    border.width: line.visualFocus ? 2 : 0; border.color: Theme.accent
                                    Rectangle { visible: line.index > 0; width: parent.width; height: 1; color: Theme.hairline }
                                }
                            }
                        }
                    }
                }
                Item { width: 1; height: 6 }
            }
        }
    }

    // -- favoritos
    AcText { objectName: "noSaved"; visible: root.place === "library/saved" && shelf.saved.length === 0; width: parent.width; text: "Aún no hay favoritos. Ábrelos o elígelos en su asignatura y pulsa ☆."; color: Theme.tertiary; wrapMode: Text.WordWrap }
    GridLayout {
        visible: root.place === "library/saved"
        width: parent.width
        columns: root.width >= 700 ? 2 : 1
        columnSpacing: 8; rowSpacing: 8
        Repeater { model: root.place === "library/saved" ? shelf.saved : []; LibraryCard { required property var modelData; file: modelData; Layout.fillWidth: true; Layout.preferredWidth: 1; onClicked: shelf.open(modelData.subject, modelData.id) } }
    }

    LibrarySubject { visible: root.place === "library/subject" && shelf.query === ""; width: parent.width }

    LibraryImport {}
    LibraryViewer {}
}
