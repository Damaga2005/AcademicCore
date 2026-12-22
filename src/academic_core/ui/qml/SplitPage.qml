// SPDX-License-Identifier: MIT
// Mandos y resultado: en dos columnas que se desplazan por separado o, en estrecho, una debajo de otra.
import QtQuick
import QtQuick.Controls.Basic

Item {
    id: root
    property bool wide: true
    property int side: 380
    property Component controls
    property Component result
    property int resultHeight: 640  // en estrecho
    Loader {
        active: root.wide
        anchors.fill: parent
        sourceComponent: Item {
            PageFlick { objectName: "controls"; width: root.side + 14; height: parent.height; Loader { width: root.side; sourceComponent: root.controls } }
            Loader { objectName: "result"; x: root.side + 22; width: parent.width - x; height: parent.height - 20; sourceComponent: root.result }
        }
    }
    Loader {
        active: !root.wide
        anchors.fill: parent
        sourceComponent: PageFlick {
            objectName: "controls"
            spacing: 18
            Loader { width: parent.width - 14; sourceComponent: root.controls }
            Loader { objectName: "result"; width: parent.width - 14; height: root.resultHeight; sourceComponent: root.result }
        }
    }
}
