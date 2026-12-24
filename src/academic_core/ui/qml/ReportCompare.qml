// SPDX-License-Identifier: MIT
// «Teoría, simulación y medida»: elige de dónde y qué filas. Con `part`, pone al día esa tabla; sin él, añade una.
import QtQuick

AcButton {
    id: root
    property string section
    property string part
    small: true
    text: "+ Teoría y medida…"
    Accessible.description: "Tabla con lo calculado, lo simulado y lo medido, desde el Laboratorio virtual o la simulación"
    onClicked: { report.askCompare(); pick.open() }

    AcFormDialog {
        id: pick
        objectName: "compareDialog"
        property string from
        property var off: []       // las que no se quieren
        readonly property var origins: report.compareFrom
        readonly property var origin: origins.find(o => o.id === from) ?? ({ rows: [] })
        readonly property bool none: origins.length === 0
        title: root.part ? "Poner al día la tabla" : "Teoría, simulación y medida"
        saveText: none ? "Entendido" : root.part ? "Traer" : "Añadir la tabla"
        cancelable: !none
        error: ""
        onAboutToShow: { error = report.compareError; off = []; from = origins[0]?.id ?? "" }
        save: () => {
            if (none) return true
            if (report.compare(root.section, root.part, from, origin.rows.map(r => r.name).filter(n => !off.includes(n)))) return true
            error = report.formError
            return false
        }
        AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary
            text: pick.none ? "Todavía no hay nada que traer. Anota medidas en el Laboratorio virtual, haz una simulación en «Simular y medir» o sube a los archivos del proyecto una sesión guardada del laboratorio."
                            : "La teoría y la simulación las calcula el programa. En «Medida» solo sale lo que apuntaste como tuyo en el laboratorio; el resto lo escribes en la tabla." }
        OptionBox { objectName: "compareFrom"; visible: !pick.none; width: parent.width; label: "De dónde"; options: pick.origins; value: pick.from; onChosen: id => { pick.off = []; pick.from = id } }
        Column {
            visible: !pick.none
            width: parent.width
            spacing: 6
            Repeater {
                model: pick.origin.rows
                Column {
                    id: line
                    required property var modelData
                    width: parent.width
                    AcCheckBox { objectName: "compareRow"; width: parent.width; text: line.modelData.name; checked: !pick.off.includes(line.modelData.name); onToggled: pick.off = checked ? pick.off.filter(n => n !== line.modelData.name) : pick.off.concat([line.modelData.name]) }
                    AcText { x: 28; width: parent.width - 28; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.tertiary; text: line.modelData.said }
                }
            }
        }
    }
}
