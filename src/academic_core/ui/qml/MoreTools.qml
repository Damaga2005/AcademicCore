// SPDX-License-Identifier: MIT
// «Más cálculos», al pie de un laboratorio: todas las funciones del motor que son suyas, con buscador y un formulario hecho solo. `area` es su ruta.
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Column {
    id: root
    required property string area
    property bool open: false
    property bool fixed: false     // sin plegar: es lo único de la página
    property string wanted: ""
    signal summoned                // la han pedido desde fuera: la página la enseña
    objectName: "moreTools"
    spacing: 14
    function reach(item) {         // la página que lo lleva, hasta ahí
        for (var p = root.parent; p && p.contentY === undefined; p = p.parent) {}
        if (p) down.go(p, item)
    }
    Timer {                        // y sigue ahí mientras lo de arriba termina de calcularse y crece; si se mueve la página a mano, la deja
        id: down
        property var page
        property var item
        property int left: 0
        property real last: -1
        interval: 60
        repeat: true
        function go(p, i) { page = p; item = i; left = 40; last = -1; restart() }
        onTriggered: {
            if (!page || !item || --left < 0 || page.moving || last >= 0 && Math.abs(page.contentY - last) > 1) { stop(); return }
            page.contentY = last = Math.max(0, Math.min(page.contentHeight - page.height, item.mapToItem(page.contentItem, 0, 0).y - 8))
        }
    }
    function ask(tool) { root.wanted = tool; root.summoned(); if (!root.fixed) root.open = true; if (body.item) body.item.take() }
    Connections { target: nav; function onEngineAsked(route, tool) { if (route === root.area) root.ask(tool) } }
    AcCard {
        visible: !root.fixed
        width: parent.width
        AbstractButton {
            id: head
            objectName: "moreToolsHead"
            width: parent.width
            text: "Más cálculos"
            Accessible.name: text + ": todas las funciones del motor de esta parte"
            Accessible.checkable: true
            Accessible.checked: root.open
            onClicked: root.open = !root.open
            Keys.onReturnPressed: clicked()
            HoverHandler { cursorShape: Qt.PointingHandCursor }
            contentItem: Item {
                implicitHeight: title.implicitHeight + about.implicitHeight + 3
                AcText { id: title; width: parent.width - 20; text: head.text; font.pixelSize: 17; font.weight: Font.DemiBold; elide: Text.ElideRight }
                AcText { id: about; anchors.top: title.bottom; anchors.topMargin: 3; width: parent.width - 20; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary; text: "Todas las funciones del motor de esta parte, una a una, también las que no salen arriba." }
                AcText { anchors.right: parent.right; text: root.open ? "▴" : "▾"; color: Theme.tertiary }
            }
            background: Rectangle { anchors.fill: parent; anchors.margins: -4; radius: 6; color: "transparent"; border.width: head.visualFocus ? 2 : 0; border.color: Theme.accent }
        }
    }
    Loader {
        id: body
        active: root.open || root.fixed
        visible: active
        width: parent.width
        sourceComponent: Column {
            id: inner
            spacing: 14
            function take() { if (root.wanted === "") return; const tool = root.wanted; root.wanted = ""; engine.pick(tool); root.reach(tools) }
            Component.onCompleted: { engine.start(root.area); take() }
            Component.onDestruction: engine.leave()
            AcText { objectName: "engineAbout"; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary; text: Number(engine.catalog.count).toLocaleString(Qt.locale("es_ES"), "f", 0) + " funciones y objetos de " + engine.catalog.title.replace("los cálculos de ", "") + ". Muchas llevan el nombre que tienen dentro del motor. Si una pide un objeto, créalo, guárdalo y elígelo." }
            SimPick { label: "Parte"; key: "enginePart"; field: Math.min(420, inner.width - 50); rows: engine.place.modules; current: engine.place.module; onPicked: id => engine.enter(id) }
            AcText { objectName: "engineFound"; visible: engine.catalog.query !== "" && engine.catalog.found > engine.catalog.shown; text: "Hay " + engine.catalog.found + "; se ven las " + engine.catalog.shown + " que mejor encajan. Escribe algo más para afinar."; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.secondary }
            GridLayout {
                id: tools
                width: parent.width
                readonly property bool wide: width >= 860
                columns: wide ? 2 : 1
                columnSpacing: 18; rowSpacing: 18
                ToolList { source: engine; Layout.alignment: Qt.AlignTop; Layout.fillWidth: !parent.wide; Layout.preferredWidth: parent.wide ? 300 : -1; most: parent.wide ? 640 : 230; onChosen: if (!parent.wide) root.reach(tool) }
                ColumnLayout {
                    Layout.alignment: Qt.AlignTop
                    Layout.fillWidth: true
                    spacing: 14
                    AcCard {
                        objectName: "engineSaved"
                        visible: engine.saved.length > 0
                        Layout.fillWidth: true
                        AcText { text: "Guardados"; font.pixelSize: 12; font.weight: Font.DemiBold; color: Theme.tertiary; Accessible.role: Accessible.Heading; Accessible.name: text }
                        Flow {
                            width: parent.width
                            spacing: 6
                            Repeater { model: engine.saved; AcButton { required property var modelData; objectName: "saved:" + modelData.id; width: Math.min(implicitWidth, parent.width); small: true; text: modelData.text + "  ✕"; Accessible.name: "Quitar " + modelData.text + ", de " + modelData.from; onClicked: engine.forget(modelData.id) } }
                        }
                        AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.secondary; text: "En un campo escribe #1 para usar el resultado 1, o #1.campo para una parte suya. Sirven en todos los laboratorios y se olvidan al cerrar la app." }
                    }
                    Repeater {
                        model: engine.missing
                        AcCard {
                            id: need
                            required property var modelData
                            objectName: "engineNeed"
                            Layout.fillWidth: true
                            AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; text: "«" + need.modelData.name + "» es un objeto «" + need.modelData.kind + "»" + (need.modelData.makers.length ? ". Créalo con una de estas, guárdalo y vuelve:" : " que sale de otras funciones del motor.") }
                            Flow {
                                width: parent.width
                                spacing: 6
                                Repeater { model: need.modelData.makers; AcButton { required property var modelData; objectName: "maker"; width: Math.min(implicitWidth, parent.width); small: true; text: modelData.text + " →"; onClicked: engine.pick(modelData.id) } }
                            }
                        }
                    }
                    ToolForm { id: tool; source: engine; objectName: "engineTool"; Layout.fillWidth: true }
                }
            }
        }
    }
}
