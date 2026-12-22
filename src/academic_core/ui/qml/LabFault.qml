// SPDX-License-Identifier: MIT
// Averías: una escondida, para encontrarla midiendo, o una puesta a propósito para ver qué cambia.
import QtQuick

AcCard {
    id: root
    readonly property var v: lab.view
    readonly property var g: v.game
    property string ref: ""
    property string kind: ""
    readonly property var part: v.suspects.find(s => s.ref === ref) ?? v.suspects[0] ?? {"ref": "", "kinds": []}
    readonly property string how: part.kinds.some(k => k.id === kind) ? kind : part.kinds[0]?.id ?? ""
    visible: v.suspects.length > 0
    AcCardHead { width: parent.width; title: "Averías" }
    AcText { objectName: "faultText"; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary
        text: root.g.hidden ? "Hay una pieza averiada. Mide, compara con el papel y di cuál es." : root.g.fault ? "Avería puesta · " + root.g.fault : "Esconde una avería que se note midiendo y encuéntrala, o pon tú una para ver qué cambia." }
    AcText { objectName: "verdict"; visible: root.g.text !== ""; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; font.weight: Font.DemiBold; color: root.g.right ? Theme.success_ink : Theme.warning_ink; text: (root.g.right ? "✓ " : "") + root.g.text }
    Flow {
        width: parent.width
        spacing: 10
        SimPick { key: "faultRef"; label: "Pieza"; field: 90; current: root.part.ref; rows: root.v.suspects.map(s => ({"id": s.ref, "text": s.ref})); onPicked: id => root.ref = id }
        SimPick { key: "faultKind"; field: 200; current: root.how; rows: root.part.kinds; onPicked: id => root.kind = id; Accessible.name: "Qué le pasa" }
    }
    Flow {
        width: parent.width
        spacing: 8
        AcButton { objectName: "guess"; visible: root.g.hidden; small: true; kind: "primary"; text: "Es esta"; onClicked: lab.guess(root.part.ref, root.how) }
        AcButton { objectName: "tell"; visible: root.g.hidden; small: true; text: "Me rindo"; onClicked: lab.tell() }
        AcButton { objectName: "hide"; visible: !root.g.hidden; small: true; text: lab.view.doing === "hide" ? "Escondiendo…" : "Esconder una avería"; onClicked: lab.hide() }
        AcButton { objectName: "break"; visible: !root.g.hidden; small: true; text: "Poner esta"; onClicked: lab.breakPart(root.part.ref, root.how) }
        AcButton { objectName: "repair"; visible: root.v.hasFault && !root.g.hidden; small: true; text: "Arreglarlo"; onClicked: lab.repair() }
    }
}
