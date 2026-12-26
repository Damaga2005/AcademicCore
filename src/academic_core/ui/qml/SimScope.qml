// SPDX-License-Identifier: MIT
// Transitorio: generador, osciloscopio, multímetro, cursores, medidas, espectro y X-Y.
import QtQuick
import QtQuick.Layouts

Column {
    id: root
    readonly property var d: sim.data
    readonly property bool ok: !!sim.figure
    spacing: 18
    component Label: AcText { font.pixelSize: 12; font.weight: Font.DemiBold; color: Theme.scope_secondary }
    Rectangle {
        width: parent.width
        height: screen.implicitHeight + 36
        radius: 14
        color: Theme.scope_card
        border.color: Theme.scope_hairline
        Column {
            id: screen
            x: 20; y: 18
            width: parent.width - 40
            spacing: 14
            AcText { objectName: "scopeTitle"; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 15; font.weight: Font.DemiBold; color: Theme.scope_ink
                text: "Osciloscopio · " + ({"rest": "de reposo a fuentes encendidas en t = 0", "op": "desde el punto de trabajo", "steady": "régimen permanente"}[sim.view.used.start] ?? "") }
            Flow {
                width: parent.width
                spacing: 12
                SimPick { key: "start"; label: "empieza"; field: 190; tint: Theme.scope_secondary; current: sim.view.used.start ?? sim.view.asked.start ?? ""
                    rows: [{"id": "rest", "text": "De reposo"}, {"id": "op", "text": "En el punto de trabajo"}, {"id": "steady", "text": "En régimen permanente"}]; onPicked: id => sim.set("start", id) }
                SimInput { key: "end"; label: "hasta"; unit: "s"; tint: Theme.scope_secondary; enabled: sim.view.used.start !== "steady"; value: sim.view.used.end ?? sim.view.asked.end ?? ""; onCommitted: text => sim.set("end", text) }
            }
            AcPlot { objectName: "simPlot"; visible: root.ok; width: parent.width; height: 320; scope: true; figure: sim.figure }
            Flow {
                id: meters
                visible: root.ok
                width: parent.width
                spacing: 12
                readonly property int across: Math.max(1, Math.min((root.d.last ?? []).length, Math.floor((width + 12) / 180)))
                Repeater {
                    model: root.d.last ?? []
                    Rectangle {
                        required property var modelData
                        objectName: "meter"
                        width: Math.floor((meters.width - 12 * (meters.across - 1)) / meters.across)
                        height: 62
                        radius: 10
                        color: "transparent"
                        border.color: Theme.scope_hairline
                        AcText { x: 12; y: 10; width: parent.width - 24; elide: Text.ElideRight; text: "Multímetro · " + parent.modelData.name + " en t = " + root.d.end; font.pixelSize: 11; color: Theme.scope_secondary }
                        MonoText { x: 12; y: 28; text: parent.modelData.value; font.pixelSize: 19; color: Theme.scope_series[parent.modelData.probe % Theme.scope_series.length] }
                    }
                }
            }
            Label { visible: root.ok; text: "Cursores" }
            Flow {
                visible: root.ok
                width: parent.width
                spacing: 12
                SimInput { key: "a"; label: "A en"; unit: "s"; tint: Theme.scope_secondary; value: sim.cursors.textA; onCommitted: text => sim.setCursor(0, text) }
                SimInput { key: "b"; label: "B en"; unit: "s"; tint: Theme.scope_secondary; value: sim.cursors.textB; onCommitted: text => sim.setCursor(1, text) }
                AcText { objectName: "between"; height: 32; verticalAlignment: Text.AlignVCenter; font.pixelSize: 13; color: Theme.scope_ink; text: "Δt = " + sim.cursors.dt + "   ·   1/Δt = " + sim.cursors.f }
            }
            SimGrid {
                objectName: "cursorTable"
                visible: root.ok
                width: parent.width
                ink: Theme.scope_ink; faint: Theme.scope_secondary; rule: Theme.scope_hairline
                least: 66
                heads: ["", "en A", "en B", "B − A"]
                rows: sim.cursors.rows.map(r => [r.name, r.a, r.b, r.delta])
            }
        }
    }
    AcCard {
        objectName: "realCard"
        visible: root.d.amps ?? false
        width: parent.width
        SimReal { width: parent.width; said: "los topes de la salida, lo deprisa que puede cambiar y su ancho de banda" }
    }
    AcCard {
        visible: (root.d.signals ?? []).length > 0
        width: parent.width
        AcCardHead { width: parent.width; title: "Generador de señales"; note: "Solo para esta prueba: el circuito de Resolver no cambia" }
        SimSignals { width: parent.width; rows: root.d.signals ?? []; onEdited: (ref, key, value) => sim.setSignal(ref, key, value) }
    }
    AcCard {
        visible: root.ok
        width: parent.width
        AcCardHead { width: parent.width; title: "Medidas automáticas"; note: "De toda la ventana" }
        SimGrid {
            objectName: "measures"
            width: parent.width
            heads: [""].concat((root.d.measures?.[0]?.cells ?? []).map(c => c.label))
            rows: (root.d.measures ?? []).map(m => [m.name].concat(m.cells.map(c => c.value)))
            least: 86
        }
    }
    FoldCard {
        objectName: "spectrumCard"
        visible: root.ok && !!sim.spectrum
        width: parent.width
        heading: "Armónicos y distorsión"
        AcPlot { objectName: "spectrum"; visible: !!sim.spectrum; width: parent.width; height: 240; figure: sim.spectrum; options: ({"marks": {"0": "stem", "1": "stem", "2": "stem", "3": "stem", "4": "stem"}}) }
        SimGrid { width: parent.width; heads: ["", "Fundamental", "Distorsión (THD)"]; rows: (root.d.harmonics ?? []).map(h => [h.name, h.fundamental, h.thd || "aún no se repite"]) }
        AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.tertiary; text: "Del último periodo, hasta el armónico 10. Si la onda todavía no se repite, elige «En régimen permanente»." }
    }
    FoldCard {
        objectName: "pairCard"
        visible: root.ok && !!sim.pair
        width: parent.width
        heading: "X-Y: la segunda sonda frente a la primera"
        AcPlot { objectName: "pair"; width: Math.min(parent.width, 460); height: 340; figure: sim.pair }
    }
}
