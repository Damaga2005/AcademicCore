// SPDX-License-Identifier: MIT
// Cronogramas: el circuito escrito, las entradas dibujadas por tramos y las salidas que calcula el motor, o que se dibujan y se corrigen.
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import AcademicCore 1.0

Column {
    id: root
    objectName: "logicWaves"
    readonly property var a: logicwaves.ask
    readonly property var v: logicwaves.view
    readonly property bool filed: a.file !== ""
    readonly property bool drawing: a.mode === "draw" && !filed
    spacing: 18
    Component.onCompleted: logicwaves.start()
    Component.onDestruction: logicwaves.leave()
    component Words: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary }
    component Head: AcText { wrapMode: Text.WordWrap; font.pixelSize: 15; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
    Words { width: root.width; text: "Escribe el circuito y dibuja sus entradas: las salidas las calcula el motor con sus retardos. O dibújalas tú y se corrigen. También abre la captura de un analizador lógico." }
    AcCard {
        id: ask
        width: root.width
        readonly property real inside: width - 2 * Theme.card_x
        Head { width: ask.inside; text: root.filed ? root.a.file : "Circuito" }
        Flow {
            width: ask.inside
            spacing: 6
            AcButton { objectName: "waveDraw"; visible: !root.filed; small: true; text: "Dibujarlo"; onClicked: { logicdraw.write(root.a.text); logic.go("draw") } }
            AcButton { objectName: "waveToPlay"; small: true; text: "Usar como estímulos"; Accessible.description: root.filed ? "Prueba el logigrama con la captura" : "Recorre el logigrama con estas ondas"; onClicked: logicplay.fromWaves() }
            AcButton { objectName: "waveOpen"; small: true; text: root.filed ? "Abrir otra" : "Abrir una captura (CSV o VCD)"; onClicked: logicwaves.browse() }
            AcButton { objectName: "waveClose"; visible: root.filed; small: true; text: "Volver al circuito"; onClicked: logicwaves.closeFile() }
        }
        Flow {
            visible: !root.filed
            width: ask.inside
            spacing: 6
            Repeater { model: root.a.examples; ToggleChip { required property string modelData; required property int index; objectName: "waveTry:" + index; limit: ask.inside; text: modelData; on: index === root.a.now; onClicked: logicwaves.example(index) } }
        }
        CodeArea { objectName: "waveText"; visible: !root.filed; width: ask.inside; lines: 3; name: "Circuito, una señal por línea"; value: root.a.text; onEdited: text => logicwaves.write(text) }
        WarnNote { objectName: "waveRefused"; visible: root.a.error !== ""; width: ask.inside; text: root.a.error }
        Repeater { model: root.filed ? [] : root.a.notes; Words { required property string modelData; width: ask.inside; color: Theme.warning_ink; text: modelData } }
        Words { visible: !root.filed; width: ask.inside; font.pixelSize: 12; text: "Una señal por línea. Puertas: Y = A·B + C'. Biestables: D(dato, CLK), T(t, CLK), JK(j, k, CLK), SR(s, r, CLK) y LATCH(dato, habilitación). Con ↓CLK, flanco de bajada. Al final pueden ir clr=…, pre=… (actúan a 1) e ini=1. Lo que no definas es una entrada; si su nombre es una palabra, escribe antes «entradas: DATO»." }
        SimPick { visible: root.filed && root.a.unit !== ""; key: "waveUnit"; label: ask.inside < 330 ? "Tiempo en" : "El tiempo del fichero está en"; field: 90; rows: root.a.units; current: root.a.unit; onPicked: id => logicwaves.unit(id) }
        Repeater { model: root.v.notes ?? []; Words { required property string modelData; width: ask.inside; text: modelData } }
    }
    WarnNote { objectName: "waveFailed"; visible: root.v.error !== ""; width: root.width; text: root.v.error }
    AcCard {
        id: board
        width: root.width
        visible: root.v.ready
        readonly property real inside: width - 2 * Theme.card_x
        Flow {
            visible: !root.filed
            width: board.inside
            spacing: 8
            AcSegmented { objectName: "waveMode"; small: true; controlled: true; model: ["Calcular las salidas", "Dibujarlas yo"]; currentIndex: root.drawing ? 1 : 0; onPicked: i => logicwaves.mode(i ? "draw" : "see") }
            Item { width: 6; height: 1 }
            Repeater { model: [["0", "0"], ["1", "1"], ["flip", "Invertir"], ["clock", "Reloj"], ["count", "Contar"]]; AcButton { required property var modelData; objectName: "waveFill:" + modelData[0]; small: true; text: modelData[1]; Accessible.name: "Rellenar lo elegido: " + modelData[1]; onClicked: logicwaves.fill(modelData[0]) } }
            SimInput { key: "waveEvery"; label: "cada"; unit: "tramos"; field: 44; value: root.a.every; onCommitted: text => logicwaves.every(text) }
            AcButton { objectName: "waveRedraw"; small: true; text: "Empezar de nuevo"; onClicked: logicwaves.redraw() }
        }
        Words { objectName: "wavePicked"; visible: !root.filed; width: board.inside; font.pixelSize: 12; text: root.v.picked ? "Elegido: " + root.v.picked + ". «Contar» hace de las filas elegidas un número, con la de arriba como la de más peso." : root.v.cell || "Pulsa un tramo para cambiarlo o arrastra para elegir varios. Pulsa el eje de arriba o una salida para poner una marca." }
        WaveItem {
            id: wave
            objectName: "waveView"
            width: board.inside
            height: implicitHeight
            names: Math.min(140, Math.max(64, width * 0.12))
            plot: logicwaves.plot
            picked: logicwaves.picked
            family: Theme.font
            colors: ({ "ink": Theme.ink, "dim": Theme.secondary, "grid": Theme.hairline, "soft": Theme.accent_soft, "input": Theme.series[0], "made": Theme.series[1], "bus": Theme.secondary, "mine": Theme.series[2], "read": Theme.series[2], "wrong": Theme.error_bg, "bad": Theme.error_ink, "mark": Theme.accent, "card": Theme.card })
            activeFocusOnTab: !root.filed
            Accessible.role: Accessible.Graphic
            Accessible.name: "Cronograma"
            Accessible.description: root.v.cell || (root.v.summary ?? "")
            onActiveFocusChanged: if (activeFocus && !area.pressed) logicwaves.step(0, 0); else if (!activeFocus) logicwaves.drop()
            Keys.onLeftPressed: logicwaves.step(0, -1)
            Keys.onRightPressed: logicwaves.step(0, 1)
            Keys.onUpPressed: logicwaves.step(-1, 0)
            Keys.onDownPressed: logicwaves.step(1, 0)
            Keys.onSpacePressed: logicwaves.press()
            Rectangle { visible: wave.activeFocus && logicwaves.picked.row >= 0; anchors.fill: parent; anchors.margins: -4; radius: 8; color: "transparent"; border.width: 2; border.color: Theme.accent }
            MouseArea {
                id: area
                anchors.fill: parent
                property var from: null
                property bool moved: false
                preventStealing: true
                cursorShape: Qt.PointingHandCursor
                onPressed: mouse => { from = wave.under(mouse.x, mouse.y); moved = false }
                onPositionChanged: mouse => {
                    const at = wave.under(mouse.x, mouse.y)
                    if (from && from.inside && from.row >= 0 && (moved || at.slot !== from.slot || at.row !== from.row)) { moved = true; logicwaves.select(from.row, from.slot, at.row, at.slot) }
                }
                onReleased: mouse => {
                    if (moved || !from || !from.inside) return
                    if (from.row >= 0 && ["input", "mine"].includes(wave.plot.rows[from.row].tone)) logicwaves.tap(from.row, from.slot)
                    else logicwaves.mark(from.time)
                }
            }
        }
        Slider {
            id: pan
            objectName: "wavePan"
            visible: root.v.zoomed
            x: wave.names; width: board.inside - wave.names; height: 18
            value: root.v.pan
            Accessible.name: "Mover la vista"
            onMoved: logicwaves.pan(value)
            background: Rectangle { y: 6; width: pan.width; height: 6; radius: 3; color: Theme.ground }
            handle: Rectangle { x: pan.visualPosition * (pan.width - width); y: 4; width: Math.max(24, pan.width * root.v.share); height: 10; radius: 5; color: pan.visualFocus ? Theme.accent : Theme.border_control }
        }
        Flow {
            width: board.inside
            spacing: 8
            AcButton { objectName: "waveIn"; small: true; text: "+"; Accessible.name: "Acercar"; onClicked: logicwaves.zoom(2) }
            AcButton { objectName: "waveOut"; small: true; text: "−"; enabled: root.v.zoomed; Accessible.name: "Alejar"; onClicked: logicwaves.zoom(0.5) }
            SimPick { visible: (logicwaves.plot.rows ?? []).some(r => r.bus && r.tone !== "read"); key: "waveRadix"; label: "Buses en"; field: 130; rows: root.a.radixes; current: root.a.radix; onPicked: id => logicwaves.radix(id) }
            AcButton { objectName: "waveUnmark"; visible: (root.v.marks?.rows.length ?? 0) > 0; small: true; text: "Quitar las marcas"; onClicked: logicwaves.unmark() }
            AcButton { objectName: "waveCopy"; visible: !root.drawing; small: true; text: "Copiar"; onClicked: logicwaves.copy() }
            AcButton { objectName: "waveCsv"; visible: !root.drawing; small: true; text: "Guardar CSV"; onClicked: logicwaves.export("csv") }
            AcButton { objectName: "waveVcd"; visible: !root.drawing; small: true; text: "Guardar VCD"; onClicked: logicwaves.export("vcd") }
            NoteButton { source: "logicwaves" }
        }
        Flow {
            visible: !root.filed
            width: board.inside
            spacing: 14
            SimPick { visible: board.inside < 420; key: "waveCount"; label: "Tramos"; field: 80; rows: root.a.sizes.map(n => ({ id: n, text: n })); current: root.a.sizes[root.a.size] ?? ""; onPicked: id => logicwaves.size(Number(id)) }
            Row { visible: board.inside >= 420; spacing: 6; AcText { anchors.verticalCenter: parent.verticalCenter; text: "Tramos"; font.pixelSize: 12; color: Theme.secondary } AcSegmented { objectName: "waveSize"; small: true; controlled: true; model: root.a.sizes; currentIndex: root.a.size; onPicked: i => logicwaves.size(Number(root.a.sizes[i])) } }
            Repeater { model: root.a.times; SimInput { required property var modelData; key: "wave:" + modelData.id; label: modelData.label; unit: "ns"; field: 60; value: modelData.value; onCommitted: text => logicwaves.put(modelData.id, text) } }
        }
        Column {
            visible: root.drawing
            width: board.inside
            spacing: 8
            Row {
                spacing: 8
                AcButton { objectName: "waveGrade"; kind: "primary"; small: true; text: "Corregir"; onClicked: logicwaves.grade() }
                Repeater { model: root.v.outs ?? []; AcButton { required property string modelData; objectName: "waveSolve:" + modelData; small: true; text: "Ver " + modelData; onClicked: logicwaves.solve(modelData) } }
            }
            Repeater {
                model: root.v.grades ?? []
                Column {
                    id: grade
                    required property var modelData
                    width: board.inside
                    spacing: 3
                    AcText { objectName: "waveMark"; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; font.weight: Font.DemiBold; color: grade.modelData.good ? Theme.success_ink : Theme.ink; text: (grade.modelData.good ? "✓ " : "") + grade.modelData.name + ": " + grade.modelData.text }
                    Repeater { model: grade.modelData.why; Words { required property string modelData; text: modelData } }
                }
            }
            Words { font.pixelSize: 12; text: "Cuenta el valor de cada tramo cuando la señal ya se ha quedado quieta: ni los retardos ni los pulsos falsos." }
        }
    }
    LogicSerial { visible: root.v.ready && !root.drawing; width: root.width }
    GridLayout {
        width: root.width
        visible: root.v.ready
        columns: width >= 940 && marks.visible ? 2 : 1
        columnSpacing: 18; rowSpacing: 18
        AcCard {
            id: says
            Layout.fillWidth: true; Layout.preferredWidth: 7; Layout.alignment: Qt.AlignTop
            visible: !root.drawing
            readonly property real inside: width - 2 * Theme.card_x
            Head { width: says.inside; text: "Lo que dice el cronograma" }
            SimKpis { objectName: "waveSaid"; width: says.inside; rows: root.v.said ?? [] }
            Repeater { model: root.v.lates ?? []; Words { required property string modelData; objectName: "waveLate"; width: says.inside; color: Theme.error_ink; text: modelData } }
            Repeater { model: root.v.blips ?? []; Words { required property string modelData; objectName: "waveBlip"; width: says.inside; text: modelData } }
            PickTable { objectName: "waveMeasures"; width: says.inside; choosable: false; heads: ["Señal", "Flancos", "Periodo", "Frecuencia", "Ciclo", "Pulso más corto"]; rows: root.v.measures ?? [] }
            Flow {
                visible: (root.v.tables ?? []).length > 0
                width: says.inside
                spacing: 8
                Repeater { model: root.v.tables ?? []; AcButton { required property string modelData; objectName: "waveTable:" + modelData; small: true; text: modelData + " → tabla de verdad"; onClicked: logicwaves.toTable(modelData) } }
            }
            Words { width: says.inside; font.pixelSize: 12; text: root.filed ? "A la tabla pasan solo las combinaciones que se ven en la captura; las demás quedan libres (X)." : "Todas las puertas tardan lo mismo. El setup y el hold se vigilan pero no cambian lo dibujado; si un dato cambia en el mismo instante que su flanco, sale X." }
        }
        AcCard {
            id: marks
            Layout.fillWidth: true; Layout.preferredWidth: 4; Layout.alignment: Qt.AlignTop
            visible: (root.v.marks?.rows.length ?? 0) > 0
            readonly property real inside: width - 2 * Theme.card_x
            Head { width: marks.inside; text: "En las marcas" }
            Words { objectName: "waveGap"; visible: text !== ""; width: marks.inside; color: Theme.ink; text: root.v.marks?.gap ?? "" }
            PickTable { objectName: "waveValues"; width: marks.inside; choosable: false; heads: root.v.marks?.heads ?? []; rows: root.v.marks?.rows ?? []; least: 70 }
        }
    }
}
