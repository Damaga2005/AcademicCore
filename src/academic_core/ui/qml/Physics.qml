// SPDX-License-Identifier: MIT
// Física: contar un problema o elegirlo, poner los datos con sus unidades y ver el resultado con su desarrollo.
import QtQuick

PageFlick {
    id: root
    objectName: "physicsPage"
    spacing: 18
    readonly property real room: width - 14
    readonly property string place: physics.view.place
    readonly property bool listing: place === "all"
    readonly property bool desk: place === "desk"
    onPlaceChanged: contentY = 0
    Component.onCompleted: physics.start()
    Component.onDestruction: { physics.leave(); physplay.open(false); physfix.open(false) }
    Connections { target: nav; function onAsked(route, what) { if (route === "learn/physics") physics.do(what) } }
    Column {
        width: root.room
        spacing: 4
        AcText { width: parent.width; wrapMode: Text.WordWrap; text: "Física"; font.pixelSize: 26; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
        AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary; text: root.place === "more" ? "Todas las funciones de Física del motor, una a una, también las que no salen en la calculadora." : root.listing ? "Todo lo que se puede calcular, por temas." : root.place === "drill" ? "Problemas con datos distintos cada vez. Contesta con tres cifras y, si quieres, en otra unidad." : root.place === "data" ? "Lo que has medido en el laboratorio: qué ley sigue y cuánto vale lo que buscabas, con su error." : "Cuenta el problema o elígelo, pon los datos con sus unidades y mira cómo se resuelve." }
    }
    PickStrip { width: root.room; bar.objectName: "physPlace"; rows: [{ id: "desk", text: "Calculadora" }, { id: "drill", text: "Ejercicios" }, { id: "data", text: "Datos medidos" }, { id: "more", text: "Más cálculos" }]; now: root.listing ? "desk" : root.place; onChosen: id => physics.go(id) }
    Loader { active: root.place === "drill"; visible: active; width: root.room; sourceComponent: DrillSheet { ex: physex; width: root.room } }
    Loader { active: root.place === "data"; visible: active; width: root.room; sourceComponent: PhysData { width: root.room } }
    PhysAll { visible: root.listing; width: root.room }
    PhysAsk { visible: root.desk; width: root.room }
    PhysForm { visible: root.desk; width: root.room }
    PhysResult { visible: root.desk && physics.view.ready; width: root.room }
    PhysPlay { visible: root.desk && physics.view.ready && physplay.view.ready; width: root.room }
    PhysCorrect { visible: root.desk && physics.view.ready; width: root.room }
    PhysRecent { visible: root.desk && physics.recent.length > 0; width: root.room }
    MoreTools { visible: root.place === "more"; fixed: visible; onSummoned: physics.go("more"); width: root.room; area: "learn/physics" }
}
