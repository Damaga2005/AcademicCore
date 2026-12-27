// SPDX-License-Identifier: MIT
// Memorias: leer y escribir una RAM, una cola FIFO ciclo a ciclo, varias memorias en un bus y la práctica.
import QtQuick
import QtQuick.Layouts
import AcademicCore 1.0

Column {
    id: root
    objectName: "logicMemory"
    readonly property var a: logicmemory.ask
    readonly property var h: logicmemory.hand
    readonly property string part: a.part
    readonly property bool timed: part === "time"
    readonly property bool cells: part !== "bus" && !timed
    readonly property var now: part === "ram" ? logicmemory.ram : logicmemory.queue
    readonly property var model: part === "ram" ? a.ram : a.queue
    readonly property bool wide: width >= 940
    readonly property var inks: ({ "ink": Theme.ink, "dim": Theme.secondary, "line": Theme.secondary, "card": Theme.card, "soft": Theme.accent_soft, "hot": Theme.accent, "grid": Theme.hairline, "input": Theme.series[0], "output": Theme.series[1], "wrong": Theme.error_bg, "bad": Theme.error_ink, "mark": Theme.accent })
    spacing: 18
    component Words: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary }
    component Small: Words { font.pixelSize: 12 }
    component Head: AcText { wrapMode: Text.WordWrap; font.pixelSize: 15; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
    component LabelTag: AcText { height: 28; verticalAlignment: Text.AlignVCenter; font.pixelSize: 12; color: Theme.secondary }
    component Count: SimPick { property int most: 16; property int low: 1; field: 72; rows: Array.from({ length: most - low + 1 }, (_, i) => ({ id: String(low + i), text: String(low + i) })) }
    AcSegmented { objectName: "memPart"; visible: root.width >= 540; controlled: true; model: root.a.parts.map(p => p.text); currentIndex: root.a.parts.findIndex(p => p.id === root.part); onPicked: i => logicmemory.go(root.a.parts[i].id) }
    SimPick { visible: root.width < 540; key: "memPart"; label: "Ver"; field: 180; rows: root.a.parts; current: root.part; onPicked: id => logicmemory.go(id) }
    Loader { active: root.timed; visible: active; width: root.width; sourceComponent: LogicMemoryTime { width: root.width } }
    Words { visible: !root.timed; width: root.width; text: root.part === "ram" ? "Escribe y lee dirección a dirección, y mira qué sale y cómo queda la memoria. Los números van en hexadecimal." : root.part === "queue" ? "El primero que entra es el primero que sale. Sirve para que uno escriba y otro lea a ritmos distintos." : "Varias memorias comparten las líneas de dirección. Di dónde empieza cada una: aquí ves cuándo contesta y si alguna choca." }
    GridLayout {
        visible: !root.timed
        width: root.width
        columns: root.wide ? 2 : 1
        columnSpacing: 18; rowSpacing: 18
        AcCard {
            id: from
            Layout.fillWidth: true; Layout.preferredWidth: root.cells ? 6 : 7; Layout.alignment: Qt.AlignTop
            readonly property real inside: width - 2 * Theme.card_x
            Head { width: from.inside; text: root.part === "ram" ? "Los accesos" : root.part === "queue" ? "Qué pasa en cada ciclo" : "Las memorias" }
            Flow { width: from.inside; spacing: 6; Repeater { model: root.a.examples; AcButton { required property string modelData; required property int index; objectName: "memTry:" + index; small: true; kind: index === root.a.example ? "primary" : "normal"; text: modelData; onClicked: logicmemory.example(index) } } }
            Flow {
                visible: root.part === "ram"
                width: from.inside
                spacing: 12
                Count { key: "memLines"; label: "Líneas de dirección"; most: 4; current: String(root.a.ram.lines); onPicked: id => logicmemory.size("lines", Number(id)) }
                Count { key: "memWidth"; label: "Bits por palabra"; current: String(root.a.ram.width); onPicked: id => logicmemory.size("width", Number(id)) }
                SimPick { key: "memKind"; label: "Tipo"; field: Math.min(230, from.inside - 50); rows: root.a.ram.kinds; current: root.a.ram.kind; onPicked: id => logicmemory.kind(id) }
            }
            Flow {
                visible: root.part === "queue"
                width: from.inside
                spacing: 12
                Count { key: "memDepth"; label: "Sitios"; low: 2; current: String(root.a.queue.depth); onPicked: id => logicmemory.size("depth", Number(id)) }
                Count { key: "memBits"; label: "Bits por dato"; current: String(root.a.queue.width); onPicked: id => logicmemory.size("width", Number(id)) }
            }
            Count { visible: root.part === "bus"; key: "memBus"; label: "Líneas del bus"; low: 4; most: 24; current: String(root.a.bus.lines); onPicked: id => logicmemory.lines(Number(id)) }
            Flickable {
                objectName: "memRows"
                visible: root.cells && root.model.steps.length > 0
                width: from.inside
                height: grid.implicitHeight
                contentWidth: grid.implicitWidth
                interactive: contentWidth > width
                flickableDirection: Flickable.HorizontalFlick
                clip: true
                Column {
                    id: grid
                    spacing: 4
                    readonly property real entry: 40 + 9 * Math.ceil(root.model.width / 4)
                    Repeater {
                        model: root.cells ? root.model.steps.length : 0
                        Row {
                            id: line
                            required property int index
                            readonly property var s: root.model.steps[index] ?? ({})
                            readonly property bool here: index === root.now.row
                            spacing: 8
                            AcButton { objectName: "memStep:" + line.index; anchors.verticalCenter: parent.verticalCenter; small: true; width: 34; kind: line.here ? "primary" : "normal"; text: String(line.index + 1); Accessible.name: "Ver el ciclo " + text; onClicked: logicmemory.look(line.index) }
                            AcButton { visible: root.part === "ram"; objectName: "memWrite:" + line.index; anchors.verticalCenter: parent.verticalCenter; small: true; width: 78; text: line.s.write ? "Escribe" : "Lee"; Accessible.name: "Ciclo " + (line.index + 1) + ": " + text + ". Pulsa para cambiarlo"; onClicked: logicmemory.flag(line.index, "write", !line.s.write) }
                            LabelTag { visible: root.part === "ram"; anchors.verticalCenter: parent.verticalCenter; text: "en" }
                            CommitField { visible: root.part === "ram"; objectName: "memWhere:" + line.index; width: 50; mono: true; name: "Dirección del ciclo " + (line.index + 1); value: line.s.where ?? ""; onCommitted: text => logicmemory.cell(line.index, "where", text) }
                            AcCheckBox { visible: root.part === "queue"; objectName: "memPop:" + line.index; anchors.verticalCenter: parent.verticalCenter; text: "Saca"; checked: line.s.pop ?? false; onClicked: logicmemory.flag(line.index, "pop", checked) }
                            AcCheckBox { visible: root.part === "queue"; objectName: "memPush:" + line.index; anchors.verticalCenter: parent.verticalCenter; text: "Mete"; checked: line.s.push ?? false; onClicked: logicmemory.flag(line.index, "push", checked) }
                            Item { width: grid.entry; height: 32; CommitField { visible: (root.part === "ram" ? line.s.write : line.s.push) ?? false; objectName: "memData:" + line.index; width: parent.width; mono: true; name: "Dato del ciclo " + (line.index + 1); value: line.s.data ?? ""; onCommitted: text => logicmemory.cell(line.index, "data", text) } }
                            LabelTag { anchors.verticalCenter: parent.verticalCenter; text: "sale" }
                            MonoText { objectName: "memOut:" + line.index; anchors.verticalCenter: parent.verticalCenter; width: 14 + 9 * Math.ceil(root.model.width / 4); font.pixelSize: 14; font.weight: line.here ? Font.DemiBold : Font.Normal; color: line.here ? Theme.accent_text : Theme.ink; text: root.now.outs[line.index] ?? "" }
                            LabelTag { visible: root.part === "queue"; anchors.verticalCenter: parent.verticalCenter; width: 62; color: ["se pierde", "no había"].includes(text) ? Theme.error_ink : Theme.secondary; text: (root.now.flags ?? [])[line.index] ?? "" }
                            AcButton { objectName: "memLess:" + line.index; anchors.verticalCenter: parent.verticalCenter; small: true; kind: "ghost"; text: "✕"; Accessible.name: "Quitar el ciclo " + (line.index + 1); onClicked: logicmemory.less(line.index) }
                        }
                    }
                }
            }
            Flickable {
                objectName: "memRows"
                visible: root.part === "bus" && root.a.bus.blocks.length > 0
                width: from.inside
                height: list.implicitHeight
                contentWidth: list.implicitWidth
                interactive: contentWidth > width
                flickableDirection: Flickable.HorizontalFlick
                clip: true
                Column {
                    id: list
                    readonly property var widths: [120, 84, 74, 110]
                    readonly property var names: ["Nombre", "Empieza en", "Tamaño", "Sin mirar"]
                    spacing: 4
                    Row { spacing: 8; Repeater { model: list.names; LabelTag { required property string modelData; required property int index; width: list.widths[index]; text: modelData } } }
                    Repeater {
                        model: root.part === "bus" ? root.a.bus.blocks.length : 0
                        Row {
                            id: chip
                            required property int index
                            spacing: 8
                            Repeater {
                                model: 4
                                CommitField { required property int modelData; objectName: "memBlock:" + chip.index + ":" + modelData; width: list.widths[modelData]; mono: modelData > 0; name: list.names[modelData] + " de la memoria " + (chip.index + 1); placeholderText: modelData === 3 ? "ninguna" : ""; value: (root.a.bus.blocks[chip.index] ?? [])[modelData] ?? ""; onCommitted: text => logicmemory.block(chip.index, modelData, text) }
                            }
                            AcButton { objectName: "memDrop:" + chip.index; anchors.verticalCenter: parent.verticalCenter; small: true; kind: "ghost"; text: "✕"; Accessible.name: "Quitar la memoria " + (chip.index + 1); onClicked: logicmemory.less(chip.index) }
                        }
                    }
                }
            }
            AcButton { objectName: "memMore"; small: true; enabled: !(root.cells ? root.model.full : root.a.bus.full); text: root.cells ? "+ Ciclo" : "+ Memoria"; onClicked: logicmemory.more() }
            WarnNote { objectName: "memWrong"; visible: root.a.wrong !== ""; width: from.inside; text: root.a.wrong }
            Small { width: from.inside; text: root.part === "ram" ? "Con 0b se escribe en binario y con 0d en decimal." : root.part === "queue" ? "Con la cola llena, lo que se mete se pierde, salvo que en ese mismo ciclo salga otro. Con 0b se escribe en binario y con 0d en decimal." : "El tamaño, en posiciones: 256, 8K, 1M. «Sin mirar» son líneas altas que no se conectan al selector, como A13: hace falta menos lógica, pero la memoria sale repetida." }
        }
        AcCard {
            id: play
            visible: root.a.wrong === "" && (!root.cells || root.now.row >= 0)
            Layout.fillWidth: true; Layout.preferredWidth: root.cells ? 6 : 5; Layout.alignment: Qt.AlignTop
            readonly property real inside: width - 2 * Theme.card_x
            Head { width: play.inside; text: root.part === "ram" ? "La memoria después del acceso " + (root.now.row + 1) : root.part === "queue" ? "La cola después del ciclo " + (root.now.row + 1) : "El mapa" }
            Words { visible: root.cells; objectName: "memSaid"; width: play.inside; font.pixelSize: 14; color: root.now.bad ? Theme.error_ink : Theme.ink; text: root.now.said }
            Flow {
                visible: root.cells
                width: play.inside
                spacing: 6
                Repeater {
                    model: root.cells ? root.now.cells : []
                    Column {
                        id: cell
                        required property var modelData
                        required property int index
                        readonly property bool here: (modelData.here || modelData.read) ?? false
                        spacing: 2
                        AcText { anchors.horizontalCenter: parent.horizontalCenter; font.pixelSize: 11; color: Theme.secondary; text: cell.modelData.at }
                        Rectangle {
                            objectName: "memCell:" + cell.index
                            width: Math.max(52, 26 + 9 * Math.ceil(root.model.width / 4)); height: 34; radius: 6
                            color: cell.modelData.wrote || (root.part === "queue" && cell.modelData.value !== "") ? Theme.accent_soft : Theme.field
                            border.width: cell.here ? 2 : 1
                            border.color: cell.here ? Theme.accent : Theme.hairline
                            Accessible.role: Accessible.StaticText
                            Accessible.name: "Posición " + cell.modelData.at + ": " + (cell.modelData.value === "?" ? "sin escribir" : cell.modelData.value || "libre")
                            MonoText { anchors.centerIn: parent; font.pixelSize: 14; color: cell.modelData.value === "?" ? Theme.secondary : Theme.ink; text: cell.modelData.value }
                        }
                        AcText { visible: root.part === "queue"; anchors.horizontalCenter: parent.horizontalCenter; font.pixelSize: 11; color: Theme.accent_text; text: [cell.modelData.read ? "sale" : "", cell.modelData.write ? "entra" : ""].filter(x => x !== "").join(", ") || " " }
                    }
                }
            }
            Row {
                visible: root.cells
                spacing: 8
                AcButton { objectName: "memBefore"; small: true; text: "‹ Anterior"; onClicked: logicmemory.look(root.now.row - 1) }
                AcButton { objectName: "memNext"; small: true; text: "Siguiente ›"; onClicked: logicmemory.look(root.now.row + 1) }
            }
            Small { visible: root.part === "ram"; width: play.inside; text: (logicmemory.ram.facts ?? "") + " «?» es lo que no se ha escrito nunca." }
            Small { visible: root.part === "queue"; width: play.inside; text: "Los datos no se mueven: avanzan las dos marcas, y al llegar al final vuelven al principio." + (logicmemory.queue.lost ? (logicmemory.queue.lost === 1 ? " Se ha perdido 1 dato." : " Se han perdido " + logicmemory.queue.lost + " datos.") : "") }
            Column {
                visible: root.part === "bus"
                width: play.inside
                spacing: 3
                Repeater {
                    model: root.part === "bus" ? logicmemory.bus.map : []
                    Rectangle {
                        id: zone
                        required property var modelData
                        required property int index
                        readonly property bool slim: play.inside < 300
                        readonly property bool clash: modelData.kind === "clash"
                        objectName: "memZone:" + index
                        width: parent.width
                        height: Math.max(slim ? 44 : 30, 26 + 10 * modelData.tall)
                        radius: 6
                        color: clash ? Theme.error_bg : modelData.kind === "used" ? Theme.accent_soft : "transparent"
                        border.width: 1
                        border.color: clash ? Theme.error_ink : modelData.kind === "free" ? Theme.hairline : Theme.accent
                        Accessible.role: Accessible.StaticText
                        Accessible.name: "De " + modelData.first + " a " + modelData.last + ": " + modelData.name
                        MonoText { x: 10; anchors.verticalCenter: parent.verticalCenter; anchors.verticalCenterOffset: zone.slim ? -9 : 0; font.pixelSize: 12; color: zone.clash ? Theme.error_ink : Theme.ink; text: zone.modelData.first + " – " + zone.modelData.last }
                        AcText { x: zone.slim ? 10 : 130; width: parent.width - x - 54; anchors.verticalCenter: parent.verticalCenter; anchors.verticalCenterOffset: zone.slim ? 9 : 0; elide: Text.ElideRight; font.pixelSize: 13; color: zone.clash ? Theme.error_ink : zone.modelData.kind === "free" ? Theme.secondary : Theme.ink; text: zone.modelData.name }
                        AcText { anchors.right: parent.right; anchors.rightMargin: 10; anchors.verticalCenter: parent.verticalCenter; font.pixelSize: 12; color: zone.clash ? Theme.error_ink : Theme.secondary; text: zone.modelData.size }
                    }
                }
                Small { visible: (logicmemory.bus.more ?? 0) > 0; text: "Y " + logicmemory.bus.more + " trozos más." }
            }
            TakeAway { source: "logicmemory"; steps: root.cells; width: parent.width }
        }
    }
    AcCard {
        id: board
        visible: !root.timed && root.a.wrong === "" && (!root.cells || root.now.row >= 0)
        width: root.width
        readonly property real inside: width - 2 * Theme.card_x
        Head { width: board.inside; text: root.cells ? "Cronograma" : "Cuándo contesta cada una" }
        WaveItem {
            objectName: "memWaves"
            visible: root.cells && (plot?.rows?.length ?? 0) > 0
            width: board.inside
            height: implicitHeight
            names: Math.min(100, Math.max(72, width * 0.09))
            plot: logicmemory.waves
            family: Theme.font
            colors: root.inks
            Accessible.role: Accessible.Graphic
            Accessible.name: "Cronograma de la memoria"
            Accessible.description: "Sale: " + root.now.outs.join(", ")
        }
        PickTable { objectName: "memSelect"; visible: !root.cells; width: board.inside; choosable: false; heads: ["Memoria", "Direcciones", "Se activa con"]; shares: [10, 12, 24]; least: 170; rows: logicmemory.bus.rows }
        Repeater {
            model: root.cells ? [] : logicmemory.bus.notes
            Words { required property var modelData; objectName: "memNote"; width: board.inside; color: modelData.bad ? Theme.error_ink : Theme.secondary; text: modelData.text }
        }
        Flow {
            visible: !root.cells
            width: board.inside
            spacing: 8
            Row { spacing: 6; LabelTag { text: "Quién contesta en" } CommitField { objectName: "memWho"; width: 84; mono: true; name: "Dirección que se consulta"; placeholderText: "8000"; value: root.a.bus.where; onCommitted: text => logicmemory.ask_who(text) } }
            LabelTag { objectName: "memWhoSaid"; width: Math.min(implicitWidth, board.inside); height: Math.max(28, implicitHeight); wrapMode: Text.WordWrap; font.pixelSize: 13; color: root.a.bus.whereWrong ? Theme.error_ink : Theme.ink; text: root.a.bus.whereWrong || logicmemory.bus.who }
        }
    }
    AcCard {
        id: burst
        visible: root.part === "queue"
        width: root.width
        readonly property real inside: width - 2 * Theme.card_x
        Head { width: burst.inside; text: "Cuánta cola hace falta" }
        Words { width: burst.inside; text: "Llega una ráfaga más deprisa de lo que se lee. Lo que no da tiempo a sacar tiene que caber en la cola." }
        Flow {
            width: burst.inside
            spacing: 12
            Row { spacing: 6; LabelTag { text: "Datos seguidos" } CommitField { objectName: "memBurst"; width: 80; mono: true; name: "Datos seguidos"; value: root.a.burst.burst; onCommitted: text => logicmemory.burst("burst", text) } }
            Row { spacing: 6; LabelTag { text: "Entran a" } CommitField { objectName: "memPut"; width: 80; mono: true; name: "Velocidad de entrada, en MHz"; value: root.a.burst.put; onCommitted: text => logicmemory.burst("put", text) } LabelTag { text: "MHz" } }
            Row { spacing: 6; LabelTag { text: "Salen a" } CommitField { objectName: "memTake"; width: 80; mono: true; name: "Velocidad de salida, en MHz"; value: root.a.burst.take; onCommitted: text => logicmemory.burst("take", text) } LabelTag { text: "MHz" } }
        }
        WarnNote { visible: root.a.burstWrong !== ""; width: burst.inside; text: root.a.burstWrong }
        Words { objectName: "memDepthSaid"; visible: root.a.burstWrong === ""; width: burst.inside; color: Theme.ink; font.pixelSize: 14; text: "Hacen falta " + (logicmemory.queue.depth?.words ?? 0) + " sitios" + (logicmemory.queue.depth?.round !== logicmemory.queue.depth?.words ? ". Se suele hacer de " + (logicmemory.queue.depth?.round ?? 0) + ", la potencia de dos siguiente." : ", que ya es potencia de dos.") }
        Repeater { model: logicmemory.queue.depth?.steps ?? []; Words { required property string modelData; width: burst.inside; text: modelData } }
        Words { objectName: "memQuick"; visible: root.a.burstWrong === "" && (logicmemory.queue.depth?.quick ?? 0) !== (logicmemory.queue.depth?.words ?? 0); width: burst.inside; text: "La cuenta rápida, datos × (1 − salida / entrada), da " + (logicmemory.queue.depth?.quick ?? 0) + ": supone que el último dato también tiene su ciclo entero para ir saliendo. En muchos apuntes verás ese resultado." }
        Small { width: burst.inside; text: "Cuenta que cada dato tarda un ciclo de lectura en salir y que se empieza a leer al llegar el primero. Si los dos relojes son independientes, añade los ciclos que tarda en pasar el aviso de uno a otro." }
    }
    AcCard {
        id: drill
        visible: !root.timed
        width: root.width
        readonly property real inside: width - 2 * Theme.card_x
        Head { width: drill.inside; text: "Practicar" }
        Flow { width: drill.inside; spacing: 6; Repeater { model: root.h.kinds; ToggleChip { required property var modelData; objectName: "memTask:" + modelData.id; text: modelData.text; on: modelData.id === root.h.kind; onClicked: logicmemory.practise(modelData.id) } } }
        Words { visible: root.h.text === ""; width: drill.inside; text: "Elige un tipo de ejercicio. Si te equivocas en algo habitual, te dice en qué." }
        Column {
            visible: root.h.text !== ""
            width: drill.inside
            spacing: 10
            Words { objectName: "memTaskText"; color: Theme.ink; font.pixelSize: 14; text: root.h.text }
            Repeater { model: root.h.given; MonoText { required property string modelData; width: drill.inside; wrapMode: Text.WordWrap; font.pixelSize: 13; text: modelData } }
            Flow {
                width: parent.width
                spacing: 8
                CommitField { id: mine; objectName: "memMine"; width: root.h.kind === "select" ? Math.min(240, parent.width) : 130; mono: true; name: "Tu respuesta"; placeholderText: root.h.hint; value: root.h.mine; onCommitted: text => logicmemory.answer(text) }
                AcButton { objectName: "memJudge"; small: true; kind: "primary"; text: "Corregir"; onClicked: logicmemory.answer(mine.text) }
                AcButton { objectName: "memReveal"; small: true; text: root.h.shown ? "Ocultar la solución" : "Ver la solución"; onClicked: logicmemory.reveal() }
                AcButton { objectName: "memAnother"; small: true; text: "Otro"; onClicked: logicmemory.another() }
                AcButton { objectName: "memStudy"; visible: root.h.opens; small: true; kind: "ghost"; text: "Verlo arriba"; onClicked: logicmemory.study() }
            }
            AcText { objectName: "memVerdict"; visible: text !== ""; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: root.h.good ? Theme.success_ink : Theme.error_ink; text: (root.h.good && root.h.said !== "" ? "✓ " : "") + root.h.said }
            Repeater { model: root.h.steps; MonoText { required property string modelData; objectName: "memSolution"; width: drill.inside; wrapMode: Text.WordWrap; font.pixelSize: 13; text: modelData } }
        }
    }
}
