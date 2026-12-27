// SPDX-License-Identifier: MIT
// Caché y páginas: la caché acceso a acceso, la traducción de direcciones, qué página se quita y la práctica.
import QtQuick
import QtQuick.Layouts
import AcademicCore 1.0

Column {
    id: root
    objectName: "logicCache"
    readonly property var a: logiccache.ask
    readonly property var h: logiccache.hand
    readonly property string part: a.part
    readonly property var now: part === "cache" ? logiccache.cache : part === "space" ? logiccache.space : logiccache.swap
    readonly property bool wide: width >= 940
    spacing: 18
    component Words: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary }
    component Small: Words { font.pixelSize: 12 }
    component Head: AcText { wrapMode: Text.WordWrap; font.pixelSize: 15; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
    component LabelTag: AcText { height: 28; verticalAlignment: Text.AlignVCenter; font.pixelSize: 12; color: Theme.secondary }
    component Field: Row { id: field; property string label: ""; property string key: ""; property string value: ""; property real wide: 72; signal put(string text); spacing: 6; LabelTag { text: field.label } CommitField { objectName: field.key; width: field.wide; name: field.label; value: field.value; onCommitted: text => field.put(text) } }
    component Steps: Row {
        spacing: 8
        AcButton { objectName: "cacheBefore"; small: true; text: "‹ Anterior"; onClicked: logiccache.look(root.now.row - 1) }
        AcButton { objectName: "cacheNext"; small: true; text: "Siguiente ›"; onClicked: logiccache.look(root.now.row + 1) }
    }
    // Una dirección partida en trozos, cada uno con sus bits.
    component Split: Flow {
        id: cut
        property var parts: []
        property string key: ""
        spacing: 4
        Repeater {
            model: cut.parts
            Rectangle {
                id: piece
                required property var modelData
                required property int index
                objectName: cut.key + ":" + index
                width: Math.min(cut.width, Math.max(bits.implicitWidth, name.implicitWidth) + 20); height: bits.implicitHeight + name.implicitHeight + 12; radius: 6
                color: index === 0 ? Theme.accent_soft : Theme.field
                border.width: 1; border.color: Theme.hairline
                Accessible.role: Accessible.StaticText
                Accessible.name: modelData.name + ", " + modelData.bits + " bits: " + modelData.text
                MonoText { id: bits; x: 10; y: 5; width: Math.min(implicitWidth, piece.width - 20); wrapMode: Text.WrapAnywhere; font.pixelSize: 14; text: piece.modelData.text }
                AcText { id: name; x: 10; anchors.top: bits.bottom; font.pixelSize: 11; color: Theme.secondary; text: piece.modelData.name + ", " + piece.modelData.bits }
            }
        }
    }
    component Rolling: Flickable {
        property alias table: inner
        height: Math.min(330, inner.implicitHeight)
        contentHeight: inner.implicitHeight
        interactive: contentHeight > height
        clip: true
        PickTable { id: inner; width: parent.width; least: 44; onChosen: i => logiccache.look(i) }
    }
    AcSegmented { objectName: "cachePart"; visible: root.width >= 460; controlled: true; model: root.a.parts.map(p => p.text); currentIndex: root.a.parts.findIndex(p => p.id === root.part); onPicked: i => logiccache.go(root.a.parts[i].id) }
    SimPick { visible: root.width < 460; key: "cachePart"; label: "Ver"; field: 200; rows: root.a.parts; current: root.part; onPicked: id => logiccache.go(id) }
    Words { visible: root.part !== "walk"; width: root.width; text: root.part === "cache" ? "La caché guarda cerca lo último que se ha usado. Escribe las direcciones que pide un programa y mira cuáles acierta y por qué falla." : root.part === "space" ? "Cada programa ve sus propias direcciones. La tabla de páginas dice dónde está cada trozo de verdad, y la TLB recuerda las últimas traducciones." : "Cuando no caben todas las páginas hay que quitar una. Según cuál se quite, hay más o menos fallos." }
    LogicWalk { visible: root.part === "walk"; width: root.width }
    GridLayout {
        visible: root.part !== "walk"
        width: root.width
        columns: root.wide ? 2 : 1
        columnSpacing: 18; rowSpacing: 18
        AcCard {
            id: from
            Layout.fillWidth: true; Layout.preferredWidth: 6; Layout.alignment: Qt.AlignTop
            readonly property real inside: width - 2 * Theme.card_x
            Head { width: from.inside; text: root.part === "cache" ? "La caché y lo que se pide" : root.part === "space" ? "Las páginas y lo que se pide" : "Lo que se pide" }
            Flow { width: from.inside; spacing: 6; Repeater { model: root.a.examples; AcButton { required property string modelData; required property int index; objectName: "cacheTry:" + index; small: true; kind: index === root.a.example ? "primary" : "normal"; text: modelData; onClicked: logiccache.example(index) } } }
            Flow {
                visible: root.part === "cache"
                width: from.inside
                spacing: 12
                Field { key: "cacheSize"; label: "Bytes"; value: root.a.cache.size; onPut: text => logiccache.put("size", text) }
                Field { key: "cacheLine"; label: "Por línea"; value: root.a.cache.line; onPut: text => logiccache.put("line", text) }
                SimPick { key: "cacheWays"; label: "Vías"; field: 126; rows: root.a.cache.allWays; current: root.a.cache.ways; onPicked: id => logiccache.put("ways", id) }
                SimPick { key: "cacheBits"; label: "Bits de dirección"; field: 72; rows: root.a.cache.allBits; current: root.a.cache.bits; onPicked: id => logiccache.put("bits", id) }
                SimPick { key: "cacheUnit"; label: "En cada dirección hay"; field: 96; rows: root.a.cache.units; current: root.a.cache.unit; onPicked: id => logiccache.put("unit", id) }
                SimPick { visible: root.a.cache.ways !== "1"; key: "cachePolicy"; label: "Se echa"; field: Math.min(270, from.inside - 60); rows: root.a.cache.policies; current: root.a.cache.policy; onPicked: id => logiccache.put("policy", id) }
                SimPick { key: "cacheWrite"; label: "La memoria se escribe"; field: Math.min(230, from.inside - 140); rows: root.a.cache.writes; current: root.a.cache.write; onPicked: id => logiccache.put("write", id) }
                SimPick { key: "cacheVictim"; label: "Caché víctima"; field: 100; rows: root.a.cache.victims; current: root.a.cache.victim; onPicked: id => logiccache.put("victim", id) }
            }
            AcCheckBox { objectName: "cacheAllocate"; visible: root.part === "cache"; width: from.inside; text: from.inside < 320 ? "Traer lo que se escribe" : "Al fallar una escritura, traer la línea"; checked: root.a.cache.allocate; onClicked: logiccache.put("allocate", checked ? "1" : "0") }
            Flow {
                visible: root.part === "space"
                width: from.inside
                spacing: 12
                Field { key: "spacePage"; label: "Bytes por página"; value: root.a.space.page; onPut: text => logiccache.put("page", text) }
                SimPick { key: "spaceVirtual"; label: "Bits virtuales"; field: 72; rows: root.a.space.allBits; current: root.a.space.virtual; onPicked: id => logiccache.put("virtual", id) }
                SimPick { key: "spacePhysical"; label: "Bits reales"; field: 72; rows: root.a.space.allBits; current: root.a.space.physical; onPicked: id => logiccache.put("physical", id) }
                SimPick { key: "spaceTlb"; label: "Sitios en la TLB"; field: 72; rows: root.a.space.tlbs; current: root.a.space.tlb; onPicked: id => logiccache.put("tlb", id) }
                SimPick { key: "spacePolicy"; label: "De la TLB se echa"; field: Math.min(270, from.inside - 116); rows: root.a.cache.policies; current: root.a.space.policy; onPicked: id => logiccache.put("tlbPolicy", id) }
            }
            Small { visible: root.part === "space"; width: from.inside; text: "Página → marco. Las que no salen no están en memoria" }
            CommitField { visible: root.part === "space"; objectName: "spaceTable"; width: from.inside; mono: true; name: "Tabla de páginas"; value: root.a.space.table; onCommitted: text => logiccache.put("table", text) }
            Flow {
                visible: root.part === "swap"
                width: from.inside
                spacing: 12
                SimPick { key: "swapFrames"; label: "Marcos"; field: 72; rows: root.a.swap.allFrames; current: root.a.swap.frames; onPicked: id => logiccache.frames(Number(id)) }
                SimPick { key: "swapRule"; label: "Se quita"; field: Math.min(290, from.inside - 60); rows: root.a.swap.rules; current: root.a.swap.rule; onPicked: id => logiccache.rule(id) }
            }
            CodeArea { objectName: "cacheAsked"; width: from.inside; lines: 3; name: root.part === "swap" ? "Páginas, en orden" : "Direcciones, en orden"; value: root.part === "cache" ? root.a.cache.asked : root.part === "space" ? root.a.space.wanted : root.a.swap.refs; onEdited: text => logiccache.write(root.part === "cache" ? "asked" : root.part === "space" ? "wanted" : "refs", text) }
            WarnNote { objectName: "cacheWrong"; visible: root.a.wrong !== ""; width: from.inside; text: root.a.wrong }
            Small { width: from.inside; text: root.part === "cache" ? "Se separan con comas. Con E delante se escribe: E 0x40. Valen decimal, 0x y 0b." : root.part === "space" ? "Valen decimal, 0x y 0b." : "Los marcos empiezan vacíos." }
        }
        AcCard {
            id: play
            visible: root.now.ready && root.a.wrong === ""
            Layout.fillWidth: true; Layout.preferredWidth: 6; Layout.alignment: Qt.AlignTop
            readonly property real inside: width - 2 * Theme.card_x
            Head { width: play.inside; text: root.part === "cache" ? "La caché después del acceso " + (root.now.row + 1) : root.part === "space" ? "Acceso " + (root.now.row + 1) : "Paso " + (root.now.row + 1) }
            Words { objectName: "cacheSaid"; width: play.inside; font.pixelSize: 14; color: root.now.fault ? Theme.error_ink : Theme.ink; text: root.now.said ?? "" }
            Split { visible: root.part !== "swap"; width: play.inside; key: "cacheField"; parts: (root.part === "cache" ? root.now.fields : root.now.from) ?? [] }
            LabelTag { visible: root.part === "space" && !root.now.fault; text: "Dirección real" }
            Split { visible: root.part === "space" && !root.now.fault; width: play.inside; key: "cacheReal"; parts: root.now.to ?? [] }
            Steps { visible: root.part !== "swap" }
            Flickable {
                objectName: "cacheRoom"
                visible: root.part === "cache"
                width: play.inside
                height: room.implicitHeight
                contentWidth: room.implicitWidth
                interactive: contentWidth > width
                flickableDirection: Flickable.HorizontalFlick
                clip: true
                Column {
                    id: room
                    spacing: 4
                    Repeater {
                        model: root.part === "cache" ? root.now.room ?? [] : []
                        Row {
                            id: line
                            required property var modelData
                            spacing: 4
                            AcText { width: 34; height: 30; verticalAlignment: Text.AlignVCenter; font.pixelSize: 12; font.weight: line.modelData.here ? Font.DemiBold : Font.Normal; color: line.modelData.here ? Theme.ink : Theme.secondary; text: line.modelData.set }
                            Repeater {
                                model: line.modelData.ways
                                Rectangle {
                                    id: slot
                                    required property var modelData
                                    required property int index
                                    objectName: "cacheSlot:" + line.modelData.set + ":" + index
                                    width: Math.max(58, tag.implicitWidth + 34); height: 30; radius: 6
                                    color: slot.modelData.here ? (slot.modelData.hit ? Theme.accent_soft : Theme.error_bg) : Theme.field
                                    border.width: slot.modelData.here ? 2 : 1
                                    border.color: slot.modelData.here ? (slot.modelData.hit ? Theme.accent : Theme.error_ink) : Theme.hairline
                                    Accessible.role: Accessible.StaticText
                                    Accessible.name: root.now.setName + " " + line.modelData.set + ", vía " + (index + 1) + ": " + (modelData.tag === "" ? "vacía" : "etiqueta " + modelData.tag + (modelData.dirty ? ", cambiada" : "") + (modelData.next ? ", la próxima en irse" : ""))
                                    MonoText { id: tag; x: 10; anchors.verticalCenter: parent.verticalCenter; font.pixelSize: 13; text: slot.modelData.tag }
                                    AcText { anchors.right: parent.right; anchors.rightMargin: 7; anchors.verticalCenter: parent.verticalCenter; font.pixelSize: 11; color: Theme.secondary; text: (slot.modelData.dirty ? "•" : "") + (slot.modelData.next ? "↗" : "") }
                                }
                            }
                        }
                    }
                }
            }
            Small { visible: root.part === "cache"; width: play.inside; text: "En cada fila, un" + (root.now.setName === "Línea" ? "a línea" : " conjunto") + " con las etiquetas que guarda, en hexadecimal. • ha cambiado y la memoria aún no lo sabe" + ((root.now.ways ?? 1) > 1 ? "; ↗ la próxima en irse" : "") + ". " + (root.now.few ?? "") }
            LabelTag { visible: victims.visible; text: "En la víctima, lo último echado" }
            Flow {
                id: victims
                visible: root.part === "cache" && root.a.cache.victim !== "0"
                width: play.inside
                spacing: 4
                Repeater {
                    model: victims.visible ? root.now.victim ?? [] : []
                    Rectangle {
                        id: kept
                        required property var modelData
                        required property int index
                        objectName: "cacheVictim:" + index
                        width: Math.max(58, mark.implicitWidth + 34); height: 30; radius: 6
                        color: modelData.new ? Theme.accent_soft : Theme.field
                        border.width: modelData.new ? 2 : 1
                        border.color: modelData.new ? Theme.accent : Theme.hairline
                        Accessible.role: Accessible.StaticText
                        Accessible.name: "Víctima, sitio " + (index + 1) + ": " + (modelData.tag === "" ? "vacío" : "línea " + modelData.tag + (modelData.dirty ? ", cambiada" : "") + (modelData.new ? ", acaba de entrar" : ""))
                        MonoText { id: mark; x: 10; anchors.verticalCenter: parent.verticalCenter; font.pixelSize: 13; text: kept.modelData.tag }
                        AcText { anchors.right: parent.right; anchors.rightMargin: 7; anchors.verticalCenter: parent.verticalCenter; font.pixelSize: 11; color: Theme.secondary; text: kept.modelData.dirty ? "•" : "" }
                    }
                }
            }
            Small { visible: victims.visible; width: play.inside; text: "Aquí cada línea lleva su dirección entera sin la posición, porque cabe en cualquier sitio. La primera es la que saldrá antes." }
            LabelTag { visible: root.part === "space"; text: "En la TLB" + ((root.now.free ?? 0) > 0 ? " (" + (root.now.free === 1 ? "queda 1 sitio" : "quedan " + root.now.free + " sitios") + ")" : "") }
            Flow {
                visible: root.part === "space"
                width: play.inside
                spacing: 6
                Repeater { model: root.part === "space" ? root.now.held ?? [] : []; Rectangle { id: entry; required property var modelData; required property int index; objectName: "cacheTlb:" + index; width: said.implicitWidth + 20; height: 30; radius: 6; color: modelData.here ? Theme.accent_soft : Theme.field; border.width: 1; border.color: modelData.here ? Theme.accent : Theme.hairline; MonoText { id: said; anchors.centerIn: parent; font.pixelSize: 13; text: entry.modelData.text } } }
                LabelTag { visible: (root.now.held ?? []).length === 0; text: "Vacía" }
            }
            Flickable {
                id: film
                objectName: "swapFilm"
                visible: root.part === "swap"
                width: play.inside
                height: steps.implicitHeight
                contentWidth: steps.implicitWidth
                interactive: contentWidth > width
                flickableDirection: Flickable.HorizontalFlick
                clip: true
                readonly property int row: root.now.row ?? 0
                onRowChanged: { const x = row * 38; if (x < contentX) contentX = x; else if (x + 38 > contentX + width) contentX = x + 38 - width }
                Row {
                    id: steps
                    spacing: 4
                    Repeater {
                        model: root.part === "swap" ? root.now.columns ?? [] : []
                        Column {
                            id: one
                            required property var modelData
                            required property int index
                            readonly property bool here: index === root.now.row
                            spacing: 3
                            AcButton { objectName: "swapStep:" + one.index; width: 34; small: true; kind: one.here ? "primary" : "ghost"; text: one.modelData.page; Accessible.name: "Paso " + (one.index + 1) + ", página " + text; onClicked: logiccache.look(one.index) }
                            Repeater {
                                model: one.modelData.frames
                                Rectangle {
                                    id: frame
                                    required property var modelData
                                    required property int index
                                    objectName: "swapFrame:" + one.index + ":" + index
                                    width: 34; height: 28; radius: 5
                                    color: modelData.new ? Theme.error_bg : one.here ? Theme.accent_soft : Theme.field
                                    border.width: modelData.hand ? 2 : 1; border.color: modelData.hand ? Theme.accent : Theme.hairline
                                    MonoText { anchors.centerIn: parent; font.pixelSize: 13; font.weight: frame.modelData.used ? Font.Bold : Font.Normal; text: frame.modelData.text }
                                }
                            }
                            AcText { anchors.horizontalCenter: parent.horizontalCenter; height: 18; font.pixelSize: 12; font.weight: Font.DemiBold; color: Theme.error_ink; text: one.modelData.fault ? "F" : "" }
                        }
                    }
                }
            }
            Steps { visible: root.part === "swap" }
            TakeAway { source: "logiccache"; width: play.inside }
            Words { objectName: "swapFaults"; visible: root.part === "swap"; width: play.inside; font.pixelSize: 14; color: Theme.ink; text: (root.now.faults ?? 0) + " fallos en " + (root.now.total ?? 0) + " peticiones." }
            Small { visible: root.now.clock ?? false; width: play.inside; text: "En negrita, las usadas desde que pasó el reloj. Con borde, la que se mirará primero." }
        }
    }
    GridLayout {
        visible: root.part !== "walk" && root.now.ready && root.a.wrong === ""
        width: root.width
        columns: root.wide ? 2 : 1
        columnSpacing: 18; rowSpacing: 18
        AcCard {
            id: all
            Layout.fillWidth: true; Layout.preferredWidth: 6; Layout.alignment: Qt.AlignTop
            readonly property real inside: width - 2 * Theme.card_x
            readonly property bool slim: inside < 420
            Head { width: all.inside; text: root.part === "swap" ? "Con otros marcos y otras normas" : "Todos los accesos" }
            Rolling { objectName: "cacheRows"; visible: root.part === "cache"; width: all.inside; table.objectName: "cacheTurns"; table.now: root.now.row ?? -1; table.heads: all.slim ? ["Dirección", "Etiq.", root.now.setName === "Línea" ? "Línea" : "Conj.", "Resultado"] : ["", "Dirección", "Etiqueta", root.now.setName ?? "", "Resultado", "Echa"]; table.shares: all.slim ? [10, 5, 5, 14] : [4, 10, 8, 8, 12, 12]; table.rows: root.part === "cache" ? (root.now.rows ?? []).map(r => all.slim ? [r[1], r[2], r[3], r[4]] : r) : [] }
            Rolling { visible: root.part === "space"; width: all.inside; table.objectName: "spaceTurns"; table.now: root.now.row ?? -1; table.heads: all.slim ? ["Virtual", "TLB", "Real"] : ["Virtual", "Página", "TLB", "Marco", "Real"]; table.shares: all.slim ? [10, 5, 10] : [11, 8, 6, 8, 11]; table.rows: root.part === "space" ? (root.now.rows ?? []).map(r => all.slim ? [r[0], r[2], r[3] === "fallo" ? "fallo" : r[4]] : r) : [] }
            PickTable { objectName: "swapTable"; visible: root.part === "swap"; width: all.inside; least: 40; heads: (root.now.heads ?? []).map((h, i) => all.slim && i === 0 ? "" : h); rows: root.part === "swap" ? root.now.table ?? [] : []; now: root.now.now ?? -1; onChosen: i => logiccache.frames(i + 1) }
            Words { objectName: "swapOdd"; visible: text !== ""; width: all.inside; color: Theme.warning_ink; text: root.now.odd ?? "" }
            AcButton { objectName: "spaceSwap"; visible: root.part === "space"; small: true; text: "Si no caben, qué página se quita"; onClicked: logiccache.swapPages() }
        }
        AcCard {
            id: cost
            visible: root.part !== "swap"
            Layout.fillWidth: true; Layout.preferredWidth: 6; Layout.alignment: Qt.AlignTop
            readonly property real inside: width - 2 * Theme.card_x
            Head { width: cost.inside; text: "Cuánto cuesta" }
            SimKpis { width: cost.inside; most: 2; rows: root.now.facts ?? [] }
            Flow {
                visible: root.part === "cache"
                width: cost.inside
                spacing: 12
                Field { key: "cacheHit"; label: "Mirar la caché"; wide: 60; value: root.a.times.hit; onPut: text => logiccache.time("hit", text) }
                Field { key: "cacheMiss"; label: "Traer una línea"; wide: 60; value: root.a.times.miss; onPut: text => logiccache.time("miss", text) }
                Field { visible: root.a.cache.victim !== "0"; key: "cacheSwap"; label: "Cambiar con la víctima"; wide: 60; value: root.a.times.swap; onPut: text => logiccache.time("swap", text) }
            }
            Flow {
                visible: root.part === "space"
                width: cost.inside
                spacing: 12
                Field { key: "spaceTlbTime"; label: "Mirar la TLB"; wide: 60; value: root.a.times.tlb; onPut: text => logiccache.time("tlb", text) }
                Field { key: "spaceMemory"; label: "Ir a la memoria"; wide: 60; value: root.a.times.memory; onPut: text => logiccache.time("memory", text) }
                Field { key: "spaceEntry"; label: "Bytes por entrada"; wide: 50; value: root.a.times.entry; onPut: text => logiccache.time("entry", text) }
            }
            WarnNote { visible: root.a.timesWrong !== ""; width: cost.inside; text: root.a.timesWrong }
            Words { objectName: "cacheAverage"; visible: text !== ""; width: cost.inside; color: Theme.ink; font.pixelSize: 14; text: root.now.average ?? "" }
            LabelTag { visible: root.part === "cache"; text: "Los mismos accesos con otras vías" }
            PickTable { objectName: "cacheOthers"; visible: root.part === "cache"; width: cost.inside; choosable: false; least: 60; heads: ["Vías", root.a.cache.victim === "0" ? "Fallos" : "Memoria", "Media"]; rows: root.part === "cache" ? root.now.others ?? [] : []; now: root.now.other ?? -1 }
            LabelTag { visible: more.visible; text: "Y con otra víctima" }
            PickTable { id: more; objectName: "cacheRescued"; visible: root.part === "cache" && rows.length > 0; width: cost.inside; choosable: false; least: 60; heads: ["Líneas", "Memoria", "Media"]; rows: root.part === "cache" ? root.now.rescued ?? [] : []; now: root.now.kept ?? -1 }
            Words { objectName: "cacheTraffic"; visible: text !== ""; width: cost.inside; text: root.now.traffic ?? "" }
            Words { objectName: "cacheStorage"; visible: text !== ""; width: cost.inside; text: root.now.storage ?? root.now.size ?? "" }
            Words { objectName: "spaceLevels"; visible: text !== ""; width: cost.inside; text: root.now.levels ?? "" }
        }
    }
    AcCard {
        visible: root.part !== "walk"
        id: drill
        width: root.width
        readonly property real inside: width - 2 * Theme.card_x
        Head { width: drill.inside; text: "Practicar" }
        Flow { width: drill.inside; spacing: 6; Repeater { model: root.h.kinds; ToggleChip { required property var modelData; objectName: "cacheTask:" + modelData.id; text: modelData.text; on: modelData.id === root.h.kind; onClicked: logiccache.practise(modelData.id) } } }
        Words { visible: root.h.text === ""; width: drill.inside; text: "Elige un tipo de ejercicio. Si te equivocas en algo habitual, te dice en qué." }
        Column {
            visible: root.h.text !== ""
            width: drill.inside
            spacing: 10
            Words { objectName: "cacheTaskText"; color: Theme.ink; font.pixelSize: 14; text: root.h.text }
            Repeater { model: root.h.given; MonoText { required property string modelData; width: drill.inside; wrapMode: Text.WordWrap; font.pixelSize: 13; text: modelData } }
            Flow {
                width: parent.width
                spacing: 8
                CommitField { id: mine; objectName: "cacheMine"; width: 140; mono: true; name: "Tu respuesta"; placeholderText: root.h.hint; value: root.h.mine; onCommitted: text => logiccache.answer(text) }
                AcButton { objectName: "cacheJudge"; small: true; kind: "primary"; text: "Corregir"; onClicked: logiccache.answer(mine.text) }
                AcButton { objectName: "cacheReveal"; small: true; text: root.h.shown ? "Ocultar la solución" : "Ver la solución"; onClicked: logiccache.reveal() }
                AcButton { objectName: "cacheAnother"; small: true; text: "Otro"; onClicked: logiccache.another() }
            }
            AcText { objectName: "cacheVerdict"; visible: text !== ""; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: root.h.good ? Theme.success_ink : Theme.error_ink; text: (root.h.good && root.h.said !== "" ? "✓ " : "") + root.h.said }
            Repeater { model: root.h.steps; MonoText { required property string modelData; objectName: "cacheSolution"; width: drill.inside; wrapMode: Text.WordWrap; font.pixelSize: 13; text: modelData } }
        }
    }
}
