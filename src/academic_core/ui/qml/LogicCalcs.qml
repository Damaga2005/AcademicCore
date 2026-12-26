// SPDX-License-Identifier: MIT
// Las calculadoras de lógica digital, con las mismas piezas que las de circuitos.
import QtQuick

Column {
    id: root
    signal reach(Item item)
    spacing: 10
    AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary; text: "Bases, signo, códigos, coma flotante, errores, tiempos y memorias: el resultado, la cuenta como se hace en papel y con qué otro método se ha comprobado." }
    ToolDesk { width: parent.width; source: logickit; area: "digital-logic"; titled: false; onReach: item => root.reach(item) }
}
