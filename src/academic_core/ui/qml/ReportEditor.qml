// SPDX-License-Identifier: MIT
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

SplitPage {
    id: root
    objectName: "reportEditor"

    controls: Column {
        spacing: 18
        AcCard {
            width: parent.width
            OptionBox { objectName: "reportProject"; width: parent.width; label: "Proyecto"; options: report.projects; value: report.projectId; onChosen: id => report.chooseProject(id) }
        }
        ReportStatement { width: parent.width }
        ReportDesign { width: parent.width }
        FoldCard { objectName: "styleCard"; width: parent.width; heading: "Personalizar diseño" + (report.design.changed ? " · modificado" : ""); Loader { width: parent.width; active: parent.visible; source: "ReportStyle.qml" } }
        FoldCard { objectName: "metaCard"; width: parent.width; heading: "Portada, cabecera y pie"; Loader { width: parent.width; active: parent.visible; source: "ReportMeta.qml" } }
        ReportContent { width: parent.width }
    }
    result: ReportPreview {}
}
