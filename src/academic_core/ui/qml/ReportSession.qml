// SPDX-License-Identifier: MIT
// «Preparar la sesión»: plan, fechas, material, avisos, enlaces y ecuaciones sacados del enunciado.
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Column {
    id: root
    spacing: 8
    readonly property var s: report.session

    component Hint: AcText { width: parent.width; font.pixelSize: 12; color: Theme.tertiary; wrapMode: Text.WordWrap }
    component Part: Column {
        id: fold
        property string title
        property int count: -1
        property bool open: false
        default property alias inside: inner.data
        width: root.width
        visible: count !== 0
        spacing: 6
        Rectangle { width: parent.width; height: 1; color: Theme.hairline }
        AbstractButton {
            id: head
            width: parent.width
            text: fold.title + (fold.count > 0 ? " · " + fold.count : "")
            Accessible.checkable: true
            Accessible.checked: fold.open
            onClicked: fold.open = !fold.open
            Keys.onReturnPressed: clicked()
            contentItem: Row { spacing: 6; AcText { text: fold.open ? "▾" : "▸"; width: 12; color: Theme.tertiary } AcText { text: head.text; font.pixelSize: 13; font.weight: Font.DemiBold; font.underline: head.visualFocus } }
        }
        Column { id: inner; visible: fold.open; width: parent.width; spacing: 6 }
    }

    AcText { text: "Preparar la sesión"; font.pixelSize: 13; font.weight: Font.DemiBold; color: Theme.secondary; Accessible.role: Accessible.Heading; Accessible.name: text }
    Part {
        title: "Plan y fechas"
        open: true
        Repeater {
            model: root.s.plan ?? []
            RowLayout {
                id: block
                required property var modelData
                objectName: "planRow"
                width: root.width
                spacing: 8
                AcText { Layout.fillWidth: true; text: block.modelData.block; font.pixelSize: 12; font.italic: block.modelData.optional; color: block.modelData.optional ? Theme.tertiary : Theme.ink; wrapMode: Text.WordWrap }
                AcText { Layout.preferredWidth: 70; text: block.modelData.questions; font.pixelSize: 12; color: Theme.secondary; wrapMode: Text.WordWrap }
                AcText { Layout.preferredWidth: 46; text: block.modelData.time; font.pixelSize: 12; color: Theme.secondary }
                AcText { Layout.preferredWidth: 54; text: block.modelData.when; font.pixelSize: 12; color: Theme.tertiary }
            }
        }
        Hint { text: (root.s.total ? root.s.total + " " : "") + "Pon la fecha de cada sesión y se fechan las tareas: el estudio previo, el día antes; las fotos y vídeos, el mismo día." }
        Flow {
            width: parent.width
            spacing: 10
            Repeater {
                model: (root.s.days ?? []).length
                AcField {
                    id: day
                    required property int index
                    readonly property var item: root.s.days[index] ?? ({name: "", day: ""})
                    function keep() { if (text !== item.day) report.setSession(item.name, text) }
                    objectName: "sessionDay"
                    width: 150
                    label: item.name[0].toUpperCase() + item.name.slice(1)
                    placeholderText: "dd/mm/aaaa"
                    text: item.day
                    onAccepted: keep()
                }
            }
        }
        Repeater {
            model: root.s.tasks ?? []
            Row {
                id: task
                required property var modelData
                objectName: "sessionTask"
                spacing: 8
                AcTag { text: task.modelData.day; tone: task.modelData.dated ? "accent" : "mute" }
                AcText { width: root.width - 110; text: task.modelData.title; font.pixelSize: 12; wrapMode: Text.WordWrap }
            }
        }
        Hint { visible: (root.s.tasks ?? []).length > 0; text: "Están en las tareas del proyecto." }
    }
    Part {
        title: "Material y datasheets"
        count: (root.s.material ?? []).length
        Repeater {
            model: (root.s.material ?? []).length
            Row {
                id: thing
                required property int index
                readonly property var item: root.s.material[index] ?? ({})
                spacing: 8
                AcCheckBox { objectName: "material"; width: Math.min(implicitWidth, root.width - 60); text: thing.item.text ?? ""; checked: thing.item.on ?? false; onToggled: report.haveMaterial(thing.item.name, checked) }
                AcLink { visible: (thing.item.search ?? "") !== ""; text: "buscar"; size: 12; onClicked: report.searchDatasheet(thing.item.search) }
            }
        }
        Hint { text: "Sale de las palabras del enunciado (una lista fija de equipos y «datasheet del …»): puede faltar algo. «Buscar» abre el navegador." }
    }
    Part {
        title: "Avisos de seguridad y notas"
        count: (root.s.warnings ?? []).length
        Repeater { model: root.s.warnings ?? []; AcText { required property string modelData; objectName: "warning"; width: root.width; text: "⚠ " + modelData; textFormat: Text.PlainText; font.pixelSize: 12; color: Theme.warning_ink; wrapMode: Text.WordWrap } }
    }
    Part {
        title: "Enlaces del enunciado"
        count: (root.s.links ?? []).length
        Repeater { model: root.s.links ?? []; AcLink { required property var modelData; width: Math.min(implicitWidth, root.width); size: 12; text: modelData.text; onClicked: report.openLink(modelData.url) } }
    }
    Part {
        title: "Ecuaciones"
        count: (root.s.equations ?? []).length
        Flow {
            width: parent.width
            spacing: 6
            Repeater { model: root.s.equations ?? []; AcButton { required property var modelData; objectName: "equation"; small: true; text: "ec. (" + modelData.number + ") · pág. " + modelData.page; onClicked: report.openEquation(modelData.number) } }
        }
        Hint { text: "Se abre el PDF del enunciado en esa página: el texto de las fórmulas no se puede sacar bien del PDF." }
    }
}
