// SPDX-License-Identifier: MIT
// «Guardar en proyecto…»: guarda un resultado de laboratorio dentro de un proyecto existente (`board.saveFromLab`).
import QtQuick

AcButton {
    id: root
    required property string lab
    property string titleText: ""
    property string bodyText: ""
    objectName: "saveProject:" + lab
    small: true
    text: "Guardar en proyecto…"
    Accessible.description: "Guarda este resultado en uno de tus proyectos"
    onClicked: pick.start()

    AcFormDialog {
        id: pick
        objectName: "saveProjectDialog"
        property string projectId: ""
        readonly property var projects: typeof board !== "undefined" && board ? board.cards : []
        title: "Guardar en un proyecto"
        saveText: "Guardar"
        error: typeof board !== "undefined" && board ? board.formError : ""
        function start() {
            if (typeof board !== "undefined" && board) {
                board.clearFormError()
                if (board.cards.length === 0) board.refresh()
                projectId = board.cards.length > 0 ? board.cards[0].id : ""
            }
            nameField.text = root.titleText || "Resultado"
            open()
        }
        save: function() {
            if (typeof board === "undefined" || !board || !projectId) return false
            return board.saveFromLab(projectId, root.lab, nameField.text.trim() || "Resultado", root.bodyText)
        }
        AcText {
            visible: pick.projects.length === 0
            width: parent.width
            wrapMode: Text.WordWrap
            font.pixelSize: 13
            color: Theme.secondary
            text: "No hay ningún proyecto creado todavía. Crea uno en Proyectos y vuelve a guardar este resultado."
        }
        OptionBox {
            objectName: "saveProjectPick"
            visible: pick.projects.length > 0
            width: parent.width
            label: "Proyecto"
            options: pick.projects.map(p => ({id: p.id, name: p.title}))
            value: pick.projectId
            onChosen: id => pick.projectId = id
        }
        AcField {
            id: nameField
            objectName: "saveProjectTitle"
            visible: pick.projects.length > 0
            width: parent.width
            label: "Título del resultado"
        }
    }
}
