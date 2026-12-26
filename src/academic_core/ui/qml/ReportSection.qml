// SPDX-License-Identifier: MIT
// La sección abierta en «Contenido».
import QtQuick
import QtQuick.Controls.Basic

Rectangle {
    id: root
    property var item: ({})
    readonly property var parts: item.parts ?? []
    implicitHeight: body.implicitHeight + 28
    radius: 10
    color: Theme.ground

    component Hint: AcText { width: parent.width; font.pixelSize: 12; color: Theme.tertiary; wrapMode: Text.WordWrap }
    component Mini: AcButton { small: true; kind: "ghost"; leftPadding: 6; rightPadding: 6 }

    Column {
        id: body
        x: 10; y: 10
        width: parent.width - 20
        spacing: 8

        // -- sección propia
        LiveField { objectName: "sectionTitle"; visible: root.item.kind === "cus"; width: parent.width; name: "Título de la sección"; bold: true; value: root.item.title ?? ""; onTyped: text => report.typeTitle(root.item.id, text) }
        Repeater {
            model: root.parts.length
            Rectangle {
                id: part
                required property int index
                readonly property var p: root.parts[index] ?? ({})
                objectName: "part"
                width: body.width
                implicitHeight: cell.implicitHeight + 16
                radius: 8
                color: Theme.card
                Column {
                    id: cell
                    x: 8; y: 8
                    width: parent.width - 16
                    spacing: 6
                    Item {
                        width: parent.width
                        height: 24
                        AcText { anchors.verticalCenter: parent.verticalCenter; width: parent.width - moves.width; text: part.p.name ?? ""; font.pixelSize: 11; font.weight: Font.DemiBold; font.capitalization: Font.AllUppercase; font.letterSpacing: 0.4; color: Theme.tertiary; elide: Text.ElideRight }
                        Row {
                            id: moves
                            anchors.right: parent.right
                            Mini { text: "↑"; enabled: part.index > 0; Accessible.name: "Subir el bloque " + (part.index + 1); onClicked: report.movePart(root.item.id, part.p.id, -1) }
                            Mini { text: "↓"; enabled: part.index < root.parts.length - 1; Accessible.name: "Bajar el bloque " + (part.index + 1); onClicked: report.movePart(root.item.id, part.p.id, 1) }
                            Mini { objectName: "partRemove"; text: "✕"; Accessible.name: "Quitar el bloque " + (part.index + 1); onClicked: report.removePart(root.item.id, part.p.id) }
                        }
                    }
                    Rectangle {
                        objectName: "ask"
                        visible: (part.p.ask ?? "") !== ""
                        width: parent.width
                        height: ask.implicitHeight + 12
                        radius: 6
                        color: Theme.accent_soft
                        Column {
                            id: ask
                            x: 8; y: 6
                            width: parent.width - 16
                            spacing: 4
                            AcText { width: parent.width; text: "Piden: " + (part.p.ask ?? ""); textFormat: Text.PlainText; font.pixelSize: 12; color: Theme.ink; wrapMode: Text.WordWrap }
                            Flow {
                                width: parent.width
                                spacing: 6
                                visible: (part.p.refs ?? []).length + (part.p.equations ?? []).length > 0
                                Repeater { model: part.p.refs ?? []; AcLink { required property string modelData; size: 12; text: "usa " + modelData + " →"; onClicked: report.openOrigin(modelData) } }
                                Repeater { model: part.p.equations ?? []; AcLink { required property string modelData; size: 12; text: "ec. (" + modelData + ")"; onClicked: report.openEquation(modelData) } }
                            }
                        }
                    }
                    NoteBox { objectName: "partText"; visible: part.p.kind === "p" || part.p.kind === "li"; width: parent.width; name: (part.p.name ?? "") + " " + (part.index + 1); lines: part.p.kind === "p" ? 4 : 3; placeholderText: part.p.kind === "li" ? "Un punto por línea" : ""; value: part.p.text ?? ""; onEdited: text => report.typePart(root.item.id, part.p.id, "text", text) }
                    LiveField { objectName: "partHead"; visible: part.p.kind === "h2"; width: parent.width; name: "Subapartado " + (part.index + 1); value: part.p.text ?? ""; onTyped: text => report.typePart(root.item.id, part.p.id, "text", text) }
                    AcText { objectName: "partMissing"; visible: (part.p.missing ?? "") !== ""; width: parent.width; text: part.p.missing ?? ""; font.pixelSize: 12; color: Theme.error_ink; wrapMode: Text.WordWrap }
                    OptionBox {
                        objectName: "partFile"
                        visible: part.p.kind === "fig" || part.p.kind === "code"
                        width: parent.width
                        name: "Archivo del bloque " + (part.index + 1)
                        options: (part.p.pending || !part.p.file ? [{id: 0, name: "— pendiente —"}] : []).concat(part.p.kind === "code" ? report.codes : report.images)
                        value: part.p.file ?? 0
                        onChosen: id => report.pickFile(root.item.id, part.p.id, id)
                    }
                    Image { visible: source != ""; source: part.p.picture ?? ""; height: 80; width: Math.min(parent.width, implicitWidth / Math.max(1, implicitHeight) * 80); fillMode: Image.PreserveAspectFit; horizontalAlignment: Image.AlignLeft }
                    Loader { active: part.p.kind === "tbl"; visible: active; width: parent.width; sourceComponent: ReportTable { section: root.item.id; part: part_ } readonly property var part_: part.p }
                    LiveField { objectName: "partCaption"; visible: part.p.kind === "fig" || part.p.kind === "tbl"; width: parent.width; name: "Leyenda"; placeholderText: "Leyenda"; value: part.p.caption ?? ""; onTyped: text => report.typePart(root.item.id, part.p.id, "caption", text) }
                }
            }
        }
        Flow {
            visible: root.item.kind === "cus"
            width: parent.width
            spacing: 6
            Repeater {
                model: [["p", "+ Texto"], ["h2", "+ Subapartado"], ["li", "+ Lista"], ["fig", "+ Figura"], ["code", "+ Código"], ["tbl", "+ Tabla"]]
                AcButton { required property var modelData; objectName: "addPart_" + modelData[0]; small: true; text: modelData[1]; onClicked: report.addPart(root.item.id, modelData[0]) }
            }
            ReportCompare { objectName: "addCompare"; section: root.item.id ?? "" }
        }
        Hint { visible: root.item.kind === "cus"; text: "Las figuras y el código salen de los archivos del proyecto. En el texto, **negrita**; deja una línea en blanco entre párrafos."; textFormat: Text.PlainText }

        // -- informe del motor
        OptionBox { objectName: "engineCircuit"; visible: root.item.kind === "eng"; width: parent.width; label: "Circuito"; options: [{id: -1, name: "ninguno"}].concat(report.circuits); value: report.engineCircuit; onChosen: id => report.chooseEngine(id) }
        Repeater {
            model: root.item.kind === "eng" ? report.engineOptions : []
            AcCheckBox { required property var modelData; objectName: "engine_" + modelData.id; text: modelData.name; checked: modelData.on; onToggled: report.setEngine(modelData.id, checked) }
        }
        Hint { visible: root.item.kind === "eng"; text: "Las secciones las calcula el motor a partir del circuito guardado: componentes, netlist, pasos y resultados. Las que no tienen datos no salen. Los títulos se traducen; el texto del motor sale en castellano." }

        // -- lo demás
        NoteBox { objectName: "bibliography"; visible: root.item.kind === "bib"; width: parent.width; name: "Bibliografía"; lines: 6; placeholderText: "Una referencia por línea"; value: report.bibliography; onEdited: text => report.typeBibliography(text) }
        Hint { visible: root.item.kind === "ob" || root.item.kind === "evid"; text: root.item.kind === "ob" ? "Sale de las tareas sin terminar y de la checklist pendiente del proyecto." : "Sale de los archivos del proyecto: nombre y descripción." }
        AcButton { visible: root.item.kind === "ob" || root.item.kind === "evid"; small: true; text: "Editar en el proyecto"; onClicked: report.goProject(root.item.kind === "ob" ? "tasks" : "files") }
    }
}
