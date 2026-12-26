// SPDX-License-Identifier: MIT
// Clase semanal: alta y cambio de toda la serie. `source` es `agenda`.
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

AcFormDialog {
    id: root
    objectName: "classForm"
    required property var source
    property string classId
    property var choices: []
    title: classId ? "Editar clase" : "Nueva clase"
    error: source.formError
    function start(info) {
        source.clearFormError()
        classId = info.id ?? ""
        choices = source.subjects
        if (classId && !choices.some(s => s.id === info.subject)) choices = [{id: info.subject, name: info.name}].concat(choices)
        subject.currentIndex = Math.max(0, choices.findIndex(s => s.id === info.subject))
        kind.currentIndex = Math.max(0, source.sessionKinds.findIndex(k => k.id === info.kind))
        weekday.currentIndex = (info.weekday ?? 1) - 1
        from.text = info.start ?? ""
        to.text = info.end ?? ""
        room.text = info.room ?? ""
        weeks.currentIndex = (info.weeks ?? 1) - 1
        dayType.currentIndex = ["", "A", "B"].indexOf(info.dayType ?? "")
        first.text = info.first ?? ""
        last.text = info.last ?? ""
        if (!classId) propose()
        open()
        subject.forceActiveFocus()
    }
    function propose() {
        var dates = source.termOf(choices[subject.currentIndex]?.id ?? "")
        first.text = dates.first ?? ""
        last.text = dates.last ?? ""
    }
    save: function() {
        return source.saveClass({id: classId, subject: choices[subject.currentIndex]?.id ?? "", kind: source.sessionKinds[kind.currentIndex].id,
                                 weekday: weekday.currentIndex + 1, start: from.text, end: to.text, room: room.text, weeks: weeks.currentIndex + 1,
                                 dayType: dayType.currentIndex, first: first.text, last: last.text})
    }
    component Pick: Column {
        property string label
        property alias model: box.model
        property alias currentIndex: box.currentIndex
        signal activated()
        spacing: 4
        Layout.fillWidth: true
        Layout.preferredWidth: 1
        function forceActiveFocus() { box.forceActiveFocus() }
        AcText { text: parent.label; font.pixelSize: 12; color: Theme.tertiary }
        AcComboBox { id: box; width: parent.width; Accessible.name: parent.label; onActivated: parent.activated() }
    }
    Pick { id: subject; width: parent.width; label: "Asignatura"; model: root.choices.map(s => s.name); onActivated: if (root.classId === "") root.propose() }
    GridLayout {
        width: parent.width
        columns: 2
        columnSpacing: 12; rowSpacing: 14
        Pick { id: kind; label: "Tipo"; model: root.source.sessionKinds.map(k => k.name) }
        Pick { id: weekday; label: "Día"; model: ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"] }
        AcField { id: from; objectName: "classStart"; Layout.fillWidth: true; Layout.preferredWidth: 1; label: "Empieza"; placeholderText: "10:00" }
        AcField { id: to; objectName: "classEnd"; Layout.fillWidth: true; Layout.preferredWidth: 1; label: "Acaba"; placeholderText: "12:00" }
        AcDateField { id: first; objectName: "classFirst"; Layout.fillWidth: true; Layout.preferredWidth: 1; label: "Desde" }
        AcDateField { id: last; objectName: "classLast"; Layout.fillWidth: true; Layout.preferredWidth: 1; label: "Hasta" }
        Pick { id: weeks; label: "Se repite"; model: ["Cada semana", "Cada 2 semanas"] }
        Pick { id: dayType; label: "Días A/B"; model: ["Todos los días", "Solo días A", "Solo días B"] }
    }
    AcField { id: room; width: parent.width; label: "Aula (opcional)" }
}
