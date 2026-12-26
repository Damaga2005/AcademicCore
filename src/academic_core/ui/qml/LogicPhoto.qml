// SPDX-License-Identifier: MIT
// Desde una foto: se arregla la imagen, se lee, se corrige lo que haya leído mal y se lleva a donde haga falta.
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Column {
    id: root
    objectName: "logicPhoto"
    readonly property var v: logicphoto.view
    readonly property bool has: v.image !== ""
    readonly property bool wide: width >= 940
    readonly property bool still: !logicphoto.busy
    readonly property var pick: v.outs.find(o => o.id === v.out)
    spacing: 18
    Component.onCompleted: logicphoto.start()
    component Words: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary }
    component Head: AcText { wrapMode: Text.WordWrap; font.pixelSize: 15; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
    Words { width: root.width; text: "Abre una foto o una captura de tu enunciado. Lee circuitos, expresiones, tablas, mapas de Karnaugh, cronogramas y diagramas de estados impresos. La imagen no sale de este equipo." }
    WarnNote { objectName: "photoMissing"; visible: root.v.missing.length > 0; width: root.width; text: "Para leer imágenes hace falta instalar algo: " + root.v.missing.join("; ") + ". Mientras tanto se abren los dibujos guardados con este programa, y puedes calcar la foto." }
    GridLayout {
        width: root.width
        columns: root.wide ? 2 : 1
        columnSpacing: 18; rowSpacing: 18
        AcCard {
            id: left
            Layout.fillWidth: true; Layout.preferredWidth: 7; Layout.alignment: Qt.AlignTop
            readonly property real inside: width - 2 * Theme.card_x
            AbstractButton {
                id: zone
                objectName: "logicPhotoDrop"
                visible: !root.has
                width: left.inside
                padding: 40
                Accessible.name: "Elegir una foto"
                onClicked: logicphoto.browse()
                Keys.onReturnPressed: clicked()
                HoverHandler { cursorShape: Qt.PointingHandCursor }
                contentItem: Column {
                    spacing: 3
                    AcText { width: parent.width; horizontalAlignment: Text.AlignHCenter; text: "<b>Arrastra una foto o captura</b> o pulsa para elegirla"; textFormat: Text.StyledText; color: Theme.secondary; wrapMode: Text.WordWrap }
                    AcText { width: parent.width; horizontalAlignment: Text.AlignHCenter; text: "PNG, JPG y otras. No se guarda al cerrar el programa."; font.pixelSize: 12; color: Theme.secondary; wrapMode: Text.WordWrap }
                }
                background: Rectangle { radius: 12; color: drop.containsDrag || zone.hovered ? Theme.accent_soft : Theme.card; border.width: zone.visualFocus || drop.containsDrag ? 2 : 1; border.color: zone.visualFocus || drop.containsDrag || zone.hovered ? Theme.accent : Theme.border_control }
            }
            AcButton { objectName: "logicPhotoClip"; visible: !root.has; kind: "ghost"; text: "Pegar captura (portapapeles)"; onClicked: logicphoto.pasteClipboard() }
            Item {
                id: sheet
                objectName: "logicPhotoSheet"
                visible: root.has
                width: Math.min(left.inside, 620 / root.v.ratio)
                height: width * root.v.ratio
                property real u: 0.5
                property real v: 0.5
                property bool aim: false
                readonly property bool marking: root.v.tool !== ""
                activeFocusOnTab: marking
                Accessible.role: Accessible.Graphic
                Accessible.name: "Tu imagen"
                Accessible.description: marking ? "Con las flechas se mueve la mira y con Intro se marca una esquina." : ""
                Keys.onPressed: event => {
                    if (!marking) return
                    const step = event.modifiers & Qt.ShiftModifier ? 0.05 : 0.005
                    const way = ({ [Qt.Key_Left]: [-1, 0], [Qt.Key_Right]: [1, 0], [Qt.Key_Up]: [0, -1], [Qt.Key_Down]: [0, 1] })[event.key]
                    if (way) { aim = true; u = Math.min(1, Math.max(0, u + way[0] * step)); v = Math.min(1, Math.max(0, v + way[1] * step)); event.accepted = true }
                    else if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter || event.key === Qt.Key_Space) { logicphoto.tap(u, v); event.accepted = true }
                }
                Image { anchors.fill: parent; source: root.v.image; cache: false; smooth: true; asynchronous: false }
                Repeater {
                    model: root.v.boxes
                    Rectangle {
                        required property var modelData
                        x: modelData.u * sheet.width - 2; y: modelData.v * sheet.height - 2
                        width: modelData.w * sheet.width + 4; height: modelData.h * sheet.height + 4
                        radius: 3
                        color: "transparent"
                        border.width: modelData.doubt ? 2 : 1
                        border.color: modelData.doubt ? Theme.warning_ink : Theme.accent
                    }
                }
                Repeater { model: root.v.marks; Rectangle { required property var modelData; x: modelData[0] * sheet.width - 5; y: modelData[1] * sheet.height - 5; width: 10; height: 10; radius: 5; color: Theme.accent; border.width: 1; border.color: Theme.card } }
                Rectangle { id: band; visible: touch.pulling; x: Math.min(touch.fromX, touch.mouseX); y: Math.min(touch.fromY, touch.mouseY); width: Math.abs(touch.mouseX - touch.fromX); height: Math.abs(touch.mouseY - touch.fromY); color: "transparent"; border.width: 2; border.color: Theme.accent }
                Item {
                    visible: sheet.activeFocus && sheet.aim && sheet.marking
                    x: sheet.u * sheet.width; y: sheet.v * sheet.height
                    Rectangle { x: -12; y: -1; width: 24; height: 2; color: Theme.accent }
                    Rectangle { x: -1; y: -12; width: 2; height: 24; color: Theme.accent }
                }
                Rectangle { anchors.fill: parent; color: "transparent"; border.width: sheet.activeFocus ? 2 : 1; border.color: sheet.activeFocus ? Theme.accent : Theme.hairline }
                MouseArea {
                    id: touch
                    property real fromX
                    property real fromY
                    readonly property bool pulling: pressed && root.v.tool === "crop"
                    enabled: sheet.marking
                    anchors.fill: parent
                    preventStealing: true
                    cursorShape: sheet.marking ? Qt.CrossCursor : Qt.ArrowCursor
                    onPressed: mouse => { fromX = mouse.x; fromY = mouse.y; sheet.forceActiveFocus(); sheet.aim = false }
                    onReleased: mouse => {
                        if (root.v.tool === "crop" && Math.max(Math.abs(mouse.x - fromX), Math.abs(mouse.y - fromY)) > 8) logicphoto.crop(fromX / width, fromY / height, mouse.x / width, mouse.y / height)
                        else logicphoto.tap(mouse.x / width, mouse.y / height)
                    }
                }
            }
            DropArea { id: drop; parent: root.has ? sheet : zone; anchors.fill: parent; onEntered: drag => drag.accepted = drag.hasUrls; onDropped: event => logicphoto.open(event.urls[0].toString()) }
            Words { visible: root.v.tool !== ""; color: Theme.ink; font.weight: Font.DemiBold; text: root.v.tool === "crop" ? "Arrastra sobre lo que quieras leer, o marca dos esquinas." : "Marca las cuatro esquinas de la hoja, en cualquier orden." }
            Words { visible: root.v.boxes.length > 0; font.pixelSize: 12; text: "Recuadrado, lo que ha leído. Más grueso y en ámbar, lo dudoso." }
            Flow {
                visible: root.has
                width: left.inside
                spacing: 6
                AcButton { objectName: "logicPhotoCrop"; small: true; text: "Recortar"; kind: root.v.tool === "crop" ? "primary" : "normal"; enabled: root.still; onClicked: logicphoto.tool("crop") }
                AcButton { objectName: "logicPhotoPaper"; small: true; text: "Marcar la hoja"; kind: root.v.tool === "paper" ? "primary" : "normal"; enabled: root.still; onClicked: logicphoto.tool("paper") }
                AcButton { objectName: "logicPhotoFind"; small: true; text: "Buscar la hoja"; enabled: root.still; onClicked: logicphoto.findPaper() }
                AcButton { objectName: "logicPhotoLevel"; small: true; text: "Enderezar"; enabled: root.still; onClicked: logicphoto.level() }
                AcButton { objectName: "logicPhotoTurn"; small: true; text: "Girar"; enabled: root.still; onClicked: logicphoto.turn() }
                AcButton { objectName: "logicPhotoUndo"; small: true; text: "Deshacer"; enabled: root.v.undo && root.still; onClicked: logicphoto.undo() }
            }
            Flow {
                width: left.inside
                spacing: 6
                AcButton { objectName: "logicPhotoPaste"; small: true; kind: "ghost"; text: "Pegar una captura"; enabled: root.still; onClicked: logicphoto.paste() }
                AcButton { visible: root.has; small: true; kind: "ghost"; text: "Otra imagen"; enabled: root.still; onClicked: logicphoto.browse() }
                AcButton { objectName: "logicPhotoAway"; visible: root.has; small: true; kind: "ghost"; text: "Quitar la imagen"; enabled: root.still; onClicked: logicphoto.drop() }
            }
        }
        AcCard {
            id: right
            Layout.fillWidth: true; Layout.preferredWidth: 5; Layout.alignment: Qt.AlignTop
            readonly property real inside: width - 2 * Theme.card_x
            Head { width: right.inside; text: "¿Qué hay en la foto?" }
            Flow { width: right.inside; spacing: 6; Repeater { model: logicphoto.kinds; ToggleChip { required property var modelData; objectName: "logicPhotoKind:" + modelData.id; text: modelData.text; on: modelData.id === root.v.kind; onClicked: logicphoto.kind(modelData.id) } } }
            Words { width: right.inside; text: root.v.help }
            Flow {
                width: right.inside
                spacing: 8
                AcButton { objectName: "logicPhotoRead"; kind: "primary"; text: root.v.read ? "Leerla otra vez" : "Leer la foto"; enabled: root.has && root.still; onClicked: logicphoto.read() }
                AcButton { objectName: "logicPhotoHalt"; visible: root.v.reading; text: "Parar"; onClicked: logicphoto.halt() }
                AcButton { objectName: "logicPhotoTrace"; visible: root.has; text: "Calcarla en el logigrama"; enabled: root.still; onClicked: logicphoto.trace() }
            }
            AcProgressBar { objectName: "logicPhotoProgress"; visible: root.v.reading; width: right.inside; value: logicphoto.progress / 100; Accessible.name: "Lectura de la foto" }
            Words { objectName: "logicPhotoSaid"; visible: text !== ""; width: right.inside; color: root.v.tone === "bad" ? Theme.error_ink : Theme.ink; text: root.v.said; Accessible.role: Accessible.StatusBar; Accessible.name: text }
        }
    }
    AcCard {
        id: result
        visible: root.v.read
        width: root.width
        readonly property real inside: width - 2 * Theme.card_x
        Head { width: result.inside; text: root.v.exact ? "El circuito de la imagen" : "Lo que ha leído: revísalo" }
        Repeater { model: root.v.notes; Words { required property var modelData; objectName: "logicPhotoNote"; width: result.inside; color: modelData.tone === "bad" ? Theme.error_ink : modelData.tone === "warn" ? Theme.warning_ink : Theme.secondary; text: modelData.text } }
        CommitField { objectName: "logicPhotoLine"; visible: root.v.kind === "expresion" && !root.v.exact; width: result.inside; mono: true; name: "Expresión leída"; value: root.v.text; onCommitted: text => logicphoto.write(text) }
        CodeArea { objectName: "logicPhotoText"; visible: root.v.grid.length === 0 && root.v.kind !== "expresion" && !root.v.exact; width: result.inside; name: "Lo leído"; lines: 6; value: root.v.text; onEdited: text => logicphoto.write(text) }
        Flickable {
            visible: root.v.grid.length > 0
            width: result.inside
            height: cells.implicitHeight
            contentWidth: cells.implicitWidth
            interactive: contentWidth > width
            clip: true
            Column {
                id: cells
                spacing: 4
                Repeater {
                    model: root.v.grid.length
                    Row {
                        id: line
                        required property int index
                        spacing: 4
                        Repeater {
                            model: root.v.grid[line.index]?.length ?? 0
                            CommitField { required property int index; objectName: "logicPhotoCell:" + line.index + ":" + index; width: root.v.kind === "karnaugh" && index === 0 ? 84 : 56; mono: true; name: "Fila " + (line.index + 1) + ", columna " + (index + 1); value: root.v.grid[line.index]?.[index] ?? ""; onCommitted: text => logicphoto.cell(line.index, index, text) }
                        }
                    }
                }
            }
        }
        Words { visible: !root.v.exact; width: result.inside; font.pixelSize: 12; text: root.v.how }
        WarnNote { objectName: "logicPhotoWrong"; visible: root.v.wrong !== ""; width: result.inside; text: root.v.wrong }
        SimKpis { visible: root.v.facts.length > 0; width: result.inside; rows: root.v.facts }
        Flow { visible: root.v.outs.length > 1; width: result.inside; spacing: 6; Repeater { model: root.v.outs; ToggleChip { required property var modelData; objectName: "logicPhotoOut:" + modelData.id; text: modelData.id; on: modelData.id === root.v.out; onClicked: logicphoto.out(modelData.id) } } }
        MonoText { objectName: "logicPhotoFunction"; visible: root.pick !== undefined; width: result.inside; text: root.pick ? root.pick.id + " = " + root.pick.text : "" }
        MonoText { objectName: "logicPhotoStates"; visible: root.v.states !== ""; width: result.inside; text: root.v.states }
        PickTable { objectName: "logicPhotoTable"; visible: root.v.rows.length > 0; width: result.inside; choosable: false; heads: root.v.heads; shares: heads.map(() => 10); least: 44; rows: root.v.rows }
        Flow {
            width: result.inside
            spacing: 8
            AcButton { objectName: "logicPhotoToTable"; visible: root.v.table; kind: "primary"; text: "Karnaugh y forma mínima"; onClicked: logicphoto.toTable() }
            AcButton { objectName: "logicPhotoToStates"; visible: root.v.kind === "diagrama_estados" && root.v.draws; kind: "primary"; text: "Estudiarla en Estados"; onClicked: logicphoto.toStates() }
            AcButton { objectName: "logicPhotoToDraw"; visible: root.v.draws; kind: root.v.table || root.v.kind === "diagrama_estados" ? "normal" : "primary"; text: "Abrir en el logigrama"; onClicked: logicphoto.toDraw() }
            AcButton { objectName: "logicPhotoToWaves"; visible: root.v.waves; kind: "primary"; text: "Abrir en Cronogramas"; onClicked: logicphoto.toWaves() }
            NoteButton { source: "logicphoto" }
        }
        Column {
            visible: root.v.compares
            width: result.inside
            spacing: 8
            CommitField { objectName: "logicPhotoAsked"; width: Math.min(420, parent.width); mono: true; name: "Función del enunciado"; placeholderText: "¿Es esta? A·B + C'"; value: root.v.asked; onCommitted: text => logicphoto.compare(text) }
            Words { objectName: "logicPhotoVerdict"; visible: text !== ""; color: root.v.good ? Theme.success_ink : Theme.error_ink; text: root.v.verdict }
        }
    }
}
