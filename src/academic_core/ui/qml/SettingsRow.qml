// SPDX-License-Identifier: MIT
// Un ajuste: nombre y explicación a la izquierda, el control a la derecha; en estrecho, debajo.
import QtQuick
import QtQuick.Layouts

Item {
    id: root
    property string title
    property string note
    property string error
    property bool small: false  // el control cabe siempre al lado
    property alias extra: more.data  // debajo de la explicación
    default property alias control: side.data
    readonly property bool wide: small || width >= 560
    width: parent ? parent.width : 0
    implicitHeight: line.implicitHeight + 28 - 2 * Theme.row_cut
    height: visible ? implicitHeight : 0
    Rectangle { visible: root.y > 0; width: parent.width; height: 1; color: Theme.hairline }
    GridLayout {
        id: line
        x: 18
        y: 14 - Theme.row_cut
        width: parent.width - 36
        columns: root.wide ? 2 : 1
        columnSpacing: 16; rowSpacing: 10
        Column {
            Layout.fillWidth: true
            spacing: 1
            AcText { width: parent.width; text: root.title; font.weight: Font.Medium; wrapMode: Text.WordWrap }
            AcText { visible: root.note !== ""; width: parent.width; text: root.note; font.pixelSize: 12; color: Theme.tertiary; wrapMode: Text.WrapAtWordBoundaryOrAnywhere }
            Column { id: more; width: parent.width }
            AcText { objectName: "rowError"; visible: root.error !== ""; width: parent.width; topPadding: 3; text: root.error; font.pixelSize: 12; color: Theme.error_ink; wrapMode: Text.WordWrap; Accessible.role: Accessible.AlertMessage; Accessible.name: text }
        }
        Item {
            id: side
            Layout.alignment: root.wide ? Qt.AlignRight | Qt.AlignVCenter : Qt.AlignLeft
            Layout.maximumWidth: line.width
            implicitWidth: childrenRect.width
            implicitHeight: childrenRect.height
        }
    }
}
