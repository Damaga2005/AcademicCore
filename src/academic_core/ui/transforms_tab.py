"""Pestana 15: transformadas y compresion."""

from __future__ import annotations
import html
from academic_core.domain.signals.library import Tone
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSpinBox,
    QSplitter,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)
from academic_core.ui.signals_plots import (
    StemPlotWidget,
)


class TransformsTabMixin:
    # ---------------------------------------------------------------------------
    # Tab 15: Transformadas y compresion (DCT/KLT/wavelet/imagen/LPC)
    # ---------------------------------------------------------------------------
    def _create_transforms_tab(self) -> QWidget:
        w = QWidget()
        lay = QHBoxLayout(w)
        ctrl_box = QGroupBox("Parametros de transformadas")
        ctrl_lay = QVBoxLayout(ctrl_box)
        ctrl_lay.addWidget(QLabel("Wavelet:"))
        self.combo_wavelet = QComboBox()
        self.combo_wavelet.addItems(["haar", "db2"])
        ctrl_lay.addWidget(self.combo_wavelet)
        ctrl_lay.addWidget(QLabel("Niveles:"))
        self.spin_wave_levels = QSpinBox()
        self.spin_wave_levels.setRange(1, 4)
        self.spin_wave_levels.setValue(2)
        ctrl_lay.addWidget(self.spin_wave_levels)
        btn = QPushButton("Analizar transformadas y compresion")
        btn.setProperty("class", "primary")
        btn.clicked.connect(self._run_transforms)
        ctrl_lay.addWidget(btn)
        ctrl_lay.addStretch(1)
        right = QSplitter(Qt.Orientation.Vertical)
        self.plot_transforms = StemPlotWidget("Coeficientes wavelet (DWT multinivel)")
        self.txt_transforms_res = QTextBrowser()
        right.addWidget(self.plot_transforms)
        right.addWidget(self.txt_transforms_res)
        right.setStretchFactor(0, 1)
        right.setStretchFactor(1, 1)
        lay.addWidget(ctrl_box, 1)
        lay.addWidget(right, 2)
        return w

    def _run_transforms(self) -> None:
        try:
            wavelet = self.combo_wavelet.currentText()
            levels = self.spin_wave_levels.value()
            sig = list(self.svc.sample_tones([Tone(1.0, 440.0, waveform="sin"), Tone(0.5, 880.0, waveform="sin")], 8000.0, 512).values)
            coeffs = self.svc.wavelet_dwt(sig, wavelet, levels)
            rec = self.svc.wavelet_idwt(coeffs, wavelet, levels, original_length=len(sig))
            err_max = self.svc.reconstruction_max_abs_error(sig, rec)
            img = [[float((r * 4 + c * 2 + (30 if (r // 8 + c // 8) % 2 else 0)) % 256) for c in range(32)] for r in range(24)]
            comp = self.svc.compress_image_grayscale(img, 75)
            dct_sig = self.svc.dct_transform(sig[:64])
            lpc = self.svc.lpc_encode(sig, 4)
            self.plot_transforms.set_discrete_series("DWT", list(range(len(coeffs))), coeffs)
            self.plot_transforms.set_status(
                f"{wavelet}, {levels} niveles · x = sen 440 Hz + 0,5·sen 880 Hz · 512 muestras, fs 8000 Hz")
            self.txt_transforms_res.setHtml(
                "<b>Wavelet " + html.escape(wavelet) + "</b> niveles=" + html.escape(str(levels)) + ", error max de reconstruccion=" + html.escape(f"{err_max:.2e}") + "<br/>"
                + "<b>Imagen DCT</b>: PSNR=" + html.escape(f"{comp.psnr_db:.2f}") + " dB, ratio=" + html.escape(f"{comp.compression_ratio:.1f}") + "x, bytes estimados=" + html.escape(str(comp.estimated_bytes)) + "<br/>"
                + "<b>LPC(4)</b> coeficientes: " + html.escape(", ".join(f"{c:.3f}" for c in lpc.predictor_coeffs)) + ", estable=" + html.escape(str(lpc.is_stable)) + "<br/>"
                + "DCT-II: primer coeficiente=" + html.escape(f"{dct_sig[0]:.3f}")
            )
        except Exception as exc:
            self.txt_transforms_res.setHtml("<b>Error:</b> " + html.escape(str(exc)))

