// SPDX-License-Identifier: MIT
// «Importar…» y «Gestionar»: calendario académico, horario, Atenea (.ics) y festivos.
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

AcFormDialog {
    id: root
    objectName: "calendarSetup"
    signal newClass(var info)
    signal dropClass(var info)
    function start(tab) { agenda.clearFormError(); tabs.currentIndex = tab; open() }
    width: Math.min(860, parent ? parent.width - 40 : 860)
    title: "Configurar el calendario"
    error: agenda.formError
    cancelable: tabs.currentIndex === 2 && agenda.icsChosen > 0
    saveText: tabs.currentIndex === 2 && agenda.icsChosen > 0 ? "Añadir " + agenda.icsChosen : "Hecho"
    save: function() { return tabs.currentIndex === 2 && agenda.icsChosen > 0 ? agenda.applyIcs() : true }

    component Lined: Column {
        id: lined
        property string text
        property string note
        default property alias actions: right.data
        width: parent.width
        Rectangle { width: parent.width; height: 1; color: Theme.hairline }
        RowLayout {
            width: parent.width
            height: 46
            spacing: 12
            Column {
                Layout.fillWidth: true
                AcText { width: parent.width; text: lined.text; font.pixelSize: 13; font.weight: Font.Medium; elide: Text.ElideRight }
                AcText { visible: text !== ""; width: parent.width; text: lined.note; font.pixelSize: 12; color: Theme.tertiary; elide: Text.ElideRight }
            }
            Row { id: right; spacing: 14 }
        }
    }

    readonly property bool narrow: width < 620
    Flickable {
        width: parent.width
        height: tabs.height
        contentWidth: tabs.width
        clip: contentWidth > width
        boundsBehavior: Flickable.StopAtBounds
        AcTabs { id: tabs; objectName: "setupTabs"; width: Math.max(implicitWidth, parent.parent.width); model: ["Calendario académico", "Horario de clases", "Atenea (.ics)", "Festivos"]; onPicked: agenda.clearFormError() }
    }

    // -- calendario académico
    Column {
        visible: tabs.currentIndex === 0
        width: parent.width
        spacing: 12
        AcText { text: "Cuatrimestres"; font.weight: Font.DemiBold }
        AcText { visible: agenda.terms.length === 0; text: "No hay ningún curso académico creado."; font.pixelSize: 13; color: Theme.tertiary }
        Repeater {
            model: agenda.terms
            Flow {
                id: term
                required property var modelData
                readonly property real cell: root.narrow ? (width - 10) / 2 : (width - 120 - keep.width) / 2
                width: parent.width
                spacing: 10
                AcText { width: root.narrow ? parent.width : 90; topPadding: root.narrow ? 0 : 26; text: term.modelData.name; elide: Text.ElideRight }
                AcDateField { id: from; objectName: "termStart"; width: term.cell; label: "Primer día de clase"; text: term.modelData.start }
                AcDateField { id: to; objectName: "termEnd"; width: term.cell; label: "Último día"; text: term.modelData.end }
                Item {
                    width: keep.width; height: root.narrow ? keep.height : from.height
                    AcButton { id: keep; objectName: "termSave"; anchors.bottom: parent.bottom; text: "Guardar"; enabled: from.text !== term.modelData.start || to.text !== term.modelData.end; onClicked: agenda.setTermDates(term.modelData.id, from.text, to.text) }
                }
            }
        }
        AcText { width: parent.width; wrapMode: Text.WordWrap; topPadding: 6; text: "Días sin clase, exámenes y cambios de horario"; font.weight: Font.DemiBold }
        Column {
            width: parent.width
            Repeater {
                model: agenda.periods
                Lined {
                    required property var modelData
                    text: modelData.title
                    note: modelData.dates + " · " + modelData.note
                    AcLink { text: "Quitar"; Accessible.name: "Quitar " + parent.parent.parent.text; onClicked: agenda.removePeriod(modelData.id) }
                }
            }
        }
        Flow {
            id: adding
            readonly property real cell: root.narrow ? (width - 10) / 2 : (width - 40 - add.width) / 4
            width: parent.width
            spacing: 10
            Column {
                width: adding.cell
                spacing: 4
                AcText { text: "Tipo"; font.pixelSize: 12; color: Theme.tertiary }
                AcComboBox { id: kind; objectName: "periodKind"; width: parent.width; model: agenda.periodKinds.map(k => k.name); Accessible.name: "Tipo" }
            }
            AcField { id: name; objectName: "periodTitle"; width: adding.cell; label: "Nombre (opcional)" }
            AcDateField { id: first; objectName: "periodFirst"; width: adding.cell; label: "Desde" }
            AcDateField { id: last; objectName: "periodLast"; width: adding.cell; label: "Hasta (opcional)" }
            Item {
                width: add.width; height: root.narrow ? add.height : name.height
                AcButton {
                    id: add
                    anchors.bottom: parent.bottom
                    objectName: "periodAdd"
                    text: "Añadir"
                    onClicked: if (agenda.addPeriod({kind: agenda.periodKinds[kind.currentIndex].id, title: name.text, first: first.text, last: last.text, follows: follows.currentIndex + 1})) { name.text = ""; first.text = ""; last.text = "" }
                }
            }
        }
        Row {
            visible: agenda.periodKinds[kind.currentIndex].id === "horario"
            spacing: 10
            AcText { anchors.verticalCenter: parent.verticalCenter; text: "Ese día se sigue el horario del"; font.pixelSize: 13 }
            AcComboBox { id: follows; width: 140; model: ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]; Accessible.name: "Horario que se sigue" }
        }
        AcText { topPadding: 6; text: "Días A/B y calendario escolar"; font.weight: Font.DemiBold }
        Flow {
            width: parent.width
            spacing: 10
            AcButton { objectName: "paintDays"; text: "Marcarlos en el mes"; onClicked: { root.close(); agenda.setBrush(1) } }
            AcButton { objectName: "importSchoolPdf"; text: "Importar calendario escolar (PDF)…"; onClicked: agenda.chooseSchoolPdf() }
            AcText { width: Math.min(implicitWidth, parent.width); wrapMode: Text.WordWrap; text: "Copia del calendario de tu escuela qué días son A y cuáles B, o importa el PDF oficial."; font.pixelSize: 12; color: Theme.tertiary }
        }
    }

    // -- horario
    Column {
        visible: tabs.currentIndex === 1
        width: parent.width
        spacing: 12
        AcButton { objectName: "addClass"; text: "+ Añadir clase"; onClicked: root.newClass({}) }
        AcText { visible: agenda.classes.length === 0; text: "Aún no hay ninguna clase."; font.pixelSize: 13; color: Theme.tertiary }
        Column {
            width: parent.width
            Repeater {
                model: agenda.classes
                Lined {
                    required property var modelData
                    objectName: "classRow"
                    text: modelData.when + " · " + modelData.name
                    note: modelData.note + " · del " + modelData.first + " al " + modelData.last
                    AcLink { text: "Editar"; onClicked: root.newClass(modelData) }
                    AcLink { text: "Eliminar"; color: Theme.error_ink; onClicked: root.dropClass(modelData) }
                }
            }
        }
    }

    // -- Atenea
    Column {
        visible: tabs.currentIndex === 2
        width: parent.width
        spacing: 12
        AcText { width: parent.width; text: "En Atenea: Calendario → Importar o exportar calendarios → Exportar. Guarda el fichero .ics y elígelo aquí. La app no se conecta a internet."; font.pixelSize: 13; color: Theme.secondary; wrapMode: Text.WordWrap }
        Flow {
            width: parent.width
            spacing: 8
            AcButton { text: "Elegir fichero .ics…"; onClicked: agenda.chooseIcs() }
            AcButton { text: "Exportar mi calendario…"; onClicked: agenda.exportIcs() }
        }
        Column {
            width: parent.width
            Repeater {
                model: agenda.ics
                Column {
                    id: event
                    required property var modelData
                    required property int index
                    width: parent.width
                    Rectangle { width: parent.width; height: 1; color: Theme.hairline }
                    RowLayout {
                        width: parent.width
                        height: 44
                        spacing: 10
                        AcCheckBox { objectName: "icsRow"; checked: event.modelData.on; enabled: event.modelData.state !== "Ya está"; Accessible.name: event.modelData.title; onToggled: agenda.toggleIcs(event.index) }
                        AcText { Layout.preferredWidth: 80; text: event.modelData.day; font.pixelSize: 12; color: Theme.secondary }
                        Column {
                            Layout.fillWidth: true
                            AcText { width: parent.width; text: event.modelData.title; font.pixelSize: 13; font.weight: Font.Medium; elide: Text.ElideRight }
                            AcText { width: parent.width; text: event.modelData.kind + " · " + (event.modelData.subject || "sin asignatura" + (event.modelData.course ? " (" + event.modelData.course + ")" : "")); font.pixelSize: 12; color: Theme.tertiary; elide: Text.ElideRight }
                        }
                        AcPill { text: event.modelData.state; tone: event.modelData.tone }
                    }
                }
            }
        }
    }

    // -- festivos
    Column {
        visible: tabs.currentIndex === 3
        width: parent.width
        spacing: 12
        Repeater {
            model: agenda.regions
            AcCheckBox { required property var modelData; objectName: "region_" + modelData.id; text: modelData.name; checked: modelData.on; onToggled: agenda.setRegion(modelData.id, checked) }
        }
        AcText { width: parent.width; text: "Se calculan por su fecha. Si un festivo cae en domingo y tu comunidad lo pasa a otro día, añade ese día en «Calendario académico» como «Festivo local», igual que los de tu ciudad."; font.pixelSize: 12; color: Theme.tertiary; wrapMode: Text.WordWrap }
    }
}
