// SPDX-License-Identifier: MIT
// UI-21: barra lateral, columna de secciones, barra superior, migas e historial.
import QtQuick
import QtQuick.Controls.Basic

Rectangle {
    id: shell
    default property alias content: page.data
    property bool sectionsOpen: true
    property bool drawerOpen: false
    readonly property bool narrow: width < 900
    onNarrowChanged: if (!narrow) drawerOpen = false
    color: Theme.ground

    Shortcut { sequence: "Ctrl+K"; onActivated: nav.searchRequested() }
    Shortcut { sequence: "Ctrl+,"; onActivated: nav.go("settings") }
    Shortcut { sequences: [StandardKey.Back]; onActivated: nav.back() }
    Shortcut { sequences: [StandardKey.Forward]; onActivated: nav.forward() }
    Shortcut { sequence: "Escape"; enabled: shell.drawerOpen; onActivated: shell.drawerOpen = false }

    AcToast { id: toast; objectName: "toast" }
    Finder {}
    Connections { target: nav; function onMessage(text) { toast.show(text) } function onChanged() { shell.drawerOpen = false } }

    component RailItem: AbstractButton {
        id: item
        required property var modelData
        width: rail.width - 6
        topPadding: 8; bottomPadding: 7
        text: modelData.label
        Accessible.name: modelData.label
        onClicked: nav.go(modelData.key)
        Keys.onReturnPressed: clicked()
        readonly property color tint: modelData.active ? Theme.accent_text : Theme.secondary
        contentItem: Column {
            spacing: 4
            AcIcon { anchors.horizontalCenter: parent.horizontalCenter; size: 20; path: item.modelData.icon; color: item.tint }
            AcText {
                width: parent.width
                horizontalAlignment: Text.AlignHCenter
                text: item.text
                color: item.tint
                font.pixelSize: item.text.length > 11 ? 10 : 11
                font.weight: item.modelData.active ? Font.DemiBold : Font.Normal
            }
        }
        background: Rectangle {
            radius: 10
            color: item.modelData.active ? Theme.accent_soft : item.hovered ? Theme.ground : "transparent"
            border.width: item.visualFocus ? 2 : 0
            border.color: Theme.accent
        }
    }

    Rectangle {
        id: rail
        width: shell.width < 520 ? 60 : 72
        height: parent.height
        z: 30
        color: Theme.card
        Column {
            y: 14
            anchors.horizontalCenter: parent.horizontalCenter
            spacing: 4
            Rectangle {
                anchors.horizontalCenter: parent.horizontalCenter
                width: 36; height: 36; radius: 10
                color: Theme.accent
                AcText { anchors.centerIn: parent; text: "A"; color: Theme.accent_ink; font.weight: Font.Bold }
            }
            Item { width: 1; height: 12 }
            Repeater { model: nav.rail.slice(0, -1); RailItem {} }
        }
        Column {
            anchors.bottom: parent.bottom
            anchors.bottomMargin: 14
            anchors.horizontalCenter: parent.horizontalCenter
            Repeater { model: nav.rail.slice(-1); RailItem {} }
        }
        Rectangle { anchors.right: parent.right; width: 1; height: parent.height; color: Theme.hairline }
    }

    Rectangle {
        id: drawerScrim
        visible: shell.narrow && shell.drawerOpen && nav.sections.length > 0
        anchors.left: rail.right
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.bottom: parent.bottom
        z: 19
        color: Theme.ink
        opacity: 0.22
        MouseArea { anchors.fill: parent; onClicked: shell.drawerOpen = false }
    }

    Rectangle {
        id: sub
        readonly property bool docked: !shell.narrow && shell.sectionsOpen && nav.sections.length > 0
        anchors.left: rail.right
        visible: nav.sections.length > 0 && (docked || (shell.narrow && shell.drawerOpen))
        width: visible ? 224 : 0
        height: parent.height
        z: docked ? 1 : 20
        color: Theme.card_header
        Flickable {
            anchors.fill: parent
            clip: true
            contentHeight: sectionList.implicitHeight + 44
            boundsBehavior: Flickable.StopAtBounds
            maximumFlickVelocity: 2600
            flickDeceleration: 3200
            ScrollBar.vertical: ScrollBar {}
            Column {
                id: sectionList
                x: 12; y: 22
                width: parent.width - 24
                spacing: 2
                Repeater {
                    model: nav.sections
                    Column {
                        id: entry
                        required property var modelData
                        required property int index
                        width: parent.width
                        AcText {
                            visible: text !== ""
                            leftPadding: 10; bottomPadding: 8; topPadding: entry.index > 0 ? 18 : 0
                            text: entry.modelData.group
                            color: Theme.tertiary
                            font.pixelSize: 11
                            font.weight: Font.DemiBold
                            font.capitalization: Font.AllUppercase
                            font.letterSpacing: 0.66
                        }
                        AbstractButton {
                            id: section
                            width: parent.width
                            padding: 7
                            leftPadding: 10
                            text: entry.modelData.label
                            onClicked: { shell.drawerOpen = false; nav.go(entry.modelData.id) }
                            Keys.onReturnPressed: clicked()
                            contentItem: Row {
                                spacing: 7
                                readonly property int series: entry.modelData.series ?? -1
                                Rectangle { id: dot; visible: parent.series >= 0; anchors.verticalCenter: parent.verticalCenter; width: 8; height: 8; radius: 4; color: Theme.series[Math.max(0, parent.series)] }
                                AcText {
                                    width: parent.width - (dot.visible ? 15 : 0) - (count.visible ? count.width + 7 : 0)
                                    text: section.text
                                    elide: Text.ElideRight
                                    color: entry.modelData.active ? Theme.ink : Theme.secondary
                                    font.weight: entry.modelData.active ? Font.DemiBold : Font.Normal
                                }
                                AcText { id: count; visible: text !== ""; anchors.verticalCenter: parent.verticalCenter; text: entry.modelData.count ?? ""; font.pixelSize: 12; color: Theme.tertiary }
                            }
                            background: Rectangle {
                                radius: 8
                                color: entry.modelData.active || section.hovered ? Theme.card : "transparent"
                                border.width: section.visualFocus ? 2 : entry.modelData.active ? 1 : 0
                                border.color: section.visualFocus ? Theme.accent : Theme.hairline
                            }
                        }
                    }
                }
            }
        }
        Rectangle { anchors.right: parent.right; width: 1; height: parent.height; color: Theme.hairline }
    }

    Item {
        anchors.left: sub.docked ? sub.right : rail.right
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.bottom: parent.bottom
        anchors.topMargin: shell.width < 600 ? 12 : 20
        anchors.bottomMargin: shell.width < 600 ? 12 : 20
        anchors.leftMargin: shell.width >= 900 ? 32 : (shell.width >= 600 ? 20 : 12)
        anchors.rightMargin: shell.width >= 900 ? 32 : (shell.width >= 600 ? 20 : 12)

        Item {
            id: top
            width: parent.width
            height: 34
            Row {
                anchors.verticalCenter: parent.verticalCenter
                spacing: 6
                AcButton {
                    objectName: "toggleSections"
                    visible: nav.sections.length > 0
                    text: "☰"
                    kind: "ghost"
                    small: true
                    Accessible.name: "Secciones"
                    onClicked: {
                        if (shell.narrow) shell.drawerOpen = !shell.drawerOpen
                        else shell.sectionsOpen = !shell.sectionsOpen
                    }
                }
                AcButton { objectName: "back"; text: "‹"; kind: "ghost"; small: true; enabled: nav.canBack; Accessible.name: "Atrás"; onClicked: nav.back() }
                AcButton { objectName: "forward"; text: "›"; kind: "ghost"; small: true; enabled: nav.canForward; Accessible.name: "Adelante"; onClicked: nav.forward() }
                Row {   // enteras o nada: a medias quedaban debajo del buscador, y el título de la pantalla ya dice dónde se está
                    objectName: "crumbs"
                    anchors.verticalCenter: parent.verticalCenter
                    spacing: 6
                    opacity: x + implicitWidth + 12 <= tools.x ? 1 : 0
                    enabled: opacity > 0
                    Repeater {
                        model: nav.crumbs
                        Row {
                            id: crumb
                            required property var modelData
                            required property int index
                            anchors.verticalCenter: parent.verticalCenter
                            spacing: 6
                            AcText { visible: crumb.index > 0; text: "/"; color: Theme.tertiary; font.pixelSize: 13 }
                            AbstractButton {
                                id: link
                                text: crumb.modelData.text
                                enabled: crumb.modelData.id !== ""
                                onClicked: nav.go(crumb.modelData.id)
                                Keys.onReturnPressed: clicked()
                                contentItem: AcText {
                                    text: link.text
                                    color: Theme.tertiary
                                    font.pixelSize: 13
                                    font.underline: link.visualFocus || (link.enabled && link.hovered)
                                }
                            }
                        }
                    }
                }
            }
            Row {
                id: tools
                anchors.right: parent.right
                spacing: 10
                AcButton {
                    objectName: "search"
                    width: shell.width >= 1100 ? 320 : (shell.width >= 600 ? 190 : 120)
                    Accessible.name: "Buscar"
                    onClicked: nav.searchRequested()
                    contentItem: Item {
                        implicitHeight: 17
                        AcText { anchors.verticalCenter: parent.verticalCenter; text: shell.width >= 1100 ? "Buscar o ejecutar un comando…" : "Buscar…"; font.pixelSize: 13; color: Theme.tertiary }
                        Rectangle {
                            visible: shell.width >= 600
                            anchors { right: parent.right; verticalCenter: parent.verticalCenter }
                            width: keys.width + 12; height: 16; radius: 5
                            color: Theme.ground
                            AcText { id: keys; anchors.centerIn: parent; text: "Ctrl K"; font.pixelSize: 11; color: Theme.tertiary }
                        }
                    }
                }
                Rectangle {
                    visible: nav.course !== "" && shell.width >= 1100
                    anchors.verticalCenter: parent.verticalCenter
                    width: course.width + 24; height: 29; radius: height / 2
                    color: Theme.card
                    border.color: Theme.hairline
                    AcText { id: course; anchors.centerIn: parent; text: nav.course; font.pixelSize: 13 }
                }
            }
        }
        Item {
            id: page
            anchors.top: top.bottom
            anchors.topMargin: 18
            anchors.bottom: parent.bottom
            width: parent.width
            Item {
                id: heading
                visible: !page.ownHeading
                width: parent.width
                height: page.ownHeading ? 0 : name.implicitHeight
                AcText { id: name; text: nav.title; font.pixelSize: 26; font.weight: Font.DemiBold }
            }
            // pantallas ya pasadas a QML, por ruta; las demás solo tienen título
            readonly property string screen: ({"home": "Home.qml", "engineering/aerospace": "Aero.qml", "labs": "Labs.qml", "learn/subjects": "Subjects.qml", "calendar": "Calendar.qml", "projects": "Projects.qml", "reports": "Reports.qml", "errors": "Errors.qml", "learn/library": "Library.qml", "learn/documents": "Documents.qml", "settings": "Settings.qml", "engineering/circuits": "Bench.qml", "engineering/analysis": "Sim.qml", "engineering/transform": "Turn.qml", "engineering/lab": "Lab.qml", "engineering/devices": "Devices.qml", "engineering/analog": "Analog.qml", "engineering/control": "Control.qml", "engineering/measurement": "Measurement.qml", "engineering/rf": "Rf.qml", "engineering/power": "Power.qml", "engineering/calculators": "Calculators.qml", "engineering/signals": "Signals.qml", "engineering/fourier": "Fourier.qml", "engineering/convolution": "Convolution.qml", "engineering/multiplex": "Multiplex.qml", "engineering/dft": "Dft.qml", "engineering/listen": "Listen.qml", "engineering/filter-design": "FilterDesign.qml", "engineering/comms": "Comms.qml", "engineering/samples": "Samples.qml", "engineering/signals-drill": "SignalsDrill.qml", "learn/math": "Maths.qml", "learn/physics": "Physics.qml", "engineering/digital-logic": "Logic.qml",
                                              "practice/exercises": "Exercises.qml", "practice/exercise": "ExerciseSolve.qml", "practice/sessions": "Mocks.qml", "practice/plan": "DailyPlan.qml", "learn/mastery": "Mastery.qml"})[nav.current]
                                              ?? (nav.current.startsWith("learn/subject/") ? "Subject.qml" : nav.current.startsWith("projects/") ? "Project.qml" : nav.current.startsWith("library/") ? "Library.qml" : "")
            // estas llevan el título y sus botones dentro, y se desplazan hasta el borde
            readonly property bool ownHeading: screen.startsWith("Subject") || screen.startsWith("Project") || ["Calendar.qml", "Reports.qml", "Errors.qml", "Library.qml", "Documents.qml", "Home.qml", "Settings.qml", "Bench.qml", "Sim.qml", "Turn.qml", "Lab.qml", "Devices.qml", "Analog.qml", "Control.qml", "Measurement.qml", "Rf.qml", "Power.qml", "Calculators.qml", "Signals.qml", "Fourier.qml", "Convolution.qml", "Multiplex.qml", "Dft.qml", "Listen.qml", "FilterDesign.qml", "Comms.qml", "Samples.qml", "SignalsDrill.qml", "Maths.qml", "Physics.qml", "Logic.qml"].includes(screen)
                                                || nav.current.startsWith("practice/") || nav.current === "learn/mastery"
            readonly property bool bleeds: ownHeading || nav.current === "labs"
            AcText {
                objectName: "pending"
                visible: page.screen === ""
                anchors.top: heading.bottom
                anchors.topMargin: 12
                width: parent.width
                wrapMode: Text.WordWrap
                color: Theme.secondary
                text: "Esta pantalla aún no se ha pasado a la interfaz nueva."
            }
            PickStrip {
                id: labTabs
                visible: nav.labTabs.length > 0
                anchors.top: heading.bottom
                anchors.topMargin: visible ? (page.ownHeading ? 0 : 10) : 0
                width: parent.width
                height: visible ? bar.implicitHeight : 0
                bar.objectName: "labTabs"
                bar.small: parent.width < 960
                rows: nav.labTabs
                now: nav.current
                onChosen: id => nav.go(id)
            }
            Item {
                id: screenHost
                objectName: "screen"
                anchors.top: labTabs.visible ? labTabs.bottom : heading.bottom
                anchors.topMargin: labTabs.visible ? 12 : (page.ownHeading ? 0 : nav.current === "labs" ? 14 : 12)
                anchors.bottom: parent.bottom
                anchors.bottomMargin: page.bleeds ? (shell.width < 600 ? -12 : -20) : 0  // se desplaza hasta el borde, como la maqueta
                width: parent.width
                // caché LRU de pantallas recientes con ListModel: append no recrea los Loaders existentes
                ListModel { id: screenCache }
                readonly property int maxCached: 12
                property Item item: null
                function indexOfSource(src) {
                    for (var i = 0; i < screenCache.count; ++i)
                        if (screenCache.get(i).src === src) return i
                    return -1
                }
                function ensure(src) {
                    if (!src) { item = null; return }
                    if (indexOfSource(src) === -1) {
                        if (screenCache.count >= maxCached) {
                            for (var i = 0; i < screenCache.count; ++i) {
                                if (screenCache.get(i).src !== page.screen) { screenCache.remove(i); break }
                            }
                        }
                        screenCache.append({ src: src })
                    }
                    syncActive()
                }
                function syncActive() {
                    var active = null
                    for (var i = 0; i < screenRepeater.count; ++i) {
                        var loader = screenRepeater.itemAt(i)
                        if (loader && loader.sourceName === page.screen) {
                            active = loader.item
                            break
                        }
                    }
                    item = active
                }
                Component.onCompleted: ensure(page.screen)
                Connections { target: page; function onScreenChanged() { screenHost.ensure(page.screen) } }
                Repeater {
                    id: screenRepeater
                    model: screenCache
                    Loader {
                        required property string src
                        readonly property string sourceName: src
                        anchors.fill: parent
                        visible: sourceName === page.screen
                        enabled: visible
                        source: sourceName
                        onItemChanged: if (sourceName === page.screen) screenHost.item = item
                    }
                }
            }
        }
    }
}
