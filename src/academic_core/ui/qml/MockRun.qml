// SPDX-License-Identifier: MIT
// Un simulacro generado: primero se contesta con el tiempo corriendo; al terminar se corrige y se le pone nota.
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Column {
    id: root
    objectName: "mockRun"
    readonly property var run: trials.run
    readonly property var items: run.items ?? []
    readonly property bool marking: run.marking ?? false
    spacing: 16

    Timer { interval: 1000; repeat: true; running: root.visible && !root.marking && root.items.length > 0; onTriggered: trials.tick() }

    GridLayout {
        width: parent.width
        columns: width >= 640 ? 2 : 1
        rowSpacing: 10
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 2
            AcText { Layout.fillWidth: true; text: root.run.title ?? ""; font.pixelSize: 24; font.weight: Font.Bold; wrapMode: Text.WordWrap; Accessible.role: Accessible.Heading; Accessible.name: text }
            AcText { Layout.fillWidth: true; text: root.marking ? "Corregido. Pon los puntos de los que no se corrigen solos y guarda la nota." : "Sin pistas ni soluciones hasta que termines."; color: Theme.secondary; wrapMode: Text.WordWrap }
        }
        Flow {
            Layout.fillWidth: parent.columns === 1
            Layout.preferredWidth: [remaining, total, leave, finish, keep].reduce((sum, c) => sum + (c.visible ? c.implicitWidth + spacing : 0), 0)
            spacing: 10
            AcText { id: remaining; objectName: "remaining"; visible: !root.marking; height: 33; verticalAlignment: Text.AlignVCenter; text: trials.remaining; font.pixelSize: 20; font.weight: Font.Bold; color: trials.remaining === "Tiempo" ? Theme.error_ink : Theme.ink; Accessible.name: "Tiempo que queda: " + text }
            AcText { id: total; objectName: "total"; visible: root.marking; height: 33; verticalAlignment: Text.AlignVCenter; text: "Nota " + trials.total; font.pixelSize: 20; font.weight: Font.Bold }
            AcButton { id: leave; objectName: "leave"; text: "Abandonar"; kind: "ghost"; onClicked: leaving.open() }
            AcButton { id: finish; objectName: "finish"; visible: !root.marking; text: "Terminar y corregir"; kind: "primary"; onClicked: ending.open() }
            AcButton { id: keep; objectName: "saveMark"; visible: root.marking; text: "Guardar la nota"; kind: "primary"; onClicked: trials.saveMark() }
        }
    }
    AcText { objectName: "runError"; visible: root.marking && trials.formError !== ""; width: parent.width; text: trials.formError; color: Theme.error_ink; wrapMode: Text.WordWrap; Accessible.role: Accessible.AlertMessage; Accessible.name: text }

    Repeater {
        model: root.items.length
        AcCard {
            id: item
            required property int index
            readonly property var entry: root.items[index] ?? {}
            objectName: "mockItem"
            width: root.width
            RowLayout {
                width: parent.width
                AcText { Layout.fillWidth: true; text: item.entry.title ?? ""; font.pixelSize: 15; font.weight: Font.DemiBold }
                AcTag { visible: root.marking; text: item.entry.verdict ?? ""; tone: item.entry.tone ?? "" }
                AcText { text: item.entry.points ?? ""; font.pixelSize: 12; color: Theme.tertiary }
            }
            AcText { width: parent.width; text: item.entry.text ?? ""; textFormat: Text.PlainText; font.pixelSize: 15; lineHeight: 1.35; wrapMode: Text.Wrap }
            Flow { visible: (item.entry.data ?? []).length > 0; width: parent.width; spacing: 6; Repeater { model: item.entry.data ?? []; AcTag { required property string modelData; text: modelData } } }
            Loader { objectName: "figure"; visible: active; active: item.entry?.box?.items !== undefined; width: parent.width; sourceComponent: SimSheet { box: item.entry?.box; most: 320 } }
            AnswerFields {
                width: parent.width
                form: item.entry
                locked: root.marking
                onWrote: (name, text) => trials.write(item.index, name, text)
                onChose: index => trials.choose(item.index, index)
            }
            Column {
                visible: root.marking
                width: parent.width
                spacing: 8
                Rectangle { width: parent.width; height: 1; color: Theme.hairline }
                AcText { visible: text !== ""; width: parent.width; text: item.entry.why ?? ""; textFormat: Text.PlainText; font.pixelSize: 13; color: Theme.secondary; wrapMode: Text.Wrap }
                AcText { visible: (item.entry.solution ?? []).length > 0; width: parent.width; text: "Solución (" + (item.entry.from ?? "") + ")\n" + (item.entry.solution ?? []).join("\n"); textFormat: Text.PlainText; font.pixelSize: 13; wrapMode: Text.Wrap }
                Row {
                    spacing: 8
                    AcText { height: 34; verticalAlignment: Text.AlignVCenter; text: "Puntos"; font.weight: Font.DemiBold }
                    LiveField { objectName: "score"; visible: item.entry.own ?? false; width: 80; name: "Puntos del " + (item.entry.title ?? "").toLowerCase(); value: item.entry.score ?? ""; onTyped: text => trials.score(item.index, text) }
                    AcText { height: 34; verticalAlignment: Text.AlignVCenter; text: (item.entry.own ? "" : (item.entry.score ?? "") + " ") + "de " + (item.entry.max ?? "") }
                }
            }
        }
    }
    AcConfirmDialog { id: ending; title: "Terminar el simulacro"; message: "Se corrige lo que has contestado y ya no se puede cambiar."; acceptText: "Terminar"; onAccepted: trials.finish() }
    AcConfirmDialog { id: leaving; title: "Abandonar el simulacro"; message: root.marking ? "No se guarda la nota. Lo que ya se ha corregido sigue contando en cada ejercicio." : "Se pierde lo que has contestado."; acceptText: "Abandonar"; onAccepted: trials.abandon() }
}
