// SPDX-License-Identifier: MIT
// El espectrograma, el espectro del instante elegido, la tabla y el razonamiento.
import QtQuick
import QtQuick.Layouts

Column {
    id: root
    readonly property var v: ear.view
    spacing: 18
    component Title: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 15; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
    component Words: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.secondary }
    component Choice: Column {
        id: choice
        property string label
        property string key
        readonly property var options: root.v.choices[key]
        Layout.fillWidth: true
        spacing: 3
        AcText { width: parent.width; elide: Text.ElideRight; text: choice.label; font.pixelSize: 12; font.weight: Font.DemiBold }
        AcComboBox {
            objectName: "earPick:" + choice.key
            width: parent.width
            model: choice.options.map(o => o.text)
            currentIndex: choice.options.findIndex(o => o.id === root.v.look[choice.key])
            Accessible.name: choice.label
            onActivated: i => ear.put(choice.key, choice.options[i].id)
        }
    }
    AcCard {
        width: root.width
        Title { text: "Espectrograma" }
        GridLayout {
            width: parent.width
            columns: 3
            columnSpacing: 10
            uniformCellWidths: true
            Choice { label: "Largo de la ventana"; key: "size" }
            Choice { label: "Ventana"; key: "window" }
            Choice { label: "Hasta dónde se ve"; key: "range" }
        }
        SoundPicture { objectName: "earMap"; width: parent.width }
        Words { text: "Cuanto más se separa del color de fondo, más fuerte suena. Pincha para ver el espectro de ese instante." }
    }
    AcCard {
        width: root.width
        Title { text: "En " + root.v.at }
        AcPlot { objectName: "earSlice"; visible: !!ear.slice; width: parent.width; height: 220; figure: ear.slice }
        SimGrid { objectName: "earPeaks"; visible: root.v.peaks.length > 0; width: parent.width; heads: ["Suena", "Nivel"]; rows: root.v.peaks; least: 90 }
    }
    AcCard {
        visible: root.v.table.length > 0
        width: root.width
        Title { text: ({ sweep: "Por dónde pasa", tone: "Tonos que no se distinguen", keys: "Teclas reconocidas", file: "Teclas reconocidas" })[root.v.mode] }
        SimGrid { objectName: "earTable"; width: parent.width; heads: root.v.heads; rows: root.v.table; least: 84 }
    }
    AcCard {
        width: root.width
        Title { text: "Paso a paso" }
        StepList { objectName: "earSteps"; width: parent.width; rows: root.v.steps }
    }
    AcCard {
        width: root.width
        Title { text: "La onda" }
        AcPlot { objectName: "earWave"; visible: !!ear.wave; width: parent.width; height: 180; figure: ear.wave }
    }
    AcCard {
        visible: root.v.code !== ""
        width: root.width
        Title { text: "Para el ordenador" }
        MonoText { objectName: "earCode"; width: parent.width; wrapMode: Text.WrapAnywhere; maximumLineCount: 18; elide: Text.ElideRight; text: root.v.code }
        AcButton { objectName: "earCopy"; small: true; text: "Copiar"; onClicked: ear.copyCode() }
    }
    FoldCard {
        objectName: "earChecks"
        visible: root.v.checks.length > 0
        width: root.width
        heading: "Comprobaciones · " + root.v.passed + " de " + root.v.checks.length
        Repeater {
            model: root.v.checks
            Column {
                id: check
                required property var modelData
                width: root.width - 2 * Theme.card_x
                spacing: 2
                AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; text: (check.modelData.ok ? "✓ " : "✗ ") + check.modelData.text; color: check.modelData.ok ? Theme.ink : Theme.warning_ink }
                Words { text: check.modelData.detail }
            }
        }
    }
}
