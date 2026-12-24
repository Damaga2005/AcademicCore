// SPDX-License-Identifier: MIT
// «Documentos»: los apuntes e informes escritos en la app. Datos de `desk` (qml_documents.py).
import QtQuick

Item {
    id: root
    Component.onCompleted: desk.load()
    Component.onDestruction: desk.flush()
    AcToast { id: toast }
    Connections { target: desk; function onSaid(text) { toast.duration = Math.max(2500, text.length * 60); toast.show(text) } }
    Loader {
        objectName: "documentsPage"
        anchors.fill: parent
        source: desk.opened ? "DocumentEditor.qml" : "DocumentList.qml"
    }
}
