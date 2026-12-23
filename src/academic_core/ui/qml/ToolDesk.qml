// SPDX-License-Identifier: MIT
// Las calculadoras de una pantalla: la lista por temas y la elegida. `area` dice cuáles.
import QtQuick
import QtQuick.Layouts

Column {
    id: root
    property string area
    property bool titled: true
    spacing: 10
    signal reach(Item item)
    Component.onCompleted: kit.start(area)
    Component.onDestruction: kit.leave()
    Connections { target: nav; function onAsked(route, what) { if (route === "engineering/" + root.area) { kit.pick(what); root.reach(tool) } } }
    AcText { objectName: "toolCount"; visible: root.titled; text: "Calculadoras · " + kit.catalog.count; font.pixelSize: 17; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
    GridLayout {
        width: parent.width
        readonly property bool wide: width >= 860
        columns: wide ? 2 : 1
        columnSpacing: 18; rowSpacing: 18
        ToolList { Layout.alignment: Qt.AlignTop; Layout.fillWidth: !parent.wide; Layout.preferredWidth: parent.wide ? 300 : -1; most: parent.wide ? 640 : 230; onChosen: if (!parent.wide) root.reach(tool) }
        ToolForm { id: tool; objectName: "tool"; Layout.alignment: Qt.AlignTop; Layout.fillWidth: true }
    }
}
