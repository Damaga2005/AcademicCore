// SPDX-License-Identifier: MIT
// Paso a paso: los mismos dibujos que van al fichero.
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

SplitPage {
    id: root
    objectName: "reportSteps"
    readonly property var s: report.steps
    readonly property var frames: report.frames
    readonly property var frame: frames[s.frame] ?? null
    readonly property bool timed: s.format >= 2
    resultHeight: 620

    component Hint: AcText { width: parent.width; font.pixelSize: 12; color: Theme.tertiary; wrapMode: Text.WordWrap }

    controls: Column {
        spacing: 18
        ReportSource { width: parent.width }
        AcCard {
            visible: report.circuit >= 0
            width: parent.width
            title: "Modo"
            Flow {
                width: parent.width
                spacing: 6
                Repeater { model: report.modes; AcButton { required property var modelData; objectName: "mode_" + modelData.id; small: true; kind: root.s.mode === modelData.id ? "primary" : "normal"; text: modelData.name; Accessible.checkable: true; Accessible.checked: root.s.mode === modelData.id; onClicked: report.chooseMode(modelData.id) } }
            }
            Hint { text: root.s.legend ?? "" }
            Flow {
                id: fields
                width: parent.width
                spacing: 10
                Repeater {
                    model: (root.s.fields ?? []).length
                    Loader {
                        id: field
                        required property int index
                        readonly property var item: root.s.fields[index] ?? ({key: "", label: "", value: "", options: []})
                        width: (fields.width - 10) / 2
                        sourceComponent: item.options.length ? choice : entry
                        Component { id: choice; OptionBox { objectName: "param"; label: field.item.label; options: field.item.options; value: field.item.value; onChosen: id => report.setParam(field.item.key, id) } }
                        Component { id: entry; AcField { objectName: "param"; label: field.item.label; text: field.item.value; onAccepted: report.setParam(field.item.key, text) } }
                    }
                }
            }
            Hint { visible: (root.s.fields ?? []).some(f => f.options.length === 0); text: "Intro para volver a calcular." }
        }
        AcCard {
            visible: report.circuit >= 0
            width: parent.width
            title: "Formato"
            AcSegmented { objectName: "stepFormat"; small: true; model: ["Serie SVG", "PDF", "GIF", "MP4"]; controlled: true; currentIndex: root.s.format; onPicked: index => report.setStep("format", index) }
            Hint {
                text: ["Un SVG por paso (x_00.svg, x_01.svg…) con el título y la descripción del paso en los metadatos.",
                       "Una página por paso: título, descripción, regla y datos del paso, con el dibujo debajo.",
                       "Un fotograma por paso; cada uno dura lo que dura en la reproducción, redondeado a centésimas.",
                       "H.264 a 25 fps. Necesita el programa ffmpeg" + (root.s.ffmpeg ? ", que está instalado." : ", que no está instalado en este equipo.")][root.s.format]
                color: root.s.format === 3 && !root.s.ffmpeg ? Theme.warning_ink : Theme.tertiary
            }
            Row {
                visible: root.timed
                spacing: 10
                AcText { anchors.verticalCenter: parent.verticalCenter; text: "Velocidad"; font.pixelSize: 13; color: Theme.secondary }
                AcSegmented { objectName: "stepSpeed"; small: true; model: ["0,5×", "1×", "2×"]; controlled: true; currentIndex: root.s.speed; onPicked: index => report.setStep("speed", index) }
            }
            RowLayout { width: parent.width; AcText { Layout.fillWidth: true; text: "Pasos"; font.pixelSize: 13 } AcText { objectName: "stepCount"; text: root.s.count; font.weight: Font.DemiBold } }
            RowLayout { visible: root.timed; width: parent.width; AcText { Layout.fillWidth: true; text: "Duración"; font.pixelSize: 13 } AcText { objectName: "stepSeconds"; text: root.s.seconds ?? ""; font.weight: Font.DemiBold } }
            AcButton { objectName: "saveSteps"; kind: "primary"; enabled: root.s.count > 0 && (root.s.format !== 3 || root.s.ffmpeg); text: ["Exportar la serie SVG…", "Exportar PDF…", "Exportar GIF…", "Exportar MP4…"][root.s.format]; onClicked: report.saveSteps() }
        }
        AcConfirmDialog { id: again; objectName: "overwriteSteps"; title: "Ya hay ficheros con ese nombre"; acceptText: "Sobrescribir"; onAccepted: report.confirmOverwrite() }
        Connections { target: report; function onOverwrite(text) { again.message = text; again.open() } }
    }

    result: PageFlick {
        spacing: 14
        AcCard {
            visible: root.frame === null && report.circuit >= 0
            width: parent.width - 12
            AcText { objectName: "stepsError"; width: parent.width; wrapMode: Text.WordWrap; color: Theme.secondary; text: "El motor no da pasos para este modo" + (root.s.error ? ": " + root.s.error : ".") }
        }
        AcCard {
            visible: root.frame !== null
            width: parent.width - 12
            RowLayout {
                width: parent.width
                spacing: 10
                AcText { objectName: "stepTitle"; Layout.fillWidth: true; text: root.s.frame + " · " + (root.frame ? root.frame.title : ""); font.pixelSize: 15; font.weight: Font.DemiBold; wrapMode: Text.WordWrap }
                AcTag { visible: text !== ""; text: root.frame ? root.frame.rule : "" }
                AcText { text: !root.frame ? "" : root.timed ? root.frame.ms + " ms" : root.s.format === 0 ? "x_" + String(root.s.frame).padStart(2, "0") + ".svg" : "página " + (root.s.frame + 1); font.pixelSize: 12; color: Theme.tertiary }
            }
            Image {
                objectName: "bigFrame"
                width: parent.width
                height: Math.min(width * 600 / 960, 420)
                source: root.frame ? root.frame.picture : ""
                fillMode: Image.PreserveAspectFit
                smooth: true
                Accessible.role: Accessible.Graphic
                Accessible.name: root.frame ? root.frame.title + ". " + root.frame.text : ""
            }
            Hint { text: root.frame ? root.frame.text : "" }
        }
        Grid {
            id: strip
            width: parent.width - 12
            columns: Math.max(1, Math.floor((width + 10) / 180))
            spacing: 10
            Repeater {
                model: root.frames.length
                AbstractButton {
                    id: shot
                    required property int index
                    readonly property var item: root.frames[index] ?? ({})
                    readonly property bool on: root.s.frame === index
                    objectName: "frame"
                    width: (strip.width - 10 * (strip.columns - 1)) / strip.columns
                    padding: 6
                    text: index + " " + (item.title ?? "")
                    Accessible.checkable: true
                    Accessible.checked: on
                    onClicked: report.setStep("frame", index)
                    Keys.onReturnPressed: clicked()
                    contentItem: Column {
                        spacing: 4
                        Image { width: parent.width; height: width * 600 / 960; source: shot.item.picture ?? ""; sourceSize.width: 480; fillMode: Image.PreserveAspectFit }
                        AcText { width: parent.width; text: shot.text; font.pixelSize: 12; color: Theme.secondary; elide: Text.ElideRight }
                        AcText { visible: root.timed; text: (shot.item.ms ?? 0) + " ms"; font.pixelSize: 11; color: Theme.tertiary }
                    }
                    background: CardBack { radius: 10; hot: shot.on || shot.hovered; focused: shot.visualFocus || shot.on }
                }
            }
        }
    }
}
