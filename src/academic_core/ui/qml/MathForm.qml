// SPDX-License-Identifier: MIT
// La operación, sus distintos cálculos y lo que se le da.
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

AcCard {
    id: root
    readonly property var a: maths.ask
    readonly property var w: maths.written
    readonly property var v: maths.view
    readonly property real inside: width - 2 * Theme.card_x
    Shortcut { sequences: ["Ctrl+Return", "Ctrl+Enter"]; enabled: root.visible; onActivated: maths.solve() }
    component Input: TextField {
        id: input
        property string key
        property string value
        property string name
        height: 36
        padding: 8
        color: Theme.ink
        selectionColor: Theme.accent_soft
        selectedTextColor: Theme.ink
        font.family: "monospace"
        font.pixelSize: 14
        selectByMouse: true
        text: value
        Accessible.name: name
        onTextEdited: maths.typed(key, text)
        onAccepted: maths.solve()
        background: Rectangle { radius: 8; color: Theme.card; border.width: input.activeFocus ? 2 : 1; border.color: input.activeFocus ? Theme.accent : Theme.border_control }
    }
    GridLayout {
        objectName: "mathHead"
        width: root.inside
        columns: root.inside < 320 ? 1 : 2                  // en estrecho, el botón va debajo del título
        columnSpacing: 10; rowSpacing: 8
        Column {
            Layout.fillWidth: true
            spacing: 2
            AcText { objectName: "mathTitle"; width: parent.width; wrapMode: Text.WordWrap; text: root.a.name; font.pixelSize: 18; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
            AcText { width: parent.width; elide: Text.ElideRight; text: root.a.block; font.pixelSize: 12; color: Theme.secondary }
        }
        AcButton { objectName: "mathChange"; Layout.alignment: Qt.AlignTop; text: root.inside > 480 ? "Cambiar de operación" : "Cambiar"; onClicked: maths.show("all") }
    }
    Flow {
        visible: root.a.variants.length > 0
        width: root.inside
        spacing: 6
        Repeater { model: root.a.variants; ToggleChip { required property string modelData; required property int index; objectName: "mathVariant:" + index; limit: root.inside; text: modelData; on: root.a.variant === index; onClicked: maths.example(index) } }
    }
    GridLayout {
        visible: !root.a.asText
        width: root.inside
        columns: root.inside >= 700 ? 4 : root.inside >= 330 ? 2 : 1
        columnSpacing: 10; rowSpacing: 8
        uniformCellWidths: true
        Repeater {
            model: root.a.fields
            Column {
                id: entry
                required property var modelData
                Layout.fillWidth: true
                Layout.columnSpan: modelData.wide ? parent.columns : 1
                spacing: 3
                AcText { width: parent.width; elide: Text.ElideRight; text: entry.modelData.label; font.pixelSize: 12; font.weight: Font.DemiBold }
                Input { objectName: "math:" + entry.modelData.key; width: parent.width; key: entry.modelData.key; value: entry.modelData.value; name: entry.modelData.label }
            }
        }
    }
    CodeArea { visible: root.a.asText; objectName: "mathRaw"; width: root.inside; lines: 4; name: "La entrada como texto"; value: root.a.raw; onEdited: text => maths.typed("", text) }
    MathText { objectName: "mathStatement"; visible: root.w.tex !== "" && drawn; width: root.inside; tex: root.w.tex; size: 20; color: Theme.secondary }
    WarnNote { objectName: "mathError"; visible: text !== ""; width: root.inside; text: root.v.error }
    Flow {
        width: root.inside
        spacing: 8
        AcButton { objectName: "mathSolve"; text: root.v.working ? "Calculando…" : "Calcular"; kind: "primary"; enabled: !root.v.working; onClicked: maths.solve() }
        AcButton { visible: root.v.working; text: "Cancelar"; onClicked: maths.cancel() }
        AcButton { text: "Restaurar el ejemplo"; kind: "ghost"; onClicked: maths.restore() }
        AcButton { objectName: "mathAsText"; text: root.a.asText ? "Ver los campos" : "Escribirlo como texto"; kind: "ghost"; onClicked: maths.asText(!root.a.asText) }
    }
    AcText { objectName: "mathStale"; visible: root.w.stale && root.v.ready; width: root.inside; wrapMode: Text.WordWrap; text: "Has cambiado los datos: el resultado de abajo es el de antes. Pulsa Intro o Calcular."; font.pixelSize: 12; color: Theme.warning_ink }
}
