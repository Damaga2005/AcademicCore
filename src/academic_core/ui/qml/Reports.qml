// SPDX-License-Identifier: MIT
// UI-15: informes y exportación. Datos de `report` (qml_reports.py); medidas de la maqueta (nxInfView, V.reports).
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Item {
    id: root
    readonly property bool wide: width >= 900   // dos columnas, cada una con su desplazamiento
    readonly property string page: ["ReportEditor.qml", "ReportSteps.qml", "ReportNetlist.qml"][report.kind]

    Component.onCompleted: report.load()
    Component.onDestruction: report.flush()

    AcToast { id: toast }
    Connections { target: report; function onSaid(text) { toast.duration = Math.max(2500, text.length * 60); toast.show(text) } }

    Column {
        id: head
        width: parent.width
        spacing: 14
        GridLayout {
            width: parent.width
            columns: root.wide ? 2 : 1
            rowSpacing: 10; columnSpacing: 24
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 2
                AcText { Layout.fillWidth: true; text: "Informes y exportación"; font.pixelSize: 26; font.weight: Font.Bold; wrapMode: Text.WordWrap; Accessible.role: Accessible.Heading; Accessible.name: text }
                AcText { Layout.fillWidth: true; Layout.maximumWidth: 720; text: "Saca lo que has hecho a un fichero: el informe de la práctica con tu diseño, el paso a paso del circuito o el netlist con la lista de materiales."; color: Theme.secondary; wrapMode: Text.WordWrap }
            }
            Flow {
                visible: report.ready
                Layout.fillWidth: !root.wide
                Layout.maximumWidth: root.wide ? 460 : -1
                Layout.preferredWidth: root.wide ? back.width + (html.visible ? html.implicitWidth + pdf.implicitWidth + 16 : 0) : -1
                Layout.alignment: root.wide ? Qt.AlignRight | Qt.AlignBottom : Qt.AlignLeft
                spacing: 8
                AcButton { id: back; objectName: "backToProject"; width: Math.min(implicitWidth, 200); text: "‹ " + report.projectName; onClicked: report.openProject() }
                AcButton { id: html; objectName: "saveHtml"; visible: report.kind === 0; text: "Descargar HTML"; onClicked: report.saveHtml() }
                AcButton { id: pdf; objectName: "savePdf"; visible: report.kind === 0; text: "Guardar PDF"; kind: "primary"; onClicked: report.savePdf() }
            }
        }
        AcSegmented { objectName: "kinds"; room: root.width; visible: report.ready; model: root.width < 520 ? ["Informe", "Paso a paso", "Netlist y materiales"] : ["Informe de práctica", "Paso a paso", "Netlist y materiales"]; controlled: true; small: root.width < 520; currentIndex: report.kind; onPicked: index => report.setKind(index) }
    }

    Column {
        objectName: "noProjects"
        visible: !report.ready
        anchors.centerIn: parent
        spacing: 12
        AcText { anchors.horizontalCenter: parent.horizontalCenter; width: Math.min(implicitWidth, root.width); horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap; text: report.errorMessage !== "" ? report.errorMessage : "Un informe es de un proyecto, y aún no hay ninguno"; font.weight: Font.DemiBold }
        AcButton { anchors.horizontalCenter: parent.horizontalCenter; text: "Ir a Proyectos"; kind: "primary"; onClicked: nav.go("projects") }
    }

    // ancho: a la izquierda los mandos y a la derecha el resultado, siempre a la vista
    Loader {
        objectName: "reportPage"
        anchors { left: parent.left; right: parent.right; top: head.bottom; bottom: parent.bottom; topMargin: 16 }
        active: report.ready
        source: root.page
        onLoaded: item.wide = Qt.binding(() => root.wide)
    }
}
