"""Pestana 6: cuantizacion ADC."""

from __future__ import annotations
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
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
from academic_core.ui.theme import live as _C
from academic_core.ui.workspace import button_icon
from academic_core.domain.signals.audio_lab import (
    AudioDitherQuantizer,
    AudioPlaybackService,
    AudioSynthesizer,
    DitherKind,
)
from academic_core.ui.signals_plots import (
    QuantizationPlotWidget,
)


class QuantizationTabMixin:
    # ---------------------------------------------------------------------------
    # Tab 6: Cuantización ADC y SQNR (Staircase Q(x) + Error Curve e(x))
    # ---------------------------------------------------------------------------
    def _create_quantization_tab(self) -> QWidget:
        w = QWidget()
        lay = QHBoxLayout(w)

        ctrl_box = QGroupBox("Parámetros del Cuantizador Uniforme")
        ctrl_lay = QVBoxLayout(ctrl_box)

        ctrl_lay.addWidget(QLabel("Número de bits B (resolución):"))
        self.spin_bits = QSpinBox()
        self.spin_bits.setRange(1, 16)
        self.spin_bits.setValue(3)
        ctrl_lay.addWidget(self.spin_bits)

        ctrl_lay.addWidget(QLabel("Rango dinámico Vmax (+/- Volts):"))
        self.spin_vmax = QDoubleSpinBox()
        self.spin_vmax.setRange(0.1, 100.0)
        self.spin_vmax.setValue(1.0)
        ctrl_lay.addWidget(self.spin_vmax)

        ctrl_lay.addWidget(QLabel("Tipo de Cuantizador:"))
        self.combo_q_type = QComboBox()
        self.combo_q_type.addItems(["Mid-tread (cero en escalón)", "Mid-rise (cero en transición)"])
        ctrl_lay.addWidget(self.combo_q_type)

        btn_eval_q = QPushButton("Analizar cuantización y SQNR")
        btn_eval_q.setProperty("class", "primary")
        btn_eval_q.clicked.connect(self._run_quantization)
        ctrl_lay.addWidget(btn_eval_q)

        ctrl_lay.addWidget(QLabel("Dither Auditivo:"))
        self.combo_q_dither = QComboBox()
        self.combo_q_dither.addItems(["Sin Dither (Truncado)", "Dither RPDF (Uniforme)", "Dither TPDF (Triangular)", "Noise Shaping (Orden 1)"])
        ctrl_lay.addWidget(self.combo_q_dither)

        btn_play_q = button_icon(QPushButton("Escuchar audio cuantizado"), "volume-2")
        btn_play_q.setToolTip("Escucha el efecto de reducir la resolución en bits y comprueba cómo el dither TPDF o noise shaping elimina la distorsión armónica.")
        btn_play_q.clicked.connect(self._play_quantization_audio)
        ctrl_lay.addWidget(btn_play_q)

        btn_stop_q = button_icon(QPushButton("Detener audio"), "square")
        btn_stop_q.clicked.connect(AudioPlaybackService.stop)
        ctrl_lay.addWidget(btn_stop_q)
        ctrl_lay.addStretch(1)

        right_splitter = QSplitter(Qt.Orientation.Vertical)
        self.plot_quant = QuantizationPlotWidget("Curva de Cuantización Q(x) y Error e(x)")
        self.txt_quant_res = QTextBrowser()
        right_splitter.addWidget(self.plot_quant)
        right_splitter.addWidget(self.txt_quant_res)
        right_splitter.setStretchFactor(0, 1)
        right_splitter.setStretchFactor(1, 1)

        lay.addWidget(ctrl_box, 1)
        lay.addWidget(right_splitter, 2)
        return w

    def _run_quantization(self) -> None:
        num_bits = self.spin_bits.value()
        v_max = self.spin_vmax.value()
        is_mid_tread = self.combo_q_type.currentIndex() == 0

        q_par = self.svc.quantizer_parameters(num_bits, -v_max, v_max)
        delta = q_par.step_size_delta
        noise_power = q_par.theoretical_noise_power
        sqnr_db = q_par.theoretical_sqnr_db

        html_out = [
            f"<h3>Análisis de Cuantizador Uniforme (B = {num_bits} bits)</h3>",
            f"<p><b>Paso de cuantización (Delta)</b>: <b>{delta:.6f} V</b><br>",
            f"<b>Número de niveles de cuantización (2^B)</b>: <b>{q_par.num_levels} niveles</b><br>",
            f"<b>Potencia de ruido de cuantización (sigma_e^2 = Delta^2 / 12)</b>: {noise_power:.8f} V²</p>",
            f"<p><b>Relación Señal a Ruido Teórica (SQNR)</b>: <span style='color:{_C.success_ink}; font-weight:bold; font-size:14px;'>"
            f"SQNR ≈ 6.02·B + 1.76 = {sqnr_db:.2f} dB</span></p>",
            "<hr>",
            "<p><i>Propiedades de Examen:</i><br>",
            "• Cada bit adicional añade exactamente <b>+6.02 dB</b> a la relación señal a ruido de cuantización.<br>",
            "• El error de cuantización se mantiene estrictamente acotado en <code>[-Delta/2, +Delta/2]</code> siempre que no exista saturación (clipping).<br>",
            "• Si <code>|x| &gt; Vmax</code>, se produce sobrecarga en amplitud y el error crece linealmente.</p>",
        ]
        self.txt_quant_res.setHtml("".join(html_out))

        if hasattr(self, "plot_quant"):
            self.plot_quant.set_quantizer(num_bits=num_bits, v_max=v_max, mid_tread=is_mid_tread)

    def _play_quantization_audio(self) -> None:
        """Synthesize and play audio demonstrating word-length reduction and dithering."""
        num_bits = self.spin_bits.value()
        dither_idx = self.combo_q_dither.currentIndex()
        dither_modes = [DitherKind.NONE, DitherKind.RPDF, DitherKind.TPDF, DitherKind.NOISE_SHAPING]
        dither_kind = dither_modes[min(dither_idx, len(dither_modes) - 1)]

        tone = AudioSynthesizer.generate_sine(freq=440.0, duration_s=1.2, sample_rate=44100, amplitude=0.7)
        res = AudioDitherQuantizer.quantize(tone, bits=num_bits, dither_kind=dither_kind)
        AudioPlaybackService.play_samples(res.quantized_samples, sample_rate=44100)

