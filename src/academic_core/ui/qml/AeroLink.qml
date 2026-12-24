// SPDX-License-Identifier: MIT
import QtQuick

ScreenForm {
    id: screen
    property var stages: [["20", "50"], ["-6", "870"], ["30", "1500"]]
    function setDistance(km) { start(); down.setDistance(km); mode.currentIndex = 0 }  // al activarse calcula
    bridge: link
    intro: "Escribe el enlace como lo da el enunciado: potencias en W, antenas por ganancia o por plato, pérdidas una a una."
    fields: Object.assign({ ber: ber, margin: margin, air_lat: airLat, air_lon: airLon, air_hs: airHs, air_r001: airR001, air_elev: airElev, air_avail: airAvail, air_p: airP, air_t: airT, air_rho: airRho }, down.fields, up.fields)
    extra: Object.assign({ scheme: scheme.currentIndex, nf: noiseKind.currentIndex, air_pol: airPol.currentIndex }, down.extra, up.extra)
    extraNow: () => ({ stages: stages, mode: mode.currentIndex })  // al cambiar de modo, `extra` aún no se ha reevaluado
    initial: "Satélite de 12/14 GHz"
    inputs: [
        SlideBar { id: mode; objectName: "linkMode"; model: ["Descendente", "Ascendente", "Extremo a extremo"]; onCurrentIndexChanged: if (screen.result.cards) screen.compute() },
        SlideBar { id: scheme; model: ["BPSK", "QPSK", "BFSK", "OOK"]; currentIndex: 1; label: "Modulación" },
        AcField { id: ber; width: 120; label: "BER" },
        AcField { id: margin; width: 150; label: "Margen pedido (dB)" },
        LinkLeg { id: down; prefix: "down"; rxDish: true; sees_rain: true; visible: mode.currentIndex === 0; width: screen.width - 48 },
        LinkLeg { id: up; prefix: "up"; txDish: true; visible: mode.currentIndex === 1; width: screen.width - 48 },
        AcText { visible: mode.currentIndex === 2; width: screen.width - 48; wrapMode: Text.WordWrap; color: Theme.secondary; text: "Transpondedor transparente: usa los datos de «Descendente» y «Ascendente»." }
    ]
    AcCard {
        width: parent.width
        visible: (screen.result.levels ?? []).length > 0
        title: "Diagrama de niveles"
        Repeater {
            model: screen.result.levels ?? []
            Item {
                required property var modelData
                readonly property bool roomy: width >= 420      // en estrecho, la barra va debajo
                width: parent.width; height: roomy ? 24 : 44
                AcText { text: modelData.name; font.pixelSize: 12; width: 110 }
                AcText { x: parent.roomy ? 110 : 0; y: parent.roomy ? 0 : 18; text: modelData.delta; font.pixelSize: 12; color: Theme.tertiary }
                Rectangle { x: parent.roomy ? 200 : 80; y: parent.roomy ? 6 : 21; height: 12; radius: 3; color: modelData.delta === "" ? Theme.warning_ink : Theme.accent; width: Math.max(2, (parent.width - (parent.roomy ? 300 : 80)) * modelData.fraction) }
                AcText { anchors.right: parent.right; text: modelData.value; font.pixelSize: 12 }
            }
        }
    }
    AcCard {
        width: parent.width
        title: "Lluvia y gases de la atmósfera (UIT-R)"
        AcText { width: parent.width; wrapMode: Text.WordWrap; color: Theme.secondary; text: "Calcula lo que se pierde en el trayecto según dónde está la estación en tierra. R0,01 es la intensidad de lluvia que solo se supera el 0,01 % del año: la da el enunciado o el mapa P.837 de la UIT." }
        Flow {
            width: parent.width; spacing: 12
            AcField { id: airLat; objectName: "airLat"; width: 120; label: "Latitud (°)" }
            AcField { id: airLon; width: 120; label: "Longitud (°)" }
            AcField { id: airHs; width: 150; label: "Altura estación (km)" }
            AcField { id: airElev; width: 120; label: "Elevación (°)" }
            AcField { id: airR001; width: 120; label: "R0,01 (mm/h)" }
            AcField { id: airAvail; objectName: "airAvail"; width: 150; label: "Disponibilidad (%)" }
            SlideBar { id: airPol; objectName: "airPol"; model: ["Horizontal", "Vertical", "Circular"]; label: "Polarización"; onCurrentIndexChanged: if (screen.result.cards) screen.compute() }
            AcField { id: airP; width: 120; label: "Presión (hPa)" }
            AcField { id: airT; width: 120; label: "Temperatura (°C)" }
            AcField { id: airRho; width: 150; label: "Vapor de agua (g/m³)" }
        }
        AcText { objectName: "airError"; visible: text !== ""; width: parent.width; wrapMode: Text.WordWrap; color: Theme.error_ink; text: screen.result.air?.error ?? "" }
        Flow {
            width: parent.width; spacing: 24
            Repeater {
                model: screen.result.air?.legs ?? []
                Column {
                    required property var modelData
                    width: screen.wide ? (parent.width - 24) / 2 : parent.width
                    spacing: 6
                    AcText { text: modelData.title; font.weight: Font.DemiBold }
                    Repeater {
                        model: modelData.rows
                        FactRow { required property var modelData; fact: modelData }
                    }
                }
            }
        }
        AcText { visible: text !== ""; width: parent.width; wrapMode: Text.WordWrap; color: Theme.secondary; text: screen.result.air?.note ?? "" }
        Flow {
            width: parent.width; spacing: 8
            AcButton { small: true; text: "Calcular"; enabled: !screen.bridge.busy; onClicked: screen.compute() }
            AcButton { objectName: "airUse"; small: true; text: screen.width < 480 ? "Usar en los dos tramos" : "Poner estas pérdidas en los dos tramos"; enabled: !screen.bridge.busy && screen.result.air?.fill !== undefined; onClicked: { screen.put(screen.result.air.fill); screen.compute() } }
        }
        AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.tertiary; text: "Métodos P.618, P.676, P.838 y P.839. Sin nubes ni centelleo. Si la Tsys que te dan es con cielo despejado, marca «Sin lluvia» en el receptor y se le suma el ruido de la lluvia." }
    }
    AcCard {
        width: parent.width
        title: "Ruido en cascada (Friis)"
        SlideBar { id: noiseKind; model: ["T (K)", "NF (dB)"] }
        Repeater {
            model: screen.stages.length
            Flow {
                required property int index
                width: parent.width
                spacing: 12
                AcField { width: 120; label: "Etapa " + (index + 1) + ": ganancia (dB)"; text: screen.stages[index][0]; onTextChanged: screen.stages[index][0] = text }
                AcField { width: 120; label: noiseKind.currentIndex ? "NF (dB)" : "T (K)"; text: screen.stages[index][1]; onTextChanged: screen.stages[index][1] = text }
                AcText { topPadding: 26; color: Theme.secondary; text: "aporta " + (screen.result.cascade?.parts[index] ?? "—") }
            }
        }
        Flow {
            width: parent.width
            spacing: 8
            AcButton { small: true; text: "+ etapa"; enabled: screen.stages.length < 8; onClicked: screen.stages = screen.stages.concat([["10", noiseKind.currentIndex ? "3" : "290"]]) }
            AcButton { small: true; text: "− quitar la última"; enabled: screen.stages.length > 1; onClicked: screen.stages = screen.stages.slice(0, -1) }
            AcText { width: Math.min(implicitWidth, parent.width); wrapMode: Text.WordWrap; text: "Te = " + (screen.result.cascade?.te ?? "—") + " · para usarla en un tramo, elige «Cascada» en su receptor." }
        }
    }
}
