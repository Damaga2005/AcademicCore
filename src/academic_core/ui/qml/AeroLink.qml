// SPDX-License-Identifier: MIT
import QtQuick

ScreenForm {
    id: screen
    property var stages: [["20", "50"], ["-6", "870"], ["30", "1500"]]
    function setDistance(km) { start(); down.setDistance(km); mode.currentIndex = 0 }  // al activarse calcula
    bridge: link
    intro: "Escribe el enlace como lo da el enunciado: potencias en W, antenas por ganancia o por plato, pérdidas una a una."
    fields: Object.assign({ ber: ber, margin: margin }, down.fields, up.fields)
    extra: Object.assign({ scheme: scheme.currentIndex, nf: noiseKind.currentIndex }, down.extra, up.extra)
    extraNow: () => ({ stages: stages, mode: mode.currentIndex })  // al cambiar de modo, `extra` aún no se ha reevaluado
    initial: "Satélite de 12/14 GHz"
    inputs: [
        AcSegmented { id: mode; objectName: "linkMode"; model: ["Descendente", "Ascendente", "Extremo a extremo"]; onCurrentIndexChanged: if (screen.result.cards) screen.compute() },
        AcSegmented { id: scheme; model: ["BPSK", "QPSK", "BFSK", "OOK"]; currentIndex: 1; Accessible.name: "Modulación" },
        AcField { id: ber; width: 120; label: "BER" },
        AcField { id: margin; width: 150; label: "Margen pedido (dB)" },
        LinkLeg { id: down; prefix: "down"; rxDish: true; visible: mode.currentIndex === 0; width: screen.width - 48 },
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
                width: parent.width; height: 24
                AcText { text: modelData.name; font.pixelSize: 12; width: 110 }
                AcText { x: 110; text: modelData.delta; font.pixelSize: 12; color: Theme.tertiary }
                Rectangle { x: 200; y: 6; height: 12; radius: 3; color: modelData.delta === "" ? Theme.warning_ink : Theme.accent; width: Math.max(2, (parent.width - 300) * modelData.fraction) }
                AcText { anchors.right: parent.right; text: modelData.value; font.pixelSize: 12 }
            }
        }
    }
    AcCard {
        width: parent.width
        title: "Ruido en cascada (Friis)"
        AcSegmented { id: noiseKind; model: ["T (K)", "NF (dB)"] }
        Repeater {
            model: screen.stages.length
            Row {
                required property int index
                spacing: 12
                AcField { width: 120; label: "Etapa " + (index + 1) + ": ganancia (dB)"; text: screen.stages[index][0]; onTextChanged: screen.stages[index][0] = text }
                AcField { width: 120; label: noiseKind.currentIndex ? "NF (dB)" : "T (K)"; text: screen.stages[index][1]; onTextChanged: screen.stages[index][1] = text }
                AcText { anchors.bottom: parent.bottom; bottomPadding: 8; color: Theme.secondary; text: "aporta " + (screen.result.cascade?.parts[index] ?? "—") }
            }
        }
        Row {
            spacing: 8
            AcButton { small: true; text: "+ etapa"; enabled: screen.stages.length < 8; onClicked: screen.stages = screen.stages.concat([["10", noiseKind.currentIndex ? "3" : "290"]]) }
            AcButton { small: true; text: "− quitar la última"; enabled: screen.stages.length > 1; onClicked: screen.stages = screen.stages.slice(0, -1) }
            AcText { text: "Te = " + (screen.result.cascade?.te ?? "—") + " · para usarla en un tramo, elige «Cascada» en su receptor." }
        }
    }
}
