// SPDX-License-Identifier: MIT
// Carpeta con hasta cuatro hojas: apiladas y asomando; con el ratón encima o el foco, suben y se abren en abanico.
// `sheets`: [{title, kind, tone, picture, colors}], la de delante la última. Con `picture` se ve el archivo; sin ella, una portada con su nombre y su tipo.
// Los colores del frente y del fondo salen de las propias miniaturas (`colors`, tres de izquierda a derecha); sin ellas, los del tema.
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Shapes

AbstractButton {
    id: root
    property var sheets: []
    property string note
    property bool animated: Theme.motion_slow > 0
    readonly property bool open: over.hovered || visualFocus
    readonly property int count: Math.min(sheets.length, 4)
    readonly property int beat: animated ? 200 : 0
    readonly property bool plain: Theme.contrast === "high"
    readonly property real head: 40                       // aire de arriba, para el abanico
    readonly property real calm: Math.min(0.56, 1 - (words.height + 17) / 114)     // a qué altura del frente acaba el color
    readonly property var first: sheets[count - 1] ?? ({})
    readonly property var glow: plain || count === 0 ? [] : first.colors?.length === 3 ? first.colors : [paint(first), paint(first), paint(first)]
    // una portada sin miniatura: los pares de estado del tema, al revés
    function look(it) { return ({pdf: "info", image: "success"})[it.tone ?? ""] ?? "idle" }
    function paint(it) { return Theme[look(it) + "_ink"] }

    implicitWidth: 220
    implicitHeight: head + 160
    leftPadding: 0; rightPadding: 0; topPadding: head; bottomPadding: 0
    Accessible.name: text + (note ? ", " + note : "")
    Keys.onReturnPressed: clicked()
    HoverHandler { id: over; cursorShape: Qt.PointingHandCursor }

    component Move: NumberAnimation { duration: root.beat; easing.type: Easing.OutCubic }
    // contorno con un escalón: la pestaña del fondo a la izquierda, la del frente a la derecha
    component Outline: Shape {
        id: shape
        property real step
        property real cut
        property bool high
        property color fill: "transparent"
        property var gradient: null
        property color edge: "transparent"
        property real edgeWidth: 1
        readonly property real r: 14
        readonly property real a: high ? step : 0
        readonly property real b: high ? 0 : step
        anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
        ShapePath {
            fillColor: shape.fill; fillGradient: shape.gradient; strokeColor: shape.edge; strokeWidth: shape.edgeWidth
            startX: 0; startY: shape.a + shape.r
            PathQuad { x: shape.r; y: shape.a; controlX: 0; controlY: shape.a }
            PathLine { x: shape.cut - 13; y: shape.a }
            PathCubic { x: shape.cut + 13; y: shape.b; control1X: shape.cut; control1Y: shape.a; control2X: shape.cut; control2Y: shape.b }
            PathLine { x: shape.width - shape.r; y: shape.b }
            PathQuad { x: shape.width; y: shape.b + shape.r; controlX: shape.width; controlY: shape.b }
            PathLine { x: shape.width; y: shape.height - shape.r }
            PathQuad { x: shape.width - shape.r; y: shape.height; controlX: shape.width; controlY: shape.height }
            PathLine { x: shape.r; y: shape.height }
            PathQuad { x: 0; y: shape.height - shape.r; controlX: 0; controlY: shape.height }
            PathLine { x: 0; y: shape.a + shape.r }
        }
    }

    background: Item {
        Item {
            id: folder
            anchors.fill: parent; anchors.topMargin: root.head
            scale: root.pressed ? 0.98 : 1
            Behavior on scale { NumberAnimation { duration: root.animated ? Theme.motion_fast : 0; easing.type: Easing.OutCubic } }

            Repeater {                                    // sombra suave, sin efectos que pidan tarjeta gráfica
                model: root.plain ? 0 : 5
                Rectangle { required property int index; x: 8 - 3 * index; y: 20; width: folder.width - 2 * x; height: folder.height - 16 + 3 * index; radius: 14 + 2 * index; color: Theme.shadow; opacity: 0.22 }
            }
            Outline {
                height: folder.height; step: 11; cut: width * 0.4
                fill: root.plain ? Theme.card : root.glow.length ? Qt.tint(Theme.card, Qt.alpha(root.glow[1], 0.85)) : Theme.control
                edge: Theme.hairline
            }

            Repeater {
                model: root.count
                Item {
                    id: page
                    required property int index
                    readonly property var it: root.sheets[index] ?? ({})
                    readonly property real side: root.count > 1 ? 2 * index / (root.count - 1) - 1 : 0      // −1 … 1
                    readonly property int back: root.count - 1 - index
                    readonly property string look: root.look(it)
                    objectName: "folderSheet"
                    width: 166 - (root.open ? 0 : 6 * back); height: 126
                    x: (folder.width - width) / 2 + (root.open ? side * 32 : 0)
                    y: root.open ? -30 + Math.abs(side) * 6 : 21 - 4 * back
                    rotation: root.open ? side * 8 : 0
                    Behavior on width { Move {} }
                    Behavior on x { Move {} }
                    Behavior on y { Move {} }
                    Behavior on rotation { Move {} }

                    Rectangle { visible: !root.plain; anchors.fill: parent; anchors.margins: -1; anchors.topMargin: 1; anchors.bottomMargin: -3; radius: 11; color: Theme.shadow; antialiasing: true }
                    Rectangle {
                        anchors.fill: parent
                        radius: 10
                        antialiasing: true
                        color: picture.shown ? Theme.card : root.paint(page.it)
                        border.color: Theme.hairline
                    }
                    Image {
                        id: picture
                        readonly property bool shown: status === Image.Ready
                        anchors.fill: parent
                        source: page.it.picture ?? ""
                        smooth: true; mipmap: true; antialiasing: true
                    }
                    Rectangle { visible: picture.shown; anchors.fill: parent; radius: 10; color: "transparent"; border.color: Theme.hairline; antialiasing: true }
                    Rectangle {                           // el nombre, siempre sobre fondo liso
                        visible: picture.shown
                        x: 7; y: 7
                        width: Math.min(name.implicitWidth + 12, page.width - 14); height: 18; radius: 5
                        color: Theme.card
                        antialiasing: true
                        AcText { id: name; anchors { fill: parent; leftMargin: 6; rightMargin: 6 } text: page.it.title ?? ""; textFormat: Text.PlainText; font.pixelSize: 11; font.weight: Font.Medium; verticalAlignment: Text.AlignVCenter; elide: Text.ElideRight }
                    }
                    AcText { visible: !picture.shown; x: 11; y: 9; width: kind.x - x - 8; text: page.it.title ?? ""; textFormat: Text.PlainText; font.pixelSize: 12; font.weight: Font.DemiBold; color: Theme[page.look + "_bg"]; elide: Text.ElideRight }
                    AcText { id: kind; visible: !picture.shown; x: page.width - implicitWidth - 11; y: 10; text: page.it.kind ?? ""; textFormat: Text.PlainText; font.pixelSize: 10; color: Theme[page.look + "_bg"] }
                }
            }

            // el frente: el color de la hoja de delante arriba, y liso donde va el texto
            Outline { id: front; height: 114; step: 11; high: true; cut: width * 0.5; fill: Theme.card }
            Outline {
                visible: root.glow.length === 3
                height: front.height; step: front.step; high: true; cut: front.cut
                gradient: LinearGradient {
                    x1: 0; y1: 0; x2: front.width; y2: 0
                    GradientStop { position: 0.1; color: root.glow[0] ?? "transparent" }
                    GradientStop { position: 0.5; color: root.glow[1] ?? "transparent" }
                    GradientStop { position: 0.9; color: root.glow[2] ?? "transparent" }
                }
            }
            Outline {
                height: front.height; step: front.step; high: true; cut: front.cut
                gradient: LinearGradient {
                    x1: 0; y1: 0; x2: 0; y2: front.height
                    GradientStop { position: 0; color: Qt.alpha(Theme.card, 0.12) }
                    GradientStop { position: root.calm / 2; color: Qt.alpha(Theme.card, 0.5) }
                    GradientStop { position: root.calm; color: Theme.card }          // de aquí abajo va el texto
                    GradientStop { position: 1; color: Theme.card }
                }
                edge: root.visualFocus ? Theme.accent : Theme.hairline
                edgeWidth: root.visualFocus ? 2 : 1
            }
            AcIcon {
                objectName: "folderEmpty"
                visible: root.count === 0
                anchors.horizontalCenter: parent.horizontalCenter
                y: (57 + 143 - words.height - size) / 2; size: 24            // en medio del hueco liso del frente, entre el escalón y el texto
                // Lucide «folder-open» (ISC), resources/icons/lucide
                path: '<path d="m6 14 1.5-2.9A2 2 0 0 1 9.24 10H20a2 2 0 0 1 1.94 2.5l-1.54 6a2 2 0 0 1-1.95 1.5H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h3.9a2 2 0 0 1 1.69.9l.81 1.2a2 2 0 0 0 1.67.9H18a2 2 0 0 1 2 2v2"/>'
            }
        }
    }

    contentItem: Item {
        Column {
            id: words
            anchors { left: parent.left; right: go.left; bottom: parent.bottom; leftMargin: 16; rightMargin: 8; bottomMargin: 13 }
            spacing: 2
            AcText { width: parent.width; text: root.text; textFormat: Text.PlainText; font.pixelSize: 14; font.weight: Font.DemiBold; wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight }
            AcText { visible: text !== ""; width: parent.width; text: root.note; textFormat: Text.PlainText; font.pixelSize: 11; color: Theme.secondary; elide: Text.ElideRight }
        }
        Rectangle {                                       // no es otro botón: toda la carpeta abre lo mismo
            id: go
            anchors { right: parent.right; bottom: parent.bottom; margins: 12 }
            width: 28; height: 28; radius: 14
            color: Theme.ink
            AcIcon { anchors.centerIn: parent; size: 14; color: Theme.card; path: '<path d="m9 18 6-6-6-6"/>' }
        }
    }
}
