// SPDX-License-Identifier: MIT
// Cadena de scan y autoprueba (generador y firma) del circuito de «Averías».
import QtQuick
import QtQuick.Layouts
import AcademicCore 1.0

GridLayout {
    id: root
    objectName: "logicProbe"
    readonly property var c: logicprobe.chain
    readonly property var v: logicprobe.view
    readonly property bool wide: width >= 940 && c.on
    columns: wide ? 2 : 1
    columnSpacing: 18; rowSpacing: 18
    Component.onCompleted: logicprobe.start()
    Component.onDestruction: logicprobe.leave()
    component Words: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary }
    component Head: AcText { wrapMode: Text.WordWrap; font.pixelSize: 15; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
    component LabelTag: AcText { height: 28; verticalAlignment: Text.AlignVCenter; font.pixelSize: 12; color: Theme.secondary }
    component Rolling: Flickable {
        property alias table: inside
        height: Math.min(300, inside.implicitHeight)
        contentHeight: inside.implicitHeight
        interactive: contentHeight > height
        clip: true
        PickTable { id: inside; width: parent.width; choosable: false; least: 34 }
    }
    AcCard {
        id: scan
        visible: root.c.on
        Layout.fillWidth: true; Layout.preferredWidth: 6; Layout.alignment: Qt.AlignTop
        readonly property real inside: width - 2 * Theme.card_x
        readonly property bool slim: inside < 380
        Head { width: scan.inside; text: "Cadena de scan" }
        Words { width: scan.inside; text: "Lo que guardan los biestables no se puede poner ni leer desde fuera. En modo de prueba (SE = 1) se enganchan uno detrás de otro: se mete un valor por SI bit a bit, se da un ciclo normal y se saca por SO." }
        MonoText { objectName: "probePath"; width: scan.inside; wrapMode: Text.WordWrap; font.pixelSize: 13; text: root.c.path ?? "" }
        SimKpis { width: scan.inside; most: 2; rows: root.c.facts ?? [] }
        Words { width: scan.inside; text: "Mientras entra una prueba sale el resultado de la anterior. El primer bit que entra acaba en el último biestable." }
        Rolling { objectName: "probeCycles"; width: scan.inside; table.objectName: "probeTurns"; table.heads: scan.slim ? ["", "Qué hace", "SI", "Estado", "SO"] : ["Ciclo", "Qué hace", "SI", root.c.pins ?? "", root.c.state ?? "", "SO"]; table.shares: scan.slim ? [4, 14, 4, 9, 4] : [6, 13, 4, 9, 10, 4]; table.rows: (root.c.rows ?? []).map(r => scan.slim ? [r[0], r[1], r[2], r[4], r[5]] : r) }
        AcButton { objectName: "probeShow"; visible: root.c.can ?? false; small: true; text: "Verlo en el logigrama"; onClicked: logicprobe.showChain() }
        AcText { font.pixelSize: 12; font.weight: Font.DemiBold; color: Theme.secondary; text: "Con la cadena puesta" }
        MonoText { objectName: "probeText"; width: scan.inside; wrapMode: Text.WordWrap; font.pixelSize: 12; text: root.c.text ?? "" }
    }
    AcCard {
        id: self
        Layout.fillWidth: true; Layout.preferredWidth: 6; Layout.alignment: Qt.AlignTop
        readonly property real inside: width - 2 * Theme.card_x
        readonly property bool slim: inside < 380
        Head { width: self.inside; text: "Que se pruebe solo" }
        Words { width: self.inside; text: "Un registro realimentado (LFSR) inventa las entradas y otro (MISR) resume todas las salidas en una firma. Si la firma no es la buena, hay una avería." + (root.c.on ? " El valor de los biestables también lo pone el generador, por la cadena." : "") }
        Flow {
            width: self.inside
            spacing: 8
            LabelTag { text: "Polinomio" }
            CommitField { objectName: "probePoly"; width: 170; name: "Polinomio del generador"; value: root.v.poly ?? ""; onCommitted: text => logicprobe.put("poly", text) }
            LabelTag { text: "Empieza en" }
            CommitField { objectName: "probeSeed"; width: 110; mono: true; name: "Valor inicial del generador"; value: root.v.seed ?? ""; onCommitted: text => logicprobe.put("seed", text) }
            LabelTag { text: "Ciclos" }
            CommitField { objectName: "probeCount"; width: 70; name: "Ciclos"; value: root.v.cycles ?? ""; onCommitted: text => logicprobe.put("cycles", text) }
        }
        Flow {
            width: self.inside
            spacing: 8
            LabelTag { text: "Firma de" }
            AcSegmented { objectName: "probeSign"; small: true; controlled: true; model: root.v.signs ?? []; currentIndex: root.v.sign ?? -1; onPicked: i => logicprobe.sign(root.v.sizes[i]) }
        }
        WarnNote { objectName: "probeWrong"; visible: (root.v.wrong ?? "") !== ""; width: self.inside; text: root.v.wrong ?? "" }
        SimKpis { visible: root.v.ready; width: self.inside; most: 3; rows: root.v.facts ?? [] }
        AcPlot { objectName: "probePlot"; visible: root.v.ready; width: self.inside; height: 190; figure: logicprobe.figure; Accessible.name: "Averías descubiertas en cada ciclo" }
        Words { objectName: "probeEnough"; visible: text !== ""; width: self.inside; text: root.v.enough ?? "" }
        Words { objectName: "probeMissed"; visible: text !== ""; width: self.inside; color: Theme.warning_ink; text: root.v.missed ?? "" }
        Words { objectName: "probeMasked"; visible: text !== ""; width: self.inside; color: Theme.warning_ink; text: root.v.masked ?? "" }
        Rolling { visible: root.v.ready; width: self.inside; table.objectName: "probeRows"; table.heads: self.slim ? ["Generador", "Sale", "Firma", "Nuevas"] : root.v.heads ?? []; table.shares: self.slim ? [12, 8, 8, 8] : [6, 11, 11, 8, 8, 8]; table.rows: (root.v.rows ?? []).map(r => self.slim ? [r[1], r[3], r[4], r[5]] : r) }
        Words { visible: text !== ""; width: self.inside; font.pixelSize: 12; text: root.v.more ?? "" }
    }
}
