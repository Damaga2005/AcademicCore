// SPDX-License-Identifier: MIT
// UI-10, «Señales y Fourier»: una señal escrita, o la base de una periódica, y su espectro.
import QtQuick
import QtQuick.Dialogs
import QtQuick.Layouts

PageFlick {
    id: root
    objectName: "fourierPage"
    spacing: 18
    readonly property real room: width - 14
    Component.onCompleted: fou.start()
    Component.onDestruction: fou.leave()
    FileDialog {
        id: fouPhotoDialog
        title: "Elegir foto de gráfica o señal"
        nameFilters: ["Imágenes (*.png *.jpg *.jpeg *.bmp *.webp)", "Todos (*)"]
        onAccepted: fou.fromPhotoFile(selectedFile)
    }
    Column {
        width: root.room
        spacing: 4
        AcText { width: parent.width; wrapMode: Text.WordWrap; text: "Señales y Fourier"; font.pixelSize: 26; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading; Accessible.name: text }
        AcText { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Theme.secondary; text: "Con periodo, lo escrito es la base x_b(t) y se repite cada T: coeficientes a_k, espectro, potencia y autocorrelación. Sin periodo, la señal sola: X(f) y energía." }
    }
    WaveInput { width: root.room }
    Flow {
        width: root.room
        spacing: 8
        AcButton { objectName: "fourierPhotoSignal"; kind: "ghost"; small: true; text: "Foto de gráfica / señal…"; onClicked: fouPhotoDialog.open() }
        AcButton { objectName: "fourierPasteSignal"; kind: "ghost"; small: true; text: "Pegar captura de señal (OCR)"; onClicked: fou.pasteSignal() }
    }
    WaveSpectrum { visible: fou.view.ready; width: root.room }
    WavePower { visible: fou.view.ready; width: root.room }
    FoldCard {
        id: synthCard
        objectName: "fourierSynthCard"
        width: root.room
        heading: "Síntesis de Fourier desde coeficientes"
        AcText { width: synthCard.inside; wrapMode: Text.WordWrap; font.pixelSize: 12; color: Theme.secondary; text: "Escribe pares k: valor (real, a+bj o M∠φ°) para reconstruir x(t) y comprobar Parseval." }
        RowLayout {
            width: synthCard.inside
            spacing: 8
            CommitField { id: synthField; objectName: "fourierSynthInput"; Layout.fillWidth: true; name: "Coeficientes c_k"; value: fou.synth.text ?? ""; placeholderText: "0: 0,5; 1: 0,6366∠-90°; 3: 0,2122∠-90°"; onCommitted: text => fou.synthesize(text) }
            AcButton { objectName: "fourierSynthFromAbove"; visible: (fou.view.periodic ?? false) && (fou.view.ready ?? false); small: true; text: "Cargar de arriba"; onClicked: fou.loadFromAbove() }
            AcButton { objectName: "fourierSynthRun"; small: true; kind: "primary"; text: "Sintetizar"; onClicked: fou.synthesize(synthField.text) }
        }
        WarnNote { visible: (fou.synth.error ?? "") !== ""; width: synthCard.inside; text: fou.synth.error ?? "" }
        SimKpis { visible: fou.synth.ready ?? false; width: synthCard.inside; rows: fou.synth.kpi ?? [] }
        AcPlot { visible: fou.synth.ready ?? false; width: synthCard.inside; height: 240; figure: fou.synthPlot }
        AcText { visible: (fou.synth.ready ?? false) && (fou.synth.check?.text ?? "") !== ""; width: synthCard.inside; wrapMode: Text.WordWrap; font.pixelSize: 12; color: (fou.synth.check?.ok ?? false) ? Theme.success_ink : Theme.warning_ink; text: ((fou.synth.check?.ok ?? false) ? "✓ " : "⚠ ") + (fou.synth.check?.text ?? "") + " · " + (fou.synth.check?.note ?? "") }
    }
    MoreTools { width: root.room; area: "engineering/fourier" }
}
