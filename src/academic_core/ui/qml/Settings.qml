// SPDX-License-Identifier: MIT
// UI-17: Ajustes. Datos de `settings` (qml_settings.py); medidas de la maqueta (V.settings).
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

PageFlick {
    id: root
    readonly property bool wide: width >= 860
    readonly property var v: settings.values
    readonly property var look: settings.look
    readonly property var blocks: [looks, profile, reports, projects, review, statements, search, keys, data_, parts, about]

    Component.onCompleted: settings.load()

    AcToast { id: toast }
    Connections { target: settings; function onSaid(text) { toast.duration = Math.max(2500, text.length * 60); toast.show(text) } }

    function show(block) { contentY = Math.max(0, Math.min(block.mapToItem(contentItem, 0, 0).y - 8, contentHeight - height)) }

    // un texto del perfil o una lista
    component TextRow: SettingsRow {
        id: row
        required property string key
        property int size: 240
        property string hint
        error: settings.errors[key] ?? ""
        LiveField { objectName: row.key; width: Math.min(row.size, row.width - 36); name: row.title; value: root.v[row.key]; placeholderText: row.hint; onTyped: text => settings.setText(row.key, text) }
    }
    component FlagRow: SettingsRow {
        id: row
        required property string key
        property bool inverted: false
        small: true
        error: settings.errors[key] ?? ""
        AcSwitch { objectName: row.key; text: row.title; on: root.v[row.key] !== row.inverted; onClicked: settings.setFlag(row.key, !root.v[row.key]) }
    }
    component Keycap: Rectangle {
        property string text
        width: cap.implicitWidth + 13; height: 21; radius: 5
        color: Theme.card
        border.color: Theme.border_control
        AcText { id: cap; anchors.centerIn: parent; text: parent.text; font.pixelSize: 12 }
    }

    GridLayout {
        width: parent.width
        columns: root.width >= 620 ? 2 : 1
        rowSpacing: 10; columnSpacing: 24
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 2
            AcText { Layout.fillWidth: true; text: "Ajustes"; font.pixelSize: 26; font.weight: Font.Bold; Accessible.role: Accessible.Heading; Accessible.name: text }
            AcText { Layout.fillWidth: true; text: "Cómo se ve la app, quién eres en los informes y cómo se comportan proyectos, repaso y búsqueda. Se guarda al momento."; color: Theme.secondary; wrapMode: Text.WordWrap }
        }
        AcButton { objectName: "reset"; Layout.alignment: Qt.AlignBottom; text: "Restablecer"; onClicked: confirm.open() }
    }
    Item { width: 1; height: 16 }

    Item {
        id: body
        width: parent.width
        height: list.implicitHeight

        Column {
            id: index
            visible: root.wide
            y: Math.max(0, Math.min(root.contentY - body.y, body.height - height))  // se queda a la vista al bajar
            width: 200
            spacing: 2
            Repeater {
                model: ["Apariencia", "Perfil", "Informes", "Proyectos", "Repaso", "Enunciados", "Búsqueda", "Atajos", "Datos", "Componentes", "Acerca de"]
                AbstractButton {
                    id: jump
                    required property int index
                    required property string modelData
                    objectName: "jump"
                    width: 200
                    leftPadding: 10; topPadding: 7; bottomPadding: 7
                    text: modelData
                    onClicked: root.show(root.blocks[index])
                    Keys.onReturnPressed: clicked()
                    HoverHandler { cursorShape: Qt.PointingHandCursor }
                    contentItem: AcText { text: jump.text; color: Theme.secondary }
                    background: Rectangle { radius: 8; color: jump.hovered ? Theme.card : "transparent"; border.width: jump.visualFocus ? 2 : 0; border.color: Theme.accent }
                }
            }
        }

        Column {
            id: list
            x: root.wide ? 228 : 0
            width: Math.min(760, parent.width - x)

            AcText { objectName: "settingsError"; visible: text !== ""; width: parent.width; bottomPadding: 12; text: settings.formError || settings.errorMessage; color: Theme.error_ink; wrapMode: Text.WordWrap; Accessible.role: Accessible.AlertMessage; Accessible.name: text }

            SettingsBlock {
                id: looks
                title: "Apariencia"
                note: "El aspecto es de este equipo. Lo demás va con tus datos, y en la copia de seguridad."
                SettingsRow {
                    title: "Tema"; note: "«Seguir el sistema» usa el modo claro u oscuro del sistema operativo"
                    AcSegmented { objectName: "mode"; controlled: true; model: [root.width < 420 ? "Sistema" : "Seguir el sistema", "Claro", "Oscuro"]; currentIndex: root.look.modeIndex; onPicked: index => settings.setMode(index) }
                }
                SettingsRow {
                    small: true
                    title: "Alto contraste"; note: "Bordes y texto más marcados"
                    AcSwitch { objectName: "contrast"; text: "Alto contraste"; on: root.look.contrast; onClicked: settings.setLook("contrast", !root.look.contrast) }
                }
                SettingsRow {
                    title: "Colores de las series"; note: "Gráficas y diagramas de Bode, polos y señales"
                    extra: Row {
                        topPadding: 5
                        spacing: 4
                        Repeater { model: root.look.swatches; Rectangle { required property string modelData; width: 16; height: 16; radius: 4; color: modelData } }
                    }
                    AcSegmented { objectName: "vision"; controlled: true; model: ["Estándar", root.width < 420 ? "Daltonismo" : "Aptos para daltonismo"]; currentIndex: root.look.vision ? 1 : 0; onPicked: index => settings.setLook("vision", index === 1) }
                }
                SettingsRow {
                    title: "Densidad"; note: "Compacta muestra más filas en tablas y listas"
                    AcSegmented { objectName: "density"; controlled: true; model: ["Cómoda", "Compacta"]; currentIndex: root.look.density === "compact" ? 1 : 0; onPicked: index => settings.setLook("density", index === 1) }
                }
                SettingsRow {
                    small: true
                    title: "Animaciones"; note: "Desactívalas si te marean; el paso a paso se ve igual"
                    AcSwitch { objectName: "motion"; text: "Animaciones"; on: root.look.motion; onClicked: settings.setLook("motion", !root.look.motion) }
                }
                SettingsRow {
                    title: "Idioma de «Lógica digital»"; note: "Es la única página traducida. Se aplica al volver a abrir la app"
                    OptionBox { objectName: "digitalLanguage"; width: 150; name: "Idioma de Lógica digital"; options: settings.languages; value: settings.digitalLanguage; onChosen: id => settings.setDigitalLanguage(id) }
                }
            }

            SettingsBlock {
                id: profile
                title: "Perfil · sale en portadas e informes"
                note: "En los informes que aún no has empezado y en los proyectos nuevos. Los que ya tienes no cambian."
                TextRow { key: "name"; title: "Nombre"; note: "Para el saludo de Inicio y como autor en informes y proyectos" }
                TextRow { key: "school"; title: "Escuela" }
                TextRow { key: "degree"; title: "Grado"; size: 320; note: "Vacío, el de la asignatura" }
                TextRow { key: "course"; title: "Curso"; size: 90; hint: "3A" }
                TextRow { key: "group"; title: "Grupo de laboratorio"; size: 90; note: "En las portadas que llevan grupo y en la cabecera" }
                TextRow { key: "partners"; title: "Compañeros habituales"; note: "Separados por comas; se añaden contigo al crear un proyecto" }
            }

            SettingsBlock {
                id: reports
                title: "Informes"
                note: "Cada informe guarda su propio diseño; esto solo decide con qué empieza uno nuevo."
                SettingsRow {
                    title: "Diseño por defecto"; note: "Lo puedes cambiar en cada informe"
                    OptionBox { objectName: "design"; width: 210; name: "Diseño por defecto"; options: settings.designs; value: root.v.design; onChosen: id => settings.setDesign(id) }
                }
                SettingsRow {
                    title: "Idioma de títulos y leyendas"; note: "Índex/Índice, Figura/Fig., Taula/Tabla…"
                    AcSegmented { objectName: "lang"; controlled: true; model: settings.langs.map(l => l.name); currentIndex: settings.langs.findIndex(l => l.id === root.v.lang); onPicked: index => settings.setText("lang", settings.langs[index].id) }
                }
                FlagRow { key: "cover"; title: "Portada" }
                FlagRow { key: "toc"; title: "Índice"; note: "Con número de página real tras maquetar" }
                FlagRow { key: "auto_date"; title: "Fecha de hoy en la portada" }
                SettingsRow {
                    small: true
                    title: "Ver los diseños"
                    AcButton { objectName: "openReports"; small: true; text: "Abrir Informes"; onClicked: nav.go("reports") }
                }
            }

            SettingsBlock {
                id: projects
                title: "Proyectos"
                SettingsRow {
                    id: checks
                    property bool editing: false
                    small: true
                    title: "Checklist de entrega por defecto"; note: "Se añade con «Aplicar plantilla» en la checklist de un proyecto"
                    error: settings.errors["template"] ?? ""
                    AcButton { objectName: "editTemplate"; small: true; text: checks.editing ? "Cerrar" : "Editar · " + root.v.count; onClicked: checks.editing = !checks.editing }
                }
                Item {
                    visible: checks.editing
                    width: parent.width
                    height: visible ? lines.implicitHeight + 14 : 0
                    NoteBox { id: lines; objectName: "template"; x: 18; width: parent.width - 36; label: "Una línea por punto"; lines: 9; value: root.v.template; onEdited: text => settings.setText("template", text) }
                }
                FlagRow { key: "as_list"; inverted: true; title: "Tablero de tareas"; note: "Por hacer · En curso · Hecho. Si lo apagas, las tareas se ven como lista" }
                SettingsRow {
                    small: true
                    title: "Tamaño máximo por archivo"; note: "En el banco de archivos de cada proyecto"
                    OptionBox { objectName: "max_mb"; width: 100; name: "Tamaño máximo por archivo"; options: settings.sizes; value: root.v.max_mb; onChosen: id => settings.setNumber("max_mb", id) }
                }
                SettingsRow {
                    title: "Tipos que acepta el banco"; note: "Los de otras clases, como un .zip, se aceptan siempre"
                    Grid {
                        columns: root.width < 420 ? 2 : 4
                        spacing: 6
                        Repeater { model: settings.types; ToggleChip { required property var modelData; objectName: "type_" + modelData.id; text: modelData.name; on: modelData.on; onClicked: settings.toggleType(modelData.id) } }
                    }
                }
            }

            SettingsBlock {
                id: review
                title: "Repaso"
                note: "Vale también para lo que ya tienes a medias: las fechas se vuelven a calcular. Si vuelves a fallar en el cuaderno, toca al día siguiente."
                SettingsRow {
                    title: "Aciertos seguidos para superar"; note: "Cuaderno de errores · en días distintos"
                    AcSegmented { objectName: "hits"; controlled: true; model: settings.hits; currentIndex: settings.hits.indexOf(String(root.v.hits)); onPicked: index => settings.setNumber("hits", Number(settings.hits[index])) }
                }
                TextRow { key: "gaps"; title: "Días entre repasos"; size: 120; note: "Cuaderno de errores · tras el primer acierto, el segundo…, separados por comas; si faltan, se repite el último" }
                TextRow { key: "practice_gaps"; title: "Días hasta repetir un ejercicio"; size: 120; note: "Practicar · si te ha costado, si bien y si fácil" }
                FlagRow { key: "notify"; title: "Avisar en Inicio cuando toque repasar" }
            }

            SettingsBlock {
                id: statements
                title: "Enunciados"
                FlagRow { key: "ai_read"; title: "Segunda lectura con la IA de este equipo"; note: "En Física y en Circuitos lee los enunciados que la app no entiende; en Física, además, comprueba los que sí. Hace falta tener Ollama con el modelo qwen3:4b. Nada sale del equipo. Sin tarjeta gráfica tarda y ocupa el procesador" }
            }

            SettingsBlock {
                id: search
                title: "Búsqueda (Ctrl+K)"
                FlagRow { key: "recents"; title: "Recordar lo último que has abierto desde la búsqueda"; note: "Se guarda solo en este equipo. Si lo apagas, se borra" }
                SettingsRow {
                    small: true
                    title: "Borrar recientes"
                    AcButton { objectName: "clearRecents"; small: true; text: "Borrar"; enabled: settings.hasRecents; onClicked: settings.clearRecents() }
                }
                FlagRow { key: "search_projects"; title: "Buscar también en proyectos y sus archivos"; note: "Por el nombre, el pie y las etiquetas; no dentro del archivo" }
            }

            SettingsBlock {
                id: keys
                title: "Atajos de teclado"
                Repeater {
                    model: [["Buscar en todo", "Ctrl", "K"], ["Ajustes", "Ctrl", ","], ["Atrás", "Alt", "←"], ["Adelante", "Alt", "→"], ["Cerrar búsqueda o ventana", "Esc"], ["Siguiente resultado", "↓"], ["Abrir resultado", "Intro"]]
                    SettingsRow {
                        id: key
                        required property var modelData
                        small: true
                        title: modelData[0]
                        Row { spacing: 4; Accessible.role: Accessible.StaticText; Accessible.name: key.modelData.slice(1).join("+"); Repeater { model: key.modelData.slice(1); Keycap { required property string modelData; text: modelData } } }
                    }
                }
            }

            SettingsBlock {
                id: data_
                title: "Datos"
                note: "La copia lleva asignaturas, notas, proyectos con sus archivos, informes, cuaderno de errores y estos ajustes, menos la apariencia."
                SettingsRow {
                    title: "Carpeta de datos"; note: settings.folder
                    AcButton { objectName: "openFolder"; text: "Abrir carpeta de datos"; enabled: settings.folder !== ""; onClicked: settings.openFolder() }
                }
                SettingsRow {
                    objectName: "backupRow"
                    title: "Copia de seguridad"; note: settings.restore.text; error: settings.dataErrors.backup
                    Row {
                        spacing: 8
                        visible: !settings.restore.pending
                        AcButton { objectName: "backup"; text: settings.busy ? "Espera…" : "Crear…"; enabled: !settings.busy && settings.folder !== ""; onClicked: settings.backup() }
                        AcButton { objectName: "restore"; visible: !settings.busy; text: "Recuperar…"; enabled: settings.folder !== ""; onClicked: settings.openBackup() }
                    }
                    Row {
                        spacing: 8
                        visible: settings.restore.pending
                        AcButton { objectName: "restoreCancel"; text: "No cambiar"; onClicked: settings.cancelRestore() }
                        AcButton { objectName: "restoreClose"; kind: "primary"; text: "Cerrar la app"; onClicked: settings.closeApp() }
                    }
                }
                SettingsRow {
                    visible: settings.restore.before.length > 0
                    title: "Volver a lo de antes"; note: "Lo que había al recuperar una copia. Sigue en la carpeta de datos hasta que la borres tú"
                    AcButton { objectName: "restoreBack"; text: "Volver…"; enabled: !settings.busy; onClicked: undo.open() }
                }
                SettingsRow {
                    objectName: "spareRow"
                    title: "Espacio en disco"; note: settings.spare.text; error: settings.dataErrors.spare
                    AcButton { objectName: "spare"; text: settings.busy ? "Espera…" : settings.spare.any ? "Borrarlos…" : "Buscar lo que sobra"; enabled: !settings.busy && settings.folder !== ""; onClicked: settings.spare.any ? free.open() : settings.lookForSpare() }
                }
                SettingsRow {
                    title: "Asignaturas"; note: "En JSON, para pasarlas a otro equipo"
                    Row {
                        spacing: 8
                        AcButton { objectName: "exportSubjects"; text: "Exportar…"; enabled: settings.folder !== ""; onClicked: settings.exportSubjects() }
                        AcButton { objectName: "importSubjects"; text: "Importar…"; enabled: settings.folder !== ""; onClicked: settings.importSubjects() }
                    }
                }
                SettingsRow {
                    title: "Ajustes"; note: "Los de esta pantalla, con la apariencia"
                    Row {
                        spacing: 8
                        AcButton { objectName: "exportSettings"; text: "Exportar…"; onClicked: settings.exportSettings() }
                        AcButton { objectName: "importSettings"; text: "Importar…"; onClicked: settings.importSettings() }
                    }
                }
            }

            SettingsBlock {
                id: parts
                title: "Componentes opcionales"
                SettingsRow { visible: settings.components.length === 0; title: settings.busy ? "Buscando…" : "Sin comprobar" }
                Repeater {
                    model: settings.components
                    SettingsRow {
                        id: part
                        required property var modelData
                        objectName: "component"
                        small: true
                        title: modelData.name; note: modelData.note
                        AcPill { text: part.modelData.state; tone: part.modelData.found ? "ok" : "mute" }
                    }
                }
            }

            SettingsBlock {
                id: about
                title: "Acerca de"
                SettingsRow {
                    small: true
                    title: "AcademicCore " + settings.version; note: "Licencia MIT · funciona sin conexión"
                    AcButton { objectName: "diagnosis"; kind: "ghost"; text: "Diagnóstico"; onClicked: details.visible = !details.visible }
                }
                Item {
                    id: details
                    visible: false
                    width: parent.width
                    height: visible ? info.implicitHeight + 16 : 0
                    TextEdit {
                        id: info
                        objectName: "diagnosisText"
                        x: 18
                        width: parent.width - 36
                        text: settings.diagnosis
                        readOnly: true
                        selectByMouse: true
                        wrapMode: TextEdit.WrapAnywhere
                        color: Theme.secondary
                        selectionColor: Theme.accent_soft
                        selectedTextColor: Theme.ink
                        font.family: "monospace"
                        font.pixelSize: 12
                        Accessible.name: "Información para diagnosticar un problema"
                    }
                }
            }
        }
    }

    Connections { target: settings; function onArchiveReady() { restoring.open() } }
    AcConfirmDialog {
        id: restoring
        objectName: "restoreDialog"
        width: Math.min(400, parent ? parent.width - 40 : 400)
        title: "¿Recuperar esta copia?"
        message: settings.restore.ask
        acceptText: "Recuperar"
        onAccepted: settings.confirmRestore()
        onRejected: settings.cancelRestore()
    }
    AcConfirmDialog {
        id: undo
        objectName: "undoDialog"
        width: Math.min(400, parent ? parent.width - 40 : 400)
        title: "¿Volver a lo de antes?"
        message: "Se pone lo de la carpeta «" + (settings.restore.before[0] ?? "") + "» al volver a abrir la app. Lo de ahora se guarda aparte."
        acceptText: "Volver"
        onAccepted: settings.goBack(settings.restore.before[0])
    }
    AcConfirmDialog {
        id: free
        objectName: "spareDialog"
        width: Math.min(400, parent ? parent.width - 40 : 400)
        title: "¿Borrar lo que no se usa?"
        message: settings.spare.ask
        acceptText: "Borrar"
        onAccepted: settings.freeSpare()
    }
    AcConfirmDialog {
        id: confirm
        title: "¿Volver a los ajustes de fábrica?"
        message: "Se pierden la plantilla de entrega y la regla de repaso que hayas puesto. El perfil, los proyectos y los informes no se tocan."
        acceptText: "Restablecer"
        onAccepted: settings.reset()
    }
}
