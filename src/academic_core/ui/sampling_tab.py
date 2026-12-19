"""Pestana 1: muestreo y aliasing."""

from __future__ import annotations
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDoubleSpinBox,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSplitter,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)
from academic_core.ui.theme import live as _C
from academic_core.ui.workspace import Tabs, button_icon
from academic_core.domain.signals.audio_lab import (
    AcousticAliasingEngine,
    AudioPlaybackService,
)
from academic_core.domain.signals.conv import f_to_F
from academic_core.domain.signals.library import Tone
from academic_core.domain.signals.sampling import evaluate_sampling_nyquist
from academic_core.ui.signals_plots import (
    SamplingSpectrumPlotWidget,
    StemPlotWidget,
)


class SamplingTabMixin:
    # ---------------------------------------------------------------------------
    # Tab 1: Muestreo y Aliasing (Stem + Replicated Spectrum Xs(f))
    # ---------------------------------------------------------------------------
    def _create_sampling_tab(self) -> QWidget:
        w = QWidget()
        lay = QHBoxLayout(w)

        ctrl_box = QGroupBox("Parámetros de Muestreo")
        ctrl_lay = QVBoxLayout(ctrl_box)

        ctrl_lay.addWidget(QLabel("Frecuencia analógica 1 (f1 en Hz):"))
        self.spin_f1 = QDoubleSpinBox()
        self.spin_f1.setRange(0.1, 100000.0)
        self.spin_f1.setValue(100.0)
        ctrl_lay.addWidget(self.spin_f1)

        ctrl_lay.addWidget(QLabel("Frecuencia analógica 2 (f2 en Hz):"))
        self.spin_f2 = QDoubleSpinBox()
        self.spin_f2.setRange(0.0, 100000.0)
        self.spin_f2.setValue(250.0)
        ctrl_lay.addWidget(self.spin_f2)

        ctrl_lay.addWidget(QLabel("Frecuencia de muestreo (fs en Hz):"))
        self.spin_fs = QDoubleSpinBox()
        self.spin_fs.setRange(1.0, 200000.0)
        self.spin_fs.setValue(400.0)
        ctrl_lay.addWidget(self.spin_fs)

        btn_eval_sampling = QPushButton("Analizar muestreo y aliasing")
        btn_eval_sampling.setProperty("class", "primary")
        btn_eval_sampling.clicked.connect(self._run_sampling_analysis)
        ctrl_lay.addWidget(btn_eval_sampling)

        btn_play_alias = button_icon(QPushButton("Escuchar tono"), "volume-2")
        btn_play_alias.setToolTip("Sintetiza la señal analógica y la reproduce a través de la frecuencia de muestreo seleccionada para percibir auditivamente el plegamiento.")
        btn_play_alias.clicked.connect(self._play_sampling_audio)
        ctrl_lay.addWidget(btn_play_alias)

        btn_stop_audio = button_icon(QPushButton("Detener audio"), "square")
        btn_stop_audio.clicked.connect(AudioPlaybackService.stop)
        ctrl_lay.addWidget(btn_stop_audio)
        ctrl_lay.addStretch(1)

        # Right splitter: Graphic tabs on top, HTML report on bottom
        right_splitter = QSplitter(Qt.Orientation.Vertical)
        self.graph_tabs_sampling = Tabs()

        self.plot_sampling = StemPlotWidget("Muestras Discretas x[n] y Envolvente Reconstruida x(t)")
        self.plot_sampling_spec = SamplingSpectrumPlotWidget("Réplicas Espectrales Xs(f) y Zona de Aliasing")
        self.graph_tabs_sampling.addTab(self.plot_sampling, "Muestras x[n]")
        self.graph_tabs_sampling.addTab(self.plot_sampling_spec, "Espectro Réplicas Xs(f)")

        # §19.3 animation: sweep of the sampling rate f_m (engine frames)
        from academic_core.ui.plot_animation import AnimationControls

        self.btn_fm_sweep = QPushButton("Preparar barrido de f_m")
        self.btn_fm_sweep.setToolTip("Recorre f_m de 0,6 a 3 veces la tasa de Nyquist 2·f_max; "
                                     "cada paso recalcula el muestreo con esa f_m.")
        self.btn_fm_sweep.clicked.connect(self._prepare_fm_sweep)
        ctrl_lay.insertWidget(ctrl_lay.indexOf(btn_eval_sampling) + 1, self.btn_fm_sweep)
        self.fm_controls = AnimationControls("barrido de f_m", self._show_fm_frame, interval_ms=450, parent=w)
        self.fm_sweep = []

        self.txt_sampling_res = QTextBrowser()
        self.txt_sampling_res.setOpenExternalLinks(True)

        graphs = QWidget()
        graphs_lay = QVBoxLayout(graphs)
        graphs_lay.setContentsMargins(0, 0, 0, 0)
        graphs_lay.addWidget(self.graph_tabs_sampling, 1)
        graphs_lay.addLayout(self.fm_controls.row)
        right_splitter.addWidget(graphs)
        right_splitter.addWidget(self.txt_sampling_res)
        right_splitter.setStretchFactor(0, 1)
        right_splitter.setStretchFactor(1, 1)

        lay.addWidget(ctrl_box, 1)
        lay.addWidget(right_splitter, 2)
        return w

    def _prepare_fm_sweep(self) -> None:
        f1, f2 = self.spin_f1.value(), self.spin_f2.value()
        freqs = [f1] if f2 <= 0 else [f1, f2]
        self.fm_sweep = self.svc.fm_sweep_frames(freqs, n_frames=41, resolution_hz=10.0 ** -self.spin_fs.decimals())
        self.fm_controls.animator.set_frame_count(len(self.fm_sweep))

    def _show_fm_frame(self, i: int) -> None:
        if not self.fm_sweep:
            return
        fr = self.fm_sweep[i]
        self.spin_fs.setValue(fr.fm_hz)
        self._run_sampling_analysis()
        app = ", ".join(f"{f:g} → {a:.4g} Hz" for f, a in fr.apparent)
        self.fm_controls.label.setText(
            f"f_m = {fr.fm_hz:.4g} Hz = {fr.fm_hz / fr.nyquist_rate_hz:.3g}·2f_max ({i + 1}/{len(self.fm_sweep)}) · "
            f"{'sin aliasing' if fr.is_clean else 'con aliasing'} · {app}")

    def _run_sampling_analysis(self) -> None:
        f1 = self.spin_f1.value()
        f2 = self.spin_f2.value()
        fs = self.spin_fs.value()

        freqs = [f1] if f2 <= 0 else [f1, f2]
        verdict = evaluate_sampling_nyquist(freqs, fm_hz=fs)

        f_max = max(freqs)
        nyq_rate = verdict.nyquist_rate_hz
        is_clean = verdict.is_clean

        html_out = [
            f"<h3>Informe de Muestreo y Reconstrucción (fs = {fs:.1f} Hz)</h3>",
            f"<p><b>Frecuencia máxima de entrada (f_max)</b>: {f_max:.1f} Hz<br>",
            f"<b>Tasa de Nyquist requerida (2 * f_max)</b>: {nyq_rate:.1f} Hz</p>",
            f"<p><b>Criterio de Nyquist cumplido</b>: "
            f"<span style='color: {f'{_C.success_ink}' if is_clean else f'{_C.error_ink}'}; font-weight: bold;'>"
            f"{'SÍ (Sin Aliasing)' if is_clean else 'NO (Existe Aliasing)'}</span></p>",
            "<hr>",
            "<h4>Desglose por Frecuencia de Entrada:</h4>",
            "<ul>",
        ]

        from academic_core.domain.signals.conv import apparent_frequency
        for f_orig in freqs:
            f_app = apparent_frequency(f_orig, fs)
            F_norm = f_to_F(f_app, fs)
            aliased = any(abs(f_orig) == o for o, _ in verdict.aliased_tones)  # veredicto del motor
            # sin comillas escapadas dentro del f-string: Python 3.11 no las admite
            etiqueta = (f'<span style="color:{_C.error_ink};">(Repliegue)</span>' if aliased
                        else f'<span style="color:{_C.success_ink};">(Exacta)</span>')
            html_out.append(
                f"<li><b>Frecuencia original {f_orig:.1f} Hz</b>: "
                f"Frecuencia aparente = <b>{f_app:.2f} Hz</b> | "
                f"Frecuencia normalizada F = <b>{F_norm:.4f}</b> "
                f"{etiqueta}</li>"
            )

        html_out.append("</ul>")
        html_out.append("<h4>Reconstrucción Continua:</h4>")
        html_out.append(f"<p>• <b>Interpolador Sinc Ideal</b>: Filtro paso bajo de corte fc = fs/2 = {fs/2:.1f} Hz.<br>")
        html_out.append(f"• <b>Retentor de Orden Cero (ZOH)</b>: Respuesta H(f) = Ts · sinc(f · Ts) · exp(-j π f Ts) con atenuación y retardo Ts/2 = {0.5/fs*1000:.3f} ms.</p>")

        self.txt_sampling_res.setHtml("".join(html_out))

        # Update stem plot
        if hasattr(self, "plot_sampling"):
            n_pts = 25
            n_vals = list(range(n_pts))
            # x[n] y su envolvente continua los evalúa el motor (suma de tonos).
            tones = [Tone(1.0, f1)] + ([Tone(0.5, f2)] if f2 > 0 else [])
            discrete_vals = list(self.svc.sample_tones(tones, fs, n_pts).values)
            t_cont_n = [i * (n_pts - 1) / 200.0 for i in range(201)]
            y_cont = self.svc.evaluate_tones(tones, fs, t_cont_n)
            self.plot_sampling.set_discrete_series(
                "x[n]",
                n_vals,
                discrete_vals,
                envelope_curve=(t_cont_n, y_cont),
            )

        # Update spectrum plot
        if hasattr(self, "plot_sampling_spec"):
            self.plot_sampling_spec.set_parameters(f_max=f_max, fs=fs, reconstructor="ideal_sinc")

    def _play_sampling_audio(self) -> None:
        """Synthesize and play audio demonstrating acoustic aliasing."""
        f1 = self.spin_f1.value()
        fs = self.spin_fs.value()
        res = AcousticAliasingEngine.simulate_aliasing(
            f0=f1, fs_decimated=int(max(1000, fs)), fs_nominal=44100, duration_s=1.0
        )
        AudioPlaybackService.play_samples(res.aliased_playback_samples, sample_rate=44100)

