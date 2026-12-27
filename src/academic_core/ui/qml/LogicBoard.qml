// SPDX-License-Identifier: MIT
// El circuito del logigrama en una placa DE2: cifras, luces, interruptores, pulsadores y a qué pin va cada cosa.
import QtQuick
import QtQuick.Layouts
import AcademicCore 1.0

AcCard {
    id: root
    objectName: "logicBoard"
    readonly property var v: logicboard.view
    readonly property real inside: width - 2 * Theme.card_x
    readonly property bool whole: inside >= 640              // caben los 18 interruptores
    readonly property real step: whole ? Math.min(44, inside / 18) : 32
    function some(list) { return (list ?? []).filter(c => root.whole || c.used) }
    component Words: AcText { width: root.inside; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary }
    component Tiny: AcText { horizontalAlignment: Text.AlignHCenter; elide: Text.ElideRight; font.pixelSize: 11; color: Theme.secondary }
    component Bar: Rectangle { property bool lit: false; radius: 2; color: lit ? Theme.error_ink : Theme.hairline }
    component Lamp: Rectangle { property int level: -1; property bool used: false; property color tint; anchors.horizontalCenter: parent.horizontalCenter; width: 14; height: 14; radius: 7; color: level === 1 ? tint : Theme.field; opacity: used ? 1 : 0.5; border.width: 1; border.color: level === 1 ? tint : Theme.hairline }
    RowLayout {
        width: root.inside
        spacing: 10
        AcText { Layout.fillWidth: true; wrapMode: Text.WordWrap; font.pixelSize: 15; font.weight: Font.DemiBold; text: "En una placa DE2"; Accessible.role: Accessible.Heading; Accessible.name: text }
        AcButton { objectName: "boardShow"; small: true; text: root.v.on ? "Quitarla" : "Enchufarlo"; onClicked: logicboard.show(!root.v.on) }
    }
    Words { visible: !root.v.on; text: "Las entradas van a interruptores y pulsadores, y las salidas a luces y cifras. Al acabar, te llevas los pines para Quartus." }
    PickStrip {
        visible: root.v.on
        width: root.inside
        bar.objectName: "boardMode"
        bar.small: true
        rows: [
            { id: "circuit", text: "Tu circuito" },
            { id: "p0", text: "P0 · MUX BCD" },
            { id: "p1", text: "P1 · Nucli_P1" },
            { id: "calc", text: "P2 · Calculadora" },
            { id: "game", text: "P3 · Juego" }
        ]
        now: root.v.mode ?? "circuit"
        onChosen: id => logicboard.setMode(id)
    }
    Words { visible: root.v.on && !root.v.ready; text: "Pon alguna entrada o salida en el dibujo." }
    Column {
        visible: root.v.ready
        width: root.inside
        spacing: 16
        Flow {
            visible: root.whole || root.v.digits.some(d => d.used)
            width: root.inside
            spacing: 10
            Repeater {
                model: root.some(root.v.digits).length
                Column {
                    id: hex
                    required property int index; readonly property var it: root.some(root.v.digits)[index] ?? ({ n: 0, used: false, lit: [0, 0, 0, 0, 0, 0, 0], reads: "" })
                    readonly property var s: it.lit
                    objectName: "boardHex:" + it.n
                    spacing: 4
                    opacity: it.used ? 1 : 0.5
                    Accessible.role: Accessible.StaticText
                    Accessible.name: "HEX" + it.n + ": " + (it.reads === "" ? "apagado" : it.reads === "?" ? "no es una cifra" : it.reads)
                    Rectangle {
                        width: 48; height: 72; radius: 6
                        color: Theme.field
                        border.width: 1; border.color: Theme.hairline
                        Bar { x: 13; y: 8; width: 22; height: 5; lit: hex.s[0] }
                        Bar { x: 35; y: 13; width: 5; height: 20; lit: hex.s[1] }
                        Bar { x: 35; y: 39; width: 5; height: 20; lit: hex.s[2] }
                        Bar { x: 13; y: 59; width: 22; height: 5; lit: hex.s[3] }
                        Bar { x: 8; y: 39; width: 5; height: 20; lit: hex.s[4] }
                        Bar { x: 8; y: 13; width: 5; height: 20; lit: hex.s[5] }
                        Bar { x: 13; y: 33; width: 22; height: 5; lit: hex.s[6] }
                    }
                    Tiny { width: 48; text: "HEX" + hex.it.n }
                }
            }
        }
        Flow {
            visible: root.some(root.v.groups.LEDR).length > 0
            width: root.inside
            Repeater {
                model: root.some(root.v.groups.LEDR).length
                Column { id: red; required property int index; readonly property var it: root.some(root.v.groups.LEDR)[index] ?? ({ n: 0, used: false, level: -1, who: "" }); objectName: "boardRed:" + it.n; width: root.step; spacing: 3; Accessible.role: Accessible.StaticText; Accessible.name: "LEDR" + it.n + (it.level === 1 ? ", encendido" : ", apagado"); Lamp { level: red.it.level; used: red.it.used; tint: Theme.error_ink } Tiny { width: root.step - 2; text: "R" + red.it.n } Tiny { width: root.step - 2; color: Theme.ink; text: red.it.who } }
            }
        }
        Flow {
            visible: root.some(root.v.groups.SW).length > 0
            width: root.inside
            Repeater {
                model: root.some(root.v.groups.SW).length
                Item {
                    id: sw
                    required property int index; readonly property var it: root.some(root.v.groups.SW)[index] ?? ({ n: 0, used: false, level: -1, who: "" })
                    objectName: "boardSwitch:" + it.n
                    width: root.step; height: 78
                    activeFocusOnTab: it.used
                    opacity: it.used ? 1 : 0.5
                    Accessible.role: Accessible.CheckBox
                    Accessible.name: "SW" + it.n + (it.who ? ", " + it.who : "")
                    Accessible.checked: it.level === 1
                    Accessible.onToggleAction: logicboard.slide(it.n)
                    Keys.onSpacePressed: logicboard.slide(it.n)
                    Rectangle {
                        anchors.horizontalCenter: parent.horizontalCenter
                        width: 20; height: 42; radius: 5
                        color: Theme.field
                        border.width: sw.activeFocus ? 2 : 1; border.color: sw.activeFocus ? Theme.accent : Theme.hairline
                        Rectangle { x: 3; width: 14; height: 18; radius: 3; y: sw.it.level === 1 ? 3 : 21; color: sw.it.level === 1 ? Theme.accent : Theme.secondary; Behavior on y { NumberAnimation { duration: Theme.motion_fast } } }
                    }
                    Tiny { y: 45; width: parent.width - 2; text: "SW" + sw.it.n }
                    Tiny { y: 60; width: parent.width - 2; color: Theme.ink; text: sw.it.who }
                    TapHandler { enabled: sw.it.used; onTapped: logicboard.slide(sw.it.n) }
                }
            }
        }
        Flow {
            width: root.inside
            spacing: 24
            Flow {
                visible: root.some(root.v.groups.LEDG).length > 0
                width: Math.min(root.inside, Math.max(1, root.some(root.v.groups.LEDG).length) * root.step)
                Repeater {
                    model: root.some(root.v.groups.LEDG).length
                    Column { id: green; required property int index; readonly property var it: root.some(root.v.groups.LEDG)[index] ?? ({ n: 0, used: false, level: -1, who: "" }); objectName: "boardGreen:" + it.n; width: root.step; spacing: 3; Accessible.role: Accessible.StaticText; Accessible.name: "LEDG" + it.n + (it.level === 1 ? ", encendido" : ", apagado"); Lamp { level: green.it.level; used: green.it.used; tint: Theme.success_ink } Tiny { width: root.step - 2; text: "G" + green.it.n } Tiny { width: root.step - 2; color: Theme.ink; text: green.it.who } }
                }
            }
            Row {
                visible: root.some(root.v.groups.KEY).length > 0
                spacing: 8
                Repeater {
                    model: root.some(root.v.groups.KEY).length
                    Column { id: key; required property int index; readonly property var it: root.some(root.v.groups.KEY)[index] ?? ({ n: 0, used: false, level: -1, who: "" }); spacing: 3; AcButton { objectName: "boardKey:" + key.it.n; width: 58; small: true; enabled: key.it.used; kind: key.it.used && key.it.level === 0 ? "primary" : "normal"; text: "KEY" + key.it.n; onPressedChanged: logicboard.push(key.it.n, pressed) } Tiny { width: 58; color: Theme.ink; text: key.it.who } }
                }
            }
        }
        Words { visible: (root.v.mode ?? "circuit") === "circuit" && text !== ""; color: Theme.warning_ink; text: root.v.clocked ?? "" }
        Words { visible: (root.v.mode ?? "circuit") === "circuit"; font.pixelSize: 12; text: "Un pulsador da 1 suelto y 0 pulsado: un biestable de flanco de subida cambia al soltarlo. Un segmento se enciende con 0." }
        Column {
            visible: (root.v.mode ?? "circuit") === "p0"
            width: root.inside
            spacing: 10
            Words { text: "Práctica 0 (MUX 2:1 de 4 bits + BCD→7seg): A en HEX6, B en HEX4 y la salida seleccionada en HEX0 y LEDG[3..0]." }
            AcText { objectName: "boardP0Status"; width: root.inside; font.pixelSize: 13; font.weight: Font.DemiBold; text: "A = " + (root.v.p0?.a ?? 0) + " · B = " + (root.v.p0?.b ?? 0) + " · sel = " + (root.v.p0?.sel ?? 0) + " → Salida = " + (root.v.p0?.out ?? 0) }
            Flow {
                width: root.inside
                spacing: 8
                AcField { id: p0A; objectName: "boardP0A"; width: 64; label: "A (0–15)"; text: String(root.v.p0?.a ?? 5); onAccepted: logicboard.setPractice0(parseInt(p0A.text) || 0, parseInt(p0B.text) || 0, root.v.p0?.sel ?? 0) }
                AcField { id: p0B; objectName: "boardP0B"; width: 64; label: "B (0–15)"; text: String(root.v.p0?.b ?? 9); onAccepted: logicboard.setPractice0(parseInt(p0A.text) || 0, parseInt(p0B.text) || 0, root.v.p0?.sel ?? 0) }
                AcButton { objectName: "boardP0Apply"; small: true; kind: "primary"; text: "Aplicar"; onClicked: logicboard.setPractice0(parseInt(p0A.text) || 0, parseInt(p0B.text) || 0, root.v.p0?.sel ?? 0) }
                AcButton { objectName: "boardP0ToggleSel"; small: true; text: (root.v.p0?.sel ?? 0) ? "Sel = 1 (B)" : "Sel = 0 (A)"; onClicked: logicboard.setPractice0(parseInt(p0A.text) || 0, parseInt(p0B.text) || 0, (root.v.p0?.sel ?? 0) ? 0 : 1) }
            }
        }
        Column {
            visible: (root.v.mode ?? "circuit") === "p1"
            width: root.inside
            spacing: 10
            Words { text: "Práctica 1 (Nucli_P1 · Ajedrez): bloques DELTA y DCSR para alfil (0) y torre (1) en tablero 8×8. LEDG2=A_OK · LEDG1=T_OK · LEDG0=MOK." }
            AcText { objectName: "boardP1Status"; width: root.inside; wrapMode: Text.WordWrap; font.pixelSize: 13; font.weight: Font.DemiBold; text: ((root.v.p1?.fitxa ?? 0) ? "Torre" : "Alfil") + " (" + (root.v.p1?.xi ?? 0) + "," + (root.v.p1?.yi ?? 0) + ") → (" + (root.v.p1?.xf ?? 0) + "," + (root.v.p1?.yf ?? 0) + ") · Δx=" + (root.v.p1?.dx ?? 0) + ", Δy=" + (root.v.p1?.dy ?? 0) + " → MOK = " + (root.v.p1?.mok ?? 0) }
            Flow {
                width: root.inside
                spacing: 8
                AcField { id: p1Xi; objectName: "boardP1Xi"; width: 52; label: "Xi"; text: String(root.v.p1?.xi ?? 2) }
                AcField { id: p1Yi; objectName: "boardP1Yi"; width: 52; label: "Yi"; text: String(root.v.p1?.yi ?? 3) }
                AcField { id: p1Xf; objectName: "boardP1Xf"; width: 52; label: "Xf"; text: String(root.v.p1?.xf ?? 5) }
                AcField { id: p1Yf; objectName: "boardP1Yf"; width: 52; label: "Yf"; text: String(root.v.p1?.yf ?? 6) }
                AcButton { objectName: "boardP1Piece"; small: true; text: (root.v.p1?.fitxa ?? 0) ? "Torre (1)" : "Alfil (0)"; onClicked: logicboard.setPractice1(parseInt(p1Xi.text) || 0, parseInt(p1Yi.text) || 0, parseInt(p1Xf.text) || 0, parseInt(p1Yf.text) || 0, (root.v.p1?.fitxa ?? 0) ? 0 : 1) }
                AcButton { objectName: "boardP1Eval"; small: true; kind: "primary"; text: "Comprobar"; onClicked: logicboard.setPractice1(parseInt(p1Xi.text) || 0, parseInt(p1Yi.text) || 0, parseInt(p1Xf.text) || 0, parseInt(p1Yf.text) || 0, root.v.p1?.fitxa ?? 0) }
            }
        }
        Column {
            visible: (root.v.mode ?? "circuit") === "calc"
            width: root.inside
            spacing: 10
            Words { text: "Práctica 2 (calc): pulsa «*» para empezar/borrar, dos dígitos (0–9) y «#» para multiplicar. Verdes: acepta datos · Rojos: mostrando resultado." }
            AcText { objectName: "boardCalcStatus"; width: root.inside; wrapMode: Text.WordWrap; font.pixelSize: 13; font.weight: Font.DemiBold; text: "Estado: " + (root.v.calc?.state ?? "ESPERA") + " · A = " + (root.v.calc?.a ?? 0) + ", B = " + (root.v.calc?.b ?? 0) + ((root.v.calc?.showing ?? false) ? " · Resultado = " + (root.v.calc?.result ?? 0) : "") }
            Flow {
                width: root.inside
                spacing: 6
                Repeater {
                    model: ["1", "2", "3", "4", "5", "6", "7", "8", "9", "*", "0", "#"]
                    AcButton {
                        required property string modelData
                        objectName: "boardCalcKey:" + modelData
                        small: true
                        width: 44
                        kind: modelData === "#" ? "primary" : "normal"
                        text: modelData
                        onClicked: logicboard.pressKey(modelData)
                    }
                }
            }
        }
        Column {
            visible: (root.v.mode ?? "circuit") === "game"
            width: root.inside
            spacing: 10
            Words { text: "Práctica 3 (jocDE2): adivina el número secreto (0–99). LEDG 7..4: demasiado bajo · LEDG 5..2: acertado · LEDG 3..0: demasiado alto." }
            RowLayout {
                width: Math.min(root.inside, 360)
                spacing: 8
                CommitField { id: guessField; objectName: "boardGameInput"; Layout.fillWidth: true; name: "Número entre 0 y 99"; placeholderText: "0..99"; onCommitted: text => logicboard.tryGuess(text) }
                AcButton { objectName: "boardGameTry"; small: true; kind: "primary"; text: "Probar"; onClicked: logicboard.tryGuess(guessField.text) }
                AcButton { objectName: "boardGameReset"; small: true; text: "Nuevo"; onClicked: { guessField.text = ""; logicboard.resetGame() } }
            }
            AcText { objectName: "boardGameHint"; width: root.inside; font.pixelSize: 13; font.weight: Font.DemiBold; text: "Indicación: " + (root.v.game?.hint ?? "INICIO") }
            WarnNote { visible: (root.v.game?.error ?? "") !== ""; width: root.inside; text: root.v.game?.error ?? "" }
        }
        Column {
            visible: (root.v.mode ?? "circuit") === "circuit"
            width: root.inside
            spacing: 12
            Rectangle { width: root.inside; height: 1; color: Theme.hairline }
            AcText { width: root.inside; font.pixelSize: 13; font.weight: Font.DemiBold; text: "Dónde va cada señal" }
            Flow {
                width: root.inside
                spacing: 14
                Repeater {
                    model: root.v.ports.length
                    Column {
                        id: port
                        required property int index
                        readonly property var p: root.v.ports[index] ?? ({ name: "", about: "", place: "", wrong: "" })
                        width: root.inside < 420 ? root.inside : 150
                        spacing: 4
                        AcText { width: parent.width; elide: Text.ElideRight; font.pixelSize: 12; color: Theme.secondary; text: port.p.name + " · " + port.p.about }
                        CommitField { objectName: "boardPlace:" + port.p.name; width: parent.width; name: "Pin de " + port.p.name; value: port.p.place; onCommitted: text => logicboard.place(port.p.name, text) }
                        AcText { objectName: "boardWrong:" + port.p.name; visible: text !== ""; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.error_ink; text: port.p.wrong }
                    }
                }
            }
            Words { font.pixelSize: 12; text: "Por ejemplo: SW3, SW7-4 para cuatro bits con el más alto en SW7, KEY0, CLOCK_50, LEDR2, HEX0 para siete bits (el 0 es el segmento a) o HEX0[3]." }
            Flow {
                width: root.inside
                spacing: 8
                AcButton { objectName: "boardCopy"; small: true; enabled: root.v.wrong === 0; text: "Copiar los pines para Quartus"; width: Math.min(implicitWidth, root.inside); onClicked: logicboard.copy() }
                AcButton { objectName: "boardExport"; small: true; enabled: root.v.wrong === 0; text: "Guardarlos (.qsf)"; onClicked: logicboard.export() }
                AcButton { objectName: "boardAgain"; visible: root.v.mine ?? false; small: true; text: "Repartir otra vez"; onClicked: logicboard.again() }
                AcButton { objectName: "boardSeven"; small: true; text: "Ejemplo con una cifra"; onClicked: logicboard.seven() }
            }
        }
    }
}
