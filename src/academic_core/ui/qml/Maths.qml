// SPDX-License-Identifier: MIT
// Matemáticas: escribir o pegar un problema, elegir la operación, y verla resuelta con sus pasos y su gráfica.
import QtQuick

PageFlick {
    id: root
    objectName: "mathPage"
    spacing: 18
    readonly property real room: width - 14
    readonly property string place: maths.view.place
    readonly property bool listing: place === "all"
    readonly property bool desk: place === "desk"
    onPlaceChanged: contentY = 0
    Component.onCompleted: maths.start()
    Component.onDestruction: maths.leave()
    Connections { target: nav; function onAsked(route, what) { if (route === "learn/math") maths.do(what) } }  // desde el cuaderno de errores
    Column {
        width: root.room
        spacing: 4
        AcText { width: parent.width; wrapMode: Text.WordWrap; text: "Matemáticas"; font.pixelSize: 26; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
        AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary; text: root.place === "more" ? "Todas las funciones de Matemáticas del motor, una a una, también las que no salen en la calculadora." : root.listing ? "Todo lo que se puede calcular, por bloques." : root.place === "graph" ? "Da los puntos, una foto o un dibujo: sale qué función es y se calcula con ella." : root.place === "drill" ? "El motor pone el ejercicio, lo corrige y explica la solución." : "Del enunciado al resultado, con cada paso explicado y comprobado." }
    }
    PickStrip { width: root.room; bar.objectName: "mathPlace"; rows: [{ id: "desk", text: "Calculadora" }, { id: "drill", text: "Ejercicios" }, { id: "graph", text: "Desde una gráfica" }, { id: "more", text: "Más cálculos" }]; now: root.listing ? "desk" : root.place; onChosen: id => maths.show(id) }
    Loader { active: root.place === "drill"; visible: active; width: root.room; sourceComponent: DrillSheet { ex: mathex; width: root.room } }
    Loader { active: root.place === "graph"; visible: active; width: root.room; sourceComponent: MathGraph { width: root.room } }
    MathAll { visible: root.listing; width: root.room }
    MathAsk { visible: root.desk; width: root.room }
    MathForm { visible: root.desk; width: root.room }
    MathResult { visible: root.desk && maths.view.ready; width: root.room }
    MathSteps { visible: root.desk && maths.view.ready && maths.steps.total > 0; width: root.room }
    MathPlot { visible: root.desk && maths.view.ready && (maths.view.plot || maths.view.space); width: root.room }
    MathRecent { visible: root.desk && maths.recent.length > 0; width: root.room }
    MoreTools { visible: root.place === "more"; fixed: visible; onSummoned: maths.show("more"); width: root.room; area: "learn/math" }
}
