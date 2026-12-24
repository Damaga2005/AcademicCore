// SPDX-License-Identifier: MIT
// Llevarse lo que hay: «Al documento…» y, donde va paso a paso, «Guardar ▾». `source` es el nombre del puente.
import QtQuick

Flow {
    id: root
    required property string source
    property bool steps: true       // lo que se ve ahora va paso a paso
    spacing: 8
    NoteButton { source: root.source }
    FilmButton { visible: root.steps; key: "film:" + root.source; source: root.source; bridge: films }
}
