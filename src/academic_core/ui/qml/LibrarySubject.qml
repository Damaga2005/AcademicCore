// SPDX-License-Identifier: MIT
// Los archivos de una asignatura por pestañas, y el elegido a la derecha.
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Column {
    id: root
    objectName: "librarySubject"
    spacing: 14
    readonly property bool prep: shelf.tab === "prep"
    readonly property bool sided: width >= 820 && !prep

    AcText { visible: shelf.subject.pending ?? false; width: parent.width; text: "Aún no la has cursado: aquí tienes lo que has ido guardando."; font.pixelSize: 13; color: Theme.tertiary; wrapMode: Text.WordWrap }
    AcCard {
        objectName: "emptySubject"
        visible: shelf.subject.empty ?? false
        width: parent.width
        AcText { width: parent.width; text: "Todavía no hay archivos de esta asignatura. Importa exámenes, apuntes o ejercicios: se clasifican solos y lo revisas antes de guardar."; color: Theme.secondary; wrapMode: Text.WordWrap }
    }

    Flow {
        id: bars
        visible: shelf.tabs.length > 0
        width: parent.width
        spacing: 10
        AcSegmented { objectName: "libraryTabs"; visible: root.width >= 620; controlled: true; model: shelf.tabs.map(t => t.name); currentIndex: shelf.tabs.findIndex(t => t.id === shelf.tab); onPicked: index => shelf.setTab(shelf.tabs[index].id) }
        OptionBox { objectName: "libraryTabBox"; visible: root.width < 620; width: Math.min(230, bars.width); name: "Qué ver"; options: shelf.tabs.concat(shelf.canPrepare ? [{id: "prep", name: "Preparar examen"}] : []); value: shelf.tab; onChosen: id => shelf.setTab(id) }
        AcSegmented { objectName: "prepTab"; visible: shelf.canPrepare && root.width >= 620; controlled: true; model: ["Preparar examen"]; currentIndex: root.prep ? 0 : -1; onPicked: shelf.setTab("prep") }
    }

    Flow {
        id: filters
        visible: shelf.tab === "ex"
        width: parent.width
        spacing: 10
        readonly property var kinds: [["", "Todos"], ["final", "Finales"], ["parcial", "Parciales"], ["reav", "Reevaluación"]]
        AcSegmented { objectName: "examKinds"; small: true; room: filters.width; controlled: true; model: filters.kinds.map(k => k[1]); currentIndex: filters.kinds.findIndex(k => k[0] === shelf.filters.exam); onPicked: index => shelf.setFilter("exam", filters.kinds[index][0]) }
        OptionBox { objectName: "examYear"; width: 160; name: "Curso"; options: [{id: "", name: "Todos los cursos"}].concat(shelf.filters.years.map(y => ({id: y, name: y}))); value: shelf.filters.year; onChosen: id => shelf.setFilter("year", id) }
        AcSegmented { visible: shelf.filters.terms; small: true; controlled: true; model: ["Ambos", "Otoño", "Primavera"]; currentIndex: ["", "T", "P"].indexOf(shelf.filters.term); onPicked: index => shelf.setFilter("term", ["", "T", "P"][index]) }
        AcCheckBox { objectName: "currentOnly"; height: 32; text: "Solo formato actual"; checked: shelf.filters.current; onClicked: { shelf.setFilter("current", checked); checked = Qt.binding(() => shelf.filters.current) } }
        AcLink { visible: shelf.filters.any; height: 32; text: "limpiar"; onClicked: shelf.clearFilters() }
    }

    GridLayout {
        visible: !root.prep && !(shelf.subject.empty ?? true)
        width: parent.width
        columns: root.sided ? 2 : 1
        columnSpacing: 18; rowSpacing: 18
        Column {
            Layout.fillWidth: true; Layout.preferredWidth: 100; Layout.alignment: Qt.AlignTop
            id: files
            spacing: 18
            AcText { visible: shelf.groups.length === 0; text: "Ningún archivo con estos filtros."; color: Theme.tertiary }
            Repeater {
                id: sections
                model: shelf.groups
                Column {
                    id: section
                    required property var modelData
                    width: files.width
                    spacing: 8
                    RowLayout {
                        visible: section.modelData.title !== ""
                        width: parent.width
                        spacing: 10
                        Rectangle { visible: section.modelData.number > 0; implicitWidth: 22; implicitHeight: 22; radius: 6; color: Theme.ground; AcText { anchors.centerIn: parent; text: section.modelData.number; font.pixelSize: 12; font.weight: Font.Bold; color: Theme.secondary } }
                        AcText { Layout.fillWidth: true; text: section.modelData.title; font.weight: Font.DemiBold; elide: Text.ElideRight; Accessible.role: Accessible.Heading; Accessible.name: text }
                        AcText { text: section.modelData.count; font.pixelSize: 12; color: Theme.tertiary }
                        AcLink { objectName: "addToTopic"; visible: section.modelData.addable; size: 12; text: "+ Añadir"; Accessible.name: "Añadir archivos al tema " + section.modelData.number; onClicked: shelf.chooseForTopic(section.modelData.number) }
                    }
                    GridLayout {
                        width: parent.width
                        columns: width >= 560 ? 2 : 1
                        columnSpacing: 8; rowSpacing: 8
                        Repeater {
                            id: cards
                            model: section.modelData.cards
                            LibraryCard {
                                required property var modelData
                                required property int index
                                file: modelData
                                movable: true
                                Layout.fillWidth: true; Layout.preferredWidth: 1; Layout.fillHeight: true
                                onClicked: shelf.pick(modelData.id)
                                onDoubleClicked: shelf.open(modelData.subject, modelData.id)
                                onDropped: id => shelf.place(id, modelData.id)
                                onStepped: by => {
                                    const all = section.modelData.cards
                                    if (by < 0 && index > 0) root.move(modelData.id, all[index - 1].id)
                                    else if (by > 0 && index < all.length - 1) root.move(all[index + 1].id, modelData.id, modelData.id)
                                }
                                Component.onCompleted: if (root.moving === modelData.id) { root.moving = ""; takeFocus() }
                            }
                        }
                        Item { visible: parent.columns === 2 && section.modelData.cards.length === 1; Layout.fillWidth: true; Layout.preferredWidth: 1 }
                    }
                    AcText { visible: section.modelData.count === 0; text: "Nada de este tema."; font.pixelSize: 12; color: Theme.tertiary }
                }
            }
            LibraryDrop { width: parent.width }
        }
        LibraryPanel { Layout.fillWidth: true; Layout.preferredWidth: root.sided ? 0 : 1; Layout.minimumWidth: root.sided ? 320 : 0; Layout.maximumWidth: root.sided ? 320 : root.width; Layout.alignment: Qt.AlignTop }
    }
    LibraryDrop { visible: shelf.subject.empty ?? false; width: parent.width }
    LibraryPrep { visible: root.prep; width: parent.width }

    property string moving: ""  // para devolver el foco al que se mueve con las flechas
    function move(id, before, focused) { moving = focused ?? id; shelf.place(id, before) }
}
