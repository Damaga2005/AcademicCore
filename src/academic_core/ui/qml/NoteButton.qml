// SPDX-License-Identifier: MIT
// «Al documento»: lleva lo que hay en una pantalla de laboratorio a un documento propio. `source` es el nombre del puente (`qml_notes.py`).
import QtQuick

AcButton {
    id: root
    required property string source
    property var given: null       // función: [[dato, valor]…], si la pantalla no los guarda
    objectName: "note:" + source
    small: true
    text: "Al documento…"
    Accessible.description: "Añade los datos, el resultado, los pasos y la gráfica a uno de tus documentos"
    onClicked: if (notes.ask(source, given ? given() : [])) pick.open()

    AcFormDialog {
        id: pick
        objectName: "noteDialog"
        property string place
        property string subject
        title: "Llevar a un documento"
        saveText: "Añadir"
        error: notes.view.error
        onAboutToShow: { place = notes.view.place; subject = ""; name.text = notes.view.title }
        save: () => notes.put(place, name.text, subject, go.checked)
        AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary; text: "Se añaden al final los datos, el resultado, los pasos, las comprobaciones y las gráficas. Desde el documento se exporta a PDF, Word, LaTeX, Markdown o página web." }
        OptionBox { objectName: "notePlace"; width: parent.width; label: "Documento"; options: notes.view.places; value: pick.place; onChosen: id => pick.place = id }
        AcField { id: name; objectName: "noteTitle"; visible: pick.place === ""; width: parent.width; label: "Título" }
        OptionBox { visible: pick.place === ""; width: parent.width; label: "Asignatura"; options: notes.view.subjects; value: pick.subject; onChosen: id => pick.subject = id }
        AcCheckBox { id: go; objectName: "noteGo"; text: "Abrirlo al terminar" }
    }
}
