"""Pestana 12: sintesis de Fourier y Gibbs."""

from __future__ import annotations
import math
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
from academic_core.ui.workspace import Tabs, button_icon
from academic_core.domain.signals.audio_lab import (
    AudioPlaybackService,
)
from academic_core.domain.signals.fourier_synth import (
    FourierSeriesSynthesizer,
    GaborUncertaintyEngine,
    SmoothingWindow,
    WaveformPreset,
)
from academic_core.ui.signals_plots import (
    GibbsOscilloscopeWidget,
    HarmonicBarPlotWidget,
)


class FourierSynthTabMixin:
    # ---------------------------------------------------------------------------
    # Tab 12: Síntesis de Fourier, Fenómeno de Gibbs y Espectrograma (Falstad Pro)
    # ---------------------------------------------------------------------------
    def _create_fourier_synth_tab(self) -> QWidget:
        w = QWidget()
        lay = QHBoxLayout(w)

        ctrl_box = QGroupBox("Síntesis de Fourier y Control de Armónicos")
        ctrl_lay = QVBoxLayout(ctrl_box)

        ctrl_lay.addWidget(QLabel("Forma de onda periódica base:"))
        self.combo_fourier_preset = QComboBox()
        self.combo_fourier_preset.addItems([
            "Onda Cuadrada (Armónicos impares 1/k)",
            "Diente de Sierra (Todos los armónicos 1/k)",
            "Onda Triangular (Armónicos impares 1/k²)",
            "Media Onda Rectificada",
            "Onda Completa Rectificada",
            "Tren de Pulsos Unipolares",
        ])
        self.combo_fourier_preset.currentIndexChanged.connect(lambda _: self._run_fourier_synth_analysis())
        ctrl_lay.addWidget(self.combo_fourier_preset)

        ctrl_lay.addWidget(QLabel("Frecuencia fundamental f0 (Hz):"))
        self.spin_fourier_f0 = QDoubleSpinBox()
        self.spin_fourier_f0.setRange(20.0, 5000.0)
        self.spin_fourier_f0.setValue(440.0)
        self.spin_fourier_f0.valueChanged.connect(lambda _: self._run_fourier_synth_analysis())
        ctrl_lay.addWidget(self.spin_fourier_f0)

        ctrl_lay.addWidget(QLabel("Número de armónicos K (1 a 32):"))
        self.spin_fourier_k = QSpinBox()
        self.spin_fourier_k.setRange(1, 32)
        self.spin_fourier_k.setValue(11)
        self.spin_fourier_k.valueChanged.connect(lambda _: self._run_fourier_synth_analysis())
        ctrl_lay.addWidget(self.spin_fourier_k)

        ctrl_lay.addWidget(QLabel("Filtro Suavizador / Mitigador de Gibbs:"))
        self.combo_fourier_smooth = QComboBox()
        self.combo_fourier_smooth.addItems([
            "Sin Suavizado (Rizado de Gibbs puro)",
            "Aproximación σ de Lanczos (sinc)",
            "Media Aritmética de Fejér / Cesàro",
            "Ventana Hann en Armónicos",
            "Ventana Hamming en Armónicos",
        ])
        self.combo_fourier_smooth.currentIndexChanged.connect(lambda _: self._run_fourier_synth_analysis())
        ctrl_lay.addWidget(self.combo_fourier_smooth)

        btn_eval_fourier = QPushButton("Sintetizar serie de Fourier")
        btn_eval_fourier.setProperty("class", "primary")
        btn_eval_fourier.clicked.connect(lambda: self._run_fourier_synth_analysis())
        ctrl_lay.addWidget(btn_eval_fourier)

        btn_play_fourier = button_icon(QPushButton("Escuchar timbre sintetizado"), "volume-2")
        btn_play_fourier.setToolTip("Reproduce el audio del timbre armónico sintetizado con K armónicos.")
        btn_play_fourier.clicked.connect(lambda: self._play_fourier_audio(smoothed=False))
        ctrl_lay.addWidget(btn_play_fourier)

        btn_play_smoothed = button_icon(QPushButton("Escuchar con filtro Lanczos"), "volume-2")
        btn_play_smoothed.setToolTip("Reproduce el audio suavizado sin el rizado de alta frecuencia de Gibbs.")
        btn_play_smoothed.clicked.connect(lambda: self._play_fourier_audio(smoothed=True))
        ctrl_lay.addWidget(btn_play_smoothed)

        btn_stop_fourier = button_icon(QPushButton("Detener audio"), "square")
        btn_stop_fourier.clicked.connect(AudioPlaybackService.stop)
        ctrl_lay.addWidget(btn_stop_fourier)
        ctrl_lay.addStretch(1)

        # Right Splitter: Graphic tabs on top, HTML report on bottom
        right_splitter = QSplitter(Qt.Orientation.Vertical)
        self.graph_tabs_fourier = Tabs()

        self.plot_fourier_gibbs = GibbsOscilloscopeWidget("Forma de Onda Reconstruida y Rizado de Gibbs")
        self.plot_fourier_bars = HarmonicBarPlotWidget("Espectro de Magnitud de Armónicos |c_k|")

        self.graph_tabs_fourier.addTab(self.plot_fourier_gibbs, "Forma de Onda y Fenómeno de Gibbs")
        self.graph_tabs_fourier.addTab(self.plot_fourier_bars, "Distribución Armónica |c_k|")

        self.txt_fourier_res = QTextBrowser()
        self.txt_fourier_res.setOpenExternalLinks(True)

        right_splitter.addWidget(self.graph_tabs_fourier)
        right_splitter.addWidget(self.txt_fourier_res)
        right_splitter.setStretchFactor(0, 1)
        right_splitter.setStretchFactor(1, 1)

        lay.addWidget(ctrl_box, 1)
        lay.addWidget(right_splitter, 2)
        return w

    def _run_fourier_synth_analysis(self) -> None:
        if not hasattr(self, "combo_fourier_preset"):
            return

        preset_idx = self.combo_fourier_preset.currentIndex()
        preset_map = {
            0: WaveformPreset.SQUARE,
            1: WaveformPreset.SAWTOOTH,
            2: WaveformPreset.TRIANGLE,
            3: WaveformPreset.HALF_WAVE_RECTIFIED,
            4: WaveformPreset.FULL_WAVE_RECTIFIED,
            5: WaveformPreset.PULSE_TRAIN,
        }
        preset = preset_map.get(preset_idx, WaveformPreset.SQUARE)

        f0 = self.spin_fourier_f0.value()
        K = self.spin_fourier_k.value()

        smooth_idx = self.combo_fourier_smooth.currentIndex()
        smooth_map = {
            0: SmoothingWindow.NONE,
            1: SmoothingWindow.LANCZOS_SIGMA,
            2: SmoothingWindow.FEJER_CESARO,
            3: SmoothingWindow.HANN,
            4: SmoothingWindow.HAMMING,
        }
        smoothing = smooth_map.get(smooth_idx, SmoothingWindow.NONE)

        a0, harmonics = FourierSeriesSynthesizer.get_preset_harmonics(preset, f0=f0, max_harmonics_K=K, amplitude=1.0)
        report = FourierSeriesSynthesizer.analyze_gibbs(preset, f0=f0, num_harmonics_K=K, amplitude=1.0, smoothing=smoothing)

        t0 = 1.0 / f0
        num_pts = 500
        t_points = [i * (2.0 * t0) / float(num_pts) for i in range(num_pts + 1)]

        y_truncated = FourierSeriesSynthesizer.evaluate_waveform(a0, harmonics, f0, t_points, smoothing=SmoothingWindow.NONE)
        y_smoothed = FourierSeriesSynthesizer.evaluate_waveform(a0, harmonics, f0, t_points, smoothing=smoothing)

        y_ideal = []
        for t in t_points:
            t_rem = (t % t0) / t0
            if preset == WaveformPreset.SQUARE:
                y_ideal.append(1.0 if t_rem < 0.5 else -1.0)
            elif preset == WaveformPreset.SAWTOOTH:
                y_ideal.append(1.0 - 2.0 * t_rem)
            elif preset == WaveformPreset.TRIANGLE:
                y_ideal.append(1.0 - 4.0 * abs(t_rem - 0.5))
            else:
                y_ideal.append(1.0 if t_rem < 0.5 else 0.0)

        if hasattr(self, "plot_fourier_gibbs"):
            self.plot_fourier_gibbs.set_data(
                t_points=t_points,
                y_truncated=y_truncated,
                y_smoothed=y_smoothed if smoothing != SmoothingWindow.NONE else None,
                y_ideal=y_ideal,
                peak_t=report.measured_peak_time_sec,
                peak_val=report.measured_peak_value,
                overshoot_pct=report.measured_overshoot_pct,
                num_harmonics_K=K,
                nominal_plateau=report.nominal_plateau,
                step_jump=report.step_jump if report.has_discontinuity else None,
                theoretical_overshoot_pct=report.theoretical_overshoot_pct,
            )

        if hasattr(self, "plot_fourier_bars"):
            h_data = [(h.k, h.freq_hz, h.magnitude) for h in harmonics]
            self.plot_fourier_bars.set_harmonics(h_data, a0=a0, f0=f0)

        win_test = [math.exp(-0.5 * ((i - 32) / 10.0) ** 2) for i in range(65)]
        gabor_rep = GaborUncertaintyEngine.calculate_uncertainty(win_test, sample_rate=44100.0)

        total_p = a0 * a0 + sum(0.5 * h.magnitude * h.magnitude for h in harmonics)
        smooth_str = self.combo_fourier_smooth.currentText()
        gibbs_col = f"{_C.error_ink}" if report.has_gibbs_ripple else f"{_C.success_ink}"

        html_out = [
            f"<h3>Síntesis de Fourier y Análisis del Fenómeno de Gibbs (K = {K})</h3>",
            f"<p><b>Forma de Onda</b>: {self.combo_fourier_preset.currentText()} | <b>Frecuencia f0</b>: {f0:.1f} Hz (T0 = {t0*1000:.2f} ms)</p>",
            f"<p><b>Sobreoscilación Medida</b>: <span style='color:{gibbs_col}; font-weight:bold; font-size:14px;'>+{report.measured_overshoot_pct:.2f}%</span> (Límite teórico de Wilbraham-Gibbs: <b>+8.949%</b>)<br>",
            f"<b>Instante del primer pico</b>: t_peak = {report.measured_peak_time_sec*1000:.3f} ms (Teórico T0/(2K) = {report.theoretical_peak_time_sec*1000:.3f} ms)<br>",
            f"<b>Atenuación de Rizado</b>: <span style='color:{_C.success_ink}; font-weight:bold;'>{report.attenuation_at_peak_pct:.1f}%</span> con filtro: <i>{smooth_str}</i></p>",
            "<hr>",
            "<h4>Balance de Potencia (Teorema de Parseval):</h4>",
            f"<p>Potencia en los primeros {K} armónicos: <b>{total_p:.4f} W</b> | Componente continua a0: <b>{a0:.4f} V</b></p>",
            "<hr>",
            "<h4>Compromiso Tiempo-Frecuencia de Gabor-Heisenberg:</h4>",
            f"<p>• Duración eficaz Δt: <b>{gabor_rep.delta_t_sec*1000:.3f} ms</b><br>",
            f"• Ancho de banda eficaz Δf: <b>{gabor_rep.delta_f_hz:.1f} Hz</b><br>",
            f"• Producto de incertidumbre: <b>Δt · Δf = {gabor_rep.uncertainty_product:.5f}</b> (Límite teórico mínimo 1/(4π) ≈ {gabor_rep.theoretical_minimum:.5f})<br>",
            f"• Eficiencia respecto al óptimo Gabor: <b>{gabor_rep.relative_efficiency:.2f}x</b></p>",
        ]
        self.txt_fourier_res.setHtml("".join(html_out))

    def _play_fourier_audio(self, smoothed: bool = False) -> None:
        if not hasattr(self, "combo_fourier_preset"):
            return
        preset_idx = self.combo_fourier_preset.currentIndex()
        preset_map = {
            0: WaveformPreset.SQUARE,
            1: WaveformPreset.SAWTOOTH,
            2: WaveformPreset.TRIANGLE,
            3: WaveformPreset.HALF_WAVE_RECTIFIED,
            4: WaveformPreset.FULL_WAVE_RECTIFIED,
            5: WaveformPreset.PULSE_TRAIN,
        }
        preset = preset_map.get(preset_idx, WaveformPreset.SQUARE)
        f0 = self.spin_fourier_f0.value()
        K = self.spin_fourier_k.value()
        smooth_kind = SmoothingWindow.LANCZOS_SIGMA if smoothed else SmoothingWindow.NONE

        a0, harmonics = FourierSeriesSynthesizer.get_preset_harmonics(preset, f0=f0, max_harmonics_K=K, amplitude=1.0)
        audio = FourierSeriesSynthesizer.synthesize_audio_timbre(
            a0, harmonics, f0=f0, duration_s=1.2, sample_rate=44100, smoothing=smooth_kind
        )
        AudioPlaybackService.play_samples(audio, sample_rate=44100)

