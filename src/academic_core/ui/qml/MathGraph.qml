// SPDX-License-Identifier: MIT
// Desde una gráfica: los puntos a un lado; qué función son y qué se calcula con ella, al otro.
import QtQuick
import QtQuick.Layouts

GridLayout {
    id: root
    readonly property var v: mathgraph.view
    readonly property bool wide: width >= 940
    columns: wide ? 2 : 1
    columnSpacing: 18
    rowSpacing: 18
    Component.onCompleted: mathgraph.start()
    Component.onDestruction: mathgraph.leave()
    AcCard {
        id: given
        readonly property real inside: width - 2 * Theme.card_x
        Layout.fillWidth: true
        Layout.preferredWidth: 1
        Layout.alignment: Qt.AlignTop
        PickStrip { width: given.inside; bar.small: true; bar.objectName: "graphSource"; rows: root.v.sources; now: root.v.source; onChosen: id => mathgraph.show(id) }
        Loader {
            width: given.inside
            sourceComponent: root.v.source === "table" ? table : root.v.source === "photo" ? photo : board
        }
        Component { id: table; GraphTable { width: given.inside } }
        Component { id: photo; GraphPhoto { width: given.inside } }
        Component { id: board; GraphBoard { width: given.inside } }
    }
    GraphFit { Layout.fillWidth: true; Layout.preferredWidth: 1; Layout.alignment: Qt.AlignTop }
}
