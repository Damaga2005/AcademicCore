// SPDX-License-Identifier: MIT
// «Preparar examen»: el próximo con fecha, qué cae en los finales y lo que ha caído de cada tema.
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Column {
    id: root
    objectName: "libraryPrep"
    spacing: 18
    readonly property var data_: shelf.prep
    readonly property var next: data_.next ?? null
    readonly property var topics: data_.topics ?? []
    component Label: AcText { width: parent.width; font.pixelSize: 12; font.weight: Font.DemiBold; font.capitalization: Font.AllUppercase; font.letterSpacing: 0.5; color: Theme.secondary; wrapMode: Text.WordWrap }
    component Number: Rectangle { property int n; implicitWidth: 22; implicitHeight: 22; radius: 6; color: Theme.ground; AcText { anchors.centerIn: parent; text: parent.n; font.pixelSize: 12; font.weight: Font.Bold; color: Theme.secondary } }
    component Line: AbstractButton {
        id: line
        property bool ticked: false
        property bool tick: false
        property string side
        property string tag
        width: parent.width
        topPadding: 6; bottomPadding: 6
        Keys.onReturnPressed: clicked()
        HoverHandler { cursorShape: Qt.PointingHandCursor }
        contentItem: RowLayout {
            spacing: 8
            AcText { visible: line.tick; text: line.ticked ? "✓" : "○"; color: line.ticked ? Theme.success_ink : Theme.tertiary; Accessible.ignored: true }
            AcText { Layout.fillWidth: true; text: line.text; font.pixelSize: 13; elide: Text.ElideRight; color: line.hovered ? Theme.accent_text : Theme.ink }
            AcText { visible: line.side !== ""; text: line.side; font.pixelSize: 13; font.weight: Font.DemiBold }
            AcTag { text: line.tag; tone: line.tag === "solución" ? "ok" : "" }
        }
        background: Rectangle { color: "transparent"; border.width: line.visualFocus ? 2 : 0; border.color: Theme.accent; Rectangle { y: parent.height - 1; width: parent.width; height: 1; color: Theme.hairline } }
    }

    AcCard {
        visible: !root.next
        width: parent.width
        AcText { objectName: "noNext"; width: parent.width; text: "No hay ningún examen pendiente con fecha. Añádelo en Actividades de la asignatura y aquí saldrá qué te falta por hacer."; color: Theme.secondary; wrapMode: Text.WordWrap }
    }
    AcCard {
        id: nextCard
        objectName: "nextExam"
        visible: !!root.next
        width: parent.width
        Rectangle { parent: nextCard; y: 12; width: 3; height: parent.height - 24; radius: 1.5; color: Theme.error_ink }
        AcText { width: parent.width; text: root.next ? root.next.title : ""; font.pixelSize: 15; font.weight: Font.DemiBold; wrapMode: Text.WordWrap }
        GridLayout {
            width: parent.width
            columns: width >= 820 ? 3 : width >= 540 ? 2 : 1
            columnSpacing: 24; rowSpacing: 16
            Column {
                Layout.fillWidth: true; Layout.preferredWidth: 1; Layout.alignment: Qt.AlignTop
                spacing: 6
                Label { text: "Exámenes · " + (root.next ? root.next.done : "") }
                AcProgressBar { width: parent.width; height: 4; value: root.next ? root.next.share : 0; tint: Theme.success_ink }
                AcText { visible: !!root.next && root.next.exams.length === 0; width: parent.width; text: "No tienes ninguno de este tipo."; font.pixelSize: 12; color: Theme.tertiary; wrapMode: Text.WordWrap }
                Repeater { model: root.next ? root.next.exams : []; Line { required property var modelData; objectName: "nextFile"; tick: true; ticked: modelData.mark !== ""; text: modelData.name; side: modelData.mark; tag: modelData.mark !== "" ? "" : modelData.solved ? "solución" : "sin sol."; onClicked: shelf.open(nav.shelfId, modelData.id) } }
                AcButton { objectName: "mock"; visible: !!root.next && root.next.first !== ""; kind: "primary"; text: "▶ Simulacro: " + (root.next ? root.next.firstName : ""); onClicked: { shelf.open(nav.shelfId, root.next.first); shelf.startMock() } }
            }
            Column {
                Layout.fillWidth: true; Layout.preferredWidth: 1; Layout.alignment: Qt.AlignTop
                spacing: 6
                Label { text: "Problemas por tema" }
                AcText { visible: root.topics.length === 0; width: parent.width; text: "La asignatura no tiene temario."; font.pixelSize: 12; color: Theme.tertiary; wrapMode: Text.WordWrap }
                Repeater { model: root.topics; Line { required property var modelData; text: modelData.number + " · " + modelData.title; side: modelData.problems > 0 ? modelData.problems + " ej." : ""; tag: modelData.asked ? "+" + modelData.asked + " de examen" : ""; onClicked: shelf.setTab("ej"); enabled: modelData.problems > 0 } }
            }
            Column {
                Layout.fillWidth: true; Layout.preferredWidth: 1; Layout.alignment: Qt.AlignTop
                spacing: 6
                Label { text: "Tus apuntes" }
                AcText { visible: !!root.next && root.next.notes.length === 0; width: parent.width; text: "Aún no tienes apuntes de esta asignatura."; font.pixelSize: 12; color: Theme.tertiary; wrapMode: Text.WordWrap }
                Repeater { model: root.next ? root.next.notes : []; Line { required property var modelData; text: modelData.name; onClicked: shelf.open(nav.shelfId, modelData.id) } }
                Label { visible: !!root.next && root.next.before.length > 0; topPadding: 8; text: "Repasar de otras asignaturas" }
                Repeater { model: root.next ? root.next.before : []; Line { required property var modelData; text: modelData.name + " ›"; onClicked: nav.go("library:" + modelData.id) } }
            }
        }
    }

    AcCard {
        visible: root.topics.length > 0
        width: parent.width
        AcCardHead { width: parent.width; title: "Qué cae en los finales"; note: root.data_.total ? root.data_.total + " del formato actual, con apartados" : "" }
        AcText { objectName: "noFrequency"; visible: !root.data_.total; width: parent.width; text: "Para saberlo, abre los finales y ponles sus apartados con el tema de cada uno."; font.pixelSize: 13; color: Theme.tertiary; wrapMode: Text.WordWrap }
        Repeater {
            model: root.data_.total ? root.topics : []
            RowLayout {
                id: freq
                required property var modelData
                objectName: "frequency"
                width: parent.width
                spacing: 10
                Accessible.role: Accessible.StaticText
                Accessible.name: modelData.title + ": " + modelData.times + " de " + root.data_.total
                Number { n: freq.modelData.number }
                AcText { Layout.preferredWidth: freq.width * (freq.width >= 600 ? 0.4 : 0.55); text: freq.modelData.title; font.pixelSize: 13; elide: Text.ElideRight }
                AcProgressBar { Layout.fillWidth: true; Layout.minimumWidth: 30; implicitHeight: 6; value: freq.modelData.share; tint: Theme.series[(freq.modelData.number - 1) % Theme.series.length]; Accessible.ignored: true }
                AcText { text: freq.modelData.times + " de " + root.data_.total; font.pixelSize: 12; font.weight: Font.DemiBold }
            }
        }
    }

    AcCardHead { visible: root.topics.some(t => t.groups.length > 0); width: parent.width; title: "Han caído en examen, por tema"; note: "pulsa un examen para abrirlo" }
    Repeater {
        model: root.topics.filter(t => t.groups.length > 0)
        AcCard {
            id: block
            required property var modelData
            width: root.width
            RowLayout { width: parent.width; spacing: 10; Number { n: block.modelData.number } AcText { Layout.fillWidth: true; text: block.modelData.title; font.weight: Font.DemiBold; elide: Text.ElideRight } }
            Repeater {
                model: block.modelData.groups
                Column {
                    id: group
                    required property var modelData
                    objectName: "asked"
                    width: parent.width
                    spacing: 5
                    AcText { width: parent.width; text: group.modelData.times + "× · " + group.modelData.text; textFormat: Text.PlainText; font.pixelSize: 13; elide: Text.ElideRight; maximumLineCount: 2; wrapMode: Text.Wrap }
                    Flow {
                        width: parent.width
                        spacing: 6
                        Repeater { model: group.modelData.exams; AcButton { required property var modelData; small: true; text: modelData.name; onClicked: shelf.open(nav.shelfId, modelData.id, modelData.page) } }
                        AcText { visible: group.modelData.more > 0; height: 25; verticalAlignment: Text.AlignVCenter; text: "+" + group.modelData.more; font.pixelSize: 12; color: Theme.tertiary }
                    }
                }
            }
        }
    }
}
