// SPDX-License-Identifier: MIT
// Propiedades, polos y ceros, y respuesta impulsional.
import QtQuick
import QtQuick.Layouts

Column {
    id: root
    readonly property var v: dsys.view
    spacing: 18
    component Title: AcText { font.pixelSize: 15; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
    component Words: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.secondary }
    AcCard {
        width: root.width
        Title { text: "Propiedades" }
        Repeater {
            model: root.v.properties
            Column {
                id: line
                required property var modelData
                objectName: "sysProperty"
                width: root.width - 2 * Theme.card_x
                spacing: 2
                AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; font.weight: Font.DemiBold; text: line.modelData.name + ": " + line.modelData.answer }
                Words { text: line.modelData.why }
            }
        }
    }
    AcCard {
        width: root.width
        Title { text: "Polos y ceros" }
        GridLayout {
            width: parent.width
            readonly property bool wide: width >= 820
            columns: wide ? 2 : 1
            columnSpacing: 22; rowSpacing: 14
            Column {
                Layout.alignment: Qt.AlignTop
                Layout.fillWidth: true
                spacing: 10
                SimGrid { objectName: "sysRoots"; width: parent.width; heads: ["", "Dónde", "En polar", "Veces", "|z| = 1"]; rows: root.v.roots; shares: [7, 18, 24, 6, 10]; least: 84 }
                Repeater { model: root.v.region; Words { required property string modelData; text: modelData } }
                Words { visible: root.v.roots.length === 0; text: "No tiene polos ni ceros: es una ganancia." }
            }
            AcPlot { objectName: "sysRootPlot"; visible: !!dsys.roots; Layout.fillWidth: !parent.wide; Layout.preferredWidth: parent.wide ? 360 : -1; Layout.preferredHeight: 360; figure: dsys.roots; options: dsys.marks.roots; Accessible.name: "Polos y ceros en el plano z" }
        }
    }
    AcCard {
        width: root.width
        Title { text: "Respuesta en el tiempo" }
        PickStrip { bar.small: true; bar.objectName: "sysTimes"; rows: root.v.times; now: root.v.time; onChosen: id => dsys.showTime(id) }
        AcPlot { objectName: "sysTimePlot"; visible: !!dsys.times; width: parent.width; height: 260; figure: dsys.times; options: dsys.marks.time }
        Repeater { model: root.v.impulse; Words { required property string modelData; text: modelData } }
    }
}
