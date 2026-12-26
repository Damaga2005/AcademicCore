// SPDX-License-Identifier: MIT
// Rejilla de horas de un día o una semana (V.calendar de la maqueta: 40 px por hora).
import QtQuick
import QtQuick.Controls.Basic

Flickable {
    id: root
    signal picked(var item)
    readonly property int hourHeight: 40
    readonly property int gutter: 52
    readonly property int first: agenda.hours[0]
    readonly property int count: agenda.hours[1] - agenda.hours[0]
    readonly property var days: agenda.days
    readonly property real dayWidth: (contentWidth - gutter) / Math.max(1, days.length)
    // en estrecho la semana se desplaza de lado
    contentWidth: Math.max(width, days.length > 1 ? 600 : 0)
    contentHeight: body.implicitHeight
    implicitHeight: contentHeight
    boundsBehavior: Flickable.StopAtBounds
    clip: contentWidth > width
    ScrollBar.horizontal: ScrollBar {}

    /// lo de «todo el día»: motivo sin clase, entregas y tareas sin hora
    component AllDay: AbstractButton {
        id: chip
        required property var modelData
        readonly property bool reason: modelData.id === ""
        width: parent.width
        padding: 3; leftPadding: 8; rightPadding: 6
        enabled: !reason
        text: modelData.text
        Accessible.name: reason ? text + ", " + modelData.title : modelData.label + ": " + text + (modelData.subjectName ? ", " + modelData.subjectName : "")
        onClicked: root.picked(modelData)
        Keys.onReturnPressed: clicked()
        ToolTip.visible: hovered && label.truncated
        ToolTip.delay: 400
        ToolTip.text: text
        contentItem: AcText { id: label; text: (chip.modelData.family === "examen" ? "★ " : "") + chip.text; font.pixelSize: 11; elide: Text.ElideRight; font.strikeout: chip.modelData.state === "hecha"
            font.weight: chip.reason || chip.modelData.family === "examen" ? Font.DemiBold : Font.Normal
            color: chip.reason ? (chip.modelData.tone === "ok" ? Theme.success_ink : Theme.error_ink) : chip.modelData.state === "hecha" ? Theme.tertiary : Theme.ink }
        background: Rectangle {
            radius: 6
            color: chip.reason ? (chip.modelData.tone === "ok" ? Theme.success_bg : Theme.error_bg) : Theme.series[chip.modelData.series]
            Rectangle { visible: !chip.reason; anchors.fill: parent; anchors.leftMargin: 3; radius: 6; color: Theme.card
                Rectangle { anchors.fill: parent; radius: 6; color: Theme.series[chip.modelData.series ?? 0]; opacity: Theme.contrast === "high" ? 0 : 0.13 } }
            Rectangle { anchors.fill: parent; radius: 6; color: "transparent"; border.width: chip.visualFocus ? 2 : chip.hovered ? 1 : 0; border.color: Theme.accent }
        }
    }

    /// una clase o una actividad con hora
    component Block: AbstractButton {
        id: block
        required property var modelData
        readonly property bool given: modelData.state === "si" || modelData.state === "hecha"
        readonly property color ink: Theme.series[modelData.series]
        readonly property bool solid: modelData.source === "class"
        objectName: "calendarBlock"
        x: 4 + modelData.x * (parent.width - 6)
        width: Math.max(12, modelData.width * (parent.width - 6) - 2)
        y: (modelData.from / 60 - root.first) * root.hourHeight + 2
        height: Math.max(18, (modelData.to - modelData.from) / 60 * root.hourHeight - 4)
        topPadding: 4; bottomPadding: 2; leftPadding: given ? 9 : 6; rightPadding: 5
        text: modelData.title
        Accessible.name: modelData.title + ", " + modelData.label + ", " + modelData.time + (modelData.room ? ", " + modelData.room : "")
                         + (modelData.state === "anulada" ? ", anulada" : modelData.state === "otro_tipo" ? ", solo días " + modelData.tag : "") + (modelData.clash ? ", se solapa" : "")
        onClicked: root.picked(modelData)
        Keys.onReturnPressed: clicked()
        HoverHandler { cursorShape: Qt.PointingHandCursor }
        ToolTip.visible: hovered
        ToolTip.delay: 600
        ToolTip.text: Accessible.name
        contentItem: Column {
            clip: true
            Row {
                width: parent.width
                spacing: 4
                AcText { width: parent.width - (tag.visible ? tag.width + 4 : 0); font.pixelSize: 11; font.weight: block.given ? Font.DemiBold : Font.Normal; font.strikeout: block.modelData.state === "anulada" || block.modelData.state === "hecha"
                    text: (block.modelData.clash ? "⚠\u00a0" : "") + (block.modelData.family === "examen" ? "★ " : "") + (block.modelData.state === "otro_tipo" ? "Día " + block.modelData.tag + "\n" : "") + block.text
                    color: block.given ? Theme.ink : Theme.tertiary; wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight }
                AcTag { id: tag; text: block.given ? block.modelData.tag : ""; tone: text === "A" ? "warn" : "accent" }
            }
            AcText { visible: block.given; width: parent.width; text: block.modelData.note; font.pixelSize: 11; color: Theme.secondary; elide: Text.ElideRight }
            AcText { visible: block.given && block.solid; width: parent.width; text: block.modelData.time; font.pixelSize: 11; color: Theme.tertiary; elide: Text.ElideRight }
        }
        background: Item {
            // clase: relleno suave con banda; actividad: borde entero; la que no se da: discontinuo
            Rectangle { visible: block.given && block.solid; anchors.fill: parent; radius: 8; color: block.ink
                Rectangle { anchors.fill: parent; anchors.leftMargin: 3; radius: 7; color: Theme.card
                    border.width: Theme.contrast === "high" ? 1 : 0; border.color: block.ink
                    Rectangle { anchors.fill: parent; radius: 7; color: block.ink; opacity: Theme.contrast === "high" ? 0 : 0.12 } } }
            Rectangle { visible: block.given && !block.solid; anchors.fill: parent; radius: 8; color: Theme.card; border.width: 1.5; border.color: block.modelData.clash ? Theme.warning_ink : block.ink }
            Canvas {
                visible: !block.given
                anchors.fill: parent
                readonly property color line: block.ink
                readonly property color fill: Theme.card
                onLineChanged: requestPaint()
                onFillChanged: requestPaint()
                onPaint: {
                    var c = getContext("2d")
                    c.reset()
                    c.globalAlpha = 0.65
                    c.fillStyle = fill
                    c.strokeStyle = line
                    c.setLineDash([4, 3])
                    c.roundedRect(1, 1, width - 2, height - 2, 8, 8)
                    c.fill()
                    c.stroke()
                }
            }
            Rectangle { anchors.fill: parent; radius: 8; color: "transparent"; border.width: block.visualFocus ? 2 : block.hovered ? 1 : 0; border.color: Theme.accent }
        }
    }

    component Rule: Rectangle { color: Theme.hairline; width: root.contentWidth; height: 1 }

    Column {
        id: body
        width: root.contentWidth
        Row {
            leftPadding: root.gutter
            bottomPadding: 6
            Repeater {
                model: root.days
                Column {
                    id: head
                    required property var modelData
                    readonly property bool holiday: modelData.kind === "festivo"
                    width: root.dayWidth
                    leftPadding: 6
                    AcText { text: head.modelData.name.toUpperCase(); font.pixelSize: 11; font.weight: Font.DemiBold; color: head.holiday ? Theme.error_ink : Theme.tertiary }
                    Row {
                        spacing: 6
                        Rectangle {
                            readonly property bool on: head.modelData.today
                            width: on ? Math.max(28, number.implicitWidth + 12) : number.implicitWidth; height: 28; radius: 14
                            color: on ? Theme.accent : "transparent"
                            AcText { id: number; anchors.centerIn: parent; text: head.modelData.number; font.pixelSize: parent.on ? 16 : 20; font.weight: Font.DemiBold; color: parent.on ? Theme.accent_ink : head.holiday ? Theme.error_ink : Theme.ink }
                        }
                        AcTag { anchors.verticalCenter: parent.verticalCenter; text: head.holiday ? "" : head.modelData.tag.text; tone: head.modelData.tag.tone }
                    }
                    AcText { width: parent.width - 10; height: 15; text: head.modelData.holiday || head.modelData.follows; font.pixelSize: 11; font.weight: Font.DemiBold; elide: Text.ElideRight
                        color: head.holiday ? Theme.error_ink : Theme.secondary }
                }
            }
        }
        Rule {}
        Row {
            AcText { width: root.gutter; topPadding: 6; text: "todo el día"; font.pixelSize: 10; color: Theme.tertiary }
            Repeater {
                model: root.days
                Item {
                    id: allDay
                    required property var modelData
                    objectName: "allDay"
                    width: root.dayWidth
                    height: Math.max(34, ...root.days.map(d => d.allday.length * 24 + 8))
                    Rectangle { width: 1; height: parent.height; color: Theme.hairline }
                    Column {
                        x: 5; y: 4
                        width: parent.width - 9
                        spacing: 3
                        Repeater { model: allDay.modelData.allday; AllDay {} }
                    }
                }
            }
        }
        Rule {}
        Row {
            Item {
                width: root.gutter; height: root.count * root.hourHeight
                Repeater {
                    model: root.count
                    AcText { required property int index; y: index * root.hourHeight - (index ? 7 : 0); width: root.gutter - 8; horizontalAlignment: Text.AlignRight; text: (root.first + index) + ":00"; font.pixelSize: 10; color: Theme.tertiary }
                }
            }
            Repeater {
                model: root.days
                Item {
                    id: day
                    required property var modelData
                    width: root.dayWidth; height: root.count * root.hourHeight
                    Rectangle { anchors.fill: parent; visible: day.modelData.weekend && day.modelData.kind === ""; color: Theme.card_header }
                    Rectangle { anchors.fill: parent; visible: day.modelData.kind === "examenes"; color: Theme.error_bg; opacity: 0.45 }
                    Canvas {  // rayado de los días sin clase
                        anchors.fill: parent
                        visible: day.modelData.kind === "festivo" || day.modelData.kind === "no_lectivo"
                        readonly property color line: day.modelData.kind === "festivo" ? Theme.error_bg : Theme.success_bg
                        onLineChanged: requestPaint()
                        onPaint: {
                            var c = getContext("2d")
                            c.reset()
                            c.strokeStyle = line
                            c.lineWidth = 6
                            for (var x = -height; x < width; x += 17) { c.moveTo(x, height); c.lineTo(x + height, 0) }
                            c.stroke()
                        }
                    }
                    Repeater { model: root.count; Rectangle { required property int index; y: (index + 1) * root.hourHeight - 1; width: day.width; height: 1; color: Theme.hairline; opacity: 0.6 } }
                    Rectangle { width: 1; height: parent.height; color: Theme.hairline }
                    Repeater { model: day.modelData.timed; Block {} }
                }
            }
        }
    }
}
