// SPDX-License-Identifier: MIT
// Hacerla a mano: la tabla, los mintérminos, los grupos del mapa y la expresión, y se corrige lo que se haya contestado.
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

GridLayout {
    id: root
    objectName: "logicHand"
    readonly property var h: logictable.hand
    columns: width >= 940 ? 2 : 1
    columnSpacing: 18; rowSpacing: 18
    component Words: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary }
    component Head: AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 15; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
    AcCard {
        id: sheet
        Layout.fillWidth: true; Layout.preferredWidth: 5; Layout.alignment: Qt.AlignTop
        readonly property real inside: width - 2 * Theme.card_x
        Head { width: sheet.inside; text: "1. Rellena la tabla" }
        AcText { objectName: "handTask"; width: sheet.inside; wrapMode: Text.WordWrap; font.pixelSize: 19; text: (root.h.task.includes("=") ? "" : root.h.name + " = ") + root.h.task }
        Flow {
            width: sheet.inside
            spacing: 8
            AcSegmented { objectName: "handLevel"; small: true; controlled: true; model: root.h.levels.map(l => l.text); currentIndex: root.h.levels.findIndex(l => l.id === root.h.level); onPicked: i => logictable.level(root.h.levels[i].id) }
            AcButton { objectName: "handNext"; small: true; text: "Otro ejercicio"; onClicked: logictable.another() }
        }
        Column {
            width: sheet.inside
            Row {
                height: 26
                MonoText { width: 34; text: "fila"; color: Theme.tertiary; font.pixelSize: 11 }
                Repeater { model: root.h.names; MonoText { required property string modelData; width: 32; horizontalAlignment: Text.AlignHCenter; text: modelData; font.pixelSize: 13; font.bold: true } }
                MonoText { width: 52; horizontalAlignment: Text.AlignHCenter; text: root.h.name; font.pixelSize: 13; font.bold: true }
            }
            Repeater {
                model: root.h.rows.length
                Row {
                    id: line
                    required property int index
                    readonly property var r: root.h.rows[index] ?? ({ bits: "", mine: "", free: false, mark: "", right: "" })
                    height: 27
                    MonoText { width: 34; height: 27; verticalAlignment: Text.AlignVCenter; text: line.index; color: Theme.tertiary; font.pixelSize: 11 }
                    Repeater { model: line.r.bits.split(""); MonoText { required property string modelData; width: 32; height: 27; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter; text: modelData; font.pixelSize: 13; color: modelData === "1" ? Theme.ink : Theme.tertiary } }
                    AbstractButton {
                        id: bit
                        objectName: "handBit:" + line.index
                        width: 52; height: 27
                        Accessible.name: "Salida en la fila " + line.index + ": " + (line.r.mine || "sin rellenar") + (line.r.mark === "bad" ? ", mal" : line.r.mark === "ok" ? ", bien" : "")
                        onClicked: logictable.put(line.index)
                        Keys.onReturnPressed: clicked()
                        HoverHandler { cursorShape: Qt.PointingHandCursor }
                        background: Rectangle { color: line.r.mark === "ok" ? Theme.success_bg : line.r.mark === "bad" ? Theme.error_bg : bit.hovered ? Theme.accent_soft : Theme.ground; border.width: bit.visualFocus ? 2 : 1; border.color: bit.visualFocus ? Theme.accent : Theme.card }
                        contentItem: MonoText { horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter; text: line.r.mine || "·"; font.pixelSize: 14; font.bold: line.r.mine === "1" }
                    }
                    AcText { height: 27; leftPadding: 10; verticalAlignment: Text.AlignVCenter; font.pixelSize: 12; color: line.r.mark === "ok" ? Theme.success_ink : Theme.error_ink; text: line.r.mark === "ok" ? "✓" : line.r.mark === "bad" ? "✗ es " + line.r.right : "" }
                }
            }
        }
        Words { width: sheet.inside; font.pixelSize: 12; text: "Pulsa la salida: vacía, 0 o 1." + (root.h.rows.some(r => r.free) ? " En las filas de d(…) da igual lo que pongas." : "") }
    }
    Column {
        id: side
        Layout.fillWidth: true; Layout.preferredWidth: 7; Layout.alignment: Qt.AlignTop
        spacing: 18
        AcCard {
            id: map
            visible: !!root.h.chart.maps
            width: side.width
            readonly property real inside: width - 2 * Theme.card_x
            Head { width: map.inside; text: "2. Haz los grupos en el mapa" }
            Words { width: map.inside; text: "El mapa se rellena con tu tabla. Marca las celdas de un grupo y pulsa «Cerrar grupo». Agrupa unos." }
            LogicMap { objectName: "handMap"; width: map.inside; chart: root.h.chart; outlines: root.h.outlines; picked: root.h.picked; word: "Celda"; onTapped: m => logictable.pick(m) }
            Flow {
                width: map.inside
                spacing: 8
                AcButton { objectName: "handClose"; small: true; text: "Cerrar grupo"; enabled: root.h.picked.length > 0; onClicked: logictable.close() }
                Repeater { model: root.h.groups; ToggleChip { required property string modelData; required property int index; objectName: "handDrop:" + index; limit: map.inside; text: "Grupo " + (index + 1) + ": " + modelData + "  ✕"; Accessible.name: "Quitar el grupo " + (index + 1); onClicked: logictable.drop(index) } }
            }
        }
        AcCard {
            id: write
            width: side.width
            readonly property real inside: width - 2 * Theme.card_x
            Head { width: write.inside; text: root.h.chart.maps ? "3. Escribe la mínima" : "2. Escribe la mínima" }
            LiveField { id: sums; objectName: "handSum"; width: write.inside; label: "Mintérminos: las filas que valen 1"; value: root.h.sum; placeholderText: "por ejemplo 3, 5, 6, 7" }
            LiveField { id: expr; objectName: "handExpr"; width: write.inside; label: "Tu expresión mínima"; value: root.h.expr; placeholderText: "por ejemplo A·B + A·C + B·C" }
            Flow {
                width: write.inside
                spacing: 8
                AcButton { objectName: "handMark"; kind: "primary"; text: "Corregir"; onClicked: logictable.mark(sums.text, expr.text) }
                AcButton { objectName: "handShow"; text: root.h.shown ? "Esconder la solución" : "Ver la solución"; onClicked: logictable.reveal(!root.h.shown) }
            }
            Repeater {
                model: root.h.marks
                AcText { required property var modelData; objectName: "handSaid"; width: write.inside; wrapMode: Text.WordWrap; font.pixelSize: 14; text: (modelData.level === "ok" ? "✓ " : modelData.level === "warn" ? "≈ " : "✗ ") + modelData.text; color: modelData.level === "ok" ? Theme.success_ink : modelData.level === "warn" ? Theme.warning_ink : Theme.error_ink; Accessible.role: Accessible.AlertMessage; Accessible.name: text }
            }
            Repeater { model: root.h.solution; AcText { required property string modelData; objectName: "handSolution"; width: write.inside; wrapMode: Text.WordWrap; font.pixelSize: 16; text: modelData } }
            Words { width: write.inside; font.pixelSize: 12; text: "Se corrige lo que hayas contestado. Los ejercicios se inventan aquí: no son de ningún examen." }
        }
    }
}
