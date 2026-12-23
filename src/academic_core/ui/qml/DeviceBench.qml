// SPDX-License-Identifier: MIT
// El banco de Dispositivos: datos a la izquierda; familia de curvas, recta de carga y punto Q a la derecha.
import QtQuick
import QtQuick.Layouts

AcCard {
    id: root
    readonly property var v: curves.view
    component Words: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.secondary }
    component Note: Rectangle {
        property alias text: words.text
        width: parent.width
        height: words.implicitHeight + 20
        radius: 8
        color: Theme.warning_bg
        AcText { id: words; x: 12; y: 10; width: parent.width - 24; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.warning_ink; Accessible.role: Accessible.AlertMessage; Accessible.name: text }
    }
    Component.onCompleted: curves.start()
    Component.onDestruction: curves.leave()
    Flickable {
        width: parent.width
        height: tabs.implicitHeight
        contentWidth: tabs.implicitWidth
        clip: true
        interactive: contentWidth > width
        flickableDirection: Flickable.HorizontalFlick
        AcSegmented { id: tabs; objectName: "deviceModes"; controlled: true; model: curves.modes.map(m => m.text); currentIndex: curves.modes.findIndex(m => m.id === root.v.mode); onPicked: index => curves.setMode(curves.modes[index].id) }
    }
    GridLayout {
        width: parent.width
        readonly property bool wide: width >= 760
        columns: wide ? 2 : 1
        columnSpacing: 22; rowSpacing: 14
        Column {
            id: side
            Layout.alignment: Qt.AlignTop
            Layout.fillWidth: !parent.wide
            Layout.preferredWidth: parent.wide ? 250 : -1
            spacing: 12
            Grid {
                width: parent.width
                columns: Math.max(1, Math.floor((width + 14) / 132))
                columnSpacing: 14; rowSpacing: 10
                Repeater {
                    model: root.v.fields.length
                    ToolInput {
                        required property int index
                        readonly property var f: root.v.fields[index] ?? ({"name": "", "symbol": "", "unit": "", "note": "", "value": "", "optional": false})
                        width: Math.floor((parent.width - 14 * (parent.columns - 1)) / parent.columns)
                        item: Object.assign({"kind": "text", "options": [], "usual": "", "needed": !f.optional}, f)
                        onCommitted: text => curves.put(f.name, text)
                    }
                }
            }
            Words { text: root.v.about }
            Flow {
                width: parent.width
                spacing: 6
                AcButton { objectName: "curveReset"; visible: root.v.touched; small: true; text: "↺ Ejemplo"; onClicked: curves.reset() }
                AcButton { objectName: "curveBench"; visible: root.v.circuit; small: true; text: "Abrir en Resolver"; onClicked: curves.toBench() }
            }
        }
        Column {
            Layout.alignment: Qt.AlignTop
            Layout.fillWidth: true
            spacing: 10
            opacity: curves.busy ? 0.6 : 1
            Note { objectName: "curveError"; visible: root.v.error !== ""; text: root.v.error }
            AcText { objectName: "curveWait"; visible: !root.v.ready && root.v.error === ""; text: "Calculando las curvas…"; font.pixelSize: 13; color: Theme.secondary }
            AcPlot { objectName: "devicePlot"; visible: !!curves.figure; width: parent.width; height: 330; figure: curves.figure }
            Repeater { model: root.v.notes; Note { required property string modelData; objectName: "curveNote"; text: modelData } }
            SimKpis { visible: root.v.ready; width: parent.width; rows: root.v.kpi }
            AcTag { objectName: "curveSeal"; visible: root.v.ready; limit: parent.width; tone: root.v.checks !== "" ? "ok" : "warn"; text: root.v.checks !== "" ? "✓ Comprobado · " + root.v.checks : "Sin comprobar: el punto Q y la curva no coinciden" }
        }
    }
}
