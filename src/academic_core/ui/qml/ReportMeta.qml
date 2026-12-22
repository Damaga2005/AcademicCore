// SPDX-License-Identifier: MIT
// Los textos de la portada, la cabecera y el pie: solo los que usa el diseño elegido.
import QtQuick

Column {
    id: root
    spacing: 10
    readonly property string cover: report.style.cover ?? ""
    readonly property bool group: cover === "lliurament"
    readonly property bool bar: cover === "izquierda"
    component Entry: LiveField { property string key; objectName: "meta_" + key; width: root.width; value: report.meta[key] ?? ""; onTyped: text => report.typeMeta(key, text) }

    Entry { key: "title"; label: "Título" }
    Entry { visible: root.cover !== "centrado"; key: "sub"; label: "Subtítulo" }
    Entry { visible: root.group || root.bar; key: "top"; label: "Línea superior"; placeholderText: "Asignatura · curso · grado" }
    Entry { visible: root.group; key: "itl"; label: "Línea en cursiva" }
    Entry { visible: root.group; key: "phase"; label: "Fase"; placeholderText: "Etapa · semanas · hito" }
    Entry { key: "authors"; label: "Autores (separados por comas)" }
    Row {
        visible: root.group || root.bar
        spacing: 10
        Entry { width: (root.width - 10) / 2; key: "group"; label: "Grupo" }
        Entry { width: (root.width - 10) / 2; key: root.group ? "version" : "date"; label: root.group ? "Versión" : "Fecha" }
    }
    Entry { visible: root.group; key: "date"; label: "Fecha" }
    Entry { visible: root.group; key: "rev"; label: "Revisión interna" }
    Entry { visible: report.style.hdr ?? false; key: "header"; label: "Cabecera" }
    Entry { visible: (report.style.foot ?? "").indexOf("{title}") >= 0; key: "footTitle"; label: "Texto del pie"; placeholderText: report.meta.title ?? "" }
    NoteBox { objectName: "meta_box"; visible: root.group; width: root.width; label: "Recuadro de la portada"; lines: 4; value: report.meta.box ?? ""; onEdited: text => report.typeMeta("box", text) }
    AcButton { objectName: "fillBox"; visible: root.group; small: true; text: "Rellenar con las tareas y la checklist"; onClicked: report.fillBox() }
}
