// SPDX-License-Identifier: MIT
// Registro: lo medido, lo del papel y, si se quiere, lo que salió en el laboratorio de verdad.
import QtQuick
import QtQuick.Layouts

AcCard {
    id: root
    readonly property var n: lab.notebook
    readonly property real inner: width - 2 * Theme.card_x
    component Small: AcText { font.pixelSize: 12; color: Theme.secondary }
    GridLayout {
        width: parent.width
        columns: width >= 560 ? 2 : 1
        AcText { Layout.fillWidth: true; font.pixelSize: 16; font.weight: Font.DemiBold; text: "Registro" + (root.n.count ? " · " + root.n.count + (root.n.count === 1 ? " medida" : " medidas") : "") }
        Row {
            spacing: 6
            AcButton { objectName: "explainLast"; small: true; text: "Explicar la última"; enabled: root.n.count > 0; onClicked: lab.explain(root.n.rows[0].n) }
            AcButton { objectName: "table"; small: true; text: "Tabla (CSV)"; enabled: root.n.count > 0; onClicked: lab.table() }
        }
    }
    AcText { visible: root.n.count === 0; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary; text: "Todavía no hay medidas. Pulsa «Anotar lectura» y quedará aquí junto al valor del papel." }
    Rectangle {
        objectName: "why"
        visible: !!root.n.why
        width: parent.width
        height: reasons.implicitHeight + 24
        radius: 10
        color: Theme.info_bg
        Column {
            id: reasons
            x: 14; y: 12
            width: parent.width - 28
            spacing: 8
            AcText { width: parent.width; wrapMode: Text.WordWrap; font.weight: Font.DemiBold; color: Theme.info_ink; text: "De dónde sale la diferencia: " + (root.n.why?.title ?? "") }
            Repeater {
                model: root.n.why?.rows ?? []
                GridLayout {
                    required property var modelData
                    objectName: "reason"
                    width: reasons.width
                    columns: width >= 520 ? 3 : 1
                    columnSpacing: 12; rowSpacing: 2
                    AcText { Layout.fillWidth: true; Layout.preferredWidth: 10; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.info_ink; text: parent.modelData.name }
                    AcText { Layout.preferredWidth: 90; font.pixelSize: 13; font.weight: Font.DemiBold; color: Theme.info_ink; text: parent.modelData.value }
                    AcText { Layout.preferredWidth: parent.columns === 1 ? parent.width : 170; Layout.maximumWidth: parent.columns === 1 ? parent.width : 170; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.info_ink; text: parent.modelData.change || (parent.columns === 1 ? "" : " ") }
                }
            }
        }
    }
    Repeater {
        model: root.n.rows.length  // por posición: al escribir no se pierde el foco
        Column {
            id: entry
            required property int index
            readonly property var e: root.n.rows[index] ?? {"n": 0, "time": "", "title": "", "shown": "", "bound": "", "expected": "", "off": "", "note": "", "mine": "", "mineOff": ""}
            objectName: "entry"
            width: root.inner
            spacing: 6
            Rectangle { width: parent.width; height: 1; color: Theme.hairline }
            GridLayout {
                width: parent.width
                columns: width >= 560 ? 3 : 1
                columnSpacing: 12; rowSpacing: 4
                Column {
                    Layout.fillWidth: true
                    Layout.preferredWidth: 10
                    AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; text: "#" + entry.e.n + " · " + entry.e.title + " = " + entry.e.shown; font.weight: Font.DemiBold }
                    Small { width: parent.width; wrapMode: Text.WordWrap; text: entry.e.time + " · en el papel " + entry.e.expected + (entry.e.off ? " (" + entry.e.off + ")" : "") }
                }
                Column {
                    Layout.preferredWidth: 180
                    spacing: 2
                    SimInput { key: "mine:" + entry.e.n; label: "la mía"; field: 100; value: entry.e.mine; onCommitted: text => lab.setMine(entry.e.n, text) }
                    Small { visible: text !== ""; text: entry.e.mineOff ? entry.e.mineOff + " respecto al papel" : "" }
                }
                Row {
                    spacing: 6
                    CommitField { objectName: "sim:note:" + entry.e.n; width: 130; height: 34; name: "Nota de la medida " + entry.e.n; placeholderText: "Nota"; value: entry.e.note; onCommitted: text => lab.setNote(entry.e.n, text) }
                    AcButton { objectName: "drop:" + entry.e.n; small: true; text: "✕"; Accessible.name: "Quitar la medida " + entry.e.n; onClicked: lab.drop(entry.e.n) }
                }
            }
        }
    }
    Flow {
        visible: root.n.count > 0 || root.n.undo !== ""
        width: parent.width
        spacing: 8
        AcButton { objectName: "clear"; visible: root.n.count > 0; small: true; kind: "ghost"; text: "Vaciar el registro"; onClicked: lab.clear() }
        AcButton { objectName: "undrop"; visible: root.n.undo !== ""; small: true; text: "Recuperar " + root.n.undo; onClicked: lab.undrop() }
    }
}
