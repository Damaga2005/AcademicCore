// SPDX-License-Identifier: MIT
// Prueba de AcFolderCard con 0, 1 y 4 archivos. No es una pantalla de la app: la abre tools/qml_folder_preview.py.
import QtQuick

Rectangle {
    color: Theme.ground
    Row {
        anchors.centerIn: parent
        spacing: 64
        Repeater {
            model: folders
            AcFolderCard {
                required property var modelData
                objectName: "folder"
                text: modelData.name; note: modelData.note; sheets: modelData.sheets
            }
        }
    }
}
