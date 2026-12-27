// SPDX-License-Identifier: MIT
// UI-12, «Transformar»: el circuito de Resolver redibujado según el análisis, cambio a cambio.
import QtQuick
import QtQuick.Layouts

PageFlick {
    id: root
    objectName: "turnPage"
    spacing: 16
    readonly property real room: width - 14
    readonly property var v: turn.view
    readonly property var s: turn.step
    Component.onCompleted: turn.start()
    Connections { target: nav; function onAsked(route, what) { if (route === "engineering/transform") bench.do(what) } }  // desde un proyecto
    Component.onDestruction: turn.leave()
    Timer {
        id: playing
        interval: 1300
        repeat: true
        onTriggered: { turn.play(); if (root.v.at >= root.v.last) stop() }
    }
    function halt() { playing.stop() }

    component Alert: Rectangle {
        property alias text: words.text
        property bool bad: false
        height: words.implicitHeight + 20
        radius: 8
        color: bad ? Theme.error_bg : Theme.warning_bg
        AcText { id: words; x: 12; y: 10; width: parent.width - 24; wrapMode: Text.WordWrap; font.pixelSize: 13; color: parent.bad ? Theme.error_ink : Theme.warning_ink; Accessible.role: Accessible.AlertMessage; Accessible.name: text }
    }
    component Label: AcText { font.pixelSize: 12; font.weight: Font.DemiBold; color: Theme.tertiary }
    component Words: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary }

    GridLayout {
        width: root.room
        columns: width >= 620 ? 2 : 1
        columnSpacing: 16; rowSpacing: 10
        Column {
            Layout.fillWidth: true
            spacing: 4
            AcText { text: "Transformar"; font.pixelSize: 26; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
            Words { text: "El circuito redibujado según el análisis: qué se abre, qué se cortocircuita y qué se sustituye, paso a paso y con la regla de cada cambio." }
        }
        AcButton { objectName: "back"; Layout.alignment: Qt.AlignTop; text: "‹ Resolver"; onClicked: nav.go("engineering/circuits") }
    }
    Flow {
        width: root.room
        spacing: 6
        AcText { height: 28; verticalAlignment: Text.AlignVCenter; text: "Circuito"; font.pixelSize: 12; color: Theme.secondary; rightPadding: 4 }
        ToggleChip { objectName: "own"; visible: root.v.example === ""; text: root.v.name + " (de Resolver)"; on: true }
        Repeater { model: turn.examples; ToggleChip { required property var modelData; objectName: "example:" + modelData.id; text: modelData.text; on: root.v.example === modelData.id; onClicked: { root.halt(); turn.example(modelData.id) } } }
    }
    Flickable {
        id: strip
        function reveal() { contentX = Math.max(0, Math.min(contentWidth - width, tabs.currentIndex / Math.max(1, tabs.model.length) * contentWidth - 40)) }
        onWidthChanged: reveal()
        onContentWidthChanged: reveal()
        width: root.room
        height: tabs.implicitHeight
        contentWidth: tabs.implicitWidth
        clip: true
        interactive: contentWidth > width
        flickableDirection: Flickable.HorizontalFlick
        AcSegmented { id: tabs; objectName: "turnModes"; controlled: true; model: root.v.modes.map(m => m.text); currentIndex: root.v.modes.findIndex(m => m.id === root.v.mode); onCurrentIndexChanged: strip.reveal(); onPicked: index => { root.halt(); turn.setMode(root.v.modes[index].id) } }
    }
    GridLayout {
        width: root.room
        columns: width >= 860 ? 2 : 1
        columnSpacing: 18; rowSpacing: 18
        opacity: turn.busy ? 0.6 : 1
        Column {
            Layout.fillWidth: true
            Layout.alignment: Qt.AlignTop
            spacing: 14
            AcCard {
                width: parent.width
                Words { objectName: "about"; font.pixelSize: 12; text: root.v.about }
                GridLayout {
                    width: parent.width
                    columns: width >= 560 ? 2 : 1
                    AcText { objectName: "stepTitle"; Layout.fillWidth: true; wrapMode: Text.WordWrap; font.pixelSize: 17; font.weight: Font.DemiBold; text: "Paso " + root.v.at + " de " + root.v.last + " · " + root.s.title; Accessible.role: Accessible.Heading; Accessible.name: text }
                    Flow {
                        Layout.fillWidth: parent.columns === 1; Layout.preferredWidth: parent.columns === 1 ? -1 : 290
                        spacing: 6
                        AcButton { objectName: "prev"; small: true; text: "‹ Anterior"; enabled: root.v.at > 0; onClicked: { root.halt(); turn.go(-1) } }
                        AcButton { objectName: "play"; small: true; text: playing.running ? "Parar" : "Reproducir"; enabled: root.v.last > 0; onClicked: { if (playing.running) { playing.stop(); return } if (root.v.at >= root.v.last) turn.jump(0); playing.start() } }
                        AcButton { objectName: "next"; small: true; text: "Siguiente ›"; enabled: root.v.at < root.v.last; onClicked: { root.halt(); turn.go(1) } }
                    }
                }
                Alert { objectName: "turnError"; visible: root.v.error !== ""; width: parent.width; bad: true; text: root.v.error }
                Alert { objectName: "turnMessage"; visible: root.v.message !== ""; width: parent.width; text: root.v.message }
                SimSheet { objectName: "turnSheet"; visible: turn.drawing.drawn; width: parent.width; most: 460; box: turn.drawing }
                MonoText { visible: !turn.drawing.drawn; width: parent.width; wrapMode: Text.WrapAnywhere; text: bench.circuit.text }
                Rectangle {
                    objectName: "quiz"
                    visible: root.s.hidden
                    width: parent.width
                    height: asking.implicitHeight + 24
                    radius: 10
                    color: Theme.info_bg
                    Column {
                        id: asking
                        x: 14; y: 12
                        width: parent.width - 28
                        spacing: 10
                        AcText { width: parent.width; wrapMode: Text.WordWrap; font.weight: Font.DemiBold; color: Theme.info_ink; text: "Antes de verlo: " + root.s.ask }
                        Flow {
                            width: parent.width
                            spacing: 8
                            Repeater { model: root.s.options; AcButton { required property string modelData; required property int index; objectName: "option:" + index; small: true; text: modelData; onClicked: turn.reply(index) } }
                            AcButton { objectName: "tell"; small: true; kind: "ghost"; text: "Enseñar sin contestar"; onClicked: turn.reply(-1) }
                        }
                    }
                }
                Column {
                    objectName: "told"
                    visible: !root.s.hidden
                    width: parent.width
                    spacing: 6
                    AcText { objectName: "verdict"; visible: root.s.answer >= 0; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; font.weight: Font.DemiBold; readonly property bool good: root.s.answer === root.s.right; color: good ? Theme.success_ink : Theme.error_ink; text: good ? "✓ Acertaste" : "✗ Era: " + (root.s.options[root.s.right] ?? "").toLowerCase() }
                    AcText { visible: root.s.becomes !== ""; width: parent.width; wrapMode: Text.WordWrap; textFormat: Text.PlainText; text: root.s.ref + ": " + root.s.was + " → " + root.s.becomes }
                    Words { objectName: "why"; visible: text !== ""; text: root.s.why }
                    AcText { visible: root.s.rule !== ""; font.pixelSize: 11; color: Theme.tertiary; text: "Regla " + root.s.rule }
                }
            }
            AcCard {
                objectName: "left"
                visible: !!turn.after && root.v.error === ""
                width: parent.width
                Label { text: "El circuito que queda" }
                Loader { width: parent.width; active: !!turn.after; sourceComponent: SimSheet { objectName: "turnAfter"; box: turn.after ?? turn.drawing; most: 360; Accessible.description: turn.netlist } }
                Flow {
                    visible: root.v.canOpen
                    width: parent.width
                    spacing: 8
                    AcButton { objectName: "openLeft"; small: true; text: "Abrir en Resolver"; onClicked: turn.open() }
                }
            }
            AcCard {
                id: outcome
                objectName: "result"
                readonly property var r: turn.result
                visible: r.kpi.length + r.tables.length + r.phasors.length > 0
                width: parent.width
                Label { text: outcome.r.title || "Resultado" }
                SimKpis { visible: rows.length > 0; width: outcome.r.square ? Math.min(parent.width, 460) : parent.width; most: outcome.r.square ? 2 : 9; rows: outcome.r.kpi }
                Repeater { model: outcome.r.formulas; MonoText { required property string modelData; text: modelData } }
                TurnPhasors { visible: arrows.length > 0; width: Math.min(parent.width, 420); arrows: outcome.r.phasors }
                Repeater {
                    model: outcome.r.tables
                    Column {
                        id: table
                        required property var modelData
                        width: outcome.width - 2 * Theme.card_x
                        spacing: 4
                        Label { text: table.modelData.title }
                        SimGrid { width: parent.width; heads: table.modelData.heads; rows: table.modelData.rows }
                    }
                }
                AcText { objectName: "turnChecked"; visible: root.v.checked !== ""; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.success_ink; text: "✓ " + root.v.checked }
            }
            Column {
                visible: root.v.error === ""
                width: parent.width
                spacing: 4
                Repeater { model: root.v.notes; Words { required property string modelData; objectName: "turnNote"; font.pixelSize: 12; text: modelData } }
            }
        }
        Column {
            Layout.alignment: Qt.AlignTop
            Layout.fillWidth: parent.columns === 1
            Layout.preferredWidth: parent.columns === 1 ? -1 : 330
            Layout.maximumWidth: parent.columns === 1 ? Number.POSITIVE_INFINITY : 330
            spacing: 18
            TurnChoices { width: parent.width }
            AcCard {
                width: parent.width
                Label { text: "Cambios, en orden" }
                Column {
                    width: parent.width
                    spacing: 2
                    Repeater {
                        model: turn.steps.length
                        TurnStep { required property int index; width: parent.width; place: index; row: turn.steps[index] ?? ({"title": "", "rule": "", "hidden": false, "here": false}); onClicked: { root.halt(); turn.jump(index) } }
                    }
                }
                Row {
                    width: parent.width
                    visible: root.v.questions > 0
                    spacing: 8
                    AcSwitch { objectName: "quizSwitch"; anchors.verticalCenter: parent.verticalCenter; text: "Preguntarme antes de cada cambio"; on: root.v.quiz; onClicked: turn.setQuiz(!root.v.quiz) }
                    AcText { width: parent.width - 44; wrapMode: Text.WordWrap; anchors.verticalCenter: parent.verticalCenter; font.pixelSize: 12; color: Theme.secondary; text: "Preguntarme antes de cada cambio" }
                }
                Words { objectName: "score"; visible: root.v.answered > 0; font.pixelSize: 12; text: "Aciertos: " + root.v.good + " de " + root.v.answered + " contestadas" }
                Flow {
                    width: parent.width
                    spacing: 6
                    AcButton { objectName: "restart"; visible: root.v.answered > 0; small: true; text: "Repetir"; onClicked: { root.halt(); turn.restart() } }
                    NoteButton { visible: root.v.ready && root.v.error === ""; source: "turn" }
                    AcButton { objectName: "saveStep"; visible: turn.drawing.drawn; small: true; text: "Guardar este paso (SVG)"; onClicked: turn.export("step") }
                    AcButton { objectName: "saveAll"; visible: turn.drawing.drawn; small: true; text: "Guardar todos"; onClicked: turn.export("all") }
                }
            }
        }
    }
    MoreTools { width: root.room; area: "engineering/transform" }
}
