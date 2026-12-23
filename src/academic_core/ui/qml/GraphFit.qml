// SPDX-License-Identifier: MIT
// Las familias que describen los puntos, lo que se lee de la elegida y a dónde se lleva.
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Column {
    id: root
    readonly property var v: mathgraph.view
    spacing: 18
    component Small: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.secondary }
    AcCard {
        id: which
        width: root.width
        readonly property real inside: width - 2 * Theme.card_x
        AcCardHead { width: which.inside; title: "Qué función es" }
        AcText { objectName: "graphWaiting"; visible: !root.v.ready; width: which.inside; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary; text: root.v.working ? "Buscando…" : root.v.enough ? "Los puntos tienen que tener al menos tres valores distintos de x." : "Hacen falta al menos 3 puntos." }
        Column {
            width: which.inside
            spacing: 2
            Repeater {
                model: root.v.fits
                AbstractButton {
                    id: fit
                    required property var modelData
                    required property int index
                    readonly property bool on: index === root.v.chosen
                    objectName: "graphFit:" + index
                    width: which.inside
                    padding: 9
                    Accessible.role: Accessible.RadioButton
                    Accessible.checkable: true
                    Accessible.checked: on
                    Accessible.name: modelData.family + ": " + modelData.show + ". R cuadrado " + modelData.r2
                    onClicked: mathgraph.choose(modelData.family)
                    Keys.onReturnPressed: clicked()
                    HoverHandler { cursorShape: Qt.PointingHandCursor }
                    contentItem: GridLayout {
                        columns: 2
                        columnSpacing: 10
                        rowSpacing: 4
                        AcText { Layout.fillWidth: true; text: fit.modelData.family + (fit.modelData.first ? " · la más probable" : ""); elide: Text.ElideRight; font.pixelSize: 12; font.weight: fit.on ? Font.DemiBold : Font.Normal; color: fit.on ? Theme.accent_text : Theme.secondary }
                        AcText { text: "R² = " + fit.modelData.r2; font.pixelSize: 12; color: fit.on ? Theme.accent_text : Theme.secondary }
                        MathText { Layout.fillWidth: true; Layout.columnSpan: 2; tex: fit.modelData.tex; show: fit.modelData.show; size: 18 }
                    }
                    background: Rectangle { radius: 8; color: fit.on ? Theme.accent_soft : fit.hovered ? Theme.field : "transparent"; border.width: fit.visualFocus ? 2 : 0; border.color: Theme.accent }
                }
            }
        }
        WarnNote { objectName: "graphWarn"; visible: root.v.warn !== ""; width: which.inside; text: root.v.warn }
        AcText { objectName: "graphNote"; visible: root.v.note !== ""; width: which.inside; wrapMode: Text.WordWrap; font.pixelSize: 13; text: root.v.note }
        AcPlot { objectName: "graphPlot"; visible: !!mathgraph.plot; width: which.inside; height: 280; figure: mathgraph.plot }
        Small { visible: root.v.ready; width: which.inside; text: "Se ordenan por BIC: la que mejor ajusta sin añadir parámetros de más. " + root.v.worst + "." }
        AcButton { id: copy; property bool done: false; objectName: "graphCopy"; visible: root.v.ready; small: true; text: done ? "Copiada" : "Copiar la función"; onClicked: { done = mathgraph.copy(); wait.restart() } Timer { id: wait; interval: 1600; onTriggered: copy.done = false } }
    }
    AcCard {
        id: traits
        visible: root.v.ready
        width: root.width
        readonly property real inside: width - 2 * Theme.card_x
        AcCardHead { width: traits.inside; title: "Lo que se lee de ella" }
        Repeater {
            model: root.v.features
            RowLayout {
                id: trait
                required property var modelData
                width: traits.inside
                spacing: 14
                AcText { Layout.preferredWidth: Math.min(200, traits.inside * 0.42); Layout.alignment: Qt.AlignTop; wrapMode: Text.WordWrap; text: trait.modelData.name; font.pixelSize: 13; color: Theme.secondary }
                AcText { Layout.fillWidth: true; wrapMode: Text.WordWrap; text: trait.modelData.text; font.pixelSize: 13 }
            }
        }
        Rectangle { width: traits.inside; height: 1; color: Theme.hairline }
        Repeater {
            model: [["x", "Cuánto vale en " + root.v.xName + " =", root.v.askX, root.v.atX], ["y", "Dónde vale " + root.v.yName + " =", root.v.askY, root.v.atY]]
            GridLayout {
                id: query
                required property var modelData
                width: traits.inside
                columns: width < 420 ? 2 : 3
                columnSpacing: 10
                rowSpacing: 4
                AcText { Layout.fillWidth: query.columns === 2; text: query.modelData[1]; font.pixelSize: 13; elide: Text.ElideRight; Layout.maximumWidth: query.width - 110 }
                CommitField { objectName: "graphAsk:" + query.modelData[0]; Layout.preferredWidth: 90; name: query.modelData[1]; value: query.modelData[2]; onCommitted: text => mathgraph.ask(query.modelData[0], text) }
                AcText { objectName: "graphTold:" + query.modelData[0]; Layout.fillWidth: true; Layout.columnSpan: query.columns === 2 ? 2 : 1; wrapMode: Text.WordWrap; text: query.modelData[3]; font.pixelSize: 13; font.weight: Font.DemiBold }
            }
        }
    }
    AcCard {
        id: next
        visible: root.v.ready
        width: root.width
        readonly property real inside: width - 2 * Theme.card_x
        AcCardHead { width: next.inside; title: "Calcular con esta función" }
        Small { width: next.inside; text: "Se abre en la calculadora, con sus pasos." }
        Flow {
            width: next.inside
            spacing: 8
            Repeater { model: root.v.work; AcButton { required property string modelData; required property int index; objectName: "graphWork:" + index; text: modelData; onClicked: mathgraph.work(index) } }
        }
    }
}
