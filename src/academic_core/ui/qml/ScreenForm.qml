// SPDX-License-Identifier: MIT
// Armazón común: ejemplos, botón, error, tarjetas, filas y pasos de un `bridge`.
import QtQuick
import QtQuick.Controls.Basic

Flickable {
    id: root
    property var bridge
    property string intro
    property var fields: ({})   // clave del formulario → AcField
    property var extra: ({})    // claves que no son campos de texto
    property var extraNow: null // función: datos que se leen justo al calcular
    default property alias content: after.data
    property alias inputs: form.data
    clip: true
    contentWidth: width
    contentHeight: column.implicitHeight + 12
    ScrollBar.vertical: ScrollBar {}
    readonly property var result: bridge.result
    readonly property bool wide: width >= 760

    function values() {
        var out = Object.assign({}, extra, extraNow ? extraNow() : {})
        for (var k in fields) out[k] = fields[k].text
        return out
    }
    // los datos con su nombre, para llevarlos a un documento: los de lo que ha salido, no los que se estén escribiendo
    property string source
    property var given: () => Object.values(fields).map(f => [f.label, f.text])
    property var asked: []
    property var told: []
    Connections { target: root.bridge; function onChanged() { root.told = root.asked } }
    function compute() { var rows = given().filter(r => r[1] !== ""); if (bridge.compute(values())) asked = rows }
    function fill(name) { put(bridge.example(name)) }
    function put(x) {
        for (var k in x) if (fields[k]) fields[k].text = x[k]
    }
    function load(name) { fill(name); compute() }

    // cada pestaña calcula al abrirla, no todas al entrar en la pantalla
    property bool active: false
    property bool started: false
    property string initial   // ejemplo con el que empieza
    function start() { if (!started) { started = true; fill(initial) } }
    onActiveChanged: if (active) { start(); compute() }

    Column {
        id: column
        width: root.width - 12
        spacing: 14
        AcText { width: parent.width; wrapMode: Text.WordWrap; color: Theme.secondary; text: root.intro }
        AcCard {
            width: parent.width
            title: "Datos"
            Flow { id: form; width: parent.width; spacing: 12 }
            Flow {
                width: parent.width
                spacing: 8
                AcButton { objectName: "compute"; kind: "primary"; text: root.bridge.busy ? "Calculando…" : "Calcular"; enabled: !root.bridge.busy; onClicked: root.compute() }
                NoteButton { visible: root.source !== ""; source: root.source; given: () => root.told; enabled: !root.bridge.busy && (root.result.cards ?? []).length > 0 }
                Repeater { model: root.bridge.examples; AcButton { required property string modelData; small: true; text: modelData; onClicked: root.load(modelData) } }
            }
            AcText {
                visible: root.bridge.errorMessage !== ""
                width: parent.width
                wrapMode: Text.WordWrap
                color: Theme.error_ink
                text: root.bridge.errorMessage + " " + root.bridge.errorAction
            }
        }
        Flow {
            width: parent.width
            spacing: 12
            Repeater {
                model: root.result.cards ?? []
                AcCard {
                    required property var modelData
                    width: root.wide ? (column.width - 36) / 4 : (column.width - 12) / 2
                    AcText { width: parent.width; wrapMode: Text.WordWrap; text: modelData.label.toUpperCase(); font.pixelSize: 11; color: Theme.tertiary }
                    AcText { width: parent.width; wrapMode: Text.WordWrap; text: modelData.value + " " + modelData.unit; font.pixelSize: 20; font.weight: Font.DemiBold }
                    AcText { width: parent.width; wrapMode: Text.WordWrap; text: modelData.note; font.pixelSize: 12; color: Theme.secondary }
                }
            }
        }
        Column { id: after; width: parent.width; spacing: 14 }
        AcCard {
            width: parent.width
            visible: (root.result.rows ?? []).length > 0
            title: "Resultados"
            Repeater {
                model: root.result.rows ?? []
                FactRow { required property var modelData; fact: modelData }
            }
        }
        AcCard {
            width: parent.width
            visible: (root.result.steps ?? []).length > 0
            title: "Paso a paso"
            Repeater {
                model: root.result.steps ?? []
                Column {
                    required property var modelData
                    required property int index
                    width: parent.width
                    AcText { width: parent.width; wrapMode: Text.WordWrap; text: (index + 1) + ". " + modelData.title; font.weight: Font.DemiBold }
                    MonoText { objectName: "stepFormula"; visible: text !== ""; width: parent.width; wrapMode: Text.Wrap; text: modelData.formula ?? "" }
                    AcText { width: parent.width; wrapMode: Text.WordWrap; text: modelData.text; color: modelData.ok === undefined ? Theme.secondary : modelData.ok ? Theme.success_ink : Theme.error_ink }
                }
            }
        }
    }
}
