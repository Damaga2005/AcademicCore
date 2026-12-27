// SPDX-License-Identifier: MIT
// UI-3: calendario. Datos de `agenda` (qml_calendar.py); medidas de la maqueta (V.calendar).
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

PageFlick {
    id: root
    readonly property bool wide: width >= 1000
    readonly property var views: ["day", "week", "month", "list"]

    Component.onCompleted: { agenda.refresh(); const tab = agenda.takeSetup(); if (tab >= 0) setup.start(tab) }
    AcToast { id: toast }
    Connections { target: nav; function onAsked(where, what) { if (where !== "calendar") return; if (what === "setup") setup.start(0); else if (what === "ics") setup.start(2); else agenda.showDay(what) } }
    Connections { target: agenda; function onSaid(text) { toast.show(text) } }

    GridLayout {
        width: parent.width
        columns: root.width >= 560 ? 2 : 1
        ColumnLayout {
            spacing: 2
            AcText { Layout.fillWidth: true; text: "Calendario"; font.pixelSize: 26; font.weight: Font.Bold; Accessible.role: Accessible.Heading; Accessible.name: text }
            AcText { Layout.fillWidth: true; text: "Todo junto: clases, entregas, exámenes y festivos"; color: Theme.secondary; elide: Text.ElideRight }
        }
        Row {
            Layout.alignment: Qt.AlignBottom
            spacing: 8
            AcButton { objectName: "openSetup"; text: "Importar…"; onClicked: setup.start(2) }
            AcButton { objectName: "newActivity"; text: "+ Nueva actividad"; kind: "primary"; onClicked: activity.start({}) }
        }
    }
    Item { width: 1; height: 16 }
    AcText { visible: agenda.errorMessage !== ""; width: parent.width; bottomPadding: 14; wrapMode: Text.WordWrap; color: Theme.error_ink; text: agenda.errorMessage + (agenda.errorAction ? " " + agenda.errorAction : "") }

    GridLayout {
        width: parent.width
        columns: root.wide ? 2 : 1
        columnSpacing: 18; rowSpacing: 18
        Item {
            objectName: "calendarCard"
            Layout.fillWidth: true
            Layout.alignment: Qt.AlignTop
            implicitHeight: main.implicitHeight + 30
            CardBack { anchors.fill: parent }
            Column {
                id: main
                x: 16; y: 14
                width: parent.width - 32
                spacing: 12
                Flow {
                    id: bar
                    width: parent.width
                    spacing: 8
                    AcButton { objectName: "previous"; small: true; height: 32; text: "‹"; Accessible.name: "Anterior"; onClicked: agenda.move(-1) }
                    AcText { objectName: "calendarTitle"; width: Math.min(implicitWidth, bar.width); height: Math.max(32, implicitHeight); wrapMode: Text.WordWrap; verticalAlignment: Text.AlignVCenter; text: agenda.title; font.pixelSize: 17; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
                    AcButton { objectName: "next"; small: true; height: 32; text: "›"; Accessible.name: "Siguiente"; onClicked: agenda.move(1) }
                    AcButton { objectName: "today"; small: true; height: 32; kind: "ghost"; text: "Hoy"; enabled: !agenda.atToday; onClicked: agenda.move(0) }
                    Item { visible: agenda.clashes > 0; width: clash.implicitWidth; height: 32; AcPill { id: clash; objectName: "clashes"; anchors.verticalCenter: parent.verticalCenter; tone: "warn"; text: "⚠ " + agenda.clashes + (agenda.clashes === 1 ? " solape" : " solapes") } }
                    Item {
                        readonly property real used: [...bar.children].filter(c => c !== this && c.visible).reduce((s, c) => s + c.width + 8, 0)
                        width: Math.max(0, bar.width - used - 1); height: 1
                    }
                    AcSegmented { objectName: "calendarView"; room: bar.width; controlled: true; model: ["Día", "Semana", "Mes", "Lista"]; currentIndex: root.views.indexOf(agenda.view); onPicked: index => agenda.setView(root.views[index]) }
                }
                Rectangle {
                    objectName: "gap"
                    visible: agenda.gap.title !== undefined && agenda.view !== "month"
                    width: parent.width
                    height: note.implicitHeight + 24
                    radius: 12
                    color: Theme.ground
                    GridLayout {
                        id: note
                        x: 14; y: 12
                        width: parent.width - 28
                        columns: width >= 520 ? 2 : 1
                        Column {
                            Layout.fillWidth: true
                            AcText { width: parent.width; text: agenda.gap.title ?? ""; font.weight: Font.DemiBold }
                            AcText { width: parent.width; text: agenda.gap.text ?? ""; font.pixelSize: 12; color: Theme.secondary; wrapMode: Text.WordWrap }
                        }
                        AcButton { text: "Añadir horario"; onClicked: setup.start(1) }
                    }
                }
                Loader {
                    id: view
                    width: parent.width
                    source: agenda.view === "month" ? "CalendarMonth.qml" : agenda.view === "list" ? "" : "CalendarGrid.qml"
                    visible: agenda.view !== "list"
                    Connections { target: view.item; ignoreUnknownSignals: true; function onPicked(item) { detail.show(item) } }
                }
                Column {
                    objectName: "calendarList"
                    visible: agenda.view === "list"
                    width: parent.width
                    readonly property var busy: visible ? agenda.days.filter(d => d.kind !== "" || d.allday.length + d.timed.length > 0) : []
                    AcText { visible: parent.busy.length === 0; text: "Nada en estas dos semanas."; color: Theme.tertiary }
                    Repeater {
                        model: parent.busy
                        Column {
                            id: day
                            required property var modelData
                            width: parent.width
                            bottomPadding: 14
                            Row {
                                spacing: 8
                                bottomPadding: 6
                                AcText { text: day.modelData.full + (day.modelData.today ? " · hoy" : ""); font.weight: Font.DemiBold; color: day.modelData.kind === "festivo" ? Theme.error_ink : Theme.ink }
                                AcTag { anchors.verticalCenter: parent.verticalCenter; anchors.verticalCenterOffset: -3; text: day.modelData.tag.text; tone: day.modelData.tag.tone }
                                AcText { text: day.modelData.holiday; font.pixelSize: 13; color: Theme.tertiary }
                            }
                            Repeater {
                                model: day.modelData.timed.concat(day.modelData.allday.filter(i => i.id !== ""))
                                AbstractButton {
                                    id: row
                                    required property var modelData
                                    readonly property bool given: modelData.state === "si"
                                    objectName: "listRow"
                                    width: parent.width
                                    height: 36
                                    text: modelData.title
                                    Accessible.name: text + ", " + modelData.label + ", " + modelData.time
                                    onClicked: detail.show(modelData)
                                    Keys.onReturnPressed: clicked()
                                    background: Rectangle { radius: 8; color: row.hovered ? Theme.ground : "transparent"; border.width: row.visualFocus ? 2 : 0; border.color: Theme.accent }
                                    contentItem: RowLayout {
                                        spacing: 10
                                        Rectangle { Layout.leftMargin: 6; width: 8; height: 8; radius: 4; color: Theme.series[row.modelData.series] }
                                        AcText { Layout.preferredWidth: 90; text: row.modelData.time; font.pixelSize: 12; color: Theme.tertiary }
                                        AcText { Layout.fillWidth: true; text: row.text; font.pixelSize: 13; font.weight: Font.Medium; font.strikeout: !row.given; color: row.given ? Theme.ink : Theme.tertiary; elide: Text.ElideRight }
                                        AcText { Layout.rightMargin: 6; text: row.modelData.state === "otro_tipo" ? "solo días " + row.modelData.tag : row.modelData.state === "anulada" ? "anulada" : row.modelData.label; font.pixelSize: 12; color: Theme.secondary }
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }

        ColumnLayout {
            Layout.preferredWidth: root.wide ? 270 : root.width
            Layout.maximumWidth: root.wide ? 270 : root.width
            Layout.alignment: Qt.AlignTop
            spacing: 18
            AcCard {
                Layout.fillWidth: true
                RowLayout {
                    width: parent.width
                    AcText { Layout.fillWidth: true; text: agenda.miniTitle; font.weight: Font.DemiBold }
                    AcButton { small: true; kind: "ghost"; text: "‹"; Accessible.name: "Mes anterior"; onClicked: agenda.moveMini(-1) }
                    AcButton { small: true; kind: "ghost"; text: "›"; Accessible.name: "Mes siguiente"; onClicked: agenda.moveMini(1) }
                }
                Grid {
                    id: mini
                    width: parent.width
                    columns: 7
                    readonly property real cell: width / 7
                    Repeater { model: ["L", "M", "X", "J", "V", "S", "D"]; AcText { required property string modelData; width: mini.cell; height: 20; horizontalAlignment: Text.AlignHCenter; text: modelData; font.pixelSize: 11; font.weight: Font.DemiBold; color: Theme.tertiary } }
                    Repeater {
                        model: agenda.miniDays
                        AbstractButton {
                            id: small
                            required property var modelData
                            width: mini.cell; height: 26
                            enabled: modelData.month
                            opacity: modelData.month ? 1 : 0
                            padding: 1
                            text: modelData.number
                            Accessible.name: text + (modelData.tag ? ", " + modelData.tag : "") + (modelData.title ? ", " + modelData.title : "")
                            onClicked: agenda.openDay(modelData.iso)
                            Keys.onReturnPressed: clicked()
                            readonly property var fills: ({warn: Theme.warning_bg, accent: Theme.accent_soft, ok: Theme.success_bg, bad: Theme.error_bg})
                            readonly property var line: Theme.contrast === "high" && !small.modelData.today ? ({warn: Theme.warning_ink, accent: Theme.accent_text, ok: Theme.success_ink, bad: Theme.error_ink})[modelData.tone] : undefined
                            contentItem: AcText { text: small.text; font.pixelSize: 11; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter; font.weight: small.modelData.today || small.modelData.holiday ? Font.Bold : Font.Normal; color: small.modelData.today ? Theme.accent_ink : small.modelData.holiday ? Theme.error_ink : Theme.ink }
                            background: Item { Rectangle { anchors.fill: parent; anchors.margins: 1; radius: 6; color: small.modelData.today ? Theme.accent : small.fills[small.modelData.tone] ?? "transparent"; border.width: small.visualFocus ? 2 : small.modelData.shown && agenda.view !== "month" ? 1.5 : small.line ? 1 : 0; border.color: small.line && !small.visualFocus ? small.line : Theme.accent } }
                        }
                    }
                }
                Flow {
                    width: parent.width
                    spacing: 6
                    AcTag { text: "A"; tone: "warn" }
                    AcText { text: "día A"; font.pixelSize: 11; color: Theme.secondary }
                    AcTag { text: "B"; tone: "accent" }
                    AcText { text: "día B"; font.pixelSize: 11; color: Theme.secondary }
                    AcTag { text: "NL"; tone: "ok" }
                    AcText { text: "no lectivo"; font.pixelSize: 11; color: Theme.secondary }
                }
            }
            AcCard {
                Layout.fillWidth: true
                AcCardHead { width: parent.width; size: 14; title: "Días A/B"; AcLink { objectName: "paint"; text: "Marcar"; onClicked: agenda.setBrush(1) } }
                AcText { width: parent.width; text: "Un laboratorio «A» solo se da los días A de su día de la semana, así que un laboratorio A y otro B a la misma hora no se solapan."; font.pixelSize: 13; color: Theme.secondary; wrapMode: Text.WordWrap }
                Repeater {
                    model: agenda.terms.filter(t => t.a + t.b > 0)
                    AcText { required property var modelData; width: parent.width; text: modelData.name + ": " + modelData.a + " días A · " + modelData.b + " días B"; font.pixelSize: 13; font.weight: Font.Medium }
                }
            }
            AcCard {
                Layout.fillWidth: true
                AcCardHead { width: parent.width; size: 14; title: "Cuatrimestres"; AcLink { objectName: "editTerms"; text: "Editar"; onClicked: setup.start(0) } }
                AcText { visible: agenda.terms.length === 0; text: "Sin curso académico."; font.pixelSize: 13; color: Theme.tertiary }
                Repeater {
                    model: agenda.terms
                    Column {
                        id: term
                        required property var modelData
                        width: parent.width
                        AcText { width: parent.width; text: term.modelData.name + " · " + term.modelData.dates; font.pixelSize: 13; font.weight: Font.Medium; wrapMode: Text.WordWrap }
                        AcText { width: parent.width; text: term.modelData.note; font.pixelSize: 12; color: term.modelData.pending ? Theme.warning_ink : Theme.tertiary; wrapMode: Text.WordWrap }
                    }
                }
            }
            AcCard {
                Layout.fillWidth: true
                AcCardHead { width: parent.width; size: 14; title: "Fuentes"; AcLink { objectName: "manage"; text: "Gestionar"; onClicked: setup.start(0) } }
                Repeater {
                    model: agenda.sources
                    RowLayout {
                        id: source
                        required property var modelData
                        width: parent.width
                        spacing: 10
                        Rectangle { Layout.alignment: Qt.AlignTop; Layout.topMargin: 6; implicitWidth: 8; implicitHeight: 8; radius: 4; color: source.modelData.ok ? Theme.success_ink : "transparent"; border.width: source.modelData.ok ? 0 : 1.5; border.color: Theme.warning_ink }
                        Column {
                            Layout.fillWidth: true
                            AcText { width: parent.width; text: source.modelData.name; font.pixelSize: 13; elide: Text.ElideRight }
                            AcText { width: parent.width; text: source.modelData.note; font.pixelSize: 12; color: Theme.tertiary; wrapMode: Text.WordWrap }
                        }
                    }
                }
            }
        }
    }

    CalendarSetup { id: setup; onNewClass: info => classForm.start(info); onDropClass: info => { remove.target = {source: "class", id: info.id, title: info.when + " · " + info.name}; remove.open() } }
    ClassForm { id: classForm; source: agenda }
    EventForm { id: activity; source: agenda; subjects: [{id: "", name: "Ninguna"}].concat(agenda.subjects); save: function() { return agenda.saveActivity(values()) } }

    AcConfirmDialog {
        id: remove
        property var target: ({})
        title: target.source === "class" ? "¿Eliminar la clase?" : "¿Eliminar la actividad?"
        message: (target.title ?? "") + (target.source === "class" ? ". Se borra todas las semanas, no solo este día." : ".")
        acceptText: "Eliminar"
        onAccepted: target.source === "class" ? agenda.removeClass(target.id) : agenda.removeActivity(target.id)
    }

    AcFormDialog {
        id: detail
        objectName: "calendarDetail"
        property var item: ({})
        readonly property bool lesson: item.source === "class"
        readonly property bool task: item.source === "task"
        function show(it) { agenda.clearFormError(); item = it; open() }
        width: Math.min(420, parent ? parent.width - 40 : 420)
        title: item.title ?? ""
        saveText: lesson ? "Editar" : task ? (item.state === "hecha" ? "Marcar como pendiente" : "Marcar como hecha") : item.project ? "Abrir proyecto" : "Abrir asignatura"
        save: function() {
            if (lesson) Qt.callLater(classForm.start, agenda.classes.find(c => c.id === item.id))
            else if (task) agenda.finish(item.id, item.state !== "hecha")
            else if (item.project) nav.openProject(item.project)
            else nav.openSubject(item.subject)
            return true
        }
        extra: Row {
            spacing: 14
            AcLink { objectName: "detailEdit"; visible: detail.task; text: "Editar"; onClicked: { detail.close(); activity.start({id: detail.item.id, title: detail.item.rawTitle, date: detail.item.date, start: detail.item.start || detail.item.end, end: detail.item.start ? detail.item.end : "", room: detail.item.room}) } }
            AcLink { objectName: "detailFinish"; visible: detail.item.source === "project_task"; text: detail.item.state === "hecha" ? "Marcar como pendiente" : "Marcar como hecha"; onClicked: { detail.close(); agenda.finish(detail.item.id, detail.item.state !== "hecha") } }
            AcLink { objectName: "detailRemove"; visible: detail.lesson || detail.task; text: "Eliminar"; color: Theme.error_ink; onClicked: { remove.target = detail.item; detail.close(); remove.open() } }
        }
        AcText { width: parent.width; text: [detail.item.label, detail.item.date, detail.item.time, detail.item.room].filter(x => x).join(" · "); color: Theme.secondary; wrapMode: Text.WordWrap }
        AcLink { visible: !!detail.item.subject && (detail.task || detail.lesson); text: detail.lesson ? "Abrir la asignatura ›" : (detail.item.subjectName ?? "") + " ›"; onClicked: { detail.close(); nav.openSubject(detail.item.subject) } }
        AcText { visible: detail.item.state === "anulada" || detail.item.state === "otro_tipo"; width: parent.width; text: detail.item.state === "anulada" ? "Ese día no hay clase." : "Solo se da los días " + detail.item.tag + "."; color: Theme.warning_ink; wrapMode: Text.WordWrap }
        AcText { visible: !!detail.item.clash; text: "Se solapa con otra cosa."; color: Theme.warning_ink }
        Flow {
            visible: detail.lesson && !!detail.item.dayIso
            width: parent.width
            spacing: 8
            AcButton { objectName: "detailCancelSession"; visible: detail.item.state !== "anulada"; small: true; text: "Anular solo hoy"; onClicked: { agenda.cancelSession(detail.item.id, detail.item.dayIso, ""); detail.close() } }
            AcButton { objectName: "detailMoveSession"; visible: detail.item.state !== "anulada"; small: true; text: "Mover esta clase…"; onClicked: { moveSession.start(detail.item); detail.close() } }
            AcButton { objectName: "detailRestoreSession"; visible: detail.item.state === "anulada"; small: true; text: "Restaurar esta clase"; onClicked: { agenda.restoreSession(detail.item.id, detail.item.dayIso); detail.close() } }
        }
    }

    AcFormDialog {
        id: moveSession
        objectName: "moveSessionDialog"
        property var target: ({})
        title: "Mover solo esta clase"
        saveText: "Mover"
        error: agenda.formError
        function start(it) {
            agenda.clearFormError()
            target = it
            mvDay.text = it.dayIso ?? ""
            mvStart.text = it.start ?? ""
            mvEnd.text = it.end ?? ""
            mvRoom.text = it.room ?? ""
            open()
        }
        save: function() { return agenda.moveSession(target.id ?? "", target.dayIso ?? "", mvDay.text.trim(), mvStart.text.trim(), mvEnd.text.trim(), mvRoom.text.trim()) }
        AcField { id: mvDay; objectName: "moveSessionDay"; width: parent.width; label: "Nueva fecha (AAAA-MM-DD)"; placeholderText: "2026-05-15" }
        RowLayout {
            width: parent.width
            spacing: 10
            AcField { id: mvStart; objectName: "moveSessionStart"; Layout.fillWidth: true; label: "Hora inicio"; placeholderText: "10:00" }
            AcField { id: mvEnd; objectName: "moveSessionEnd"; Layout.fillWidth: true; label: "Hora fin"; placeholderText: "12:00" }
        }
        AcField { id: mvRoom; objectName: "moveSessionRoom"; width: parent.width; label: "Aula (opcional)"; placeholderText: "A3-102" }
    }
}
