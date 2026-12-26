// SPDX-License-Identifier: MIT
// Importar: qué parece cada archivo. Se revisa antes de guardar.
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

AcFormDialog {
    id: root
    objectName: "importForm"
    readonly property var rows: shelf.proposals
    readonly property bool wide: width >= 760
    width: Math.min(960, parent ? parent.width - 40 : 960)
    title: "Importar" + (rows.length ? " · " + rows.length + (rows.length === 1 ? " archivo" : " archivos") : "")
    saveText: shelf.busy ? "Espera…" : "Importar " + shelf.ready
    closePolicy: Popup.CloseOnEscape
    save: () => { if (!shelf.busy && shelf.ready > 0) shelf.take(); return false }  // lo cierra el puente al terminar
    onRejected: shelf.cancelImport()
    Connections { target: shelf; function onImportChanged() { if (shelf.importing) root.open(); else root.close() } }

    AcText { width: parent.width; text: root.rows.length ? "Clasificados por el nombre y el principio del texto. Revisa lo que no esté claro." : "Elige archivos o una carpeta. Se guarda una copia y se propone dónde va cada uno; nada se importa hasta que lo confirmes."; font.pixelSize: 13; color: Theme.secondary; wrapMode: Text.WordWrap }
    AcText { objectName: "importError"; visible: shelf.errorMessage !== ""; width: parent.width; text: shelf.errorMessage; color: Theme.error_ink; wrapMode: Text.WordWrap }
    Repeater {
        model: root.rows.length
        GridLayout {
            id: row
            required property int index
            readonly property var file: root.rows[index] ?? ({name: "", subject: "", category: "", note: "", level: "", levelTone: "", state: "", stateTone: "", error: ""})
            objectName: "proposal"
            width: parent.width
            columns: root.wide ? 5 : 2
            columnSpacing: 12; rowSpacing: 6
            Column {
                Layout.fillWidth: true; Layout.preferredWidth: 3; Layout.columnSpan: root.wide ? 1 : 2
                AcText { width: parent.width; text: row.file.name; textFormat: Text.PlainText; font.pixelSize: 13; font.weight: Font.Medium; elide: Text.ElideMiddle }
                AcText { visible: text !== ""; width: parent.width; text: row.file.note; font.pixelSize: 12; color: Theme.tertiary; elide: Text.ElideRight }
            }
            OptionBox { objectName: "rowSubject"; Layout.columnSpan: root.wide ? 1 : 2; Layout.fillWidth: true; Layout.preferredWidth: 2; enabled: row.file.error === ""; name: "Asignatura de " + row.file.name; options: shelf.importSubjects; value: row.file.subject; onChosen: id => shelf.setProposal(row.index, "subject_id", id) }
            OptionBox { objectName: "rowCategory"; Layout.columnSpan: root.wide ? 1 : 2; Layout.fillWidth: true; Layout.preferredWidth: 2; enabled: row.file.error === ""; name: "Qué es " + row.file.name; options: shelf.importCategories; value: row.file.category; onChosen: id => shelf.setProposal(row.index, "category", id) }
            Flow {
                Layout.fillWidth: true; Layout.preferredWidth: 2
                spacing: 6
                AcTag { text: row.file.level ? "seguridad " + row.file.level : ""; tone: row.file.levelTone }
                AcTag { text: row.file.state; tone: row.file.stateTone }
            }
            AcLink { objectName: "dropRow"; Layout.alignment: Qt.AlignRight; text: "✕"; color: Theme.tertiary; Accessible.name: "No importar " + row.file.name; onClicked: shelf.dropProposal(row.index) }
        }
    }
    Flow {
        width: parent.width
        spacing: 8
        AcButton { objectName: "chooseFiles"; text: "Elegir archivos…"; enabled: !shelf.busy; onClicked: shelf.chooseFiles() }
        AcButton { objectName: "chooseFolder"; text: "Importar carpeta…"; enabled: !shelf.busy; onClicked: shelf.chooseFolder() }
        AcText { visible: shelf.busy; height: 34; verticalAlignment: Text.AlignVCenter; text: shelf.step; font.pixelSize: 12; color: Theme.tertiary }
        AcButton { objectName: "stopImport"; visible: shelf.busy; text: "Parar"; onClicked: shelf.stop() }
    }
}
