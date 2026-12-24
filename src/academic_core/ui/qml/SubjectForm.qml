// SPDX-License-Identifier: MIT
// Datos de una asignatura: alta (portada) y «editar» (ficha). `source` es el puente.
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

AcFormDialog {
    id: root
    objectName: "subjectForm"
    required property var source
    property bool editing: false
    error: source.formError
    title: editing ? "Editar asignatura" : "Nueva asignatura"
    function start(info) {
        source.clearFormError()
        name.text = info.name ?? ""
        code.text = info.code ?? ""
        ects.text = info.ects ?? "6"
        kind.pick(info.kind ?? "obligatoria")
        course.currentIndex = info.course ?? 0
        term.pick(info.term ?? (source.terms.length ? source.terms[source.terms.length - 1].id : ""))
        state.pick(info.state ?? "cursando")
        description.text = info.description ?? ""
        virtual.text = info.virtual ?? ""
        finalGrade.text = info.final ?? ""
        open()
        name.focusInput()
    }
    function values() {
        return {name: name.text, code: code.text, ects: ects.text, kind: kind.value, course: course.currentIndex, term: term.value,
                state: state.value, description: description.text, virtual: virtual.text, final: finalGrade.text}
    }
    component Pick: Column {
        property string label
        property var options: []
        readonly property string value: options[box.currentIndex]?.id ?? ""
        function pick(id) { box.currentIndex = options.findIndex(o => o.id === id) }
        spacing: 4
        AcText { text: parent.label; font.pixelSize: 12; color: Theme.tertiary }
        AcComboBox { id: box; width: parent.width; model: parent.options.map(o => o.name); Accessible.name: parent.label }
    }
    AcField { id: name; objectName: "subjectName"; width: parent.width; label: "Nombre" }
    GridLayout {
        width: parent.width
        columns: 2
        columnSpacing: 12; rowSpacing: 14
        AcField { id: code; Layout.fillWidth: true; Layout.preferredWidth: 1; label: "Código" }
        AcField { id: ects; Layout.fillWidth: true; Layout.preferredWidth: 1; label: "Créditos ECTS" }
        Pick { id: kind; Layout.fillWidth: true; Layout.preferredWidth: 1; label: "Tipo"; options: root.source.kinds }
        Column {
            Layout.fillWidth: true; Layout.preferredWidth: 1
            spacing: 4
            AcText { text: "Curso"; font.pixelSize: 12; color: Theme.tertiary }
            AcComboBox { id: course; width: parent.width; model: ["Sin indicar", "1.º", "2.º", "3.º", "4.º", "5.º", "6.º"]; Accessible.name: "Curso" }
        }
        Pick { id: term; Layout.fillWidth: true; Layout.preferredWidth: 1; label: "Periodo"; options: root.source.terms }
        Pick { id: state; visible: !root.editing; Layout.fillWidth: true; Layout.preferredWidth: 1; label: "Estado"; options: root.source.states }
        AcField { id: finalGrade; visible: root.editing; Layout.fillWidth: true; Layout.preferredWidth: 1; label: "Nota final a mano (opcional)" }
    }
    AcField { id: virtual; visible: root.editing; width: parent.width; label: "Aula virtual (enlace)"; placeholderText: "https://…" }
    AcField { id: description; visible: root.editing; width: parent.width; label: "Descripción" }
}
