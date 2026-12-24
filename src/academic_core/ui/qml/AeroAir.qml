// SPDX-License-Identifier: MIT
// «Lluvia y gases»: la atmósfera entre la estación y el satélite, con el clima escrito o con los mapas de la UIT.
import QtQuick

AcCard {
    id: root
    property var maps              // MapStore
    property var air: null         // lo que ha salido
    property bool busy: false
    signal wanted()                // hay que volver a calcular; al cambiar una opción, después: `extra` aún lleva la de antes
    signal used(var fill)          // llevar las pérdidas a los tramos
    readonly property var fields: ({ air_lat: lat, air_lon: lon, air_hs: hs, air_r001: r001, air_elev: elev, air_avail: avail, air_p: p, air_t: t, air_rho: rho })
    readonly property var extra: ({ air_pol: pol.currentIndex, air_src: source.currentIndex })
    function given() {
        return [lat, lon, hs, elev, avail].concat(mapped ? [] : [r001, p, t, rho]).map(f => ["Estación · " + f.label, f.text])
            .concat([["Polarización", pol.model[pol.currentIndex].toLowerCase()], ["Clima", source.model[source.currentIndex].toLowerCase()]])
    }
    readonly property bool mapped: source.currentIndex === 1
    // lo que ha salido con la otra opción no se enseña mientras llega lo nuevo
    readonly property var shown: air && (air.mapped ?? mapped) === mapped ? air : null
    readonly property bool lacking: mapped && !maps.state.ready
    title: "La atmósfera: lluvia y gases (UIT-R)"

    AcText { width: parent.width; wrapMode: Text.WordWrap; color: Theme.secondary; text: "Calcula lo que se pierde en el trayecto según dónde está la estación en tierra." }
    SlideBar { id: source; objectName: "airSource"; model: ["Clima escrito", "Mapas de la UIT"]; label: "De dónde sale el clima"; onCurrentIndexChanged: Qt.callLater(root.wanted) }
    AcText {
        width: parent.width; wrapMode: Text.WordWrap; color: Theme.secondary
        text: root.mapped ? "Con la latitud y la longitud, los mapas dan la lluvia, las nubes y el aire de ese sitio, y se añade el centelleo de la antena."
                          : "R0,01 es la intensidad de lluvia que solo se supera el 0,01 % del año: la da el enunciado o el mapa P.837 de la UIT."
    }
    Column {
        objectName: "airMaps"
        visible: root.lacking
        width: parent.width; spacing: 8
        AcText { width: parent.width; wrapMode: Text.WordWrap; text: "Los mapas no vienen con la aplicación. Se descargan una vez de itu.int: unos " + root.maps.state.pending + " MB, que se quedan en unos " + root.maps.state.disk + " MB en el disco. Puede tardar varios minutos; mientras, la aplicación se puede seguir usando." }
        AcProgressBar { visible: root.maps.state.busy; width: Math.min(420, parent.width); value: root.maps.state.share; Accessible.name: "Descarga de los mapas" }
        AcText { visible: text !== ""; text: root.maps.state.text; color: Theme.secondary }
        AcText { objectName: "airMapsError"; visible: text !== ""; width: parent.width; wrapMode: Text.WordWrap; color: Theme.error_ink; text: root.maps.state.error }
        AcButton { objectName: "airFetch"; small: true; text: root.maps.state.busy ? "Parar" : "Descargar los mapas"; onClicked: root.maps.state.busy ? root.maps.stop() : root.maps.fetch() }
    }
    Connections { target: root.maps; function onArrived() { if (root.mapped) root.wanted() } }
    Flow {
        width: parent.width; spacing: 12
        AcField { id: lat; objectName: "airLat"; width: 120; label: "Latitud (°)" }
        AcField { id: lon; width: 120; label: "Longitud (°)" }
        AcField { id: hs; width: 150; label: "Altura estación (km)" }
        AcField { id: elev; objectName: "airElev"; width: 120; label: "Elevación (°)" }
        AcField { id: r001; visible: !root.mapped; width: 120; label: "R0,01 (mm/h)" }
        AcField { id: avail; objectName: "airAvail"; width: 150; label: "Disponibilidad (%)" }
        SlideBar { id: pol; objectName: "airPol"; model: ["Horizontal", "Vertical", "Circular"]; label: "Polarización"; onCurrentIndexChanged: Qt.callLater(root.wanted) }
        AcField { id: p; visible: !root.mapped; width: 120; label: "Presión (hPa)" }
        AcField { id: t; visible: !root.mapped; width: 120; label: "Temperatura (°C)" }
        AcField { id: rho; visible: !root.mapped; width: 150; label: "Vapor de agua (g/m³)" }
    }
    AcText { objectName: "airError"; visible: text !== "" && !root.lacking; width: parent.width; wrapMode: Text.WordWrap; color: Theme.error_ink; text: root.air?.error ?? "" }
    Flow {
        width: parent.width; spacing: 24
        Repeater {
            model: root.shown?.legs ?? []
            Column {
                required property var modelData
                width: root.width >= 730 ? (parent.width - 24) / 2 : parent.width
                spacing: 6
                AcText { text: modelData.title; font.weight: Font.DemiBold }
                Repeater {
                    model: modelData.rows
                    FactRow { required property var modelData; fact: modelData }
                }
            }
        }
    }
    AcText { visible: text !== ""; width: parent.width; wrapMode: Text.WordWrap; color: Theme.secondary; text: root.shown?.note ?? "" }
    Flow {
        width: parent.width; spacing: 8
        AcButton { small: true; text: "Calcular"; enabled: !root.busy; onClicked: root.wanted() }
        AcButton { objectName: "airUse"; small: true; text: root.width < 480 ? "Usar en los dos tramos" : "Poner estas pérdidas en los dos tramos"; enabled: !root.busy && root.shown?.fill !== undefined; onClicked: root.used(root.shown.fill) }
    }
    AcText {
        width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.tertiary
        text: (root.mapped ? "Método P.618 § 2.5 con los mapas P.453, P.837, P.840, P.1510 y P.2145." : "Métodos P.618, P.676, P.838 y P.839. Sin nubes ni centelleo: esos salen con los mapas.")
              + " Si la Tsys que te dan es con cielo despejado, marca «Sin lluvia» en el receptor y se le suma el ruido de la lluvia."
    }
}
