// SPDX-License-Identifier: MIT
// Las ondas de un cronograma o de una captura, paso a paso sobre el logigrama.
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import AcademicCore 1.0

Column {
    id: root
    objectName: "logicPlayback"
    readonly property var v: logicplay.view
    spacing: 10
    Component.onDestruction: logicplay.stop()
    Connections { target: logicplay; function onSaid(text) { nav.message(text) } }
    component Words: AcText { width: root.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary }

    Flow {
        width: root.width
        spacing: 8
        AcButton { objectName: "playFirst"; small: true; text: "|‹"; Accessible.name: "Primer paso"; enabled: root.v.at > 0; onClicked: logicplay.step(-1000) }
        AcButton { objectName: "playBack"; small: true; text: "‹"; Accessible.name: "Paso anterior"; enabled: root.v.at > 0; onClicked: logicplay.step(-1) }
        AcButton { objectName: "playRun"; small: true; kind: "primary"; text: root.v.moving ? "Parar" : "Reproducir"; onClicked: logicplay.play() }
        AcButton { objectName: "playNext"; small: true; text: "›"; Accessible.name: "Paso siguiente"; enabled: root.v.at < root.v.last; onClicked: logicplay.step(1) }
        AcSegmented { objectName: "playPace"; small: true; controlled: true; model: root.v.paces ?? []; currentIndex: root.v.pace ?? 1; onPicked: i => logicplay.pace(i) }
        AcButton {
            id: save
            objectName: "playSave"
            small: true; text: "Guardar ▾"
            onClicked: files.open()
            AcMenu {
                id: files
                y: save.height + 4
                implicitWidth: 230
                MenuItem { text: "Animación GIF"; onTriggered: logicplay.export("gif") }
                MenuItem { text: "Vídeo MP4"; onTriggered: logicplay.export("mp4") }
                MenuItem { text: "PDF, un paso por página"; onTriggered: logicplay.export("pdf") }
                MenuItem { text: "Imágenes PNG, una por paso"; onTriggered: logicplay.export("png") }
            }
        }
        AcButton { objectName: "playClose"; small: true; text: "Quitar las ondas"; onClicked: logicplay.close() }
    }
    WarnNote { objectName: "playFailed"; visible: text !== ""; width: root.width; text: root.v.wrong ?? "" }
    Words { objectName: "playWhere"; text: root.v.on ? root.v.title + ": " + root.v.where : "" }
    WaveItem {
        id: wave
        objectName: "playWave"
        width: root.width
        height: implicitHeight
        names: Math.min(150, Math.max(74, width * 0.12))
        plot: root.v.plot ?? ({ "rows": [] })
        picked: root.v.picked ?? ({})
        family: Theme.font
        colors: ({ "ink": Theme.ink, "dim": Theme.secondary, "grid": Theme.hairline, "soft": Theme.accent_soft, "input": Theme.series[0], "made": Theme.series[1], "bus": Theme.secondary, "mine": Theme.series[2], "wrong": Theme.error_bg, "bad": Theme.error_ink, "mark": Theme.accent, "card": Theme.card })
        activeFocusOnTab: true
        Accessible.role: Accessible.Graphic
        Accessible.name: "Ondas"
        Accessible.description: root.v.where ?? ""
        Keys.onLeftPressed: logicplay.step(-1)
        Keys.onRightPressed: logicplay.step(1)
        Keys.onSpacePressed: logicplay.play()
        Rectangle { visible: wave.activeFocus; anchors.fill: parent; anchors.margins: -4; radius: 8; color: "transparent"; border.width: 2; border.color: Theme.accent }
        MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: mouse => { const at = wave.under(mouse.x, mouse.y); if (at.inside) { logicplay.stop(); logicplay.go(at.slot) } } }
    }
    AcText { objectName: "playSaid"; visible: text !== ""; width: root.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: root.v.good ? Theme.success_ink : Theme.error_ink; text: root.v.said ?? "" }
    Words { objectName: "playUnsure"; visible: text !== ""; color: Theme.warning_ink; text: root.v.unsure ?? "" }
    AcButton { objectName: "playWrong"; visible: (root.v.first ?? -1) >= 0; small: true; text: "Ir al primero"; onClicked: { logicplay.stop(); logicplay.go(root.v.first) } }
    Words { objectName: "playLeft"; visible: text !== ""; text: root.v.left ?? "" }
}
