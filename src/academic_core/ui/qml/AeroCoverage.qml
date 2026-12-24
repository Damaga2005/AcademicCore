// SPDX-License-Identifier: MIT
import QtQuick

ScreenForm {
    id: screen
    objectName: "coverageScreen"
    signal useDistance(string km)
    property var orbit: null   // la pestaña Órbitas
    extraNow: () => orbit ? ({ orbit: orbit.form() }) : ({})
    bridge: coverage
    source: "coverage"
    intro: "Huella de un satélite, distancia y retardo según la elevación, apuntamiento a un GEO y traza en tierra."
    fields: ({ h: h, elev: elev, lat: lat, lon: lon, geo: geo })
    given: () => Object.values(fields).map(f => [f.label, f.text]).concat(orbit ? orbit.given().map(r => ["Órbita de la traza · " + r[0], r[1]]) : [])
    initial: "LEO 780 km (Iridium)"
    inputs: [
        AcField { id: h; width: 150; label: "Altitud del satélite (km)" },
        AcField { id: elev; width: 150; label: "Elevación mínima (°)" },
        AcField { id: lat; width: 150; label: "Estación: latitud (°)"; text: "41.39" },
        AcField { id: lon; width: 150; label: "Estación: longitud (° E)"; text: "2.11" },
        AcField { id: geo; width: 150; label: "Longitud del GEO (° E)"; text: "19.2" }
    ]
    AcCard {
        width: parent.width
        title: "Distancia según la elevación"
        AcPlot { width: parent.width; height: 240; figure: coverage.figure }
        AcButton { small: true; visible: (screen.result.geo_range ?? "") !== ""; text: screen.width < 480 ? "Usar en el balance de enlace" : "Usar la distancia al GEO en el balance de enlace"; onClicked: screen.useDistance(screen.result.geo_range) }
    }
    AcCard {
        width: parent.width
        title: "Traza en tierra de la órbita de «Órbitas» (desde J2000, sin J2)"
        AcPlot { width: parent.width; height: 320; figure: coverage.track }
    }
}
