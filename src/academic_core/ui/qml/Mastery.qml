// SPDX-License-Identifier: MIT
// UI-6: dominio por tema. Datos de `mastery` (qml_mastery.py); medidas de la maqueta (V.mastery).
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

PageFlick {
    id: root
    readonly property bool wide: width >= 900
    readonly property bool some: mastery.rows.length > 0

    Component.onCompleted: mastery.refresh()

    AcToast { id: toast }
    Connections { target: mastery; function onSaid(text) { toast.show(text) } }

    component EvidenceBar: Item {
        id: track
        required property var entry
        implicitHeight: 18
        Rectangle { anchors.verticalCenter: parent.verticalCenter; width: parent.width; height: 6; radius: 3; color: Theme.ground; border.width: Theme.contrast === "high" ? 1 : 0; border.color: Theme.hairline }
        Rectangle { anchors.verticalCenter: parent.verticalCenter; x: track.entry.low * parent.width; width: Math.max(4, (track.entry.high - track.entry.low) * parent.width); height: 6; radius: 3; color: Qt.alpha(Theme.accent, 0.35) }
        Column { x: mastery.goal * parent.width; spacing: 2; Repeater { model: 5; Rectangle { width: 1; height: 2; color: Theme.secondary } } }
        Rectangle { anchors.verticalCenter: parent.verticalCenter; x: track.entry.mean * parent.width - 1.5; width: 3; height: 14; radius: 1; color: Theme.accent }
    }

    AcText { width: parent.width; text: "Dominio"; font.pixelSize: 26; font.weight: Font.Bold; Accessible.role: Accessible.Heading; Accessible.name: text }
    AcText { width: parent.width; topPadding: 2; text: "Lo que tú dices y lo que dicen tus ejercicios y simulacros"; color: Theme.secondary; wrapMode: Text.WordWrap }
    Item { width: 1; height: 16 }
    AcText { visible: mastery.errorMessage !== ""; width: parent.width; bottomPadding: 12; text: mastery.errorMessage + " " + mastery.errorAction; color: Theme.error_ink; wrapMode: Text.WordWrap }
    SubjectChips { width: parent.width; source: mastery }
    Item { width: 1; height: 16 }

    AcCard {
        objectName: "noTopics"
        visible: !root.some
        width: parent.width
        AcText { width: parent.width; text: mastery.subject === "" ? "No tienes ninguna asignatura en curso." : mastery.subjectName + " aún no tiene temas"; font.pixelSize: 15; font.weight: Font.DemiBold; wrapMode: Text.WordWrap }
        AcText { visible: mastery.subject !== ""; width: parent.width; text: "Escribe los temas en la ficha de la asignatura o cópialos de la guía docente para seguir tu dominio por tema y concepto."; color: Theme.secondary; wrapMode: Text.WordWrap }
        AcButton { text: mastery.subject === "" ? "Ver asignaturas" : "Abrir la ficha de la asignatura"; kind: "primary"; onClicked: nav.go(mastery.subject === "" ? "learn/subjects" : mastery.subject) }
    }

    GridLayout {
        visible: root.some
        width: parent.width
        columns: root.wide ? 4 : 2
        columnSpacing: 12; rowSpacing: 12
        Repeater {
            model: mastery.tiles
            AcCard {
                required property var modelData
                objectName: "tile"
                Layout.fillWidth: true; Layout.preferredWidth: 1; Layout.fillHeight: true
                Column {
                    width: parent.width
                    spacing: 2
                    AcText { text: modelData.value; font.pixelSize: 22; font.weight: Font.Bold }
                    AcText { width: parent.width; text: modelData.note; font.pixelSize: 12; color: Theme.secondary; wrapMode: Text.WordWrap }
                }
            }
        }
        AcCard {
            visible: mastery.step.title !== undefined
            Layout.fillWidth: true; Layout.preferredWidth: root.wide ? 2 : 1; Layout.fillHeight: true
            AcText { text: "Siguiente paso"; font.pixelSize: 12; color: Theme.secondary }
            AbstractButton {
                id: next
                objectName: "nextStep"
                width: parent.width
                text: (mastery.step.title ?? "") + "\u00a0›"
                onClicked: nav.go(mastery.step.route)
                Keys.onReturnPressed: clicked()
                HoverHandler { cursorShape: Qt.PointingHandCursor }
                contentItem: AcText { text: next.text; font.pixelSize: 15; font.weight: Font.DemiBold; font.underline: next.hovered || next.visualFocus; wrapMode: Text.WordWrap }
            }
        }
    }
    Item { visible: root.some; width: 1; height: 16 }

    Item {
        visible: root.some
        width: parent.width
        height: list.implicitHeight + 8
        CardBack { anchors.fill: parent }
        Column {
            id: list
            x: 1; y: 4
            width: parent.width - 2
            component Head: AcText { font.pixelSize: 12; font.weight: Font.DemiBold; color: Theme.tertiary; elide: Text.ElideRight }
            RowLayout {
                visible: root.wide
                x: 18
                width: parent.width - 36
                height: 34
                spacing: 14
                Head { Layout.fillWidth: true; text: "Tema" }
                Head { Layout.preferredWidth: 218; text: "Tú dices" }
                Head { Layout.preferredWidth: 230; text: "Tus resultados · media · ┆ 70 %" }
                Item { Layout.preferredWidth: 150 }
            }
            Repeater {
                model: mastery.rows.length
                Column {
                    id: row
                    required property int index
                    readonly property var topic: mastery.rows[index] ?? {id: "", number: 0, title: "", rating: -1, note: "", known: false, mean: 0, low: 0, high: 0, percent: "", range: "", flag: "", tone: "", open: false, concepts: []}
                    width: list.width
                    Rectangle { visible: root.wide || row.index > 0; x: 18; width: parent.width - 36; height: 1; color: Theme.hairline }
                    GridLayout {
                        x: 18
                        width: parent.width - 36
                        columns: root.wide ? 4 : 1
                        columnSpacing: 14; rowSpacing: 8
                        AbstractButton {
                            id: name
                            objectName: "topicRow"
                            Layout.fillWidth: true
                            topPadding: 11 - Theme.row_cut; bottomPadding: root.wide ? topPadding : 4
                            text: row.topic.title
                            Accessible.name: text + ", " + row.topic.note + ", " + row.topic.range
                            Accessible.checkable: true
                            Accessible.checked: row.topic.open
                            onClicked: mastery.fold(row.topic.id)
                            Keys.onReturnPressed: clicked()
                            HoverHandler { cursorShape: Qt.PointingHandCursor }
                            contentItem: RowLayout {
                                spacing: 9
                                AcText { text: row.topic.open ? "▾" : "▸"; color: Theme.tertiary }
                                TopicNumber { number: row.topic.number }
                                ColumnLayout {
                                    Layout.fillWidth: true; Layout.minimumWidth: 0
                                    spacing: 1
                                    AcText { Layout.fillWidth: true; text: name.text; font.weight: Font.DemiBold; elide: Text.ElideRight; font.underline: name.hovered }
                                    AcText { Layout.fillWidth: true; text: row.topic.note; font.pixelSize: 12; color: Theme.tertiary; elide: Text.ElideRight }
                                }
                            }
                            background: Rectangle { color: "transparent"; radius: 6; border.width: name.visualFocus ? 2 : 0; border.color: Theme.accent }
                        }
                        Item {
                            Layout.preferredWidth: 218
                            implicitHeight: said.implicitHeight
                            AcSegmented {
                                id: said
                                objectName: "rating"
                                small: true
                                controlled: true
                                model: ["No lo llevo", "Regular", "Lo llevo"]
                                tones: [Theme.error_ink, Theme.warning_ink, Theme.success_ink]
                                currentIndex: row.topic.rating
                                onPicked: index => mastery.rate(row.topic.id, index)
                                Accessible.name: "Tú dices de " + row.topic.title
                            }
                        }
                        RowLayout {
                            Layout.preferredWidth: 230
                            Layout.fillWidth: !root.wide
                            spacing: 10
                            Accessible.role: Accessible.StaticText
                            Accessible.name: row.topic.percent + ", " + row.topic.range
                            EvidenceBar { visible: row.topic.known; Layout.fillWidth: true; entry: row.topic }
                            AcText { visible: !row.topic.known; Layout.fillWidth: true; text: row.topic.range; font.pixelSize: 12; color: Theme.tertiary }
                            AcText { objectName: "percent"; Layout.preferredWidth: 42; horizontalAlignment: Text.AlignRight; text: row.topic.percent; font.weight: Font.DemiBold }
                        }
                        Item {
                            visible: root.wide || row.topic.flag !== ""
                            Layout.preferredWidth: 150
                            implicitHeight: flag.implicitHeight
                            Rectangle {
                                id: flag
                                objectName: "flag"
                                readonly property var pair: ({ok: [Theme.success_bg, Theme.success_ink], bad: [Theme.error_bg, Theme.error_ink], warn: [Theme.warning_bg, Theme.warning_ink]})[row.topic.tone] ?? [Theme.ground, Theme.secondary]
                                visible: row.topic.flag !== ""
                                implicitHeight: flagText.implicitHeight + 6
                                width: Math.min(root.wide ? 150 : 300, flagText.implicitWidth + 14); radius: 5
                                color: pair[0]
                                border.width: Theme.contrast === "high" ? 1 : 0
                                border.color: pair[1]
                                AcText { id: flagText; anchors.centerIn: parent; width: Math.min(implicitWidth, root.wide ? 136 : 286); text: row.topic.flag; font.pixelSize: 11; font.weight: Font.Bold; color: flag.pair[1]; wrapMode: Text.WordWrap }
                            }
                        }
                    }
                    Item { visible: !root.wide; width: 1; height: 10 }
                    Column {
                        visible: row.topic.open
                        x: 18
                        width: parent.width - 36
                        leftPadding: 34; bottomPadding: 12
                        AcText { visible: row.topic.concepts.length === 0; width: parent.width - 34; text: "Este tema no tiene conceptos. Escríbelos en la ficha de la asignatura, separados con «·»."; font.pixelSize: 13; color: Theme.tertiary; wrapMode: Text.WordWrap }
                        Repeater {
                            model: row.topic.open ? row.topic.concepts : []
                            GridLayout {
                                id: concept
                                required property var modelData
                                objectName: "conceptRow"
                                width: parent.width - 34
                                columns: width >= 480 ? 4 : 2
                                columnSpacing: 10; rowSpacing: 0
                                Rectangle { implicitWidth: 9; implicitHeight: 9; radius: 4.5; color: ({ok: Theme.success_ink, bad: Theme.error_ink, "new": Theme.accent_soft})[concept.modelData.tone] ?? "transparent"; border.width: ["ok", "bad"].includes(concept.modelData.tone) ? 0 : 1; border.color: concept.modelData.tone === "new" ? Theme.accent : Theme.border_control }
                                AcText { Layout.fillWidth: true; Layout.topMargin: 6; Layout.bottomMargin: 6; text: concept.modelData.name; font.pixelSize: 13; elide: Text.ElideRight }
                                AcText { Layout.column: concept.columns === 2 ? 1 : 2; Layout.row: concept.columns === 2 ? 1 : 0; Layout.preferredWidth: 170; Layout.minimumWidth: concept.columns === 4 ? 170 : 0; text: concept.modelData.note; font.pixelSize: 12; color: Theme.tertiary }
                                AcLink { objectName: "practise"; readonly property bool some: concept.modelData.total > 0; size: 12; Layout.preferredWidth: 62; Layout.column: concept.columns === 2 ? 1 : 3; Layout.row: concept.columns === 2 ? 2 : 0; text: some ? "Practicar" : "+ Añadir"; Accessible.name: (some ? "Practicar " : "Añadir ejercicios de ") + concept.modelData.name; onClicked: nav.go(concept.modelData.route) }
                            }
                        }
                    }
                }
            }
        }
    }
    AcText {
        visible: root.some
        width: parent.width
        topPadding: 12
        text: "«Tú dices» es la misma valoración del temario de la ficha. «Tus resultados»: media de Beta(1 + aciertos, 1 + fallos). Cuenta el último intento de cada ejercicio, y cada tema de un simulacro cuenta 2, repartidos según los puntos. La franja es un intervalo aproximado del 90 %: si es ancha hay poca evidencia, no mal resultado. Listo para el final: 4 pruebas o más y media de al menos el 70 %."
        font.pixelSize: 12
        color: Theme.tertiary
        wrapMode: Text.WordWrap
    }
}
