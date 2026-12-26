// SPDX-License-Identifier: MIT
// «Personalizar diseño»: cada valor, en su sitio.
import QtQuick
import QtQuick.Controls.Basic

Column {
    id: root
    spacing: 8
    readonly property var s: report.style
    readonly property bool es: report.options.lang === "es"
    function mm(px) { return Math.round(px / 3.7795) }

    component Label: AcText { topPadding: 6; font.pixelSize: 13; font.weight: Font.DemiBold; color: Theme.secondary; Accessible.role: Accessible.Heading; Accessible.name: text }
    component Pick: Item {  // rótulo y desplegable
        id: pick
        property string key
        property string label
        property var options: []
        width: root.width
        height: 34
        AcText { anchors.verticalCenter: parent.verticalCenter; width: 118; text: pick.label; font.pixelSize: 13; color: Theme.secondary; elide: Text.ElideRight }
        OptionBox { objectName: "style_" + pick.key; x: 122; width: parent.width - 122; name: pick.label; options: pick.options.map(o => ({id: o[0], name: o[1]})); value: root.s[pick.key]; onChosen: id => report.setStyle(pick.key, id) }
    }
    component Choose: Flow {  // rótulo y opciones a la vista
        id: choose
        property string key
        property string label
        property var options: []
        width: root.width
        spacing: 4
        AcText { width: 118; height: 30; verticalAlignment: Text.AlignVCenter; text: choose.label; font.pixelSize: 13; color: Theme.secondary; elide: Text.ElideRight }
        AcSegmented { objectName: "style_" + choose.key; small: true; model: choose.options.map(o => o[1]); controlled: true; currentIndex: choose.options.findIndex(o => o[0] === root.s[choose.key]); onPicked: index => report.setStyle(choose.key, choose.options[index][0]) }
    }
    component Check: AcCheckBox {
        width: Math.min(implicitWidth, parent?.width ?? implicitWidth); property string key; objectName: "style_" + key; checked: root.s[key] ?? false; onToggled: report.setStyle(key, checked) }
    component Tint: Flow {
        id: tint
        property string key
        property string label
        width: root.width
        spacing: 6
        AcText { width: 116; height: 24; verticalAlignment: Text.AlignVCenter; text: tint.label; font.pixelSize: 13; color: Theme.secondary }
        Repeater {
            model: report.choices.colors
            AbstractButton {
                id: dot
                required property string modelData
                width: 24; height: 24
                Accessible.name: tint.label + " " + modelData
                Accessible.checkable: true
                Accessible.checked: root.s[tint.key] === modelData
                onClicked: report.setStyle(tint.key, modelData)
                Keys.onReturnPressed: clicked()
                background: Rectangle { radius: 7; color: "transparent"; border.width: dot.visualFocus || dot.Accessible.checked ? 2 : 0; border.color: Theme.accent; Rectangle { anchors.centerIn: parent; width: 16; height: 16; radius: 4; color: dot.modelData; border.color: Theme.hairline } }
            }
        }
        LiveField { width: 84; compact: true; name: tint.label + ", en hexadecimal"; value: root.s[tint.key] ?? ""; onTyped: text => { if (/^#[0-9a-fA-F]{6}$/.test(text)) report.setStyle(tint.key, text) } }
    }

    Label { text: "Texto"; topPadding: 0 }
    Pick { key: "font"; label: "Fuente"; options: report.choices.fonts.map(f => [f.id, f.name]) }
    Pick { key: "size"; label: "Tamaño"; options: [12, 13, 14, 15, 16, 17].map(n => [n, n + " px ≈ " + String(Math.round(n * 1.5) / 2).replace(".", ",") + " pt"]) }
    Pick { key: "lh"; label: "Interlineado"; options: [1.3, 1.4, 1.45, 1.5, 1.6, 1.8].map(n => [n, String(n).replace(".", ",")]) }
    Check { key: "just"; text: "Texto justificado" }

    Label { text: "Títulos" }
    Tint { key: "hcol"; label: "Color" }
    Tint { key: "h2col"; label: "Subapartados" }
    Pick { key: "h1"; label: "Tamaño"; options: [18, 19, 20, 21, 22, 23, 24, 26].map(n => [n, n + " px"]) }
    Choose { key: "num"; label: "Numeración"; options: [["1.", "1.  1.1"], ["1", "1  1.1"], ["none", "Sin números"]] }
    Check { key: "hrule"; text: "Raya bajo los títulos" }

    Label { text: "Página" }
    Choose { key: "margin"; label: "Márgenes"; options: [["n", "Estrechos"], ["m", "Normales"], ["w", "Anchos"]] }
    AcText { width: parent.width; text: "Ahora: arriba " + root.mm(root.s.mt) + " mm, lados " + root.mm(root.s.ms) + " mm, abajo " + root.mm(root.s.mb) + " mm"; font.pixelSize: 12; color: Theme.tertiary; wrapMode: Text.WordWrap }
    Check { key: "hdr"; text: "Cabecera en cada página" }
    Choose { visible: root.s.hdr ?? false; key: "hdrAlign"; label: "Alineación"; options: [["left", "Izq."], ["center", "Centro"], ["right", "Der."]] }
    Check { visible: root.s.hdr ?? false; key: "hdrRule"; text: "Raya bajo la cabecera" }
    Pick { key: "foot"; label: "Pie"; options: [["{n}", "3"], ["{pag} {n}", root.es ? "página 3" : "Pàgina 3"], ["{n} / {tot}", "3 / 8"], ["{title} · {pag} {n}", "Título · página 3"], ["", "Sin número"]] }
    Choose { key: "footAlign"; label: "Alineación del pie"; options: [["left", "Izq."], ["center", "Centro"], ["right", "Der."]] }
    Check { key: "coverCounts"; text: "La portada cuenta en la numeración" }

    Label { text: "Portada e índice" }
    Pick { key: "cover"; label: "Portada"; options: [["lliurament", "Datos del grupo y recuadro"], ["centrado", "Título y autores"], ["subtitulo", "Título, subtítulo y autores"], ["cem", "Título, subtítulo, «A y B»"], ["izquierda", "A la izquierda con barra"]] }
    Check { key: "tocRule"; text: "Raya bajo «Índice»" }
    Choose { key: "tocDots"; label: "Puntos del índice"; options: [["dense", "Densos"], ["fine", "Finos"], ["none", "Sin"]] }

    Label { text: "Tablas y figuras" }
    Pick { key: "table"; label: "Tablas"; options: [["booktabs", "Tres rayas"], ["grid", "Rejilla"], ["gridgray", "Rejilla, cabecera gris"], ["soft", "Suave"]] }
    Choose { key: "tabPos"; label: "Leyenda de tabla"; options: [["none", "Sin"], ["above", "Encima"], ["below", "Debajo"]] }
    Choose { visible: root.s.tabPos !== "none"; key: "tabLbl"; label: "Etiqueta"; options: [["dot", (root.es ? "Tabla" : "Taula") + " 1."], ["colon", (root.es ? "Tabla" : "Taula") + " 1:"], ["short", "Tab. 1."]] }
    Choose { visible: root.s.tabPos !== "none"; key: "tabSt"; label: "Estilo"; options: [["italic", "Cursiva"], ["bolditalic", "Negrita"], ["normal", "Normal"]] }
    Choose { key: "figLbl"; label: "Leyenda de figura"; options: [["dot", "Figura 1."], ["colon", "Figura 1:"], ["short", "Fig. 1."]] }
    Choose { key: "figSt"; label: "Estilo"; options: [["italic", "Cursiva"], ["bolditalic", "Negrita"], ["normal", "Normal"]] }
    Choose { key: "figPos"; label: "Posición"; options: [["below", "Debajo"], ["above", "Encima"]] }

    Label { text: "Código" }
    Choose { key: "code"; label: "Recuadro"; options: [["box", "Borde"], ["gray", "Fondo gris"], ["plain", "Nada"]] }
    Check { key: "codeCol"; text: "Colores (VHDL, Python)" }

    Flow {
        width: parent.width
        spacing: 6
        topPadding: 6
        AcButton { objectName: "resetDesign"; visible: (report.design.changed ?? false) && (report.design.known ?? false); small: true; text: "Volver a «" + report.design.name + "»"; onClicked: report.useDesign(report.designs.find(d => d.on).id) }
        AcButton { objectName: "saveDesign"; small: true; kind: "primary"; text: "Guardar como diseño…"; onClicked: { report.clearFormError(); name.text = ""; save.open(); name.focusInput() } }
        AcButton { small: true; text: "Exportar (.json)"; onClicked: report.exportDesign() }
        AcButton { small: true; text: "Importar…"; onClicked: report.importDesign() }
    }
    AcFormDialog {
        id: save
        objectName: "designForm"
        title: "Guardar como diseño"
        error: report.formError
        save: () => report.saveDesign(name.text)
        AcField { id: name; objectName: "designName"; width: parent.width; label: "Nombre"; placeholderText: "p. ej. El de Mesures"; onEdited: report.clearFormError() }
    }
}
