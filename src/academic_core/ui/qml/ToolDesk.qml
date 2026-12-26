// SPDX-License-Identifier: MIT
// Las calculadoras de una pantalla: la lista por temas y la elegida. `area` dice cuáles.
import QtQuick
import QtQuick.Layouts

Column {
    id: root
    property var source: kit  // el puente: kit o logickit
    property string area
    property bool titled: true
    spacing: 10
    Reacher { id: down }  // la calculadora pedida, a la vista
    Component.onCompleted: root.source.start(area)
    Component.onDestruction: root.source.leave()
    Connections { target: nav; function onAsked(route, what) { if (route === "engineering/" + root.area) { root.source.pick(what); down.go(tool) } } }
    AcText { objectName: "toolCount"; visible: root.titled; text: "Calculadoras · " + root.source.catalog.count; font.pixelSize: 17; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
    GridLayout {
        width: parent.width
        readonly property bool wide: width >= 860
        columns: wide ? 2 : 1
        columnSpacing: 18; rowSpacing: 18
        ToolList { source: root.source; Layout.alignment: Qt.AlignTop; Layout.fillWidth: !parent.wide; Layout.preferredWidth: parent.wide ? 300 : -1; most: parent.wide ? 640 : 230; onChosen: if (!parent.wide) down.go(tool) }
        ToolForm { id: tool; source: root.source; objectName: "tool"; Layout.alignment: Qt.AlignTop; Layout.fillWidth: true }
    }
}
