// SPDX-License-Identifier: MIT
// La operación, su caso y los datos. Cada campo dice su unidad y admite otra: «72 km/h» donde van m/s.
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

AcCard {
    id: root
    readonly property var a: physics.ask
    readonly property var w: physics.written
    readonly property var v: physics.view
    readonly property bool many: a.cases.length > 12         // tantos botones no se leen: una lista
    readonly property real inside: width - 2 * Theme.card_x
    readonly property int across: inside >= 760 ? 4 : inside >= 520 ? 3 : inside >= 330 ? 2 : 1
    Shortcut { sequences: ["Ctrl+Return", "Ctrl+Enter"]; enabled: root.visible; onActivated: physics.solve() }
    component Entry: Column {
        id: entry
        required property var modelData
        readonly property var m: modelData
        readonly property bool sampled: m.from === "sample"
        Layout.preferredWidth: ((root.inside + 10) / root.across) * Layout.columnSpan - 10
        Layout.alignment: Qt.AlignTop
        Layout.columnSpan: m.kind === "list" && m.value.length > 14 ? Math.min(2, root.across) : 1
        spacing: 3
        AcText {
            width: parent.width
            wrapMode: Text.WordWrap
            maximumLineCount: 2
            elide: Text.ElideRight
            text: entry.m.label + (entry.m.symbol ? " " + entry.m.symbol : "")
            font.pixelSize: 12; font.weight: Font.DemiBold
        }
        TextField {
            id: input
            objectName: "phys:" + entry.m.path
            visible: entry.m.kind === "num" || entry.m.kind === "list" || entry.m.kind === "text"
            width: parent.width
            height: 36
            leftPadding: 9
            rightPadding: tail.width + 9
            text: entry.m.value
            placeholderText: root.a.blanks ? "por hallar" : ""
            placeholderTextColor: Theme.tertiary
            color: entry.sampled ? Theme.secondary : Theme.ink
            selectionColor: Theme.accent_soft
            selectedTextColor: Theme.ink
            font.family: Theme.font
            font.pixelSize: 14
            selectByMouse: true
            Accessible.name: entry.m.label + (entry.m.unit ? ", en " + entry.m.unit : "") + (entry.m.note ? ", " + entry.m.note : "")
            onTextEdited: physics.typed(entry.m.path, text)
            onAccepted: physics.solve()
            background: Rectangle { radius: 8; color: Theme.card; border.width: input.activeFocus ? 2 : 1; border.color: input.activeFocus ? Theme.accent : Theme.border_control }
            Row {
                id: tail
                anchors.right: parent.right
                anchors.rightMargin: 8
                anchors.verticalCenter: parent.verticalCenter
                spacing: 4
                AcText { visible: entry.m.unit !== "" && !/[a-zA-Z°%Ωµ]/.test(input.text.replace(/e[-+]?\d+/gi, "")); text: entry.m.unit; font.pixelSize: 12; color: Theme.tertiary }
                AcText {
                    visible: entry.m.remove >= 0
                    text: "×"; font.pixelSize: 16; color: Theme.secondary
                    Accessible.role: Accessible.Button; Accessible.name: "Quitar " + entry.m.label
                    TapHandler { onTapped: physics.fewer(entry.m.path.slice(0, entry.m.path.lastIndexOf(".")), entry.m.remove) }
                    HoverHandler { cursorShape: Qt.PointingHandCursor }
                }
            }
        }
        AcComboBox {
            objectName: "physPick:" + entry.m.path
            visible: entry.m.kind === "choice"
            width: parent.width
            model: entry.m.options.map(o => o.text)
            currentIndex: entry.m.options.findIndex(o => o.id === entry.m.value)
            onModelChanged: currentIndex = Qt.binding(() => entry.m.options.findIndex(o => o.id === entry.m.value))
            Accessible.name: entry.m.label
            onActivated: index => physics.pick(entry.m.path, entry.m.options[index].id)
        }
        AcSwitch { objectName: "physSwitch:" + entry.m.path; visible: entry.m.kind === "bool"; on: entry.m.on; text: entry.m.label; onClicked: physics.pick(entry.m.path, entry.m.on ? "no" : "sí") }
        AcText { visible: root.a.sampled && entry.m.note !== ""; width: parent.width; elide: Text.ElideRight; text: entry.m.note; font.pixelSize: 11; color: entry.sampled ? Theme.warning_ink : Theme.secondary }
    }
    RowLayout {
        width: root.inside
        spacing: 10
        Column {
            Layout.fillWidth: true
            spacing: 2
            AcText { width: parent.width; wrapMode: Text.WordWrap; text: root.a.name; font.pixelSize: 18; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
            AcText { width: parent.width; elide: Text.ElideRight; text: root.a.block; font.pixelSize: 12; color: Theme.secondary }
        }
        AcButton { objectName: "physChange"; Layout.alignment: Qt.AlignTop; text: root.inside > 480 ? "Cambiar de operación" : "Cambiar"; onClicked: physics.go("all") }
    }
    Flow {
        visible: root.a.cases.length > 0 && !root.many
        width: root.inside
        spacing: 6
        Repeater { model: root.many ? [] : root.a.cases; ToggleChip { required property var modelData; objectName: "physCase:" + modelData.id; limit: root.inside; text: modelData.text; on: root.a.case === modelData.id; onClicked: physics.pickCase(modelData.id) } }
    }
    AcComboBox {
        objectName: "physCases"
        visible: root.many
        width: Math.min(root.inside, 520)
        model: root.many ? root.a.cases.map(c => c.text) : []
        currentIndex: root.a.cases.findIndex(c => c.id === root.a.case)
        onModelChanged: currentIndex = Qt.binding(() => root.a.cases.findIndex(c => c.id === root.a.case))
        Accessible.name: "Tema"
        onActivated: index => physics.pickCase(root.a.cases[index].id)
    }
    AcText { objectName: "physBlanks"; visible: root.a.blanks; width: root.inside; wrapMode: Text.WordWrap; text: "Pon lo que sabes y deja en blanco lo demás."; font.pixelSize: 13; color: Theme.secondary }
    Repeater {
        model: root.a.groups
        Column {
            id: group
            required property var modelData
            width: root.inside
            spacing: 8
            RowLayout {
                visible: group.modelData.title !== ""
                width: parent.width
                spacing: 8
                AcText { Layout.fillWidth: true; elide: Text.ElideRight; text: group.modelData.title + (group.modelData.unit ? " (" + group.modelData.unit + ")" : ""); font.pixelSize: 13; font.weight: Font.DemiBold; color: group.modelData.path ? Theme.ink : Theme.secondary }
                AcButton { visible: group.modelData.path !== ""; small: true; objectName: "physMore:" + group.modelData.path; text: "Añadir"; Accessible.name: "Añadir a " + group.modelData.title; onClicked: physics.more(group.modelData.path) }
                AcButton { visible: group.modelData.path === "" && group.modelData.remove >= 0; small: true; kind: "ghost"; text: "Quitar"; Accessible.name: "Quitar " + group.modelData.title; onClicked: physics.fewer(group.modelData.parent, group.modelData.remove) }
            }
            GridLayout {
                visible: group.modelData.fields.length > 0
                columns: root.across
                columnSpacing: 10; rowSpacing: 10
                Repeater { model: group.modelData.fields; Entry {} }
            }
        }
    }
    WarnNote { objectName: "physError"; visible: text !== ""; width: root.inside; text: root.v.error }
    Flow {
        width: root.inside
        spacing: 8
        AcButton { objectName: "physSolve"; text: root.v.working ? "Calculando…" : "Calcular"; kind: "primary"; enabled: !root.v.working; onClicked: physics.solve() }
        AcButton { visible: root.v.working; text: "Cancelar"; onClicked: physics.cancel() }
        AcButton { objectName: "physRestore"; text: "Datos del ejemplo"; kind: "ghost"; onClicked: physics.restore() }
    }
    AcText { objectName: "physStale"; visible: root.w.stale && root.v.ready; width: root.inside; wrapMode: Text.WordWrap; text: root.w.bad !== "" ? root.w.bad : "Has cambiado los datos: el resultado de abajo es el de antes. Pulsa Intro o Calcular."; font.pixelSize: 12; color: Theme.warning_ink }
}
