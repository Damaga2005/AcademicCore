// SPDX-License-Identifier: MIT
// «¿Qué quieres saber?»: lo que admite este circuito, para pulsarlo o escribirlo.
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

AcCard {
    id: root
    readonly property var q: bench.asking
    function solve() { bench.ask(line.text) }
    AcCardHead { width: parent.width; title: "¿Qué quieres saber?"; note: root.width >= 480 ? "pulsa para añadir o quitar; o escríbelo" : "" }
    Column {
        width: parent.width
        spacing: 8
        Repeater {
            model: bench.options.length  // por posición: al pulsar no se pierde el foco
            GridLayout {
                id: group
                required property int index
                readonly property var modelData: bench.options[index] ?? {"title": "", "items": []}
                width: parent.width
                columns: width >= 560 ? 2 : 1
                columnSpacing: 10; rowSpacing: 4
                AcText { Layout.preferredWidth: group.columns === 2 ? 150 : -1; Layout.alignment: Qt.AlignTop; topPadding: 5; text: group.modelData.title; font.pixelSize: 12; color: Theme.tertiary; wrapMode: Text.WordWrap }
                Flow {
                    Layout.fillWidth: true
                    spacing: 6
                    Repeater { model: group.modelData.items.length; AskChip { required property int index; readonly property var modelData: group.modelData.items[index] ?? {"ask": "", "note": "", "on": false}; objectName: "askChip"; text: modelData.ask; note: modelData.note; on: modelData.on; onClicked: bench.toggle(modelData.ask) } }
                }
            }
        }
    }
    RowLayout {
        width: parent.width
        spacing: 8
        TextField {
            id: line
            objectName: "askLine"
            readonly property string saved: root.q.text
            onSavedChanged: text = saved
            Component.onCompleted: text = saved
            Layout.fillWidth: true
            padding: 8
            placeholderText: "V(b), I(R3), Thevenin(b,0)"
            font.family: "monospace"; font.pixelSize: 13
            color: Theme.ink; placeholderTextColor: Theme.tertiary; selectionColor: Theme.accent_soft; selectedTextColor: Theme.ink
            Accessible.name: "Lo que se pide"
            Keys.onReturnPressed: root.solve()
            Keys.onEnterPressed: root.solve()
            background: Rectangle { radius: 8; color: Theme.card; border.width: line.activeFocus ? 2 : 1; border.color: line.activeFocus ? Theme.accent : Theme.border_control }
        }
        AcButton { objectName: "solve"; kind: "primary"; text: bench.busy ? "Calculando…" : "Resolver"; onClicked: root.solve() }
    }
    Flow {
        width: parent.width
        spacing: 16
        OptionBox { objectName: "method"; visible: root.q.canMethod && root.q.methods.length > 2; width: Math.min(250, parent.width); name: "Método"; options: root.q.methods.map(m => ({id: m.id, name: m.text})); value: root.q.method; onChosen: id => bench.setMethod(id) }
        AcCheckBox { objectName: "letters"; visible: root.q.canLetters || root.q.letters; text: "Con letras (R1, C1…)"; checked: root.q.letters; onClicked: bench.setLetters(checked) }
        AcCheckBox { objectName: "tryFirst"; text: "Primero lo intento yo"; checked: root.q.first; onClicked: bench.setFirst(checked) }
        AcCheckBox { objectName: "stepped"; text: "Pasos de uno en uno"; checked: root.q.stepped; onClicked: bench.setStepped(checked) }
    }
    AcText {
        width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.tertiary; lineHeight: 1.2
        text: "Se puede escribir: V(n) · V(a,b) · I(R1) · P(R1) · Thevenin(a,b) · Norton(a,b) · Superposicion(V(n)) · Q · H(in,out) · fc(in,out) · Bode(in,out) · x(C1) · x(C1,1m) · V(n)@50Hz · Av(in,out)@1kHz · Zin(n,0)@1kHz · Zout(n,0)@1kHz · EDO(in,out)"
    }
}
