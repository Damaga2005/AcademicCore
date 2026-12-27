// SPDX-License-Identifier: MIT
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Column {
    id: root
    signal newActivity()
    readonly property bool wide: width >= 900
    readonly property var families: ({examen: [Theme.error_ink, Theme.error_bg], entrega: [Theme.warning_ink, Theme.warning_bg], tarea: [Theme.accent_text, Theme.accent_soft]})
    spacing: 18

    AcCardHead {
        width: parent.width
        title: "Exámenes y entregas"
        note: sheet.upcoming.length ? "sincronizado con Calendario" : "nada pendiente"
        AcLink { text: "Ver todas ›"; onClicked: nav.go("learn/subject/activities") }
    }
    GridLayout {
        width: parent.width
        columns: root.width >= 900 ? 4 : root.width >= 560 ? 2 : 1
        columnSpacing: 12; rowSpacing: 12
        Repeater {
            model: sheet.upcoming
            Item {
                id: due
                required property var modelData
                readonly property var tint: root.families[modelData.family]
                objectName: "upcomingCard"
                Layout.fillWidth: true; Layout.preferredWidth: 1; Layout.fillHeight: true
                implicitHeight: Math.max(116, body.implicitHeight + 27)
                Rectangle { width: parent.width; height: 28; radius: 14; color: due.tint[0] }
                CardBack { anchors.fill: parent; anchors.topMargin: 3 }
                Column {
                    id: body
                    x: 14; y: 15
                    width: parent.width - 28
                    RowLayout {
                        width: parent.width
                        Rectangle {
                            implicitWidth: tag.implicitWidth + 16; implicitHeight: tag.implicitHeight + 4; radius: 5
                            color: due.tint[1]
                            AcText { id: tag; anchors.centerIn: parent; text: due.modelData.label; font.pixelSize: 11; font.weight: Font.DemiBold; color: due.tint[0] }
                        }
                        Item { Layout.fillWidth: true }
                        AcText { visible: text !== "—"; text: due.modelData.weight; font.pixelSize: 12; color: Theme.tertiary }
                    }
                    AcText { width: parent.width; topPadding: 6; text: due.modelData.bigDay; font.pixelSize: 19; font.weight: Font.Bold; elide: Text.ElideRight }
                    AcText { width: parent.width; topPadding: 2; text: due.modelData.title; font.pixelSize: 13; font.weight: Font.Medium; elide: Text.ElideRight }
                    AcText { width: parent.width; topPadding: 2; text: due.modelData.note; font.pixelSize: 12; color: due.modelData.tone === "bad" ? Theme.error_ink : Theme.tertiary; elide: Text.ElideRight }
                }
            }
        }
        AbstractButton {
            id: add
            objectName: "addActivity"
            Layout.fillWidth: true; Layout.preferredWidth: 1; Layout.fillHeight: true
            implicitHeight: 116
            text: "Añadir examen, entrega o tarea"
            onClicked: root.newActivity()
            Keys.onReturnPressed: clicked()
            HoverHandler { cursorShape: Qt.PointingHandCursor }
            contentItem: Item {
                Column {
                    anchors.centerIn: parent
                    AcText { anchors.horizontalCenter: parent.horizontalCenter; text: "+"; font.pixelSize: 22; font.weight: Font.Bold; color: Theme.secondary }
                    AcText { horizontalAlignment: Text.AlignHCenter; text: "Añadir examen,\nentrega o tarea"; font.pixelSize: 13; color: Theme.secondary }
                }
            }
            background: Canvas {
                readonly property color line: add.visualFocus || add.hovered ? Theme.accent : Theme.border_control
                onLineChanged: requestPaint()
                onPaint: {
                    var c = getContext("2d")
                    c.reset()
                    c.strokeStyle = line
                    c.lineWidth = add.visualFocus ? 2 : 1
                    c.setLineDash([4, 3])
                    c.roundedRect(1, 1, width - 2, height - 2, 14, 14)
                    c.stroke()
                }
            }
        }
        Repeater { model: root.wide ? Math.max(0, 3 - sheet.upcoming.length) : 0; Item { Layout.fillWidth: true; Layout.preferredWidth: 1 } }
    }

    GridLayout {
        width: parent.width
        columns: root.wide ? 2 : 1
        columnSpacing: 18; rowSpacing: 18
        ColumnLayout {
            Layout.fillWidth: true
            Layout.alignment: Qt.AlignTop
            spacing: 18
            AcCard {
                Layout.fillWidth: true
                AcCardHead {
                    width: parent.width
                    title: "Herramientas"; note: "de la app, para esta asignatura"
                    AcLink { objectName: "pickTools"; text: "personalizar"; onClicked: assign.start(sheet.info.id, sheet.info.name, sheet.ownTools) }
                }
                AcText { visible: sheet.tools.length === 0; text: "Sin herramientas asociadas. Elige las que uses."; font.pixelSize: 13; color: Theme.tertiary }
                GridLayout {
                    visible: sheet.tools.length > 0
                    width: parent.width
                    columns: width >= 480 ? 2 : 1
                    columnSpacing: 8; rowSpacing: 8
                    Repeater {
                        model: sheet.tools
                        AbstractButton {
                            id: tool
                            required property var modelData
                            Layout.fillWidth: true; Layout.preferredWidth: 1
                            padding: 10
                            text: modelData.name
                            Accessible.name: modelData.name + ", " + modelData.where
                            onClicked: nav.go(modelData.route)
                            Keys.onReturnPressed: clicked()
                            HoverHandler { cursorShape: Qt.PointingHandCursor }
                            background: Rectangle { radius: 10; color: Theme.ground; border.width: tool.visualFocus ? 2 : tool.hovered || Theme.contrast === "high" ? 1 : 0; border.color: Theme.accent }
                            contentItem: RowLayout {
                                spacing: 10
                                Rectangle { implicitWidth: 32; implicitHeight: 32; radius: 9; color: Theme.card; border.color: Theme.hairline; AcIcon { anchors.centerIn: parent; size: 16; path: tool.modelData.icon; color: Theme.accent } }
                                ColumnLayout {
                                    spacing: 0
                                    AcText { Layout.fillWidth: true; text: tool.text; font.pixelSize: 13; font.weight: Font.DemiBold; elide: Text.ElideRight }
                                    AcText { Layout.fillWidth: true; text: tool.modelData.where; font.pixelSize: 12; color: Theme.tertiary; elide: Text.ElideRight }
                                }
                            }
                        }
                    }
                }
            }
            AcCard {
                Layout.fillWidth: true
                AcCardHead {
                    width: parent.width
                    title: "Temario"; note: sheet.topics.length ? "" : "sin temas todavía"
                    AcLink { objectName: "addTopic"; text: "+ Añadir tema"; onClicked: topic.start({}) }
                }
                Column {
                    width: parent.width
                    Repeater {
                        model: sheet.topics
                        Column {
                            id: line
                            required property var modelData
                            width: parent.width
                            Rectangle { width: parent.width; height: 1; color: Theme.hairline }
                            GridLayout {
                                width: parent.width
                                columns: width >= 520 ? 3 : 2
                                columnSpacing: 12; rowSpacing: 0
                                Rectangle { Layout.topMargin: 11; Layout.bottomMargin: 11; implicitWidth: 22; implicitHeight: 22; radius: 6; color: Theme.ground; AcText { anchors.centerIn: parent; text: line.modelData.number; font.pixelSize: 12; font.weight: Font.DemiBold; color: Theme.secondary } }
                                AcLink { Layout.fillWidth: true; Layout.minimumWidth: 60; color: Theme.ink; size: 14; text: line.modelData.title; Accessible.name: "Editar el tema " + text; onClicked: topic.start(line.modelData)
                                    contentItem: AcText { text: line.modelData.title; font.underline: parent.hovered || parent.visualFocus; elide: Text.ElideRight } }
                                AcSegmented {
                                    objectName: "rating"
                                    Layout.columnSpan: parent.columns === 2 ? 2 : 1
                                    Layout.bottomMargin: parent.columns === 2 ? 10 : 0
                                    small: true
                                    model: ["No lo llevo", "Regular", "Lo llevo"]
                                    tones: [Theme.error_ink, Theme.warning_ink, Theme.success_ink]
                                    currentIndex: line.modelData.rating
                                    onPicked: index => sheet.rate(line.modelData.title, index)
                                }
                            }
                        }
                    }
                }
            }
        }
        ColumnLayout {
            Layout.preferredWidth: root.wide ? 380 : root.width
            Layout.maximumWidth: root.wide ? 380 : root.width
            Layout.alignment: Qt.AlignTop
            spacing: 18
            AcCard {
                id: marks
                readonly property var g: sheet.grades
                Layout.fillWidth: true
                AcCardHead {
                    width: parent.width
                    size: 14; title: "Notas"
                    AcLink { text: marks.g.id ? "Ver detalle ›" : "Definir la evaluación ›"; onClicked: nav.go("learn/subject/grades") }
                }
                AcText { visible: !marks.g.id; width: parent.width; text: sheet.info.final !== "" ? "Nota final: " + sheet.info.final : "Indica las partes y sus pesos para saber cómo vas y qué necesitas."; font.pixelSize: 13; color: Theme.tertiary; wrapMode: Text.WordWrap }
                RowLayout {
                    visible: !!marks.g.id
                    id: both
                    width: parent.width
                    readonly property real half: (width - 12) / 2
                    Column {
                        Layout.maximumWidth: marks.g.final ? both.width : both.half
                        AcText { text: marks.g.final ? "Nota final" : "Ahora"; font.pixelSize: 12; color: Theme.tertiary }
                        AcText { objectName: "nowMark"; text: marks.g.final || marks.g.mean || ""; font.pixelSize: 28; font.weight: Font.Bold }
                        AcText { width: Math.min(implicitWidth, both.half); wrapMode: Text.WordWrap; text: marks.g.final ? "puesta a mano" : "sobre el " + marks.g.percent + " % evaluado"; font.pixelSize: 12; color: Theme.tertiary }
                    }
                    Item { Layout.fillWidth: true }
                    Column {
                        visible: !marks.g.final
                        AcText { anchors.right: parent.right; text: "Para el 5"; font.pixelSize: 12; color: Theme.tertiary }
                        AcText { objectName: "neededMark"; anchors.right: parent.right; text: marks.g.needed ?? ""; font.pixelSize: 28; font.weight: Font.Bold }
                        AcText { anchors.right: parent.right; width: Math.min(implicitWidth, both.half); wrapMode: Text.WordWrap; horizontalAlignment: Text.AlignRight; text: marks.g.neededNote ?? ""; font.pixelSize: 12; color: Theme.tertiary }
                    }
                }
                GradeBar { visible: !!marks.g.id; width: parent.width; height: 8; obtained: marks.g.obtainedShare ?? 0; lost: marks.g.lostShare ?? 0 }
            }
            AcCard {
                objectName: "studyHoursCard"
                Layout.fillWidth: true
                AcCardHead { width: parent.width; size: 14; title: "Horas de estudio"; note: sheet.totalStudyHours + " h en total" }
                RowLayout {
                    width: parent.width
                    spacing: 6
                    AcField { id: hoursInput; objectName: "studyHoursInput"; Layout.preferredWidth: 68; placeholderText: "1,5"; Accessible.name: "Horas estudiadas" }
                    AcField { id: hoursNote; objectName: "studyHoursNote"; Layout.fillWidth: true; placeholderText: "Tema o práctica…"; Accessible.name: "Nota de estudio"; onAccepted: if (hoursInput.text.trim() !== "" && sheet.logStudyHours(hoursInput.text, hoursNote.text)) { hoursInput.text = ""; hoursNote.text = "" } }
                    AcButton { objectName: "logStudyHours"; small: true; text: "+ Añadir"; enabled: hoursInput.text.trim() !== ""; onClicked: if (sheet.logStudyHours(hoursInput.text, hoursNote.text)) { hoursInput.text = ""; hoursNote.text = "" } }
                }
                AcText { visible: sheet.studyHours.length === 0; text: "Aún no has registrado sesiones de estudio."; font.pixelSize: 12; color: Theme.tertiary }
                Repeater {
                    model: sheet.studyHours
                    RowLayout {
                        id: logRow
                        required property var modelData
                        objectName: "studyHourRow"
                        width: parent.width
                        spacing: 8
                        AcText { text: logRow.modelData.hours + " h"; font.pixelSize: 13; font.weight: Font.DemiBold }
                        AcText { Layout.fillWidth: true; text: logRow.modelData.note || logRow.modelData.date; font.pixelSize: 12; color: Theme.secondary; elide: Text.ElideRight }
                        AcLink { text: "✕"; color: Theme.tertiary; Accessible.name: "Borrar sesión de estudio"; onClicked: sheet.deleteStudyLog(logRow.modelData.id) }
                    }
                }
            }
            AcCard {
                Layout.fillWidth: true
                AcCardHead {
                    width: parent.width
                    size: 14; title: "Profesores"
                    AcLink { objectName: "addStaff"; text: "+ Añadir"; onClicked: person.start({}) }
                }
                AcText { visible: sheet.staff.length === 0; text: "Ninguno todavía."; font.pixelSize: 13; color: Theme.tertiary }
                Repeater {
                    model: sheet.staff
                    Column {
                        id: teacher
                        required property var modelData
                        width: parent.width
                        spacing: 10
                        Rectangle { width: parent.width; height: 1; color: Theme.hairline }
                        RowLayout {
                            width: parent.width
                            spacing: 10
                            Rectangle { implicitWidth: 30; implicitHeight: 30; radius: 15; color: Theme.accent_soft; AcText { anchors.centerIn: parent; text: teacher.modelData.initials; font.pixelSize: 12; font.weight: Font.DemiBold; color: Theme.accent_text } }
                            Column {
                                Layout.fillWidth: true
                                AcText { width: parent.width; text: teacher.modelData.name; font.pixelSize: 13; elide: Text.ElideRight }
                                AcText { width: parent.width; text: teacher.modelData.note; font.pixelSize: 12; color: Theme.tertiary; elide: Text.ElideRight }
                                AcText { visible: text !== ""; width: parent.width; text: [teacher.modelData.email, teacher.modelData.office].filter(x => x).join(" · "); font.pixelSize: 12; color: Theme.secondary; elide: Text.ElideRight }
                                AcLink { visible: teacher.modelData.virtual !== ""; size: 12; text: "Sala virtual"; onClicked: sheet.openLink(teacher.modelData.virtual) }
                            }
                            AcLink { size: 12; text: "editar"; Accessible.name: "Editar a " + teacher.modelData.name; onClicked: person.start(teacher.modelData) }
                        }
                    }
                }
            }
            AcCard {
                Layout.fillWidth: true
                AcCardHead {
                    width: parent.width
                    size: 14; title: "Recursos"
                    AcLink { objectName: "addLink"; text: "+ Añadir"; onClicked: resource.start() }
                }
                GridLayout {
                    width: parent.width
                    columns: 2
                    columnSpacing: 6; rowSpacing: 6
                    Repeater {
                        model: [{id: "", name: "Biblioteca", note: "exámenes, apuntes…", url: ""}]
                                .concat(sheet.info.virtual ? [{id: "", name: "Aula virtual", note: "campus virtual", url: sheet.info.virtual}] : [])
                                .concat(sheet.links)
                        AbstractButton {
                            id: link
                            required property var modelData
                            objectName: "resource"
                            Layout.fillWidth: true; Layout.preferredWidth: 1
                            padding: 8
                            text: modelData.name
                            Accessible.name: modelData.name + ", " + modelData.note
                            onClicked: modelData.url === "" ? nav.go("library:" + sheet.info.id) : sheet.openLink(modelData.url)
                            Keys.onReturnPressed: clicked()
                            Keys.onDeletePressed: if (modelData.id !== "") unlink.ask(modelData)
                            HoverHandler { cursorShape: Qt.PointingHandCursor }
                            background: Rectangle { radius: 8; color: Theme.ground; border.width: link.visualFocus ? 2 : link.hovered || Theme.contrast === "high" ? 1 : 0; border.color: Theme.accent }
                            contentItem: RowLayout {
                                spacing: 8
                                AcText { Layout.preferredWidth: 20; horizontalAlignment: Text.AlignHCenter; text: link.text.charAt(0).toUpperCase(); font.pixelSize: 11; font.weight: Font.Bold; color: Theme.secondary }
                                ColumnLayout {
                                    spacing: 0
                                    AcText { Layout.fillWidth: true; text: link.text; font.pixelSize: 13; font.weight: Font.Medium; elide: Text.ElideRight }
                                    AcText { Layout.fillWidth: true; text: link.modelData.note; font.pixelSize: 11; color: Theme.tertiary; elide: Text.ElideRight }
                                }
                                AcLink { visible: link.modelData.id !== ""; size: 12; color: Theme.tertiary; text: "×"; Accessible.name: "Eliminar el enlace " + link.text; onClicked: unlink.ask(link.modelData) }
                            }
                        }
                    }
                }
            }
        }
    }

    AssignTools { id: assign; onChosenTools: (id, tools) => sheet.assignTools(tools) }

    AcFormDialog {
        id: topic
        objectName: "topicDialog"
        property string topicId
        function start(t) { sheet.clearFormError(); topicId = t.id ?? ""; topicTitle.text = t.title ?? ""; topicText.text = t.description ?? ""; open(); topicTitle.focusInput() }
        title: topicId ? "Editar tema" : "Nuevo tema"
        error: sheet.formError
        save: function() { return sheet.saveTopic(topicId, topicTitle.text, topicText.text) }
        extra: AcLink { visible: topic.topicId !== ""; text: "Eliminar"; color: Theme.error_ink; onClicked: if (sheet.removeTopic(topic.topicId)) topic.close() }
        AcField { id: topicTitle; objectName: "topicTitle"; width: parent.width; label: "Título" }
        AcField { id: topicText; width: parent.width; label: "Contenidos (opcional)"; placeholderText: "Convolución · Sistemas lineales…" }
    }

    AcFormDialog {
        id: person
        objectName: "staffDialog"
        property string personId
        function start(p) {
            sheet.clearFormError()
            personId = p.id ?? ""
            fullName.text = p.name ?? ""; role.text = p.role ?? ""; groups.text = p.groups ?? ""
            email.text = p.email ?? ""; office.text = p.office ?? ""; hall.text = p.virtual ?? ""
            open()
            if (personId) role.focusInput(); else fullName.focusInput()
        }
        title: personId ? fullName.text : "Añadir profesor"
        error: sheet.formError
        save: function() { return sheet.saveStaff({id: personId, name: fullName.text, role: role.text, groups: groups.text, email: email.text, office: office.text, virtual: hall.text}) }
        extra: AcLink { visible: person.personId !== ""; text: "Quitar"; color: Theme.error_ink; onClicked: if (sheet.removeStaff(person.personId)) person.close() }
        AcField { id: fullName; objectName: "staffName"; visible: person.personId === ""; width: parent.width; label: "Nombre" }
        AcField { id: role; width: parent.width; label: "Función"; placeholderText: "responsable, docente, laboratorio…" }
        AcField { id: groups; width: parent.width; label: "Grupos" }
        AcField { id: email; width: parent.width; label: "Correo" }
        AcField { id: office; width: parent.width; label: "Despacho" }
        AcField { id: hall; width: parent.width; label: "Sala virtual (enlace)"; placeholderText: "https://…" }
    }

    AcFormDialog {
        id: resource
        objectName: "linkDialog"
        function start() { sheet.clearFormError(); linkName.text = ""; linkUrl.text = ""; open(); linkName.focusInput() }
        title: "Añadir enlace"
        saveText: "Añadir"
        error: sheet.formError
        save: function() { return sheet.addLink(linkName.text, linkUrl.text) }
        AcField { id: linkName; objectName: "linkName"; width: parent.width; label: "Nombre"; placeholderText: "Atenea, Wuolah, grupo de clase…" }
        AcField { id: linkUrl; objectName: "linkUrl"; width: parent.width; label: "Enlace"; placeholderText: "https://…" }
    }

    AcConfirmDialog {
        id: unlink
        property var target: ({})
        function ask(link) { target = link; open() }
        title: "¿Eliminar el enlace?"
        message: (target.name ?? "") + "\n" + (target.url ?? "")
        acceptText: "Eliminar"
        onAccepted: sheet.removeLink(target.id)
    }
}
