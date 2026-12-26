// SPDX-License-Identifier: MIT
// Dos cables que se tocan, en el circuito de «Averías».
import QtQuick
import AcademicCore 1.0

AcCard {
    id: root
    objectName: "logicBridges"
    readonly property var v: logicbridges.view
    readonly property var f: logicbridges.fits
    readonly property real inside: width - 2 * Theme.card_x
    readonly property bool slim: inside < 420
    Component.onCompleted: logicbridges.start()
    Component.onDestruction: logicbridges.leave()
    component Words: AcText { width: root.inside; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary }
    AcText { width: root.inside; wrapMode: Text.WordWrap; font.pixelSize: 15; font.weight: Font.DemiBold; text: "Dos cables que se tocan"; Accessible.role: Accessible.Heading; Accessible.name: text }
    Words { text: "Una gota de soldadura o una pista mal hecha une dos cables, y los dos quedan con el mismo valor. Quién gana cuando no coinciden depende de los transistores." }
    AcSegmented { objectName: "bridgeModel"; visible: !root.slim; small: true; controlled: true; model: root.v.models.map(m => m.text); currentIndex: root.v.models.findIndex(m => m.id === root.v.model); onPicked: i => logicbridges.model(root.v.models[i].id) }
    SimPick { visible: root.slim; key: "bridgeModel"; label: "Si no coinciden"; field: 130; rows: root.v.models; current: root.v.model; onPicked: id => logicbridges.model(id) }
    WarnNote { objectName: "bridgeWrong"; visible: root.v.wrong !== ""; width: root.inside; text: root.v.wrong }
    Column {
        visible: root.v.ready
        width: root.inside
        spacing: 12
        SimKpis { width: parent.width; most: 3; rows: root.v.facts ?? [] }
        Words { objectName: "bridgeSaid"; color: Theme.ink; font.pixelSize: 14; text: root.v.said ?? "" }
        Words { objectName: "bridgeSupply"; visible: text !== ""; text: root.v.supply ?? "" }
        Words { objectName: "bridgeFits"; visible: root.f.on; color: Theme.accent; text: root.f.text ?? "" }
        Flow {
            width: parent.width
            spacing: 8
            AcSegmented { objectName: "bridgeList"; visible: !root.slim; small: true; controlled: true; model: root.v.lists.map(m => m.text); currentIndex: root.v.lists.findIndex(m => m.id === root.v.list); onPicked: i => logicbridges.show(root.v.lists[i].id) }
            SimPick { visible: root.slim; key: "bridgeList"; label: "Ver"; field: 150; rows: root.v.lists; current: root.v.list; onPicked: id => logicbridges.show(id) }
            SimPick { key: "bridgeNet"; label: "Cable"; field: 110; rows: root.v.nets ?? []; current: root.v.only; onPicked: id => logicbridges.only(id) }
        }
        Words { objectName: "bridgeEmpty"; visible: (root.v.rows ?? []).length === 0; text: root.v.empty ?? "" }
        Flickable {
            visible: (root.v.rows ?? []).length > 0
            width: parent.width
            height: Math.min(300, pairs.implicitHeight)
            contentHeight: pairs.implicitHeight
            interactive: contentHeight > height
            clip: true
            PickTable { id: pairs; objectName: "bridgeRows"; width: parent.width; heads: ["Se tocan", root.v.list === "hidden" ? "Por qué" : "Se nota con"]; shares: [10, 16]; least: 60; rows: root.v.rows ?? []; now: root.v.row ?? -1; onChosen: i => logicbridges.pick(i) }
        }
        Words { visible: (root.v.more ?? 0) > 0; font.pixelSize: 12; text: "Y " + (root.v.more ?? 0) + " más: elige un cable para verlas." }
        Words { objectName: "bridgeWhy"; visible: text !== ""; color: Theme.ink; font.pixelSize: 14; text: root.v.why ?? "" }
        NoteButton { source: "logicbridges" }
        Words { font.pixelSize: 12; text: "Se prueban todas las parejas, sin saber cuáles van de verdad una al lado de otra. Si un cable depende del otro se cierra un lazo; si entonces oscila o depende de lo de antes, no se cuenta como descubierto." }
    }
}
