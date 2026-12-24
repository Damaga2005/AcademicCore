// SPDX-License-Identifier: MIT
// Examen, entrega o tarea: alta y cambio. Con `subjects` se elige la asignatura (calendario).
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

AcFormDialog {
    id: root
    objectName: "activityDialog"
    required property var source
    property var subjects: []
    property string activityId
    title: activityId ? "Editar actividad" : "Nueva actividad"
    saveText: activityId ? "Guardar" : "Añadir"
    error: source.formError
    function start(info) {
        source.clearFormError()
        activityId = info.id ?? ""
        name.text = info.title ?? ""
        when.text = info.date ?? ""
        from.text = info.start ?? ""
        to.text = info.end ?? ""
        room.text = info.room ?? ""
        kind.currentIndex = info.kind ?? 0
        subject.currentIndex = Math.max(0, subjects.findIndex(s => s.id === (info.subject ?? "")))
        open()
        name.focusInput()
    }
    function values() {
        return {id: activityId, kind: kind.currentIndex, title: name.text, day: when.text, start: from.text, end: to.text,
                room: room.text, subject: subjects[subject.currentIndex]?.id ?? ""}
    }
    SlideBar { id: kind; label: "Qué es"; objectName: "activityKind"; visible: root.activityId === ""; model: ["Entrega", "Tarea", "Parcial", "Examen final"] }
    AcField { id: name; objectName: "activityTitle"; width: parent.width; label: "Título" }
    Column {
        visible: root.subjects.length > 0 && root.activityId === ""
        width: parent.width
        spacing: 4
        AcText { text: "Asignatura"; font.pixelSize: 12; color: Theme.tertiary }
        AcComboBox { id: subject; objectName: "activitySubject"; width: parent.width; model: root.subjects.map(s => s.name); Accessible.name: "Asignatura" }
    }
    AcDateField { id: when; objectName: "activityDay"; width: parent.width; label: "Fecha" }
    RowLayout {
        width: parent.width
        spacing: 12
        AcField { id: from; Layout.fillWidth: true; Layout.preferredWidth: 1; label: "Hora (opcional)"; placeholderText: "15:00" }
        AcField { id: to; Layout.fillWidth: true; Layout.preferredWidth: 1; label: "Hasta (opcional)"; placeholderText: "17:00" }
        AcField { id: room; Layout.fillWidth: true; Layout.preferredWidth: 1; label: "Aula (opcional)" }
    }
}
