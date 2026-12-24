// SPDX-License-Identifier: MIT
// UI-13 «Órbitas»: datos como los da el enunciado; todo lo calculado llega de `orbit`.
import QtQuick
import QtQuick.Controls.Basic

Flickable {
    id: root
    clip: true
    contentWidth: width
    contentHeight: column.implicitHeight + 12
    ScrollBar.vertical: ScrollBar {}
    readonly property bool wide: width >= 760

    function form() {
        return { body: body.currentIndex, radius: radius.currentIndex, mode: mode.currentIndex,
                 perigee: perigee.text, apogee: apogee.text, a: semi.text, e: ecc.text,
                 period: period.text, inclination: inclination.text, raan: raan.text, argp: argp.text }
    }
    // los datos con su nombre, los de lo que ha salido
    property var asked: []
    property var told: []
    Connections { target: orbit; function onChanged() { root.told = root.asked } }
    function given() {
        var own = [[perigee, apogee], [semi, ecc], [period, ecc]][mode.currentIndex]
        return [["Cuerpo", body.model[body.currentIndex]], ["Radio", radius.model[radius.currentIndex].toLowerCase()]].concat(own.concat([inclination, raan, argp]).map(f => [f.label, f.text]).filter(r => r[1] !== ""))
    }
    function compute() { var rows = given(); if (orbit.compute(form())) asked = rows }
    function load(name) {
        var x = orbit.example(name)
        mode.currentIndex = x.mode
        perigee.text = x.perigee ?? perigee.text
        apogee.text = x.apogee ?? apogee.text
        semi.text = x.a ?? semi.text
        ecc.text = x.e ?? ecc.text
        period.text = x.period ?? period.text
        inclination.text = x.inclination
        compute()
    }
    Component.onCompleted: load("ISS")

    Column {
        id: column
        width: root.width - 12
        spacing: 14

        AcText { width: parent.width; wrapMode: Text.WordWrap; color: Theme.secondary; text: "Escribe la órbita como te la den: altitudes, semieje y excentricidad, o periodo." }

        AcCard {
            width: parent.width
            title: "Datos"
            Flow {
                width: parent.width
                spacing: 12
                SlideBar { id: body; model: ["Tierra", "Luna", "Marte"]; label: "Cuerpo" }
                SlideBar { id: radius; model: ["Radio medio", "Ecuatorial"] }
                SlideBar { id: mode; model: ["Altitudes", "a y e", "Periodo"] }
            }
            Flow {
                width: parent.width
                spacing: 12
                AcField { id: perigee; objectName: "perigee"; visible: mode.currentIndex === 0; width: 150; label: "Altitud del perigeo (km)" }
                AcField { id: apogee; objectName: "apogee"; visible: mode.currentIndex === 0; width: 150; label: "Altitud del apogeo (km)" }
                AcField { id: semi; visible: mode.currentIndex === 1; width: 150; label: "Semieje a (km)" }
                AcField { id: period; visible: mode.currentIndex === 2; width: 150; label: "Periodo (min)" }
                AcField { id: ecc; visible: mode.currentIndex !== 0; width: 150; label: "Excentricidad e"; text: "0" }
                AcField { id: inclination; width: 150; label: "Inclinación i (°)" }
                AcField { id: raan; width: 120; label: "Nodo Ω (°)"; text: "0" }
                AcField { id: argp; width: 150; label: "Arg. del perigeo ω (°)"; text: "0" }
                AcButton { objectName: "compute"; kind: "primary"; text: orbit.busy ? "Calculando…" : "Calcular"; enabled: !orbit.busy; onClicked: root.compute() }
                NoteButton { source: "orbit"; given: () => root.told; enabled: !orbit.busy && orbit.cards.length > 0 }
            }
            Flow {
                width: parent.width
                spacing: 8
                AcText { text: "Ejemplos"; font.pixelSize: 12; color: Theme.tertiary; height: 28; verticalAlignment: Text.AlignVCenter }
                Repeater { model: orbit.examples; AcButton { required property string modelData; small: true; text: modelData; onClicked: root.load(modelData) } }
            }
            AcText {
                objectName: "error"
                visible: orbit.errorMessage !== ""
                width: parent.width
                wrapMode: Text.WordWrap
                color: Theme.error_ink
                text: orbit.errorMessage + " " + orbit.errorAction
            }
        }

        Flow {
            width: parent.width
            spacing: 12
            Repeater {
                model: orbit.cards
                AcCard {
                    required property var modelData
                    width: root.wide ? (column.width - 48) / 5 : (column.width - 12) / 2
                    AcText { width: parent.width; wrapMode: Text.WordWrap; text: modelData.label.toUpperCase(); font.pixelSize: 11; color: Theme.tertiary }
                    AcText { width: parent.width; wrapMode: Text.WordWrap; text: modelData.value + " " + modelData.unit; font.pixelSize: 20; font.weight: Font.DemiBold }
                    AcText { width: parent.width; wrapMode: Text.WordWrap; text: modelData.note; font.pixelSize: 12; color: Theme.secondary }
                }
            }
        }

        Grid {
            width: parent.width
            columns: root.wide ? 2 : 1
            spacing: 14
            AcCard {
                width: root.wide ? (column.width - 14) / 2 : column.width
                title: "La órbita"
                AcPlot { width: parent.width; height: 320; figure: orbit.orbitFigure; options: ({ equal: true, axes: false, fill: [0] }); Accessible.name: "Órbita en su plano" }
                Slider {
                    id: time
                    objectName: "time"
                    width: parent.width
                    background: Rectangle {
                        x: time.leftPadding; y: time.topPadding + time.availableHeight / 2 - 2
                        width: time.availableWidth; height: 4; radius: 2
                        color: Theme.hairline
                        Rectangle { width: time.visualPosition * parent.width; height: 4; radius: 2; color: Theme.accent }
                    }
                    handle: Rectangle {
                        x: time.leftPadding + time.visualPosition * (time.availableWidth - width)
                        y: time.topPadding + time.availableHeight / 2 - height / 2
                        implicitWidth: 16; implicitHeight: 16; radius: 8
                        color: Theme.card
                        border.width: time.visualFocus ? 3 : 2; border.color: Theme.accent
                    }
                    value: 0.15
                    stepSize: 0.01
                    Accessible.name: "Tiempo dentro del periodo"
                    onMoved: orbit.setTime(value)
                }
                Grid {
                    width: parent.width
                    columns: width >= 420 ? 2 : 1
                    columnSpacing: 16; rowSpacing: 4
                    Repeater {
                        model: orbit.now
                        FactRow { required property var modelData; width: parent.columns === 2 ? (parent.width - 16) / 2 : parent.width; size: 12; fact: modelData }
                    }
                }
            }
            Column {
                width: root.wide ? (column.width - 14) / 2 : column.width
                spacing: 14
                AcCard {
                    width: parent.width
                    title: "Altitud y velocidad frente al tiempo"
                    AcPlot { width: parent.width; height: 260; figure: orbit.seriesFigure }
                }
                AcCard {
                    width: parent.width
                    title: "Perturbación J2"
                    Repeater {
                        model: orbit.j2
                        FactRow { required property var modelData; fact: modelData }
                    }
                    AcText { width: parent.width; wrapMode: Text.WordWrap; text: orbit.j2Note; font.pixelSize: 12; color: Theme.secondary }
                }
            }
        }

        AcCard {
            width: parent.width
            title: "Paso a paso"
            Repeater {
                model: orbit.steps
                Column {
                    required property var modelData
                    required property int index
                    width: parent.width
                    AcText { text: (index + 1) + ". " + modelData.title; font.weight: Font.DemiBold }
                    AcText { width: parent.width; wrapMode: Text.WordWrap; text: modelData.text; color: Theme.secondary }
                }
            }
        }
    }
}
