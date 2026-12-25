// SPDX-License-Identifier: MIT
// «Lo que piden»: el enunciado leído y qué hay escrito para cada punto.
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

AcCard {
    id: root
    objectName: "statement"
    readonly property var st: report.statement
    readonly property bool read: st.source !== undefined
    property bool pasting: false

    component Hint: AcText { width: parent.width; font.pixelSize: 12; color: Theme.tertiary; wrapMode: Text.WordWrap }

    AcCardHead { width: parent.width; title: "Lo que piden"; size: 13; note: root.read ? root.st.source : "enunciado"; AcLink { objectName: "dropStatement"; visible: root.read; text: "Quitar"; color: Theme.secondary; onClicked: drop.open() } }

    // -- sin enunciado
    Hint { visible: !root.read; text: "Elige el PDF del enunciado: se sacan los apartados, qué tipo de cosa pide cada uno y las condiciones de entrega, y el informe se va comprobando contra esa lista." }
    Flow {
        visible: !root.read
        width: parent.width
        spacing: 8
        AcButton { objectName: "chooseStatement"; text: "Elegir enunciado (PDF)…"; kind: "primary"; onClicked: report.chooseStatement() }
        Repeater { model: report.pdfs; AcButton { required property var modelData; objectName: "bankStatement"; width: Math.min(implicitWidth, root.width - 40); text: "Usar " + modelData.name; onClicked: report.readStatement(modelData.id) } }
        AcButton { objectName: "paste"; text: "Pegar texto"; kind: "ghost"; onClicked: root.pasting = !root.pasting }
    }
    NoteBox { id: pasted; objectName: "pasted"; visible: !root.read && root.pasting; width: parent.width; name: "Texto del enunciado"; lines: 7; placeholderText: "Pega aquí el texto del enunciado" }
    AcButton { objectName: "readPasted"; visible: !root.read && root.pasting; small: true; text: "Leer"; onClicked: if (report.pasteStatement(pasted.text)) root.pasting = false }

    // -- leído
    RowLayout {
        visible: root.read
        width: parent.width
        spacing: 10
        AcText { objectName: "covered"; text: (root.st.done ?? 0) + " de " + (root.st.total ?? 0) + " puntos"; font.pixelSize: 13; color: Theme.secondary }
        AcProgressBar { Layout.fillWidth: true; value: root.st.share ?? 0; tint: root.st.done === root.st.total ? Theme.success_ink : Theme.accent }
    }
    Flow {
        visible: root.read
        width: parent.width
        spacing: 6
        Repeater { model: root.st.pills ?? []; AcPill { required property var modelData; text: modelData.text; tone: modelData.tone } }
    }
    AcButton { visible: root.read && (root.st.tables ?? false); small: true; text: "Descargar hoja de medidas (.csv)"; onClicked: report.saveMeasures() }
    Hint { visible: root.read && (root.st.include ?? "") !== ""; text: "Hay que adjuntar: " + (root.st.include ?? "") }
    Column {
        visible: root.read && (root.st.built ?? false)
        width: parent.width
        AcCheckBox { objectName: "likeStatement"; text: "Numerar como el enunciado"; checked: report.options.like_statement ?? false; onToggled: report.setOption("like_statement", checked) }
        Hint { leftPadding: 26; text: "Las demás secciones van sin número." }
    }
    AcButton { objectName: "buildStatement"; width: Math.min(implicitWidth, parent.width); visible: root.read; small: true; kind: root.st.built ? "normal" : "primary"; text: root.st.built ? "Completar la estructura con lo que falte" : "Montar el informe desde el enunciado"; onClicked: report.buildFromStatement() }

    ListView {
        id: list
        objectName: "asked"
        visible: root.read
        width: parent.width
        height: visible ? Math.min(contentHeight, 420) : 0
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar {}
        cacheBuffer: 4000
        model: root.read ? report.asked.length : 0
        delegate: Item {
            id: row
            required property int index
            readonly property var item: report.asked[index] ?? ({})
            readonly property int shift: 16 * ((item.level ?? 1) - 1)
            objectName: "askedRow"
            width: list.width - 10
            height: inner.implicitHeight + 13
            Rectangle { visible: row.index > 0; width: parent.width; height: 1; color: Theme.hairline }
            AcPill { x: row.shift; y: 7; width: 24; text: row.item.mark ?? ""; tone: row.item.tone ?? "mute"; Accessible.role: Accessible.StaticText; Accessible.name: row.item.why ?? "" }
            Column {
                id: inner
                x: row.shift + 32; y: 7
                width: parent.width - x
                spacing: 3
                AbstractButton {
                    id: go
                    width: parent.width
                    enabled: (row.item.section ?? "") !== ""
                    text: ((row.item.number ?? "") + " " + (row.item.text ?? "")).trim()
                    Accessible.name: text
                    onClicked: report.openSection(row.item.section)
                    Keys.onReturnPressed: clicked()
                    contentItem: AcText { text: go.text; textFormat: Text.PlainText; font.pixelSize: 13; font.weight: row.item.level === 1 ? Font.DemiBold : Font.Normal; font.underline: go.enabled && (go.hovered || go.visualFocus); wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight }
                }
                Flow {
                    visible: (row.item.tags ?? []).length > 0
                    width: parent.width
                    spacing: 4
                    Repeater { model: row.item.tags ?? []; AcTag { required property var modelData; text: modelData.text; tone: modelData.tone } }
                }
                Hint { objectName: "why"; text: row.item.why ?? "" }
                OptionBox { objectName: "linkBox"; visible: row.item.linkable ?? false; width: Math.min(200, parent.width); name: "Enlazar " + (row.item.number ?? ""); options: [{id: "", name: "Enlazar…"}].concat(report.places); value: ""; onChosen: id => { if (id) report.link(row.item.id, id) } }
            }
        }
    }
    Loader { width: parent.width; active: root.read && (root.st.labelled ?? false); visible: active; source: "ReportSession.qml" }

    AcConfirmDialog { id: drop; objectName: "confirmDrop"; title: "¿Quitar el enunciado?"; message: "Las secciones creadas se quedan, pero se deja de comprobar qué falta."; acceptText: "Quitar"; onAccepted: report.dropStatement() }
}
