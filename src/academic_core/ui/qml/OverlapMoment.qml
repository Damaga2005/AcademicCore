// SPDX-License-Identifier: MIT
// La cuenta en un instante: las dos señales puestas una sobre otra, su producto y la suma.
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

AcCard {
    id: root
    readonly property var v: conv.view
    Connections { target: conv; function onSaid(text) { nav.message(text) } }
    AcText { text: "Paso a paso"; font.pixelSize: 15; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
    GridLayout {
        id: ruler
        readonly property bool slim: width < 420        // el deslizador, debajo
        width: parent.width
        columns: slim ? 4 : 5
        columnSpacing: 10; rowSpacing: 8
        AcButton { objectName: "convBack"; small: true; text: "◀"; Accessible.name: "Anterior"; onClicked: conv.step(-1) }
        AcText { text: root.v.kind + " ="; font.pixelSize: 13 }
        CommitField { objectName: "conv:at"; Layout.preferredWidth: 76; height: 32; mono: true; name: "Instante"; value: root.v.nowText; onCommitted: text => conv.put("at", text) }
        AcButton { objectName: "convNext"; small: true; text: "▶"; Accessible.name: "Siguiente"; onClicked: conv.step(1) }
        Slider {
            id: slide
            objectName: "convSlide"
            Layout.fillWidth: true
            Layout.columnSpan: ruler.slim ? 4 : 1
            Layout.minimumWidth: 60
            from: root.v.low; to: root.v.high
            stepSize: root.v.kind === "n" ? 1 : (to - from) / 200
            snapMode: Slider.SnapAlways
            onMoved: conv.moveTo(value)
            Accessible.name: "Instante"
            Binding on value { when: !slide.pressed; value: root.v.now; restoreMode: Binding.RestoreNone }
            background: Rectangle {
                x: slide.leftPadding; y: slide.topPadding + slide.availableHeight / 2 - 2
                width: slide.availableWidth; height: 4; radius: 2
                color: Theme.hairline
                Rectangle { width: slide.visualPosition * parent.width; height: 4; radius: 2; color: Theme.accent }
            }
            handle: Rectangle {
                x: slide.leftPadding + slide.visualPosition * (slide.availableWidth - width)
                y: slide.topPadding + slide.availableHeight / 2 - height / 2
                width: 18; height: 18; radius: 9
                color: Theme.card
                border.width: slide.visualFocus ? 3 : 1.5
                border.color: Theme.accent
            }
        }
    }
    WarnNote { objectName: "convFailed"; visible: text !== ""; width: parent.width; text: root.v.wrong ?? "" }
    AcPlot { objectName: "convBothPlot"; visible: !!conv.both; width: parent.width; height: 220; figure: conv.both; options: conv.marks.both }
    AcPlot { objectName: "convProductPlot"; visible: !!conv.product; width: parent.width; height: 180; figure: conv.product; options: conv.marks.product }
    FilmButton { key: "convSave"; bridge: conv }
    StepList { objectName: "convSteps"; width: parent.width; rows: root.v.steps }
}
