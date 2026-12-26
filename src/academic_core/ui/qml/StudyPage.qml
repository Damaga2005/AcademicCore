// SPDX-License-Identifier: MIT
// Una pantalla de estudios: varias herramientas con sus campos y lo que sale. `panel` es el puente (`qml_study.py`) y `tag`, el prefijo de los nombres.
import QtQuick

PageFlick {
    id: root
    required property var panel
    required property string tag
    objectName: tag + "Page"
    spacing: 18
    readonly property real room: width - 14
    Component.onCompleted: root.panel.start()
    Component.onDestruction: root.panel.leave()
    Column {
        width: root.room
        spacing: 4
        AcText { width: parent.width; wrapMode: Text.WordWrap; text: root.panel.view.title; font.pixelSize: 26; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
        AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary; text: root.panel.view.about }
    }
    StudyForm { panel: root.panel; tag: root.tag; width: root.room }
    StudyResult { panel: root.panel; tag: root.tag; visible: root.panel.view.ready; width: root.room }
    MoreTools { width: root.room; area: "engineering/" + root.tag }
}
