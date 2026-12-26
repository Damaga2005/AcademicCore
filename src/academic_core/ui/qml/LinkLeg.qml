// SPDX-License-Identifier: MIT
// Datos de un tramo del enlace; `fields` y `extra` van con el prefijo del tramo.
import QtQuick

Column {
    id: root
    property string prefix
    property bool txDish: false
    property bool rxDish: false
    spacing: 8
    readonly property var fields: {
        var all = { ptx: ptx, gtx: gtx, dtx: dtx, etx: etx, ltx: ltx, f: f, d: d, la: la, lr: lr, lp: lp,
                    lpt: lpt, grx: grx, drx: drx, erx: erx, lrx: lrx, ts: ts, b: b, rb: rb }
        var out = {}
        for (var k in all) out[prefix + "_" + k] = all[k]
        return out
    }
    readonly property var extra: {
        var out = {}
        out[prefix + "_gtx_dish"] = txMode.currentIndex
        out[prefix + "_grx_dish"] = rxMode.currentIndex
        out[prefix + "_cascade"] = noise.currentIndex
        return out
    }
    function setDistance(km) { d.text = km }

    AcText { text: "Transmisor"; font.weight: Font.DemiBold }
    Flow {
        width: parent.width; spacing: 12
        AcField { id: ptx; width: 120; label: "Ptx (W)" }
        AcSegmented { id: txMode; model: ["Ganancia", "Plato"]; currentIndex: root.txDish ? 1 : 0; Accessible.name: "Antena transmisora" }
        AcField { id: gtx; visible: txMode.currentIndex === 0; width: 120; label: "Gtx (dBi)" }
        AcField { id: dtx; visible: txMode.currentIndex === 1; width: 120; label: "Diámetro tx (m)" }
        AcField { id: etx; visible: txMode.currentIndex === 1; width: 120; label: "Eficiencia tx" }
        AcField { id: ltx; width: 150; label: "Ltx, cables (dB)" }
    }
    AcText { text: "Trayecto"; font.weight: Font.DemiBold }
    Flow {
        width: parent.width; spacing: 12
        AcField { id: f; width: 120; label: "Frecuencia (GHz)" }
        AcField { id: d; width: 120; label: "Distancia (km)" }
        AcField { id: la; width: 120; label: "Gases (dB)" }
        AcField { id: lr; width: 120; label: "Lluvia (dB)" }
        AcField { id: lp; width: 120; label: "Polarización (dB)" }
        AcField { id: lpt; width: 120; label: "Apuntamiento (dB)" }
    }
    AcText { text: "Receptor"; font.weight: Font.DemiBold }
    Flow {
        width: parent.width; spacing: 12
        AcSegmented { id: rxMode; model: ["Ganancia", "Plato"]; currentIndex: root.rxDish ? 1 : 0; Accessible.name: "Antena receptora" }
        AcField { id: grx; visible: rxMode.currentIndex === 0; width: 120; label: "Grx (dBi)" }
        AcField { id: drx; visible: rxMode.currentIndex === 1; width: 120; label: "Diámetro rx (m)" }
        AcField { id: erx; visible: rxMode.currentIndex === 1; width: 120; label: "Eficiencia rx" }
        AcField { id: lrx; width: 120; label: "Lrx (dB)" }
        AcSegmented { id: noise; model: ["Tsys", "Cascada"]; Accessible.name: "Ruido del receptor" }
        AcField { id: ts; visible: noise.currentIndex === 0; width: 120; label: "Tsys (K)" }
        AcField { id: b; width: 150; label: "Ancho de banda (MHz)" }
        AcField { id: rb; width: 150; label: "Régimen Rb (Mbit/s)" }
    }
}
