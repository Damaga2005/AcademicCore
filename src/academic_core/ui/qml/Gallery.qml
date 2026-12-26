// SPDX-License-Identifier: MIT
import QtQuick
import QtQuick.Controls.Basic

// Muestra de todos los componentes, para tests y capturas. No es una pantalla de la app.
ApplicationWindow {
    id: win
    width: 1440; height: 900
    color: Theme.ground
    title: "AcademicCore · componentes QML"

    Column {
        x: 32; y: 24
        width: win.width - 64
        spacing: 18

        AcText { text: "Componentes"; font.pixelSize: 26; font.weight: Font.DemiBold }
        AcTabs { width: parent.width; model: ["Resumen", "Actividades", "Notas"] }

        Row {
            spacing: 18
            AcScene3D { width: 560; height: 240 }
            AcTiming { width: 560 }
            AcSpectrogram { width: 560; height: 220 }
            AcPlot { width: 560; height: 240; Accessible.name: "Gráfica de ejemplo" }
            AcCard {
                width: 560; title: "Carpetas"
                Row {
                    spacing: 16
                    AcFolderCard { text: "Señales y Sistemas"; note: "3 archivos"; sheets: [{title: "Tema 1. Fourier", kind: "PDF", tone: "pdf"}, {title: "Pizarra", kind: "JPG", tone: "image"}, {title: "Resumen", kind: "DOCX", tone: "text"}] }
                    AcFolderCard { text: "Cálculo"; note: "Sin archivos" }
                }
            }
            AcCard {
                width: 440; title: "Botones y selección"
                Row {
                    spacing: 8
                    AcButton { text: "Normal" }
                    AcButton { text: "Principal"; kind: "primary" }
                    AcButton { text: "Pequeño"; small: true }
                    AcButton { text: "Deshabilitado"; enabled: false }
                }
                AcSegmented { model: ["Semana", "Mes"] }
                Row {
                    spacing: 6
                    AcPill { text: "Neutro" }
                    AcPill { text: "Correcto"; tone: "ok" }
                    AcPill { text: "Aviso"; tone: "warn" }
                    AcPill { text: "Error"; tone: "bad" }
                    AcPill { text: "Acento"; tone: "accent" }
                }
                AcTag { text: "A"; tone: "warn" }
                AcCheckBox { text: "Casilla marcada"; checked: true }
                AcCheckBox { text: "Casilla sin marcar" }
                AcSwitch { text: "Interruptor"; on: true }
                AcIcon { path: '<path d="M3 3v18h18"/><path d="M7 15l4-5 3 3 5-7"/>'; color: Theme.accent }
            }
            AcCard {
                width: 300; title: "Entradas"
                AcField { width: parent.width; label: "Nombre"; placeholderText: "Escribe…" }
                AcDateField { width: parent.width; label: "Fecha" }
                AcComboBox { width: parent.width; model: ["Circuitos", "Señales", "Física"] }
                AcProgressBar { width: parent.width; value: 0.6 }
                Row {
                    spacing: 8
                    AcButton { text: "Aviso"; onClicked: toast.show("Guardado") }
                    AcButton { text: "Menú"; onClicked: menu.popup() }
                }
                Row {
                    spacing: 8
                    AcButton { text: "Confirmar"; onClicked: confirm.open() }
                    AcButton { text: "Visor"; onClicked: viewer.open() }
                    AcButton { text: "Formulario"; onClicked: form.open() }
                }
            }
            AcCard {
                width: 560
                AcCardHead { width: parent.width; title: "Tabla"; note: "con nota"; AcLink { text: "Enlace ›" } }
                AcTable {
                    width: parent.width
                    headers: ["Asignatura", "Curso", "Nota"]
                    rows: [["Circuitos", "1", "8,5"], ["Señales", "2", "7,0"], ["Física", "1", "9,1"]]
                }
            }
        }
    }

    AcToast { id: toast; objectName: "toast" }
    AcMenu { id: menu; objectName: "menu"; Action { text: "Abrir" } Action { text: "Borrar"; enabled: false } }
    AcConfirmDialog { id: confirm; objectName: "confirm"; title: "¿Borrar?"; message: "No se puede deshacer." }
    AcFormDialog { id: form; title: "Formulario"; AcField { width: parent.width; label: "Nombre" } }
    AcViewer { id: viewer; objectName: "viewer"; title: "Visor"; AcText { anchors.centerIn: parent; text: "Contenido a pantalla completa" } }
}
