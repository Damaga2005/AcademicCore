// SPDX-License-Identifier: MIT
// UI-14: el proyecto abierto. Cada pestaña es una ruta. Datos de `board` (qml_projects.py).
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

PageFlick {
    id: root
    readonly property string tab: nav.current.startsWith("projects/") ? (nav.current.split("/")[1] ?? "") : ""
    readonly property int tabIndex: board.tabs.findIndex(t => t.id === tab)
    readonly property var info: board.info
    onTabChanged: contentY = 0

    Component.onCompleted: board.load()

    AcToast { id: toast }
    Connections { target: board; function onSaid(text) { toast.show(text) } }

    Item {
        objectName: "noProject"
        visible: !board.ready
        width: parent.width
        height: visible ? 200 : 0
        Column {
            anchors.centerIn: parent
            spacing: 12
            AcText { anchors.horizontalCenter: parent.horizontalCenter; text: board.errorMessage !== "" ? board.errorMessage : "No hay ningún proyecto abierto"; font.weight: Font.DemiBold }
            AcButton { anchors.horizontalCenter: parent.horizontalCenter; text: "Elegir un proyecto"; kind: "primary"; onClicked: nav.go("projects") }
        }
    }

    // franja de color, o la portada con el icono encima
    Item {
        visible: board.ready
        width: parent.width
        height: root.info.cover ? 180 : 20
        Rectangle { objectName: "band"; visible: !root.info.cover; width: parent.width; height: 6; radius: 3; color: Theme.series[root.info.color ?? 0] }
        Rectangle {
            visible: !!root.info.cover
            width: parent.width; height: 150; radius: 14
            color: Theme.card
            border.color: Theme.hairline
            Image {
                objectName: "cover"
                anchors.fill: parent; anchors.margins: 1
                source: root.info.cover ?? ""
                fillMode: Image.PreserveAspectCrop
                sourceSize: Qt.size(1600, 1200)
                Accessible.role: Accessible.Graphic
                Accessible.name: "Portada del proyecto"
            }
            Rectangle {
                visible: !!root.info.icon
                x: 18; y: 112; width: 56; height: 56; radius: 12
                color: Theme.card
                border.color: Theme.hairline
                AcText { anchors.centerIn: parent; text: root.info.icon ?? ""; font.pixelSize: 34 }
            }
        }
    }

    GridLayout {
        visible: board.ready
        width: parent.width
        columns: root.width >= 860 ? 2 : 1
        rowSpacing: 10; columnSpacing: 24
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 4
            AcText { objectName: "projectTitle"; Layout.fillWidth: true; text: (root.info.icon ? root.info.icon + " " : "") + (root.info.title ?? ""); font.pixelSize: 26; font.weight: Font.Bold; wrapMode: Text.WordWrap; Accessible.role: Accessible.Heading; Accessible.name: root.info.title ?? "" }
            Flow {
                Layout.fillWidth: true
                spacing: 8
                AcLink { topPadding: 3; text: root.info.subject ?? ""; onClicked: nav.openSubject(root.info.subjectId) }
                AcPill { id: pill; text: root.info.stateLabel ?? ""; tone: root.info.tone ?? "mute" }
                AcText { objectName: "projectLine"; width: Math.min(implicitWidth, parent.width); height: Math.max(pill.height, implicitHeight); verticalAlignment: Text.AlignVCenter; text: root.info.line ?? ""; font.pixelSize: 13; color: Theme.secondary; wrapMode: Text.WordWrap }
            }
        }
        Flow {
            Layout.preferredWidth: back.width + report.width + pack.width + 16
            Layout.maximumWidth: root.width
            Layout.alignment: root.width >= 860 ? Qt.AlignRight | Qt.AlignBottom : Qt.AlignLeft
            spacing: 8
            AcButton { id: back; text: "‹ Proyectos"; onClicked: nav.go("projects") }
            AcButton { id: report; objectName: "projectReport"; text: "Informe"; onClicked: nav.go("reports") }
            AcButton { id: pack; objectName: "exportProject"; text: "Exportar proyecto"; kind: "primary"; onClicked: board.export() }
        }
    }
    Item { width: 1; height: 12 }

    Flickable {
        visible: board.ready
        width: parent.width
        height: bar.implicitHeight
        contentWidth: Math.max(width, bar.implicitWidth)
        contentX: Math.max(0, Math.min(contentWidth - width, (contentWidth / Math.max(1, board.tabs.length)) * (root.tabIndex - 0.5)))
        boundsBehavior: Flickable.StopAtBounds
        clip: true
        AcTabs {
            id: bar
            objectName: "projectTabs"
            width: parent.width
            model: board.tabs.map(t => t.name)
            controlled: true
            currentIndex: root.tabIndex
            onPicked: index => nav.go("projects/" + board.tabs[index].id)
        }
    }
    Item { width: 1; height: 18 }

    AcText { visible: board.ready && root.tabIndex < 0; text: "Esta pestaña está escondida. Se vuelve a enseñar en Personalizar."; color: Theme.secondary }
    Loader {
        objectName: "projectPage"
        width: parent.width
        active: board.ready && root.tabIndex >= 0
        source: ({summary: "ProjectSummary.qml", tasks: "ProjectTasks.qml", check: "ProjectCheck.qml", files: "ProjectFiles.qml",
                  circuits: "ProjectCircuits.qml", items: "ProjectItems.qml", edit: "ProjectEdit.qml"})[root.tab] ?? ""
    }
}
