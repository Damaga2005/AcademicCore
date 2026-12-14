# SPDX-License-Identifier: MIT
"""Laboratorio de Señales y Sistemas (SIGNALS_LAB): Interfaz gráfica y panel interactivo.

Proporciona un entorno visual interactivo de alta fidelidad para explorar, parametrizar
y resolver los problemas de la asignatura Senyals i Sistemes (UPC):
- 1. Muestreo, Aliasing y Reconstrucción (Nyquist, réplicas espectrales Xs(f), sinc y ZOH).
- 2. Sistemas LTI, Plano Z y Bode (Función de transferencia H(z), polos, ceros, ROC y Bode).
- 3. Convolución Temporal Continua y Discreta (Pulsos rectangulares, regímenes transitorios y meseta).
- 4. Síntesis de Filtros Digitales y Ventanas (FIR/IIR, plantillas de tolerancia y lóbulos de ventana).
- 5. Filtro Adaptado y Radar (Detección de eco, correlación cruzada r_xy[tau] y espectrograma STFT).
- 6. Cuantización Uniforme ADC y SQNR (Curva escalera Q(x), error en diente de sierra y saturación).
- 7. Multiplexación en Frecuencia (FDM) (Portadoras, anchos de banda, bandas de guarda y colisiones).
"""

from __future__ import annotations

import cmath
import html
import math
import random
from typing import Dict, List, Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QPushButton,
    QSpinBox,
    QSplitter,
    QStackedWidget,
    QTabWidget,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from academic_core.ui.theme import live as _C
from academic_core.ui.signals_plots import _tok
from academic_core.ui.workspace import Tabs, button_icon
from academic_core.application.signals_service import SignalsService
from academic_core.domain.circuits.signals.audio_lab import (
    AcousticAliasingEngine,
    AudioDitherQuantizer,
    AudioFilterEngine,
    AudioPlaybackService,
    AudioSynthesizer,
    DitherKind,
    DTMFSequenceDialer,
    DTMFStreamDecoder,
    load_wav_file,
    save_wav_file,
)
from academic_core.domain.circuits.signals.dtmf import (
    DTMF_KEYPAD,
    detect_dtmf_key,
    generate_dtmf_tone,
)
from academic_core.domain.circuits.signals.biquad_sos import (
    BiquadCascade,
    CodeGenerator,
    FixedPointQuantizer,
)
from academic_core.domain.circuits.signals.conv import f_to_F
from academic_core.domain.circuits.signals.model import Axis, Signal, SignalKind
from academic_core.domain.circuits.signals.modulation import FDMChannel, check_fdm_spectral_overlap
from academic_core.domain.circuits.signals.errors import SignalsError
from academic_core.domain.circuits.signals.sampling import evaluate_sampling_nyquist
from academic_core.domain.circuits.signals.spectrum import compute_spectrum
from academic_core.domain.circuits.signals.stft import compute_spectrogram
from academic_core.domain.circuits.signals.template import FilterTemplate, FilterType
from academic_core.domain.circuits.signals.transfer_function import TransferFunctionZ
from academic_core.domain.circuits.signals.windows import WindowKind, get_window_samples
from academic_core.domain.circuits.signals.trs_digital import (
    LineCodeType,
    ModulationKind,
    compute_ber,
    compute_ber_curve,
    generate_eye_diagram_traces,
    generate_line_code_waveform,
    get_constellation_ideal_points,
    shannon_spectral_efficiency,
)
from academic_core.domain.circuits.signals.trs_advanced import (
    ChannelImpairments,
    MappingScheme,
    apply_channel_impairments,
    calculate_evm_mer,
    generate_apsk16_points,
    generate_eye_persistence,
    generate_qam256_points,
    get_standard_eye_mask,
    simulate_monte_carlo_ber,
)
from academic_core.domain.circuits.signals.trs_noise_link import (
    LinkBudgetParameters,
    StageNoise,
    compute_friis_cascade,
    compute_link_budget,
)
from academic_core.domain.circuits.signals.rf_lines import (
    SParameterSweep,
    SingleStubReport,
    StubSolution,
    calculate_return_loss_db,
    export_touchstone_s2p,
    parse_touchstone_s2p,
    simulate_stub_matched_network,
    solve_single_stub_matching,
)
from academic_core.domain.circuits.signals.fourier_synth import (
    FourierSeriesSynthesizer,
    GaborUncertaintyEngine,
    SmoothingWindow,
    WaveformPreset,
)
from academic_core.ui.signals_plots import (
    AudioOscilloscopeWidget,
    AudioSpectrumPlotWidget,
    BERWaterfallPlotWidget,
    BodePlotWidget,
    ConstellationPlotWidget,
    ConvolutionRegimesPlotWidget,
    CorrelationRadarPlotWidget,
    DTMFPowerPlotWidget,
    EyeDiagramPlotWidget,
    FDMSpectrumPlotWidget,
    FrequencyResponsePlotWidget,
    GibbsOscilloscopeWidget,
    HarmonicBarPlotWidget,
    LinkBudgetPlotWidget,
    PoleZeroPlotWidget,
    QuantizationPlotWidget,
    SParameterPlotWidget,
    SamplingSpectrumPlotWidget,
    SmithChartPlotWidget,
    SpectrogramPlotWidget,
    StemPlotWidget,
    WindowedSpectrumPlotWidget,
)


class SignalsLabPanel(QWidget):
    """Panel interactivo de Señales y Sistemas para AcademicCore."""

    def __init__(self, svc: Optional[SignalsService] = None, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.svc = svc or SignalsService()
        self.setWindowTitle("Laboratorio de Señales y Sistemas")
        self._init_ui()

    def _init_ui(self) -> None:
        from academic_core.ui.workspace import ListStack, PageHeader, Panel
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(12)

        # Cabecera de la página (spec §6.4, §8.3): el título lo pone la ventana con la ruta;
        # el subtítulo sustituye al rótulo con estilo propio (D11). Cada práctica conserva
        # su propia acción primaria en su cuerpo (desviación D-9 del spec).
        self.page_header = PageHeader()
        self.page_header.set_subtitle("Laboratorio de Señales y Sistemas (ETSETB / UPC)")
        self.page_header.layout().setContentsMargins(12, 12, 12, 0)
        main_layout.addWidget(self.page_header)

        # Las 12 prácticas se eligen en el panel «Prácticas» (spec §7.4, D10); las
        # etiquetas no cambian.
        self.lista_practicas = QListWidget()
        self.lista_practicas.setAccessibleName("Prácticas del laboratorio de señales")
        self.tabs = ListStack(self.lista_practicas)
        self.tabs.addTab(self._create_sampling_tab(), "1. Muestreo y Aliasing")
        self.tabs.addTab(self._create_lti_zplane_tab(), "2. Sistemas LTI y Plano Z")
        self.tabs.addTab(self._create_convolution_tab(), "3. Convolución")
        self.tabs.addTab(self._create_filter_design_tab(), "4. Diseño de Filtros")
        self.tabs.addTab(self._create_radar_tab(), "5. Radar y Filtro Adaptado")
        self.tabs.addTab(self._create_quantization_tab(), "6. Cuantización ADC")
        self.tabs.addTab(self._create_fdm_tab(), "7. Modulación y FDM")
        self.tabs.addTab(self._create_trs_constellation_tab(), "8. TRS: Constelaciones I/Q y BER")
        self.tabs.addTab(self._create_trs_eye_tab(), "9. TRS: Banda Base y Ojo")
        self.tabs.addTab(self._create_trs_noise_link_tab(), "10. TRS: Ruido y Enlace RF")
        self.tabs.addTab(self._create_audio_lab_tab(), "11. Laboratorio Acústico y Audio Real")
        self.tabs.addTab(self._create_fourier_synth_tab(), "12. Síntesis de Fourier y Fenómeno de Gibbs")
        self.tabs.addTab(self._create_stochastic_tab(), "13. Procesos, Deteccion y Estimacion")
        self.tabs.addTab(self._create_wiener_tab(), "14. Wiener y Filtrado Adaptativo")
        self.tabs.addTab(self._create_transforms_tab(), "15. Transformadas y Compresion")
        self.tabs.addTab(self._create_ofdm_tab(), "16. OFDM, FEC y MIMO")
        self.tabs.addTab(self._create_sync_sensors_tab(), "17. Sincronizacion, Sensores y Punto Fijo")

        practicas = Panel("Prácticas")
        practicas.add(self.lista_practicas, 1)
        practicas.setFixedWidth(240)
        trabajo = Panel()
        trabajo.add(self.tabs, 1)
        cuerpo = QSplitter(Qt.Orientation.Horizontal)
        cuerpo.addWidget(practicas)
        cuerpo.addWidget(trabajo)
        cuerpo.setStretchFactor(1, 1)
        cuerpo.setChildrenCollapsible(False)
        main_layout.addWidget(cuerpo, 1)

        # Pre-populate all tabs with initial analytical curves
        self._run_sampling_analysis()
        self._run_lti_analysis()
        self._run_convolution()
        self._run_filter_design()
        self._run_radar_detection()
        self._run_quantization()
        self._run_fdm()
        self._run_trs_constellation()
        self._run_trs_eye()
        self._run_trs_noise_link()
        self._run_audio_lab_analysis()
        self._run_fourier_synth_analysis()
        self._run_stochastic()
        self._run_wiener()
        self._run_transforms()
        self._run_ofdm()
        self._run_sync_sensors()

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

        self.txt_sampling_res = QTextBrowser()
        self.txt_sampling_res.setOpenExternalLinks(True)

        right_splitter.addWidget(self.graph_tabs_sampling)
        right_splitter.addWidget(self.txt_sampling_res)
        right_splitter.setStretchFactor(0, 1)
        right_splitter.setStretchFactor(1, 1)

        lay.addWidget(ctrl_box, 1)
        lay.addWidget(right_splitter, 2)
        return w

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

        from academic_core.domain.circuits.signals.conv import apparent_frequency
        for f_orig in freqs:
            f_app = apparent_frequency(f_orig, fs)
            F_norm = f_to_F(f_app, fs)
            aliased = (f_orig > fs / 2.0)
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
            discrete_vals = [
                math.cos(2.0 * math.pi * (f1 / fs) * n) + (0.5 * math.cos(2.0 * math.pi * (f2 / fs) * n) if f2 > 0 else 0.0)
                for n in n_vals
            ]
            t_cont_n = [i * (n_pts - 1) / 200.0 for i in range(201)]
            y_cont = [
                math.cos(2.0 * math.pi * (f1 / fs) * tn) + (0.5 * math.cos(2.0 * math.pi * (f2 / fs) * tn) if f2 > 0 else 0.0)
                for tn in t_cont_n
            ]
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

    # ---------------------------------------------------------------------------
    # Tab 2: Sistemas LTI y Plano Z (Interactive Pole/Zero + Biquad SOS + Fixed-Point)
    # ---------------------------------------------------------------------------
    def _create_lti_zplane_tab(self) -> QWidget:
        w = QWidget()
        lay = QHBoxLayout(w)

        ctrl_box = QGroupBox("Función de Transferencia H(z) = B(z) / A(z)")
        ctrl_lay = QVBoxLayout(ctrl_box)

        ctrl_lay.addWidget(QLabel("Coeficientes Numerador b [b0, b1, ...] (potencias z^-k):"))
        self.edit_b = QLineEdit("1.0, 0.0, -0.6")
        ctrl_lay.addWidget(self.edit_b)

        ctrl_lay.addWidget(QLabel("Coeficientes Denominador a [a0, a1, ...] (potencias z^-k):"))
        self.edit_a = QLineEdit("1.0, -0.8")
        ctrl_lay.addWidget(self.edit_a)

        ctrl_lay.addWidget(QLabel("Frecuencia de muestreo fs (opcional, Hz):"))
        self.spin_lti_fs = QDoubleSpinBox()
        self.spin_lti_fs.setRange(0.0, 100000.0)
        self.spin_lti_fs.setValue(1000.0)
        ctrl_lay.addWidget(self.spin_lti_fs)

        ctrl_lay.addWidget(QLabel("Análisis de Cuantización y Punto Fijo:"))
        self.combo_qbits = QComboBox()
        self.combo_qbits.addItems([
            "Sin cuantizar (Float 64)",
            "8 bits (Q7)",
            "12 bits (Q11)",
            "16 bits (Q15 - DSP estándar)",
            "24 bits (Q23 - Audio Pro)",
            "32 bits (Q31)",
        ])
        self.combo_qbits.setCurrentIndex(0)
        ctrl_lay.addWidget(self.combo_qbits)

        btn_eval_lti = QPushButton("Analizar polos, ceros y estabilidad")
        btn_eval_lti.setProperty("class", "primary")
        btn_eval_lti.clicked.connect(self._run_lti_analysis)
        ctrl_lay.addWidget(btn_eval_lti)

        # Bode Group Delay toggle button
        self.btn_toggle_gd = QPushButton("Ver retardo de grupo τ_g(f)")
        self.btn_toggle_gd.clicked.connect(self._toggle_group_delay)
        ctrl_lay.addWidget(self.btn_toggle_gd)

        # Code export action box
        code_box = QGroupBox("Exportar Código de Implementación")
        code_lay = QVBoxLayout(code_box)
        btn_c_cmsis = QPushButton("Exportar C (ARM CMSIS-DSP)")
        btn_c_cmsis.clicked.connect(lambda: self._export_code("cmsis"))
        code_lay.addWidget(btn_c_cmsis)

        btn_c_std = QPushButton("Exportar C (Standalone TDF2)")
        btn_c_std.clicked.connect(lambda: self._export_code("c_std"))
        code_lay.addWidget(btn_c_std)

        btn_py = QPushButton("Exportar Python (SciPy)")
        btn_py.clicked.connect(lambda: self._export_code("python"))
        code_lay.addWidget(btn_py)

        btn_matlab = QPushButton("Exportar MATLAB (freqz/SOS)")
        btn_matlab.clicked.connect(lambda: self._export_code("matlab"))
        code_lay.addWidget(btn_matlab)
        ctrl_lay.addWidget(code_box)

        ctrl_lay.addStretch(1)

        right_splitter = QSplitter(Qt.Orientation.Vertical)
        self.graph_tabs_lti = Tabs()

        self.plot_lti_zplane = PoleZeroPlotWidget("Diagrama de Polos, Ceros y ROC (Plano Z - Interactivo)")
        self.plot_lti_zplane.pole_zero_changed.connect(self._on_pole_zero_interactively_moved)

        self.plot_bode = BodePlotWidget("Diagrama de Bode (Magnitud, Fase y Retardo de Grupo)")
        self.graph_tabs_lti.addTab(self.plot_lti_zplane, "Plano Z (Interactivo)")
        self.graph_tabs_lti.addTab(self.plot_bode, "Diagrama de Bode")

        self.txt_lti_res = QTextBrowser()
        self.txt_lti_res.setOpenExternalLinks(True)
        right_splitter.addWidget(self.graph_tabs_lti)
        right_splitter.addWidget(self.txt_lti_res)
        right_splitter.setStretchFactor(0, 1)
        right_splitter.setStretchFactor(1, 1)

        lay.addWidget(ctrl_box, 1)
        lay.addWidget(right_splitter, 2)
        return w

    def _toggle_group_delay(self) -> None:
        """Toggle between Phase in degrees and Group Delay in samples on the Bode plot."""
        if hasattr(self, "plot_bode"):
            new_mode = not self.plot_bode.show_group_delay
            self.plot_bode.set_group_delay_mode(new_mode)
            if hasattr(self, "btn_toggle_gd"):
                txt = "Ver fase ∠H(f)" if new_mode else "Ver retardo de grupo τ_g(f)"
                self.btn_toggle_gd.setText(txt)

    def _on_pole_zero_interactively_moved(self, poles: List[complex], zeros: List[complex]) -> None:
        """Invoked when the user drags a pole or zero interactively in the complex Z-plane."""
        fs = self.spin_lti_fs.value() if self.spin_lti_fs.value() > 0 else None
        cascade = BiquadCascade.from_poles_zeros(poles, zeros, gain=1.0, fm_hz=fs)

        b_poly = [1.0]
        for z in zeros:
            new_b = [0.0] * (len(b_poly) + 1)
            for i, c in enumerate(b_poly):
                new_b[i] += c
                new_b[i + 1] -= c * z
            b_poly = new_b

        a_poly = [1.0]
        for p in poles:
            new_a = [0.0] * (len(a_poly) + 1)
            for i, c in enumerate(a_poly):
                new_a[i] += c
                new_a[i + 1] -= c * p
            a_poly = new_a

        b_str = ", ".join(f"{c.real:.4f}" for c in b_poly)
        a_str = ", ".join(f"{c.real:.4f}" for c in a_poly)
        self.edit_b.blockSignals(True)
        self.edit_a.blockSignals(True)
        self.edit_b.setText(b_str)
        self.edit_a.setText(a_str)
        self.edit_b.blockSignals(False)
        self.edit_a.blockSignals(False)

        f_norm, mag_db, phase_deg = cascade.frequency_response(num_points=128)
        _, g_delays, _ = cascade.group_delay(num_points=128)
        self.plot_bode.set_bode(
            freqs=f_norm,
            mag_db=mag_db,
            phase_deg=phase_deg,
            group_delay_samples=g_delays,
        )

        is_stable = cascade.is_stable
        roc = max([abs(p) for p in poles] + [0.0])
        status = "ESTABLE BIBO" if is_stable else "INESTABLE"
        color = f"{_C.success_ink}" if is_stable else f"{_C.error_ink}"

        html_out = [
            f"<h3>Diseño Interactivo de Filtro LTI (Tiempo Real)</h3>",
            f"<p><b>Estado del Sistema</b>: <span style='color:{color}; font-weight:bold;'>{status}</span> | <b>Radio ROC</b>: {{z : |z| &gt; {roc:.4f}}}</p>",
            f"<p><b>Polos actuales ({len(poles)})</b>: " + ", ".join(f"{p.real:.4f} + {p.imag:.4f}j (|p|={abs(p):.4f})" for p in poles) + "<br>",
            f"<b>Ceros actuales ({len(zeros)})</b>: " + (", ".join(f"{z.real:.4f} + {z.imag:.4f}j" for z in zeros) if zeros else "Ninguno") + "</p>",
            f"<p><i>Arrastra cualquier polo o cero para esculpir la respuesta en frecuencia de inmediato. Doble clic añade polo; Shift+Doble clic añade cero.</i></p>",
        ]
        self.txt_lti_res.setHtml("".join(html_out))

    def _export_code(self, kind: str) -> None:
        """Generate and display exportable C, Python, or MATLAB code for the current filter."""
        try:
            b_vals = [float(x.strip()) for x in self.edit_b.text().split(",") if x.strip()]
            a_vals = [float(x.strip()) for x in self.edit_a.text().split(",") if x.strip()]
        except ValueError:
            self.txt_lti_res.setHtml(f"<p style='color:{_C.error_ink};'>Error de formato en coeficientes para exportación.</p>")
            return

        fs = self.spin_lti_fs.value() if self.spin_lti_fs.value() > 0 else None
        cascade = BiquadCascade.from_tf(b=b_vals, a=a_vals, fm_hz=fs)

        if kind == "cmsis":
            code = CodeGenerator.generate_c_cmsis_dsp(cascade, "academic_biquad")
            lang = "C (ARM CMSIS-DSP)"
        elif kind == "c_std":
            code = CodeGenerator.generate_c_standalone(cascade, "academic_biquad")
            lang = "C (Standalone TDF2)"
        elif kind == "python":
            code = CodeGenerator.generate_python_scipy(cascade)
            lang = "Python (SciPy sosfilt)"
        else:
            code = CodeGenerator.generate_matlab(cascade)
            lang = "MATLAB (freqz / SOS)"

        escaped = html.escape(code)
        html_out = [
            f"<h3>Código de Implementación Generado: {lang}</h3>",
            f"<p>Copia y pega este bloque en tu proyecto embebido o entorno de simulación:</p>",
            f"<pre style='background:{_C.ground}; color:{_C.accent_text}; padding:10px; border-radius:4px; font-family:monospace;'>{escaped}</pre>",
        ]
        self.txt_lti_res.setHtml("".join(html_out))

    def _run_lti_analysis(self) -> None:
        try:
            b_vals = [float(x.strip()) for x in self.edit_b.text().split(",") if x.strip()]
            a_vals = [float(x.strip()) for x in self.edit_a.text().split(",") if x.strip()]
        except ValueError:
            self.txt_lti_res.setHtml(f"<p style='color:{_C.error_ink};'>Error de formato en coeficientes numéricos.</p>")
            return

        fs = self.spin_lti_fs.value() if self.spin_lti_fs.value() > 0 else None
        tf = TransferFunctionZ(b=b_vals, a=a_vals, fm_hz=fs)
        cascade = BiquadCascade.from_tf(b=b_vals, a=a_vals, fm_hz=fs)

        poles = tf.poles()
        zeros = tf.zeros()
        is_stable = tf.is_stable
        roc = tf.roc_infimum

        h_preview = tf.impulse_response(12)
        f_norm, g_delays, p_delays = cascade.group_delay(num_points=128)

        q_idx = self.combo_qbits.currentIndex()
        q_bits_map = {1: 8, 2: 12, 3: 16, 4: 24, 5: 32}
        q_report = None
        if q_idx in q_bits_map:
            quantizer = FixedPointQuantizer(bits=q_bits_map[q_idx])
            _, q_report = quantizer.quantize_cascade(cascade)

        html_out = [
            f"<h3>Análisis de Sistema Discreto H(z) y Biquads SOS</h3>",
            f"<p><b>Orden Numerador M</b>: {tf.order_M} | <b>Orden Denominador N</b>: {tf.order_N} | <b>Secciones de 2º Orden (SOS)</b>: {cascade.num_sections}</p>",
            f"<p><b>Estabilidad BIBO</b>: <span style='color: {f'{_C.success_ink}' if is_stable else f'{_C.error_ink}'}; font-weight: bold;'>"
            f"{'ESTABLE (Todos los polos dentro del círculo unidad |p| < 1)' if is_stable else 'INESTABLE (Existen polos fuera o sobre |z| = 1)'}</span><br>",
            f"<b>Región de Convergencia Causal (ROC)</b>: {{z : |z| &gt; {roc:.4f}}}</p>",
            "<hr>",
            "<h4>Descomposición Óptima en Secciones de Segundo Orden (Biquads SOS):</h4>",
            f"<p><b>Ganancia Global g</b>: {cascade.gain:.6f}</p>",
            f"<table border='1' cellspacing='0' cellpadding='5' style='border-color:{_C.hairline}; border-collapse:collapse; width:100%; font-size:11px;'>",
            f"<tr style='background:{_C.card}; color:{_C.ink};'><th>Sección</th><th>Numerador (b0, b1, b2)</th><th>Denominador (1, a1, a2)</th><th>Factor Q</th><th>F0 normalizada</th></tr>",
        ]

        for idx, sec in enumerate(cascade.sections):
            html_out.append(
                f"<tr><td>Etapa {idx + 1}</td>"
                f"<td>{sec.b0:+.4f}, {sec.b1:+.4f}, {sec.b2:+.4f}</td>"
                f"<td>1.0000, {sec.a1:+.4f}, {sec.a2:+.4f}</td>"
                f"<td>{sec.q_factor:.2f}</td>"
                f"<td>{sec.natural_freq:.4f}</td></tr>"
            )
        html_out.append("</table>")

        if q_report is not None:
            q_color = f"{_C.success_ink}" if q_report.is_stable_quantized else f"{_C.error_ink}"
            q_stat = "ESTABLE" if q_report.is_stable_quantized else "INESTABLE (Desbordamiento de polos)"
            lc_str = f"<span style='color:{_C.error_ink}; font-weight:bold;'>DETECTADO (Amplitud = {q_report.limit_cycle_amplitude:.4f})</span>" if q_report.limit_cycle_detected else f"<span style='color:{_C.success_ink};'>No detectado (Decaimiento a 0)</span>"
            html_out.extend([
                "<hr>",
                f"<h4>Efectos de Cuantización en Punto Fijo ({q_report.bits} bits / Q{q_report.fractional_bits}):</h4>",
                f"<p>• <b>Estabilidad tras cuantización</b>: <span style='color:{q_color}; font-weight:bold;'>{q_stat}</span><br>",
                f"• <b>Deriva máxima de polos (Δr)</b>: {q_report.max_pole_drift:.6f}<br>",
                f"• <b>Ciclo límite de oscilación autónoma (Zero-Input)</b>: {lc_str}</p>",
            ])

        html_out.extend([
            "<hr>",
            "<h4>Polos y Ceros en el Plano Z:</h4>",
            f"<p><b>Polos ({len(poles)})</b>: " + ", ".join(f"{p.real:.4f} + {p.imag:.4f}j (|p| = {abs(p):.4f})" for p in poles) + "<br>",
            f"<b>Ceros ({len(zeros)})</b>: " + (", ".join(f"{z.real:.4f} + {z.imag:.4f}j" for z in zeros) if zeros else "Ninguno finito") + "</p>",
            "<h4>Respuesta Impulsional h[n] (primeras 12 muestras):</h4>",
            "<p><code>" + ", ".join(f"h[{i}] = {val:.4f}" for i, val in enumerate(h_preview)) + "</code></p>",
        ])

        self.txt_lti_res.setHtml("".join(html_out))

        # Update pole-zero plot
        if hasattr(self, "plot_lti_zplane"):
            self.plot_lti_zplane.set_data(
                poles=poles,
                zeros=zeros,
                roc_radius=roc,
                is_z_plane=True,
            )

        # Update Bode plot with both phase and group delay
        if hasattr(self, "plot_bode"):
            bode = tf.frequency_response(num_points=128)
            phase_deg = [math.degrees(p) for p in bode.phase_rad]
            self.plot_bode.set_bode(
                freqs=bode.freqs_norm,
                mag_db=bode.mag_db,
                phase_deg=phase_deg,
                group_delay_samples=g_delays,
            )


    # ---------------------------------------------------------------------------
    # Tab 3: Convolución Temporal (Stem + Regimes Shading)
    # ---------------------------------------------------------------------------
    def _create_convolution_tab(self) -> QWidget:
        w = QWidget()
        lay = QHBoxLayout(w)

        ctrl_box = QGroupBox("Parámetros de Señales")
        ctrl_lay = QVBoxLayout(ctrl_box)

        ctrl_lay.addWidget(QLabel("Señal x[n] (valores separados por coma):"))
        self.edit_conv_x = QLineEdit("1.0, 2.0, 3.0, 2.0, 1.0")
        ctrl_lay.addWidget(self.edit_conv_x)

        ctrl_lay.addWidget(QLabel("Respuesta h[n] (valores separados por coma):"))
        self.edit_conv_h = QLineEdit("0.5, 0.5")
        ctrl_lay.addWidget(self.edit_conv_h)

        btn_conv = QPushButton("Calcular convolución lineal y circular")
        btn_conv.setProperty("class", "primary")
        btn_conv.clicked.connect(self._run_convolution)
        ctrl_lay.addWidget(btn_conv)
        ctrl_lay.addStretch(1)

        right_splitter = QSplitter(Qt.Orientation.Vertical)
        self.graph_tabs_conv = Tabs()

        self.plot_conv = StemPlotWidget("Resultado de Convolución Discreta y[n] = (x * h)[n]")
        self.plot_conv_regimes = ConvolutionRegimesPlotWidget("Regímenes de Respuesta Temporal")
        self.graph_tabs_conv.addTab(self.plot_conv, "Muestras y[n] (Stem)")
        self.graph_tabs_conv.addTab(self.plot_conv_regimes, "Regímenes de Convolución")

        self.txt_conv_res = QTextBrowser()
        right_splitter.addWidget(self.graph_tabs_conv)
        right_splitter.addWidget(self.txt_conv_res)
        right_splitter.setStretchFactor(0, 1)
        right_splitter.setStretchFactor(1, 1)

        lay.addWidget(ctrl_box, 1)
        lay.addWidget(right_splitter, 2)
        return w

    def _run_convolution(self) -> None:
        try:
            x_vals = [float(v.strip()) for v in self.edit_conv_x.text().split(",") if v.strip()]
            h_vals = [float(v.strip()) for v in self.edit_conv_h.text().split(",") if v.strip()]
        except ValueError:
            self.txt_conv_res.setHtml(f"<p style='color:{_C.error_ink};'>Error de formato en las muestras.</p>")
            return

        sig_x = Signal(
            kind=SignalKind.DIGITAL,
            axis=Axis(origin=0.0, step=1.0, count=len(x_vals), unit="sample"),
            values=tuple(x_vals),
        )
        sig_h = Signal(
            kind=SignalKind.DIGITAL,
            axis=Axis(origin=0.0, step=1.0, count=len(h_vals), unit="sample"),
            values=tuple(h_vals),
        )

        res = self.svc.convolve_discrete(sig_x, sig_h, mode="linear")
        y_lin = list(res.signal.values)
        L_lin = res.length

        circ_res = self.svc.convolve_discrete(
            sig_x, sig_h, mode="circular", circular_N=max(len(x_vals), len(h_vals))
        )
        circ_vals = circ_res.circular_values
        N_circ = circ_res.N

        html_out = [
            f"<h3>Resultados de Convolución Discreta</h3>",
            f"<p><b>Longitud de x[n]</b>: {len(x_vals)} | <b>Longitud de h[n]</b>: {len(h_vals)}</p>",
            f"<p><b>Longitud de convolución lineal</b>: L_y = L_x + L_h - 1 = <b>{L_lin} muestras</b></p>",
            f"<h4>Salida Lineal y[n] = x[n] * h[n]:</h4>",
            f"<p><code>{y_lin}</code></p>",
            f"<h4>Convolución Circular (N = {N_circ}):</h4>",
            f"<p><code>{circ_vals}</code></p>",
            f"<p><i>Nota: Para evitar solapamiento circular (aliasing en tiempo), N_dft debe ser &ge; {L_lin}.</i></p>",
        ]
        self.txt_conv_res.setHtml("".join(html_out))

        if hasattr(self, "plot_conv"):
            self.plot_conv.set_discrete_series(
                "y[n]",
                list(range(len(y_lin))),
                list(y_lin),
            )

        if hasattr(self, "plot_conv_regimes"):
            l_min = min(len(x_vals), len(h_vals))
            l_max = max(len(x_vals), len(h_vals))
            regimes = [
                {"start": 0, "end": max(0, l_min - 1), "name": "Transitorio Entrada"},
                {"start": max(0, l_min - 1), "end": max(0, l_max - 1), "name": "Meseta / Solapamiento Pleno"},
                {"start": max(0, l_max - 1), "end": max(0, L_lin - 1), "name": "Transitorio Salida"},
            ]
            self.plot_conv_regimes.set_convolution_data(
                t_vals=list(range(len(y_lin))),
                y_vals=y_lin,
                regimes=regimes,
            )

    # ---------------------------------------------------------------------------
    # Tab 4: Diseño de Filtros (Magnitude Mask + Window Spectral Reading)
    # ---------------------------------------------------------------------------
    def _create_filter_design_tab(self) -> QWidget:
        w = QWidget()
        lay = QHBoxLayout(w)

        ctrl_box = QGroupBox("Plantilla del Filtro Paso Bajo")
        ctrl_lay = QVBoxLayout(ctrl_box)

        ctrl_lay.addWidget(QLabel("Frecuencia banda paso Fp [0, 0.5]:"))
        self.spin_fp = QDoubleSpinBox()
        self.spin_fp.setRange(0.01, 0.49)
        self.spin_fp.setSingleStep(0.01)
        self.spin_fp.setValue(0.15)
        ctrl_lay.addWidget(self.spin_fp)

        ctrl_lay.addWidget(QLabel("Frecuencia banda eliminada Fa [0, 0.5]:"))
        self.spin_fa = QDoubleSpinBox()
        self.spin_fa.setRange(0.01, 0.49)
        self.spin_fa.setSingleStep(0.01)
        self.spin_fa.setValue(0.25)
        ctrl_lay.addWidget(self.spin_fa)

        ctrl_lay.addWidget(QLabel("Rizado en banda paso alpha_p (dB):"))
        self.spin_ap = QDoubleSpinBox()
        self.spin_ap.setRange(0.01, 10.0)
        self.spin_ap.setValue(0.5)
        ctrl_lay.addWidget(self.spin_ap)

        ctrl_lay.addWidget(QLabel("Atenuación mínima alpha_a (dB):"))
        self.spin_aa = QDoubleSpinBox()
        self.spin_aa.setRange(10.0, 100.0)
        self.spin_aa.setValue(40.0)
        ctrl_lay.addWidget(self.spin_aa)

        btn_design = QPushButton("Estimar órdenes y diseñar filtro")
        btn_design.setProperty("class", "primary")
        btn_design.clicked.connect(self._run_filter_design)
        ctrl_lay.addWidget(btn_design)
        ctrl_lay.addStretch(1)

        right_splitter = QSplitter(Qt.Orientation.Vertical)
        self.graph_tabs_filter = Tabs()

        self.plot_filter = FrequencyResponsePlotWidget("Respuesta en Frecuencia |H(F)| y Plantilla de Tolerancia")
        self.plot_window_spec = WindowedSpectrumPlotWidget("Lectura Espectral de Ventana (Lóbulos y Atenuación)")
        self.graph_tabs_filter.addTab(self.plot_filter, "Plantilla |H(F)|")
        self.graph_tabs_filter.addTab(self.plot_window_spec, "Ventana Espectral")

        self.txt_filter_res = QTextBrowser()
        right_splitter.addWidget(self.graph_tabs_filter)
        right_splitter.addWidget(self.txt_filter_res)
        right_splitter.setStretchFactor(0, 1)
        right_splitter.setStretchFactor(1, 1)

        lay.addWidget(ctrl_box, 1)
        lay.addWidget(right_splitter, 2)
        return w

    def _run_filter_design(self) -> None:
        fp = self.spin_fp.value()
        fa = self.spin_fa.value()
        ap = self.spin_ap.value()
        aa = self.spin_aa.value()

        if fa <= fp:
            self.txt_filter_res.setHtml(f"<p style='color:{_C.error_ink};'>Error: Fa debe ser mayor que Fp para paso bajo.</p>")
            return

        try:
            tmpl = FilterTemplate.from_db(
                filter_type=FilterType.LOWPASS,
                Fp=fp,
                Fa=fa,
                alpha_p_db=ap,
                alpha_a_db=aa,
            )
            orders = self.svc.estimate_filter_orders(tmpl)
            fir_res = self.svc.design_fir(tmpl, window_kind=WindowKind.HAMMING)
            iir_res = self.svc.design_iir_butterworth(tmpl)
        except SignalsError as err:
            self.txt_filter_res.setHtml(f"<p style='color:{_C.error_ink};'>Error al diseñar filtros: {err.message}</p>")
            return

        html_out = [
            f"<h3>Síntesis de Filtro Paso Bajo Digital</h3>",
            f"<p><b>Banda de transición</b>: Delta_F = {tmpl.transition_band_F:.4f}<br>",
            f"<b>Tolerancias lineales</b>: delta_p = {tmpl.delta_p:.5f}, delta_a = {tmpl.delta_a:.5f}</p>",
            "<hr>",
            "<h4>Comparativa de Órdenes Requeridos:</h4>",
            "<ul>",
            f"<li><b>FIR Equiripple (Parks-McClellan Bellanger)</b>: Orden M = <b>{orders['fir_pm_order']}</b> (Longitud L = {orders['fir_pm_length']})</li>",
            f"<li><b>IIR Butterworth (Bilineal)</b>: Orden M = <b>{orders['butterworth_order']}</b></li>",
            f"<li><b>IIR Chebyshev Tipo 1</b>: Orden M = <b>{orders['chebyshev1_order']}</b></li>",
            f"<li><b>IIR Cauer / Elíptico</b>: Orden M = <b>{orders['cauer_order']}</b></li>",
            "</ul>",
            f"<h4>Filtro FIR Ventana Hamming Diseñado:</h4>",
            f"<p>Longitud L = {fir_res.length_L} muestras, retardo de grupo constante tau = {fir_res.group_delay_samples:.1f} muestras.</p>",
            f"<h4>Filtro IIR Butterworth Diseñado:</h4>",
            f"<p>Secciones SOS de segundo orden = {len(iir_res.sos)}, Polos z = {len(iir_res.poles)}.</p>",
        ]
        self.txt_filter_res.setHtml("".join(html_out))

        num_eval = 128
        freqs_F = [i * 0.5 / (num_eval - 1) for i in range(num_eval)]
        mag_db: List[float] = []
        b_fir = fir_res.b_coefficients
        for F_val in freqs_F:
            w_val = 2.0 * math.pi * F_val
            H_val = sum(bk * cmath.exp(-1j * w_val * k) for k, bk in enumerate(b_fir))
            mag = abs(H_val)
            db = 20.0 * math.log10(max(1e-5, mag))
            mag_db.append(db)

        if hasattr(self, "plot_filter"):
            self.plot_filter.set_response(
                freqs_F=freqs_F,
                mag_db=mag_db,
                template_bounds=(fp, fa, ap, aa),
            )

        if hasattr(self, "plot_window_spec"):
            L_win = max(1, fir_res.length_L)
            w_samples = get_window_samples(kind=WindowKind.HAMMING, L=L_win, symmetric=True)
            w_sig = Signal(
                kind=SignalKind.DIGITAL,
                axis=Axis(origin=0.0, step=1.0, count=len(w_samples), unit="samples"),
                values=tuple(w_samples),
            )
            spec_w = compute_spectrum(w_sig, N=512)
            half_len = len(spec_w.F_frequencies) // 2 + 1
            self.plot_window_spec.set_window_spectrum(
                freqs_F=spec_w.F_frequencies[:half_len],
                mag_db=spec_w.magnitudes_db[:half_len],
                window_name="Hamming",
                sidelobe_db=-42.7,
                null_F=2.0 / L_win,
            )

    # ---------------------------------------------------------------------------
    # Tab 5: Radar y Filtro Adaptado (Cross-Correlation + STFT Spectrogram)
    # ---------------------------------------------------------------------------
    def _create_radar_tab(self) -> QWidget:
        w = QWidget()
        lay = QHBoxLayout(w)

        ctrl_box = QGroupBox("Parámetros del Sistema Radar")
        ctrl_lay = QVBoxLayout(ctrl_box)

        ctrl_lay.addWidget(QLabel("Longitud del pulso transmitido s[n]:"))
        self.spin_pulse_len = QSpinBox()
        self.spin_pulse_len.setRange(4, 128)
        self.spin_pulse_len.setValue(16)
        ctrl_lay.addWidget(self.spin_pulse_len)

        ctrl_lay.addWidget(QLabel("Retardo de canal simulado (muestras D):"))
        self.spin_delay = QSpinBox()
        self.spin_delay.setRange(0, 200)
        self.spin_delay.setValue(35)
        ctrl_lay.addWidget(self.spin_delay)

        ctrl_lay.addWidget(QLabel("Frecuencia de muestreo fs (kHz):"))
        self.spin_radar_fs = QDoubleSpinBox()
        self.spin_radar_fs.setRange(1.0, 10000.0)
        self.spin_radar_fs.setValue(100.0)
        ctrl_lay.addWidget(self.spin_radar_fs)

        btn_radar = QPushButton("Simular eco y detección de retardo")
        btn_radar.setProperty("class", "primary")
        btn_radar.clicked.connect(self._run_radar_detection)
        ctrl_lay.addWidget(btn_radar)
        ctrl_lay.addStretch(1)

        right_splitter = QSplitter(Qt.Orientation.Vertical)
        self.graph_tabs_radar = Tabs()

        self.plot_radar = CorrelationRadarPlotWidget("Correlación Cruzada Radar r_xy[τ] y Detección de Blanco")
        self.plot_spectrogram = SpectrogramPlotWidget("Espectrograma STFT del Eco Radar")
        self.graph_tabs_radar.addTab(self.plot_radar, "Correlación r_xy[τ]")
        self.graph_tabs_radar.addTab(self.plot_spectrogram, "Espectrograma STFT")

        self.txt_radar_res = QTextBrowser()
        right_splitter.addWidget(self.graph_tabs_radar)
        right_splitter.addWidget(self.txt_radar_res)
        right_splitter.setStretchFactor(0, 1)
        right_splitter.setStretchFactor(1, 1)

        lay.addWidget(ctrl_box, 1)
        lay.addWidget(right_splitter, 2)
        return w

    def _run_radar_detection(self) -> None:
        L_pulse = self.spin_pulse_len.value()
        D = self.spin_delay.value()
        fs_khz = self.spin_radar_fs.value()
        fs_hz = fs_khz * 1000.0

        s_vals = [1.0 if i % 2 == 0 else -1.0 for i in range(L_pulse)]
        alpha = 0.65

        tx = Signal(
            kind=SignalKind.DIGITAL,
            axis=Axis(origin=0.0, step=1.0 / fs_hz, count=L_pulse, unit="s"),
            values=tuple(s_vals),
            fm=fs_hz,
            name="tx_pulse",
        )

        rx_vals = [0.0] * D + [alpha * v for v in s_vals] + [0.0] * 20
        rx = Signal(
            kind=SignalKind.DIGITAL,
            axis=Axis(origin=0.0, step=1.0 / fs_hz, count=len(rx_vals), unit="s"),
            values=tuple(rx_vals),
            fm=fs_hz,
            name="rx_echo",
        )

        report = self.svc.estimate_radar(transmitted=tx, received=rx)

        html_out = [
            f"<h3>Detección Radar por Filtro Adaptado (fs = {fs_khz:.1f} kHz)</h3>",
            f"<p><b>Retardo detectado</b>: <b>{report.sample_delay} muestras</b><br>",
            f"<b>Tiempo de propagación de ida y vuelta (tau)</b>: {report.time_delay_seconds * 1e6:.2f} µs<br>",
            f"<b>Distancia al blanco (d = c · tau / 2)</b>: <b>{report.distance_meters:.2f} metros</b> ({report.distance_meters/1000.0:.3f} km)</p>",
            f"<p><b>Pico de correlación normalizado</b>: {report.correlation_peak:.4f}</p>",
            "<hr>",
            "<p><i>Principio: La correlación cruzada con el pulso transmitido concentra la energía en el instante exacto de llegada, maximizando la relación señal a ruido (SNR).</i></p>",
        ]
        self.txt_radar_res.setHtml("".join(html_out))

        tau_range = list(range(len(rx_vals)))
        r_xy: List[float] = []
        for tau in tau_range:
            corr_val = sum(
                rx_vals[tau + i] * s_vals[i]
                for i in range(len(s_vals))
                if tau + i < len(rx_vals)
            )
            r_xy.append(corr_val)

        th_val = 0.5 * max(r_xy) if r_xy else 1.0
        if hasattr(self, "plot_radar"):
            self.plot_radar.set_correlation(
                tau_samples=tau_range,
                corr_values=r_xy,
                peak_delay=report.sample_delay,
                threshold=th_val,
            )

        if hasattr(self, "plot_spectrogram"):
            spec_data = compute_spectrogram(rx, window_length=min(16, len(rx_vals)), hop_size=4)
            n_frames = len(spec_data.power_db_matrix)
            n_freqs = len(spec_data.freqs_hz)
            mat_f_t = [
                [spec_data.power_db_matrix[m][k] for m in range(n_frames)]
                for k in range(n_freqs)
            ]
            self.plot_spectrogram.set_spectrogram(
                times=spec_data.time_points_sec,
                freqs=spec_data.freqs_hz,
                matrix_db=mat_f_t,
            )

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

        delta = (2.0 * v_max) / (2.0 ** num_bits)
        noise_power = (delta ** 2.0) / 12.0
        sqnr_db = 6.02 * num_bits + 1.76

        html_out = [
            f"<h3>Análisis de Cuantizador Uniforme (B = {num_bits} bits)</h3>",
            f"<p><b>Paso de cuantización (Delta)</b>: <b>{delta:.6f} V</b><br>",
            f"<b>Número de niveles de cuantización (2^B)</b>: <b>{2 ** num_bits} niveles</b><br>",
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

    # ---------------------------------------------------------------------------
    # Tab 7: Modulación y FDM (Carrier Channels + Guard Bands)
    # ---------------------------------------------------------------------------
    def _create_fdm_tab(self) -> QWidget:
        w = QWidget()
        lay = QHBoxLayout(w)

        ctrl_box = QGroupBox("Parámetros Canales FDM")
        ctrl_lay = QVBoxLayout(ctrl_box)

        ctrl_lay.addWidget(QLabel("Canal 1: Portadora fc1 (kHz) y Ancho B1 (kHz):"))
        self.spin_fc1 = QDoubleSpinBox()
        self.spin_fc1.setRange(10.0, 500.0)
        self.spin_fc1.setValue(50.0)
        self.spin_b1 = QDoubleSpinBox()
        self.spin_b1.setRange(1.0, 50.0)
        self.spin_b1.setValue(10.0)
        ctrl_lay.addWidget(self.spin_fc1)
        ctrl_lay.addWidget(self.spin_b1)

        ctrl_lay.addWidget(QLabel("Canal 2: Portadora fc2 (kHz) y Ancho B2 (kHz):"))
        self.spin_fc2 = QDoubleSpinBox()
        self.spin_fc2.setRange(10.0, 500.0)
        self.spin_fc2.setValue(75.0)
        self.spin_b2 = QDoubleSpinBox()
        self.spin_b2.setRange(1.0, 50.0)
        self.spin_b2.setValue(12.0)
        ctrl_lay.addWidget(self.spin_fc2)
        ctrl_lay.addWidget(self.spin_b2)

        ctrl_lay.addWidget(QLabel("Canal 3: Portadora fc3 (kHz) y Ancho B3 (kHz):"))
        self.spin_fc3 = QDoubleSpinBox()
        self.spin_fc3.setRange(10.0, 500.0)
        self.spin_fc3.setValue(105.0)
        self.spin_b3 = QDoubleSpinBox()
        self.spin_b3.setRange(1.0, 50.0)
        self.spin_b3.setValue(15.0)
        ctrl_lay.addWidget(self.spin_fc3)
        ctrl_lay.addWidget(self.spin_b3)

        btn_eval_fdm = QPushButton("Verificar solapamiento y espectro FDM")
        btn_eval_fdm.setProperty("class", "primary")
        btn_eval_fdm.clicked.connect(self._run_fdm)
        ctrl_lay.addWidget(btn_eval_fdm)
        ctrl_lay.addStretch(1)

        right_splitter = QSplitter(Qt.Orientation.Vertical)
        self.plot_fdm = FDMSpectrumPlotWidget("Espectro de Canales FDM y Portadoras")
        self.txt_fdm_res = QTextBrowser()
        right_splitter.addWidget(self.plot_fdm)
        right_splitter.addWidget(self.txt_fdm_res)
        right_splitter.setStretchFactor(0, 1)
        right_splitter.setStretchFactor(1, 1)

        lay.addWidget(ctrl_box, 1)
        lay.addWidget(right_splitter, 2)
        return w

    def _run_fdm(self) -> None:
        c1 = FDMChannel(name="Canal 1", carrier_hz=self.spin_fc1.value() * 1000.0, bandwidth_hz=self.spin_b1.value() * 1000.0)
        c2 = FDMChannel(name="Canal 2", carrier_hz=self.spin_fc2.value() * 1000.0, bandwidth_hz=self.spin_b2.value() * 1000.0)
        c3 = FDMChannel(name="Canal 3", carrier_hz=self.spin_fc3.value() * 1000.0, bandwidth_hz=self.spin_b3.value() * 1000.0)

        fm_eval = max(c1.carrier_hz + c1.bandwidth_hz, c2.carrier_hz + c2.bandwidth_hz, c3.carrier_hz + c3.bandwidth_hz) * 2.5
        report = check_fdm_spectral_overlap([c1, c2, c3], fm_hz=fm_eval)
        has_overlap = not report.is_valid

        html_out = [
            f"<h3>Verificación de Multiplexación Espectral FDM</h3>",
            f"<p><b>Estado de Interferencia Intercanal (ICI)</b>: <span style='color: {f'{_C.error_ink}' if has_overlap else f'{_C.success_ink}'}; font-weight: bold; font-size: 14px;'>"
            f"{'EXISTE SOLAPAMIENTO / COLISIÓN ESPECTRAL' if has_overlap else 'SIN SOLAPAMIENTO (Canales Ortogonales en Frecuencia)'}</span></p>",
            f"<p><b>Frecuencia de muestreo requerida mínima</b>: <b>{report.min_required_fm / 1000.0:.2f} kHz</b></p>",
            "<hr>",
            "<h4>Distribución de Canales:</h4>",
            "<ul>",
            f"<li><b>Canal 1</b>: Portadora fc = {c1.carrier_hz/1000.0:.1f} kHz | Ancho B = {c1.bandwidth_hz/1000.0:.1f} kHz</li>",
            f"<li><b>Canal 2</b>: Portadora fc = {c2.carrier_hz/1000.0:.1f} kHz | Ancho B = {c2.bandwidth_hz/1000.0:.1f} kHz</li>",
            f"<li><b>Canal 3</b>: Portadora fc = {c3.carrier_hz/1000.0:.1f} kHz | Ancho B = {c3.bandwidth_hz/1000.0:.1f} kHz</li>",
            "</ul>",
            "<p><i>Condición de no interferencia:</i> Para cada par de canales adyacentes i, j se debe cumplir <code>|fc_i - fc_j| &ge; (B_i + B_j) / 2</code>.</p>",
        ]
        self.txt_fdm_res.setHtml("".join(html_out))

        if hasattr(self, "plot_fdm"):
            ch_data = [
                ("Ch 1", self.spin_fc1.value(), self.spin_b1.value(), None),
                ("Ch 2", self.spin_fc2.value(), self.spin_b2.value(), None),
                ("Ch 3", self.spin_fc3.value(), self.spin_b3.value(), None),
            ]
            self.plot_fdm.set_channels(ch_data)

    # ---------------------------------------------------------------------------
    # Tab 8: TRS Constelaciones I/Q, Canal Real y Curvas de BER (Waterfall)
    # ---------------------------------------------------------------------------
    def _create_trs_constellation_tab(self) -> QWidget:
        w = QWidget()
        lay = QHBoxLayout(w)

        ctrl_box = QGroupBox("Parámetros Modulación y Canal Real TRS")
        ctrl_lay = QVBoxLayout(ctrl_box)

        ctrl_lay.addWidget(QLabel("Modulación Digital:"))
        self.combo_trs_mod = QComboBox()
        self.combo_trs_mod.addItems(["QPSK", "BPSK", "8-PSK", "16-QAM", "64-QAM", "256-QAM", "16-APSK", "BFSK"])
        self.combo_trs_mod.currentIndexChanged.connect(self._run_trs_constellation)
        ctrl_lay.addWidget(self.combo_trs_mod)

        ctrl_lay.addWidget(QLabel("Mapeo de Bits:"))
        self.combo_trs_mapping = QComboBox()
        self.combo_trs_mapping.addItems(["Codificación de Gray", "Codificación Natural (Binaria)"])
        self.combo_trs_mapping.currentIndexChanged.connect(self._run_trs_constellation)
        ctrl_lay.addWidget(self.combo_trs_mapping)

        ctrl_lay.addWidget(QLabel("Eb/N0 (dB):"))
        self.spin_trs_ebn0 = QDoubleSpinBox()
        self.spin_trs_ebn0.setRange(-2.0, 25.0)
        self.spin_trs_ebn0.setValue(9.0)
        self.spin_trs_ebn0.setSingleStep(0.5)
        self.spin_trs_ebn0.valueChanged.connect(self._run_trs_constellation)
        ctrl_lay.addWidget(self.spin_trs_ebn0)

        ctrl_lay.addWidget(QLabel("Jitter de Fase (°):"))
        self.spin_trs_jitter = QDoubleSpinBox()
        self.spin_trs_jitter.setRange(0.0, 15.0)
        self.spin_trs_jitter.setValue(0.0)
        self.spin_trs_jitter.setSingleStep(0.5)
        self.spin_trs_jitter.valueChanged.connect(self._run_trs_constellation)
        ctrl_lay.addWidget(self.spin_trs_jitter)

        ctrl_lay.addWidget(QLabel("Carrier Freq Offset CFO (Hz):"))
        self.spin_trs_cfo = QDoubleSpinBox()
        self.spin_trs_cfo.setRange(-500.0, 500.0)
        self.spin_trs_cfo.setValue(0.0)
        self.spin_trs_cfo.setSingleStep(10.0)
        self.spin_trs_cfo.valueChanged.connect(self._run_trs_constellation)
        ctrl_lay.addWidget(self.spin_trs_cfo)

        ctrl_lay.addWidget(QLabel("I/Q Desbalance Ganancia (dB):"))
        self.spin_trs_gain_imb = QDoubleSpinBox()
        self.spin_trs_gain_imb.setRange(-3.0, 3.0)
        self.spin_trs_gain_imb.setValue(0.0)
        self.spin_trs_gain_imb.setSingleStep(0.2)
        self.spin_trs_gain_imb.valueChanged.connect(self._run_trs_constellation)
        ctrl_lay.addWidget(self.spin_trs_gain_imb)

        ctrl_lay.addWidget(QLabel("I/Q Error Cuadratura (°):"))
        self.spin_trs_phase_imb = QDoubleSpinBox()
        self.spin_trs_phase_imb.setRange(-20.0, 20.0)
        self.spin_trs_phase_imb.setValue(0.0)
        self.spin_trs_phase_imb.setSingleStep(1.0)
        self.spin_trs_phase_imb.valueChanged.connect(self._run_trs_constellation)
        ctrl_lay.addWidget(self.spin_trs_phase_imb)

        ctrl_lay.addWidget(QLabel("Símbolos Simulados:"))
        self.spin_trs_syms = QSpinBox()
        self.spin_trs_syms.setRange(100, 2000)
        self.spin_trs_syms.setValue(600)
        self.spin_trs_syms.setSingleStep(100)
        self.spin_trs_syms.valueChanged.connect(self._run_trs_constellation)
        ctrl_lay.addWidget(self.spin_trs_syms)

        btn_eval = QPushButton("Simular canal y recalcular")
        btn_eval.clicked.connect(self._run_trs_constellation)
        ctrl_lay.addWidget(btn_eval)

        self.btn_monte_carlo = QPushButton("Simular Monte Carlo BER (10.000 bits)")
        self.btn_monte_carlo.clicked.connect(self._run_monte_carlo_ber)
        ctrl_lay.addWidget(self.btn_monte_carlo)

        ctrl_lay.addStretch(1)

        right_splitter = QSplitter(Qt.Orientation.Vertical)
        plot_tabs = Tabs()
        self.plot_trs_constellation = ConstellationPlotWidget("Diagrama de Constelación I/Q")
        self.plot_trs_ber = BERWaterfallPlotWidget("Curvas de Cascada BER (Waterfall)")
        plot_tabs.addTab(self.plot_trs_constellation, "Constelación I/Q")
        plot_tabs.addTab(self.plot_trs_ber, "Curvas BER vs Eb/N0")

        self.txt_trs_const_res = QTextBrowser()
        right_splitter.addWidget(plot_tabs)
        right_splitter.addWidget(self.txt_trs_const_res)
        right_splitter.setStretchFactor(0, 3)
        right_splitter.setStretchFactor(1, 2)

        lay.addWidget(ctrl_box, 1)
        lay.addWidget(right_splitter, 2)
        return w

    def _run_trs_constellation(self) -> None:
        if not hasattr(self, "combo_trs_mod"):
            return

        mod_str = self.combo_trs_mod.currentText()
        use_gray = ("Gray" in self.combo_trs_mapping.currentText()) if hasattr(self, "combo_trs_mapping") else True
        mapping_enum = MappingScheme.GRAY if use_gray else MappingScheme.NATURAL

        ebn0_db = self.spin_trs_ebn0.value()
        jitter_deg = self.spin_trs_jitter.value()
        cfo_hz = self.spin_trs_cfo.value() if hasattr(self, "spin_trs_cfo") else 0.0
        gain_imb_db = self.spin_trs_gain_imb.value() if hasattr(self, "spin_trs_gain_imb") else 0.0
        phase_imb_deg = self.spin_trs_phase_imb.value() if hasattr(self, "spin_trs_phase_imb") else 0.0
        n_syms = self.spin_trs_syms.value()

        # Build impairments
        impairments = ChannelImpairments(
            eb_n0_db=ebn0_db,
            cfo_hz=cfo_hz,
            symbol_rate_hz=1000.0,
            iq_gain_imbalance_db=gain_imb_db,
            iq_phase_error_deg=phase_imb_deg,
            phase_jitter_deg=jitter_deg,
        )

        # Ideal points resolution
        if mod_str == "256-QAM":
            adv_pts = generate_qam256_points()
            ideal_pts_tuples = [
                (p.gray_bits if use_gray else p.natural_bits, p.i, p.q)
                for p in adv_pts
            ]
            k_bits = 8
            # Exact BER calculation for 256-QAM
            norm256 = 1.0 / math.sqrt(170.0)
            eb_n0_lin = 10.0 ** (ebn0_db / 10.0)
            p_sqrt = 1.875 * 0.5 * math.erfc(math.sqrt((24.0 / 255.0) * eb_n0_lin) / math.sqrt(2.0))
            pb = min(0.5, (2.0 * p_sqrt - p_sqrt**2) / 8.0)
        elif mod_str == "16-APSK":
            adv_pts = generate_apsk16_points()
            ideal_pts_tuples = [
                (p.gray_bits if use_gray else p.natural_bits, p.i, p.q)
                for p in adv_pts
            ]
            k_bits = 4
            pb = compute_ber(ModulationKind.QAM16, ebn0_db) * 1.15
        else:
            kind_map = {
                "BPSK": ModulationKind.BPSK,
                "QPSK": ModulationKind.QPSK,
                "8-PSK": ModulationKind.PSK8,
                "16-QAM": ModulationKind.QAM16,
                "64-QAM": ModulationKind.QAM64,
                "BFSK": ModulationKind.BFSK,
            }
            kind = kind_map.get(mod_str, ModulationKind.QPSK)
            ideal_pts = get_constellation_ideal_points(kind)
            ideal_pts_tuples = [(p.bits, p.i, p.q) for p in ideal_pts]
            k_bits = {"BPSK": 1, "QPSK": 2, "8-PSK": 3, "16-QAM": 4, "64-QAM": 6, "BFSK": 1}.get(mod_str, 2)
            pb = compute_ber(kind, ebn0_db)

        # Transmit symbols and apply channel impairments
        rng = random.Random(42)
        tx_sample_indices = [rng.randrange(len(ideal_pts_tuples)) for _ in range(n_syms)]
        tx_symbols = [(ideal_pts_tuples[idx][1], ideal_pts_tuples[idx][2]) for idx in tx_sample_indices]
        noisy_pts = apply_channel_impairments(tx_symbols, impairments, bits_per_symbol=k_bits, seed=42)

        # Calculate EVM and MER
        evm_rep = calculate_evm_mer(tx_symbols, noisy_pts)

        # Update Constellation Plot
        if hasattr(self, "plot_trs_constellation"):
            self.plot_trs_constellation.set_constellation_data(
                modulation_kind=mod_str,
                ideal_points=ideal_pts_tuples,
                noisy_points=noisy_pts,
                eb_n0_db=ebn0_db,
                pb_theoretical=pb,
                evm_report=evm_rep,
                mapping_scheme="gray" if use_gray else "natural",
            )

        # Update BER Waterfall Plot
        if hasattr(self, "plot_trs_ber"):
            eb_range = [-2.0 + 0.5 * k for k in range(37)]  # -2 to 16 dB
            colors = {
                ModulationKind.BPSK: ("BPSK / QPSK", _tok("series0")),
                ModulationKind.PSK8: ("8-PSK", _tok("series2")),
                ModulationKind.QAM16: ("16-QAM", _tok("warning_ink")),
                ModulationKind.QAM64: ("64-QAM", _tok("error_ink")),
                ModulationKind.BFSK: ("BFSK", _tok("success_ink")),
            }
            for m_k, (nm, col) in colors.items():
                curve_ber = compute_ber_curve(m_k, eb_range)
                self.plot_trs_ber.set_curve(nm, eb_range, curve_ber, col)
            self.plot_trs_ber.set_active_operating_point(mod_str, ebn0_db)

        es_n0_db = ebn0_db + 10.0 * math.log10(k_bits)
        shannon_eta = shannon_spectral_efficiency(ebn0_db)

        html_out = [
            f"<h3>Análisis de Modulación Digital y Canal Físico: {mod_str}</h3>",
            f"<p><b>Métricas Vectoriales IEEE/ETSI</b>: <b>EVM = <span style='color: {_C.accent}; font-size: 15px;'>{evm_rep.evm_rms_pct:.2f}% RMS</span></b> ({evm_rep.evm_db:.1f} dB) | <b>MER = <span style='color: {_C.success_ink}; font-size: 15px;'>{evm_rep.mer_db:.1f} dB</span></b></p>",
            f"<p><b>Probabilidad de Error Teórica (Pb / BER)</b>: <span style='color: {_C.error_ink}; font-weight: bold;'>{pb:.3e}</span> | <b>Eficiencia Espectral</b>: <b>{k_bits} bit/s/Hz</b> (Es/N0 = {es_n0_db:.2f} dB)</p>",
            f"<p><b>Capacidad de Shannon Teórica</b>: <b>{shannon_eta:.2f} bit/s/Hz</b> a Eb/N0 = {ebn0_db:.1f} dB</p>",
            "<hr>",
            "<h4>No-Idealidades de Hardware y Canal Simuladas:</h4>",
            "<ul>",
            f"<li><b>Carrier Frequency Offset (CFO)</b>: {cfo_hz:+.1f} Hz ({'Rotación angular activa' if abs(cfo_hz) > 1e-3 else 'Sintonía perfecta'})</li>",
            f"<li><b>Desbalance de Amplitud I/Q</b>: {gain_imb_db:+.2f} dB | <b>Error de Cuadratura Ortogonal</b>: {phase_imb_deg:+.1f}°</li>",
            f"<li><b>Jitter de Fase Gaussiano RMS</b>: {jitter_deg:.1f}° | <b>Mapeo de Bits</b>: {'Gray (1 bit/error adyacente)' if use_gray else 'Natural Binario (múltiples bits/error)'}</li>",
            "</ul>",
        ]
        self.txt_trs_const_res.setHtml("".join(html_out))

    def _run_monte_carlo_ber(self) -> None:
        """Ejecuta una simulación empírica de Monte Carlo (10.000 bits) y calcula fita de Wilson al 95%."""
        if not hasattr(self, "combo_trs_mod"):
            return

        mod_str = self.combo_trs_mod.currentText()
        use_gray = ("Gray" in self.combo_trs_mapping.currentText()) if hasattr(self, "combo_trs_mapping") else True
        mapping_enum = MappingScheme.GRAY if use_gray else MappingScheme.NATURAL

        ebn0_db = self.spin_trs_ebn0.value()
        jitter_deg = self.spin_trs_jitter.value()
        cfo_hz = self.spin_trs_cfo.value() if hasattr(self, "spin_trs_cfo") else 0.0
        gain_imb_db = self.spin_trs_gain_imb.value() if hasattr(self, "spin_trs_gain_imb") else 0.0
        phase_imb_deg = self.spin_trs_phase_imb.value() if hasattr(self, "spin_trs_phase_imb") else 0.0

        impairments = ChannelImpairments(
            eb_n0_db=ebn0_db,
            cfo_hz=cfo_hz,
            symbol_rate_hz=1000.0,
            iq_gain_imbalance_db=gain_imb_db,
            iq_phase_error_deg=phase_imb_deg,
            phase_jitter_deg=jitter_deg,
        )

        res = simulate_monte_carlo_ber(
            kind_str=mod_str,
            impairments=impairments,
            mapping=mapping_enum,
            num_symbols=3000,
            seed=42,
        )

        if hasattr(self, "plot_trs_ber"):
            self.plot_trs_ber.add_monte_carlo_point(
                eb_n0_db=ebn0_db,
                ber_emp=max(1e-7, res.ber_emp),
                ci_low=max(1e-7, res.ber_ci_lower_95),
                ci_high=max(1e-7, res.ber_ci_upper_95),
                label=f"MC {mod_str}",
                color=_tok("error_ink"),
            )

        curr_html = self.txt_trs_const_res.toHtml()
        mc_block = [
            f"<div style='background: {_C.selection}; border-left: 4px solid {_C.accent}; padding: 8px; margin-top: 10px; border-radius: 4px;'>",
            f"<h4>Resultado Simulación Empírica de Monte Carlo:</h4>",
            f"<p><b>BER Medido</b>: <span style='color: {_C.accent}; font-weight: bold; font-size: 15px;'>{res.ber_emp:.3e}</span> ({res.bit_errors} errores en {res.num_bits} bits)</p>",
            f"<p><b>Intervalo de Confianza Asintótico de Wilson (95%)</b>: <b>[{res.ber_ci_lower_95:.3e}, {res.ber_ci_upper_95:.3e}]</b></p>",
            f"<p><b>Tasa de Error de Símbolo (SER)</b>: <b>{res.ser_emp:.3e}</b> ({res.symbol_errors} símbolos erróneos de {res.num_symbols})</p>",
            "</div>",
        ]
        self.txt_trs_const_res.setHtml(curr_html + "".join(mc_block))

    # ---------------------------------------------------------------------------
    # Tab 9: TRS Banda Base, Diagrama de Ojo DSO y Persistencia Térmica
    # ---------------------------------------------------------------------------
    def _create_trs_eye_tab(self) -> QWidget:
        w = QWidget()
        lay = QHBoxLayout(w)

        ctrl_box = QGroupBox("Parámetros Banda Base y Osciloscopio DSO")
        ctrl_lay = QVBoxLayout(ctrl_box)

        ctrl_lay.addWidget(QLabel("Código de Línea:"))
        self.combo_trs_line_code = QComboBox()
        self.combo_trs_line_code.addItems(["NRZ-Polar", "NRZ-Unipolar", "RZ-Unipolar", "Manchester", "AMI"])
        self.combo_trs_line_code.currentIndexChanged.connect(self._run_trs_eye)
        ctrl_lay.addWidget(self.combo_trs_line_code)

        ctrl_lay.addWidget(QLabel("Forma de Pulso Nyquist:"))
        self.combo_trs_pulse = QComboBox()
        self.combo_trs_pulse.addItems(["Coseno Alzado (RC)", "Raíz Coseno Alzado (RRC)"])
        self.combo_trs_pulse.currentIndexChanged.connect(self._run_trs_eye)
        ctrl_lay.addWidget(self.combo_trs_pulse)

        ctrl_lay.addWidget(QLabel("Factor de Roll-off (α):"))
        self.spin_trs_alpha = QDoubleSpinBox()
        self.spin_trs_alpha.setRange(0.0, 1.0)
        self.spin_trs_alpha.setValue(0.35)
        self.spin_trs_alpha.setSingleStep(0.05)
        self.spin_trs_alpha.valueChanged.connect(self._run_trs_eye)
        ctrl_lay.addWidget(self.spin_trs_alpha)

        ctrl_lay.addWidget(QLabel("Modo de Persistencia DSO:"))
        self.combo_trs_eye_mode = QComboBox()
        self.combo_trs_eye_mode.addItems([
            "Persistencia Térmica (Inferno Heatmap)",
            "Fósforo Verde (CRT DSO Clásico)",
            "Trazas Vectoriales Clásicas",
        ])
        self.combo_trs_eye_mode.currentIndexChanged.connect(self._run_trs_eye)
        ctrl_lay.addWidget(self.combo_trs_eye_mode)

        self.check_trs_eye_mask = QCheckBox("Probar Máscara ITU-T G.957 (Conformidad)")
        self.check_trs_eye_mask.setChecked(True)
        self.check_trs_eye_mask.toggled.connect(self._run_trs_eye)
        ctrl_lay.addWidget(self.check_trs_eye_mask)

        ctrl_lay.addWidget(QLabel("Tasa de Bit Rb (kbps):"))
        self.spin_trs_rb = QDoubleSpinBox()
        self.spin_trs_rb.setRange(1.0, 1000.0)
        self.spin_trs_rb.setValue(100.0)
        self.spin_trs_rb.setSingleStep(10.0)
        self.spin_trs_rb.valueChanged.connect(self._run_trs_eye)
        ctrl_lay.addWidget(self.spin_trs_rb)

        btn_eval = QPushButton("Generar y capturar ojo DSO")
        btn_eval.clicked.connect(self._run_trs_eye)
        ctrl_lay.addWidget(btn_eval)
        ctrl_lay.addStretch(1)

        right_splitter = QSplitter(Qt.Orientation.Vertical)
        plot_tabs = Tabs()
        self.plot_trs_eye = EyeDiagramPlotWidget("Diagrama de Ojo DSO (Persistencia)")
        self.plot_trs_line_code = StemPlotWidget("Forma de Onda del Código de Línea x(t)")
        plot_tabs.addTab(self.plot_trs_eye, "Diagrama de Ojo DSO")
        plot_tabs.addTab(self.plot_trs_line_code, "Forma de Onda de Bits")

        self.txt_trs_eye_res = QTextBrowser()
        right_splitter.addWidget(plot_tabs)
        right_splitter.addWidget(self.txt_trs_eye_res)
        right_splitter.setStretchFactor(0, 3)
        right_splitter.setStretchFactor(1, 2)

        lay.addWidget(ctrl_box, 1)
        lay.addWidget(right_splitter, 2)
        return w

    def _run_trs_eye(self) -> None:
        if not hasattr(self, "combo_trs_line_code"):
            return

        code_str = self.combo_trs_line_code.currentText()
        code_map = {
            "NRZ-Polar": LineCodeType.NRZ_POLAR,
            "NRZ-Unipolar": LineCodeType.NRZ_UNIPOLAR,
            "RZ-Unipolar": LineCodeType.RZ_UNIPOLAR,
            "Manchester": LineCodeType.MANCHESTER,
            "AMI": LineCodeType.AMI,
        }
        c_type = code_map.get(code_str, LineCodeType.NRZ_POLAR)
        pulse_str = "rc" if "Coseno Alzado (RC)" in self.combo_trs_pulse.currentText() else "rrc"
        alpha = self.spin_trs_alpha.value()
        rb_kbps = self.spin_trs_rb.value()
        rb_hz = rb_kbps * 1000.0

        # Bit sequence for test
        test_bits = [1, 0, 1, 1, 0, 0, 1, 0, 1, 0, 1, 1, 0, 1, 0, 0, 1, 1, 1, 0]
        t_vals, v_vals = generate_line_code_waveform(test_bits, code=c_type, samples_per_bit=16, amplitude=1.0)

        # Eye diagram traces (60 traces for deep persistence gradient)
        eye_data = generate_eye_diagram_traces(
            bits=None,
            t_sym=1.0,
            alpha=alpha,
            samples_per_symbol=32,
            num_traces=60,
            pulse_type=pulse_str,
        )

        mode_idx = self.combo_trs_eye_mode.currentIndex() if hasattr(self, "combo_trs_eye_mode") else 0
        mode_str = "phosphor_heat" if mode_idx == 0 else ("phosphor_green" if mode_idx == 1 else "vector")
        use_mask = self.check_trs_eye_mask.isChecked() if hasattr(self, "check_trs_eye_mask") else True
        mask = get_standard_eye_mask() if use_mask else None

        # 2D Persistence Heatmap generation
        p_data = generate_eye_persistence(
            traces=eye_data.traces,
            t_trace=eye_data.t_trace,
            t_sym=1.0,
            mask=mask,
            grid_w=128,
            grid_h=96,
        )

        if hasattr(self, "plot_trs_eye"):
            self.plot_trs_eye.traces = eye_data.traces
            self.plot_trs_eye.t_trace = eye_data.t_trace
            self.plot_trs_eye.show_mask = use_mask
            self.plot_trs_eye.set_persistence_data(
                data=p_data,
                alpha=alpha,
                mask=mask,
                display_mode=mode_str,
            )

        if hasattr(self, "plot_trs_line_code"):
            indices = list(range(len(test_bits)))
            sampled_vals = [1.0 if b else 0.0 for b in test_bits]
            self.plot_trs_line_code.set_discrete_series(
                name="x[n] Bits",
                n_indices=indices,
                values=sampled_vals,
                color=_tok("series0"),
                envelope_curve=(t_vals[:len(test_bits) * 16], v_vals[:len(test_bits) * 16]),
            )

        bw_nyquist = (1.0 + alpha) * (rb_hz / 2.0)
        bw_min = rb_hz / 2.0
        tb_ns = (1.0 / rb_hz) * 1e9

        mask_color = f"{_C.success_ink}" if p_data.mask_pass else f"{_C.error_ink}"
        mask_text = "CONFORME (0 Violaciones de Máscara)" if p_data.mask_pass else f"NO CONFORME ({p_data.mask_violations_count} Violaciones detectadas)"

        html_out = [
            f"<h3>Diagrama de Ojo DSO e Instrumentación Temporal: {code_str}</h3>",
            f"<p><b>Prueba de Conformidad de Máscara ITU-T G.957</b>: <span style='color: {mask_color}; font-weight: bold; font-size: 14px;'>{mask_text}</span></p>",
            f"<p><b>Apertura Vertical del Ojo (Margen de Ruido)</b>: <span style='color: {_C.success_ink}; font-weight: bold; font-size: 15px;'>{p_data.eye_height * 100:.1f}%</span> | <b>Apertura Horizontal</b>: <b>{p_data.eye_width * 100:.1f}%</b></p>",
            f"<p><b>Jitter RMS</b>: <b>{p_data.jitter_rms_sec * 1000.0:.2f} ps</b> | <b>Jitter Peak-to-Peak</b>: <b>{p_data.jitter_pp_sec * 1000.0:.2f} ps</b> (Tb = {tb_ns:.1f} ns)</p>",
            f"<p><b>Factor de Calidad Q</b>: <b>{p_data.q_factor:.2f}</b> | <b>BER Estimado por Flancos</b>: <b>{p_data.equivalent_ber:.2e}</b></p>",
            f"<p><b>Ancho de Banda de Transmisión B</b>: <b>{bw_nyquist / 1000.0:.2f} kHz</b> (Nyquist mínimo: {bw_min / 1000.0:.2f} kHz con α={alpha:.2f})</p>",
            "<hr>",
            "<h4>Propiedades del Criterio de Nyquist para ISI Nula:</h4>",
            "<ul>",
            f"<li><b>Paso por Cero del Pulso</b>: Garantizado exactamente en t = k * Tb con {self.combo_trs_pulse.currentText()}</li>",
            f"<li><b>Persistencia del Fósforo</b>: Gradiente térmico continuo acumulado sobre {len(eye_data.traces)} barridos temporales</li>",
            "</ul>",
        ]
        self.txt_trs_eye_res.setHtml("".join(html_out))

    # ---------------------------------------------------------------------------
    # Tab 10: TRS Ruido, Cascada y Balance de Enlace & RF Stub Matching (.s2p)
    # ---------------------------------------------------------------------------
    def _create_trs_noise_link_tab(self) -> QWidget:
        w = QWidget()
        lay = QHBoxLayout(w)

        # Tabbed control box: Subtab 1 for Link & Noise, Subtab 2 for Stub Matching & RF
        tab_ctrls = Tabs()

        # Page 1: Balanço d'Enllaç & Cascada de Friis
        page_link = QWidget()
        ctrl_lay = QVBoxLayout(page_link)

        ctrl_lay.addWidget(QLabel("Preset de Enlace:"))
        self.combo_trs_preset = QComboBox()
        self.combo_trs_preset.addItems(["Radioenlace Terrestre 2.4 GHz", "Estación Satelital 12 GHz", "Enlace Microondas 5.8 GHz"])
        self.combo_trs_preset.currentIndexChanged.connect(self._apply_trs_link_preset)
        ctrl_lay.addWidget(self.combo_trs_preset)

        ctrl_lay.addWidget(QLabel("Potencia Tx (dBm):"))
        self.spin_trs_ptx = QDoubleSpinBox()
        self.spin_trs_ptx.setRange(-30.0, 60.0)
        self.spin_trs_ptx.setValue(30.0)
        self.spin_trs_ptx.valueChanged.connect(self._run_trs_noise_link)
        ctrl_lay.addWidget(self.spin_trs_ptx)

        ctrl_lay.addWidget(QLabel("Ganancia Antena Tx (dBi):"))
        self.spin_trs_gtx = QDoubleSpinBox()
        self.spin_trs_gtx.setRange(0.0, 50.0)
        self.spin_trs_gtx.setValue(15.0)
        self.spin_trs_gtx.valueChanged.connect(self._run_trs_noise_link)
        ctrl_lay.addWidget(self.spin_trs_gtx)

        ctrl_lay.addWidget(QLabel("Distancia (km):"))
        self.spin_trs_dist = QDoubleSpinBox()
        self.spin_trs_dist.setRange(0.1, 1000.0)
        self.spin_trs_dist.setValue(25.0)
        self.spin_trs_dist.valueChanged.connect(self._run_trs_noise_link)
        ctrl_lay.addWidget(self.spin_trs_dist)

        ctrl_lay.addWidget(QLabel("Frecuencia (MHz):"))
        self.spin_trs_freq = QDoubleSpinBox()
        self.spin_trs_freq.setRange(10.0, 60000.0)
        self.spin_trs_freq.setValue(2400.0)
        self.spin_trs_freq.valueChanged.connect(self._run_trs_noise_link)
        ctrl_lay.addWidget(self.spin_trs_freq)

        ctrl_lay.addWidget(QLabel("Ganancia Antena Rx (dBi):"))
        self.spin_trs_grx = QDoubleSpinBox()
        self.spin_trs_grx.setRange(0.0, 60.0)
        self.spin_trs_grx.setValue(18.0)
        self.spin_trs_grx.valueChanged.connect(self._run_trs_noise_link)
        ctrl_lay.addWidget(self.spin_trs_grx)

        ctrl_lay.addWidget(QLabel("Figura de Ruido Rx (dB):"))
        self.spin_trs_nf = QDoubleSpinBox()
        self.spin_trs_nf.setRange(0.5, 20.0)
        self.spin_trs_nf.setValue(4.0)
        self.spin_trs_nf.valueChanged.connect(self._run_trs_noise_link)
        ctrl_lay.addWidget(self.spin_trs_nf)

        ctrl_lay.addWidget(QLabel("Ancho de Banda (MHz):"))
        self.spin_trs_bw = QDoubleSpinBox()
        self.spin_trs_bw.setRange(0.01, 500.0)
        self.spin_trs_bw.setValue(20.0)
        self.spin_trs_bw.valueChanged.connect(self._run_trs_noise_link)
        ctrl_lay.addWidget(self.spin_trs_bw)

        btn_eval = QPushButton("Recalcular balance")
        btn_eval.clicked.connect(self._run_trs_noise_link)
        ctrl_lay.addWidget(btn_eval)
        ctrl_lay.addStretch(1)

        tab_ctrls.addTab(page_link, "1. Enllaç i Ruido")

        # Page 2: Adaptador de Stub Simple & Línies RF
        page_stub = QWidget()
        lay_stub = QVBoxLayout(page_stub)

        lay_stub.addWidget(QLabel("Preset de Càrrega RF:"))
        self.combo_trs_stub_preset = QComboBox()
        self.combo_trs_stub_preset.addItems([
            "Dipol 2.4 GHz (73 + j42.5 Ω)",
            "Càrrega inductiva (25 + j50 Ω)",
            "Càrrega capacitiva (30 - j40 Ω)",
            "Càrrega resistiva alta (120 + j0 Ω)",
            "Càrrega baixa (15 + j10 Ω)",
        ])
        self.combo_trs_stub_preset.currentIndexChanged.connect(self._apply_trs_stub_preset)
        lay_stub.addWidget(self.combo_trs_stub_preset)

        lay_stub.addWidget(QLabel("Resistència Càrrega RL (Ω):"))
        self.spin_trs_rl = QDoubleSpinBox()
        self.spin_trs_rl.setRange(0.1, 2000.0)
        self.spin_trs_rl.setValue(73.0)
        self.spin_trs_rl.valueChanged.connect(self._run_trs_stub_matching)
        lay_stub.addWidget(self.spin_trs_rl)

        lay_stub.addWidget(QLabel("Reactància Càrrega XL (Ω):"))
        self.spin_trs_xl = QDoubleSpinBox()
        self.spin_trs_xl.setRange(-2000.0, 2000.0)
        self.spin_trs_xl.setValue(42.5)
        self.spin_trs_xl.valueChanged.connect(self._run_trs_stub_matching)
        lay_stub.addWidget(self.spin_trs_xl)

        lay_stub.addWidget(QLabel("Impedància de Línia Z0 (Ω):"))
        self.spin_trs_z0 = QDoubleSpinBox()
        self.spin_trs_z0.setRange(10.0, 300.0)
        self.spin_trs_z0.setValue(50.0)
        self.spin_trs_z0.valueChanged.connect(self._run_trs_stub_matching)
        lay_stub.addWidget(self.spin_trs_z0)

        lay_stub.addWidget(QLabel("Freqüència de Treball (MHz):"))
        self.spin_trs_rf_freq = QDoubleSpinBox()
        self.spin_trs_rf_freq.setRange(10.0, 60000.0)
        self.spin_trs_rf_freq.setValue(2400.0)
        self.spin_trs_rf_freq.valueChanged.connect(self._run_trs_stub_matching)
        lay_stub.addWidget(self.spin_trs_rf_freq)

        lay_stub.addWidget(QLabel("Factor de Velocitat (VF = vp/c):"))
        self.spin_trs_vf = QDoubleSpinBox()
        self.spin_trs_vf.setRange(0.20, 1.00)
        self.spin_trs_vf.setSingleStep(0.01)
        self.spin_trs_vf.setValue(0.66)
        self.spin_trs_vf.valueChanged.connect(self._run_trs_stub_matching)
        lay_stub.addWidget(self.spin_trs_vf)

        lay_stub.addWidget(QLabel("Topologia de l'Stub:"))
        self.combo_trs_topology = QComboBox()
        self.combo_trs_topology.addItems(["Shunt (Paral·lel)", "Sèrie"])
        self.combo_trs_topology.currentIndexChanged.connect(self._run_trs_stub_matching)
        lay_stub.addWidget(self.combo_trs_topology)

        lay_stub.addWidget(QLabel("Terminació de l'Stub:"))
        self.combo_trs_stub_term = QComboBox()
        self.combo_trs_stub_term.addItems(["Curtcircuit (Short)", "Circuit Obert (Open)"])
        self.combo_trs_stub_term.currentIndexChanged.connect(self._run_trs_stub_matching)
        lay_stub.addWidget(self.combo_trs_stub_term)

        btn_calc_stub = QPushButton("Calcular adaptación con stub")
        btn_calc_stub.clicked.connect(self._run_trs_stub_matching)
        lay_stub.addWidget(btn_calc_stub)

        btn_sim_sweep = QPushButton("Simular banda S11/S21")
        btn_sim_sweep.clicked.connect(self._run_trs_stub_sweep)
        lay_stub.addWidget(btn_sim_sweep)

        box_s2p_btns = QHBoxLayout()
        btn_exp_s2p = QPushButton("Exportar .s2p")
        btn_exp_s2p.clicked.connect(self._export_touchstone_s2p)
        btn_imp_s2p = QPushButton("Importar .s2p")
        btn_imp_s2p.clicked.connect(self._import_touchstone_s2p)
        box_s2p_btns.addWidget(btn_exp_s2p)
        box_s2p_btns.addWidget(btn_imp_s2p)
        lay_stub.addLayout(box_s2p_btns)
        lay_stub.addStretch(1)

        tab_ctrls.addTab(page_stub, "2. Adaptador Stub & .s2p")

        right_splitter = QSplitter(Qt.Orientation.Vertical)
        self.plot_tabs_trs = Tabs()
        self.plot_trs_link_budget = LinkBudgetPlotWidget("Balanç d'Enllaç (Cascada de Potències)")
        self.plot_trs_smith = SmithChartPlotWidget("Carta de Smith (Adaptació d'Impedàncies)")
        self.plot_trs_sparam = SParameterPlotWidget("Paràmetres S (S11 Reflexió & S21 Transmissió)")
        self.plot_tabs_trs.addTab(self.plot_trs_link_budget, "Balanç d'Enllaç (dBm)")
        self.plot_tabs_trs.addTab(self.plot_trs_smith, "Carta de Smith RF")
        self.plot_tabs_trs.addTab(self.plot_trs_sparam, "Paràmetres S (dB)")

        self.txt_trs_link_res = QTextBrowser()
        right_splitter.addWidget(self.plot_tabs_trs)
        right_splitter.addWidget(self.txt_trs_link_res)
        right_splitter.setStretchFactor(0, 3)
        right_splitter.setStretchFactor(1, 2)

        lay.addWidget(tab_ctrls, 1)
        lay.addWidget(right_splitter, 2)

        self.last_stub_report: Optional[SingleStubReport] = None
        self.last_stub_solution: Optional[StubSolution] = None
        self.last_s_sweep: Optional[SParameterSweep] = None

        return w

    def _apply_trs_link_preset(self) -> None:
        idx = self.combo_trs_preset.currentIndex()
        if idx == 0:  # Terrestre 2.4 GHz
            self.spin_trs_ptx.setValue(30.0)
            self.spin_trs_gtx.setValue(15.0)
            self.spin_trs_dist.setValue(25.0)
            self.spin_trs_freq.setValue(2400.0)
            self.spin_trs_grx.setValue(18.0)
            self.spin_trs_nf.setValue(4.0)
            self.spin_trs_bw.setValue(20.0)
        elif idx == 1:  # Satelital 12 GHz
            self.spin_trs_ptx.setValue(45.0)
            self.spin_trs_gtx.setValue(40.0)
            self.spin_trs_dist.setValue(36000.0)
            self.spin_trs_freq.setValue(12000.0)
            self.spin_trs_grx.setValue(42.0)
            self.spin_trs_nf.setValue(1.5)
            self.spin_trs_bw.setValue(36.0)
        elif idx == 2:  # Microondas 5.8 GHz
            self.spin_trs_ptx.setValue(23.0)
            self.spin_trs_gtx.setValue(24.0)
            self.spin_trs_dist.setValue(15.0)
            self.spin_trs_freq.setValue(5800.0)
            self.spin_trs_grx.setValue(24.0)
            self.spin_trs_nf.setValue(3.5)
            self.spin_trs_bw.setValue(40.0)
        self._run_trs_noise_link()

    def _apply_trs_stub_preset(self) -> None:
        idx = self.combo_trs_stub_preset.currentIndex()
        if idx == 0:  # Dipol 2.4 GHz (73 + j42.5)
            self.spin_trs_rl.setValue(73.0)
            self.spin_trs_xl.setValue(42.5)
            self.spin_trs_z0.setValue(50.0)
            self.spin_trs_rf_freq.setValue(2400.0)
            self.spin_trs_vf.setValue(0.66)
        elif idx == 1:  # Inductiva (25 + j50)
            self.spin_trs_rl.setValue(25.0)
            self.spin_trs_xl.setValue(50.0)
            self.spin_trs_z0.setValue(50.0)
            self.spin_trs_rf_freq.setValue(2400.0)
            self.spin_trs_vf.setValue(0.66)
        elif idx == 2:  # Capacitiva (30 - j40)
            self.spin_trs_rl.setValue(30.0)
            self.spin_trs_xl.setValue(-40.0)
            self.spin_trs_z0.setValue(50.0)
            self.spin_trs_rf_freq.setValue(2400.0)
            self.spin_trs_vf.setValue(0.66)
        elif idx == 3:  # Resistiva alta (120 + j0)
            self.spin_trs_rl.setValue(120.0)
            self.spin_trs_xl.setValue(0.0)
            self.spin_trs_z0.setValue(50.0)
            self.spin_trs_rf_freq.setValue(1000.0)
            self.spin_trs_vf.setValue(0.70)
        elif idx == 4:  # Càrrega baixa (15 + j10)
            self.spin_trs_rl.setValue(15.0)
            self.spin_trs_xl.setValue(10.0)
            self.spin_trs_z0.setValue(50.0)
            self.spin_trs_rf_freq.setValue(1800.0)
            self.spin_trs_vf.setValue(0.66)
        self._run_trs_stub_matching()

    def _run_trs_stub_matching(self) -> None:
        if not hasattr(self, "spin_trs_rl"):
            return

        rl = self.spin_trs_rl.value()
        xl = self.spin_trs_xl.value()
        z0 = self.spin_trs_z0.value()
        f_mhz = self.spin_trs_rf_freq.value()
        f_hz = f_mhz * 1e6
        vf = self.spin_trs_vf.value()
        vp = 299792458.0 * vf

        top_str = "shunt" if self.combo_trs_topology.currentIndex() == 0 else "series"
        term_str = "short" if self.combo_trs_stub_term.currentIndex() == 0 else "open"

        z_load = complex(rl, xl)
        rep = solve_single_stub_matching(
            z_load=z_load,
            z0=z0,
            f_hz=f_hz,
            vp=vp,
            topology=top_str,
            stub_type=term_str,
        )
        self.last_stub_report = rep

        # Update Smith Chart
        if hasattr(self, "plot_trs_smith"):
            self.plot_trs_smith.set_load_impedance(r_norm=rl / z0, x_norm=xl / z0, z0=z0)
            if rep.solutions:
                self.plot_trs_smith.set_matching_trajectory(rep.trajectory_solution1)
                self.last_stub_solution = rep.solutions[0]

        if hasattr(self, "plot_tabs_trs"):
            self.plot_tabs_trs.setCurrentIndex(1)

        lam_mm = rep.wavelength_m * 1000.0
        gamma_l = rep.gamma_load
        mag_gamma = abs(gamma_l)
        ang_deg = math.degrees(cmath.phase(gamma_l))
        rl_db = calculate_return_loss_db(gamma_l)

        html_out = [
            "<h3>Adaptació d'Impedàncies amb Stub Simple (Single-Stub Tuner)</h3>",
            f"<p><b>Càrrega Z_L</b>: <b>{rl:.1f} {'+' if xl >= 0 else '-'} j{abs(xl):.1f} Ω</b> | "
            f"<b>Z0</b>: <b>{z0:.1f} Ω</b> | <b>Freqüència</b>: <b>{f_mhz:.1f} MHz</b> | <b>VF</b>: <b>{vf:.2f}</b></p>",
            f"<p><b>Coeficient de Reflexió Desadaptat |Γ_L|</b>: <b>{mag_gamma:.4f} ∠{ang_deg:.1f}°</b> | "
            f"<b>ROE inicial</b>: <b>{rep.vswr_unmatched:.2f}</b> | <b>Pèrdues de Retorn (RL)</b>: <b>{rl_db:.1f} dB</b></p>",
            f"<p><b>Longitud d'Ona Guíada λ</b>: <b>{lam_mm:.2f} mm</b> (vp = {vp / 1e8:.2f}·10⁸ m/s)</p>",
            "<hr>",
            f"<h4>Solucions de Disseny ({self.combo_trs_topology.currentText()} - {self.combo_trs_stub_term.currentText()}):</h4>",
            "<table border='1' cellspacing='0' cellpadding='6' style='border-collapse:collapse; width:100%;'>",
            f"<tr style='background-color:{_C.field}; color:{_C.accent}; font-weight:bold;'>"
            "<th>Solució</th><th>Distància d (λ)</th><th>Distància d (mm)</th>"
            "<th>Longitud Stub l (λ)</th><th>Longitud Stub l (mm)</th><th>Susceptància / Reactància</th><th>Z_in Matched</th></tr>",
        ]

        for s in rep.solutions:
            d_mm = s.distance_m * 1000.0
            l_mm = s.stub_length_m * 1000.0
            tag = "<b>Principal (Més curta)</b>" if s.solution_index == 1 else "Alternativa"
            html_out.append(
                f"<tr>"
                f"<td>{tag}</td>"
                f"<td><b>{s.distance_lambda:.4f} λ</b></td>"
                f"<td><b>{d_mm:.2f} mm</b></td>"
                f"<td><b>{s.stub_length_lambda:.4f} λ</b></td>"
                f"<td><b>{l_mm:.2f} mm</b></td>"
                f"<td>{s.stub_susceptance:+.3f}</td>"
                f"<td style='color:{_C.success_ink}; font-weight:bold;'>50.0 + j0.0 Ω (ROE=1.00)</td>"
                f"</tr>"
            )

        html_out.extend([
            "</table>",
            "<hr>",
            "<h4>Procediment sobre la Carta de Smith:</h4>",
            "<ol>",
            f"<li><b>Punt de Càrrega</b>: Situar z_L = {rl / z0:.2f} {'+' if xl >= 0 else '-'} j{abs(xl / z0):.2f}. En paral·lel, calcular y_L.</li>",
            "<li><b>Rotació cap al Generador</b>: Avançar una distància <i>d</i> al llarg de la línia sobre el cercle de |Γ| constant (cercle de ROE) fins a tallar la circumferència de conductància unitat <b>g = 1</b>.</li>",
            "<li><b>Cancel·lació de Susceptància</b>: Connectar l'stub de longitud <i>l</i> per aportar la susceptància oposada <i>-j*b</i>, traslladant el punt directament al <b>centre de la Carta de Smith (1 + j0)</b>.</li>",
            "</ol>",
        ])
        self.txt_trs_link_res.setHtml("".join(html_out))

    def _run_trs_stub_sweep(self) -> None:
        if not hasattr(self, "spin_trs_rl"):
            return

        if not self.last_stub_solution:
            self._run_trs_stub_matching()

        if not self.last_stub_solution:
            return

        rl = self.spin_trs_rl.value()
        xl = self.spin_trs_xl.value()
        z0 = self.spin_trs_z0.value()
        f_mhz = self.spin_trs_rf_freq.value()
        f_hz = f_mhz * 1e6
        vf = self.spin_trs_vf.value()
        vp = 299792458.0 * vf

        top_str = "shunt" if self.combo_trs_topology.currentIndex() == 0 else "series"
        term_str = "short" if self.combo_trs_stub_term.currentIndex() == 0 else "open"

        # Sweep from 0.5 * f0 to 1.5 * f0 (101 points)
        f_start = 0.5 * f_hz
        f_stop = 1.5 * f_hz
        sweep = simulate_stub_matched_network(
            f_start_hz=f_start,
            f_stop_hz=f_stop,
            n_points=101,
            z_load=complex(rl, xl),
            z0=z0,
            vp=vp,
            solution=self.last_stub_solution,
            topology=top_str,
            stub_type=term_str,
        )
        self.last_s_sweep = sweep

        if hasattr(self, "plot_trs_sparam"):
            self.plot_trs_sparam.set_sweep(sweep)

        if hasattr(self, "plot_trs_smith"):
            self.plot_trs_smith.set_frequency_sweep(sweep.s11_complex, sweep.frequencies_hz)

        if hasattr(self, "plot_tabs_trs"):
            self.plot_tabs_trs.setCurrentIndex(2)

        f_dip, s11_dip = sweep.min_s11()
        flow, fhigh, bw_10db = sweep.bandwidth_below_threshold(-10.0)
        bw_pct = (bw_10db / f_hz) * 100.0 if f_hz > 0 else 0.0

        html_out = [
            "<h3>Simulació de Resposta en Freqüència i Paràmetres S</h3>",
            f"<p><b>Freqüència de ressonància (mínim S11)</b>: <b>{f_dip / 1e6:.2f} MHz</b> amb <b>{s11_dip:.1f} dB</b> de reflexió.</p>",
            f"<p><b>Ample de Banda Operatiu (S11 ≤ -10 dB / ROE ≤ 1.92)</b>: <b>{bw_10db / 1e6:.2f} MHz</b> ({bw_pct:.1f}% d'ample de banda fraccional).</p>",
            f"<p><b>Rangs de Banda Passant</b>: [{flow / 1e6:.2f} MHz — {fhigh / 1e6:.2f} MHz]</p>",
            "<p>Els resultats es mostren a la pestanya <i>'Paràmetres S (dB)'</i> i la trajectòria polar a la <i>'Carta de Smith RF'</i>.</p>",
        ]
        self.txt_trs_link_res.setHtml("".join(html_out))

    def _export_touchstone_s2p(self) -> None:
        if self.last_s_sweep is None:
            self._run_trs_stub_sweep()

        if self.last_s_sweep is None:
            return

        filename, _ = QFileDialog.getSaveFileName(
            self,
            "Exportar Paràmetres S a Touchstone (.s2p)",
            "stub_matched_network.s2p",
            "Touchstone v1.1 (*.s2p);;All Files (*)",
        )
        if not filename:
            return

        header_notes = (
            f"Generated by AcademicCore SIGNALS_LAB\n"
            f"Topology: {self.combo_trs_topology.currentText()} - {self.combo_trs_stub_term.currentText()}\n"
            f"Z_load = {self.spin_trs_rl.value():.1f} + j{self.spin_trs_xl.value():.1f} Ohm, Z0 = {self.spin_trs_z0.value():.1f} Ohm"
        )
        s2p_text = export_touchstone_s2p(
            sweep=self.last_s_sweep,
            freq_unit="GHZ",
            format_type="DB",
            r_ref=self.spin_trs_z0.value(),
            comment_header=header_notes,
        )

        with open(filename, "w", encoding="utf-8") as f:
            f.write(s2p_text)

        self.txt_trs_link_res.append(f"<p style='color:{_C.success_ink};'><b>Fletxer Touchstone exportat correctament:</b> {filename}</p>")

    def _import_touchstone_s2p(self) -> None:
        filename, _ = QFileDialog.getOpenFileName(
            self,
            "Importar Fitxer Touchstone (.s2p)",
            "",
            "Touchstone Files (*.s2p *.s1p *.s*p);;All Files (*)",
        )
        if not filename:
            return

        with open(filename, "r", encoding="utf-8", errors="replace") as f:
            content = f.read()

        sweep = parse_touchstone_s2p(content)
        self.last_s_sweep = sweep

        if hasattr(self, "plot_trs_sparam"):
            self.plot_trs_sparam.set_sweep(sweep)

        if hasattr(self, "plot_trs_smith"):
            self.plot_trs_smith.set_frequency_sweep(sweep.s11_complex, sweep.frequencies_hz)

        if hasattr(self, "plot_tabs_trs"):
            self.plot_tabs_trs.setCurrentIndex(2)

        f_min = min(sweep.frequencies_hz)
        f_max = max(sweep.frequencies_hz)
        f_dip, s11_dip = sweep.min_s11()

        html_out = [
            f"<h3>Fitxer Touchstone Carregat: {filename}</h3>",
            f"<p><b>Punts mesurats</b>: <b>{len(sweep.frequencies_hz)}</b> | "
            f"<b>Rang de Freqüències</b>: <b>{f_min / 1e6:.2f} MHz — {f_max / 1e6:.2f} MHz</b></p>",
            f"<p><b>Mínim de S11 (Dip de Ressonància)</b>: <b>{s11_dip:.1f} dB @ {f_dip / 1e6:.2f} MHz</b></p>",
            "<p>Gràfiques actualitzades a la pestanya <i>'Paràmetres S (dB)'</i> i <i>'Carta de Smith RF'</i>.</p>",
        ]
        self.txt_trs_link_res.setHtml("".join(html_out))

    def _run_trs_noise_link(self) -> None:
        if not hasattr(self, "spin_trs_ptx"):
            return

        params = LinkBudgetParameters(
            ptx_dbm=self.spin_trs_ptx.value(),
            gtx_dbi=self.spin_trs_gtx.value(),
            tx_losses_db=1.5,
            distance_km=self.spin_trs_dist.value(),
            frequency_mhz=self.spin_trs_freq.value(),
            grx_dbi=self.spin_trs_grx.value(),
            rx_losses_db=1.0,
            bandwidth_hz=self.spin_trs_bw.value() * 1e6,
            rx_noise_figure_db=self.spin_trs_nf.value(),
            required_snr_db=12.0,
            antenna_temp_k=290.0,
            misc_losses_db=0.5,
        )

        rep = compute_link_budget(params)

        # Friis Cascade example for Rx chain
        stages = [
            StageNoise("LNA", gain_db=20.0, noise_figure_db=params.rx_noise_figure_db),
            StageNoise("Filtre", gain_db=-2.0, noise_figure_db=2.0),
            StageNoise("Mesclador", gain_db=10.0, noise_figure_db=7.0),
        ]
        friis_rep = compute_friis_cascade(stages)

        if hasattr(self, "plot_trs_link_budget"):
            self.plot_trs_link_budget.set_budget_data(
                waterfall_levels=rep.level_waterfall,
                noise_floor_dbm=rep.thermal_noise_floor_dbm,
                sensitivity_dbm=rep.receiver_sensitivity_dbm,
                fade_margin_db=rep.fade_margin_db,
            )

        if hasattr(self, "plot_trs_smith"):
            self.plot_trs_smith.set_load_impedance(r_norm=1.4, x_norm=0.7, z0=50.0)

        if hasattr(self, "plot_tabs_trs"):
            self.plot_tabs_trs.setCurrentIndex(0)

        viable_color = f"{_C.success_ink}" if rep.link_viable else f"{_C.error_ink}"
        viable_text = "ENLACE VIABLE (Margen Positivo)" if rep.link_viable else "ENLACE NO VIABLE (Potencia Insuficiente)"

        html_out = [
            f"<h3>Balanç d'Enllaç de Ràdio (Link Budget)</h3>",
            f"<p><b>Estado del Enlace</b>: <span style='color: {viable_color}; font-weight: bold; font-size: 15px;'>{viable_text}</span></p>",
            f"<p><b>Margen de Desvanecimiento (Fade Margin)</b>: <span style='color: {viable_color}; font-weight: bold; font-size: 14px;'>{rep.fade_margin_db:+.2f} dB</span></p>",
            "<hr>",
            "<h4>Resumen de Potencias y Pérdidas:</h4>",
            "<ul>",
            f"<li><b>PIRE / EIRP</b>: <b>{rep.eirp_dbm:.2f} dBm</b></li>",
            f"<li><b>Pérdidas de Espacio Libre (Lfs)</b>: <b>{rep.free_space_loss_db:.2f} dB</b> (d = {params.distance_km:.1f} km, f = {params.frequency_mhz:.1f} MHz)</li>",
            f"<li><b>Potencia Recibida (Prx)</b>: <b>{rep.prx_dbm:.2f} dBm</b></li>",
            f"<li><b>Piso de Ruido Térmico</b>: <b>{rep.thermal_noise_floor_dbm:.2f} dBm</b></li>",
            f"<li><b>Sensibilidad del Receptor</b>: <b>{rep.receiver_sensitivity_dbm:.2f} dBm</b> (SNRreq = {params.required_snr_db:.1f} dB)</li>",
            f"<li><b>Figura de Mérito G/T</b>: <b>{rep.g_over_t_dbk:.2f} dB/K</b></li>",
            "</ul>",
            "<hr>",
            f"<h4>Cascada de Friis del Receptor:</h4>",
            f"<p>Ganancia total: <b>{friis_rep.total_gain_db:.1f} dB</b> | Figura de Ruido Cascada: <b>{friis_rep.cascade_noise_figure_db:.2f} dB</b> | Te: <b>{friis_rep.cascade_equivalent_temp_k:.1f} K</b></p>",
        ]
        self.txt_trs_link_res.setHtml("".join(html_out))

    # ---------------------------------------------------------------------------
    # Tab 11: Laboratorio Acústico y Audio Real (GNU Radio / Audacity / LabVIEW)
    # ---------------------------------------------------------------------------
    def _create_audio_lab_tab(self) -> QWidget:
        w = QWidget()
        lay = QHBoxLayout(w)

        ctrl_box = QGroupBox("Laboratorio Acústico y Audio Real")
        ctrl_lay = QVBoxLayout(ctrl_box)

        ctrl_lay.addWidget(QLabel("Modo de Operación:"))
        self.combo_audio_mode = QComboBox()
        self.combo_audio_mode.addItems([
            "1. Teclado DTMF e ITU-T Goertzel",
            "2. Demostrador de Aliasing Acústico",
            "3. Cuantización, Dither y Noise Shaping",
            "4. Filtrado Biquad en Vivo (Audio EQ)",
            "5. Importar / Exportar Archivo WAV",
        ])
        self.combo_audio_mode.currentIndexChanged.connect(self._on_audio_mode_changed)
        ctrl_lay.addWidget(self.combo_audio_mode)

        self.stack_audio_ctrls = QStackedWidget()

        # Page 0: DTMF Keypad & Goertzel
        page_dtmf = QWidget()
        lay_dtmf = QVBoxLayout(page_dtmf)
        lay_dtmf.setContentsMargins(0, 4, 0, 0)
        lay_dtmf.addWidget(QLabel("Teclado Telefónico DTMF (ITU-T Q.23):"))

        grid_keys = QGridLayout()
        grid_keys.setSpacing(4)
        key_matrix = [
            ["1", "2", "3", "A"],
            ["4", "5", "6", "B"],
            ["7", "8", "9", "C"],
            ["*", "0", "#", "D"],
        ]
        self._dtmf_buttons: Dict[str, QPushButton] = {}
        for r, row in enumerate(key_matrix):
            for c, key in enumerate(row):
                btn = QPushButton(key)  # estilo del tema, sin hoja local (D11)
                btn.setAccessibleName(f"Tecla DTMF {key}")
                btn.clicked.connect(lambda _checked=False, k=key: self._on_dtmf_key_clicked(k))
                self._dtmf_buttons[key] = btn
                grid_keys.addWidget(btn, r, c)
        lay_dtmf.addLayout(grid_keys)

        lay_dtmf.addWidget(QLabel("Secuencia a marcar:"))
        self.edit_dtmf_seq = QLineEdit("934016000*#")
        lay_dtmf.addWidget(self.edit_dtmf_seq)

        lay_dtmf.addWidget(QLabel("Duración de tono / pausa (ms):"))
        dur_hlay = QHBoxLayout()
        self.spin_dtmf_tone_dur = QDoubleSpinBox()
        self.spin_dtmf_tone_dur.setRange(20.0, 500.0)
        self.spin_dtmf_tone_dur.setValue(70.0)
        dur_hlay.addWidget(self.spin_dtmf_tone_dur)
        self.spin_dtmf_pause_dur = QDoubleSpinBox()
        self.spin_dtmf_pause_dur.setRange(10.0, 500.0)
        self.spin_dtmf_pause_dur.setValue(50.0)
        dur_hlay.addWidget(self.spin_dtmf_pause_dur)
        lay_dtmf.addLayout(dur_hlay)

        lay_dtmf.addWidget(QLabel("Twist (dB) y SNR Ruido (dB):"))
        twist_hlay = QHBoxLayout()
        self.spin_dtmf_twist = QDoubleSpinBox()
        self.spin_dtmf_twist.setRange(-12.0, 12.0)
        self.spin_dtmf_twist.setValue(0.0)
        twist_hlay.addWidget(self.spin_dtmf_twist)
        self.spin_dtmf_snr = QDoubleSpinBox()
        self.spin_dtmf_snr.setRange(5.0, 60.0)
        self.spin_dtmf_snr.setValue(35.0)
        twist_hlay.addWidget(self.spin_dtmf_snr)
        lay_dtmf.addLayout(twist_hlay)

        btn_dial_seq = button_icon(QPushButton("Marcar y decodificar cadena DTMF"), "play")
        btn_dial_seq.setProperty("class", "primary")
        btn_dial_seq.clicked.connect(self._run_dtmf_sequence_analysis)
        lay_dtmf.addWidget(btn_dial_seq)
        lay_dtmf.addStretch(1)
        self.stack_audio_ctrls.addWidget(page_dtmf)

        # Page 1: Aliasing Demonstrator
        page_alias = QWidget()
        lay_alias = QVBoxLayout(page_alias)
        lay_alias.setContentsMargins(0, 4, 0, 0)
        lay_alias.addWidget(QLabel("Frecuencia analógica f0 (Hz):"))
        self.spin_alias_f0 = QDoubleSpinBox()
        self.spin_alias_f0.setRange(100.0, 20000.0)
        self.spin_alias_f0.setValue(7000.0)
        lay_alias.addWidget(self.spin_alias_f0)

        lay_alias.addWidget(QLabel("Frecuencia de muestreo fs (Hz):"))
        self.spin_alias_fs = QDoubleSpinBox()
        self.spin_alias_fs.setRange(1000.0, 44100.0)
        self.spin_alias_fs.setValue(8000.0)
        lay_alias.addWidget(self.spin_alias_fs)

        btn_play_orig_alias = button_icon(QPushButton("Escuchar tono original (f0)"), "volume-2")
        btn_play_orig_alias.setProperty("class", "primary")
        btn_play_orig_alias.clicked.connect(lambda: self._run_aliasing_audio_analysis("original"))
        lay_alias.addWidget(btn_play_orig_alias)

        btn_play_fold_alias = button_icon(QPushButton("Escuchar tono con aliasing muestreado"), "volume-2")
        btn_play_fold_alias.clicked.connect(lambda: self._run_aliasing_audio_analysis("aliased"))
        lay_alias.addWidget(btn_play_fold_alias)
        lay_alias.addStretch(1)
        self.stack_audio_ctrls.addWidget(page_alias)

        # Page 2: Cuantización y Dithering
        page_dither = QWidget()
        lay_dither = QVBoxLayout(page_dither)
        lay_dither.setContentsMargins(0, 4, 0, 0)
        lay_dither.addWidget(QLabel("Señal de prueba:"))
        self.combo_dither_sig = QComboBox()
        self.combo_dither_sig.addItems(["Tono Puro 440 Hz", "Barrido Chirp FM", "Ruido Rosa (1/f)", "Multitono Armónico"])
        lay_dither.addWidget(self.combo_dither_sig)

        lay_dither.addWidget(QLabel("Resolución en bits B (1 a 16):"))
        self.spin_dither_bits = QSpinBox()
        self.spin_dither_bits.setRange(1, 16)
        self.spin_dither_bits.setValue(4)
        lay_dither.addWidget(self.spin_dither_bits)

        lay_dither.addWidget(QLabel("Tipo de Dither:"))
        self.combo_dither_mode = QComboBox()
        self.combo_dither_mode.addItems([
            "Sin Dither (Truncado)",
            "Dither RPDF (Uniforme)",
            "Dither TPDF (Triangular)",
            "Noise Shaping (Orden 1)",
        ])
        lay_dither.addWidget(self.combo_dither_mode)

        btn_eval_dither = QPushButton("Analizar espectro y SQNR")
        btn_eval_dither.setProperty("class", "primary")
        btn_eval_dither.clicked.connect(lambda: self._run_dither_audio_analysis(play=False))
        lay_dither.addWidget(btn_eval_dither)

        btn_play_dither = button_icon(QPushButton("Reproducir audio cuantizado"), "volume-2")
        btn_play_dither.clicked.connect(lambda: self._run_dither_audio_analysis(play=True))
        lay_dither.addWidget(btn_play_dither)

        btn_play_orig_dither = button_icon(QPushButton("Reproducir audio original"), "volume-2")
        btn_play_orig_dither.clicked.connect(self._play_dither_orig_audio)
        lay_dither.addWidget(btn_play_orig_dither)
        lay_dither.addStretch(1)
        self.stack_audio_ctrls.addWidget(page_dither)

        # Page 3: Filtrado Biquad en Vivo
        page_filt = QWidget()
        lay_filt = QVBoxLayout(page_filt)
        lay_filt.setContentsMargins(0, 4, 0, 0)
        lay_filt.addWidget(QLabel("Tipo de Filtro Biquad:"))
        self.combo_filter_kind = QComboBox()
        self.combo_filter_kind.addItems(["Pasa Bajos", "Pasa Altos", "Pasa Banda", "Rechazo de Banda (Notch)"])
        lay_filt.addWidget(self.combo_filter_kind)

        lay_filt.addWidget(QLabel("Frecuencia de corte fc (Hz) y Factor Q:"))
        filt_hlay = QHBoxLayout()
        self.spin_filter_fc = QDoubleSpinBox()
        self.spin_filter_fc.setRange(20.0, 20000.0)
        self.spin_filter_fc.setValue(1000.0)
        filt_hlay.addWidget(self.spin_filter_fc)
        self.spin_filter_q = QDoubleSpinBox()
        self.spin_filter_q.setRange(0.1, 20.0)
        self.spin_filter_q.setValue(1.0)
        filt_hlay.addWidget(self.spin_filter_q)
        lay_filt.addLayout(filt_hlay)

        lay_filt.addWidget(QLabel("Señal de entrada:"))
        self.combo_filter_sig = QComboBox()
        self.combo_filter_sig.addItems(["Barrido Chirp FM", "Ruido Blanco", "Tono Puro 1 kHz"])
        lay_filt.addWidget(self.combo_filter_sig)

        btn_eval_filt = QPushButton("Analizar filtro")
        btn_eval_filt.setProperty("class", "primary")
        btn_eval_filt.clicked.connect(lambda: self._run_filter_audio_analysis(play=False))
        lay_filt.addWidget(btn_eval_filt)

        btn_play_filt = button_icon(QPushButton("Escuchar audio filtrado"), "volume-2")
        btn_play_filt.clicked.connect(lambda: self._run_filter_audio_analysis(play=True))
        lay_filt.addWidget(btn_play_filt)

        btn_play_orig_filt = button_icon(QPushButton("Escuchar original"), "volume-2")
        btn_play_orig_filt.clicked.connect(self._play_filter_orig_audio)
        lay_filt.addWidget(btn_play_orig_filt)
        lay_filt.addStretch(1)
        self.stack_audio_ctrls.addWidget(page_filt)

        # Page 4: WAV File I/O
        page_wav = QWidget()
        lay_wav = QVBoxLayout(page_wav)
        lay_wav.setContentsMargins(0, 4, 0, 0)
        btn_load_wav = button_icon(QPushButton("Cargar archivo .WAV…"), "folder-open")
        btn_load_wav.setProperty("class", "primary")
        btn_load_wav.clicked.connect(self._load_wav_file_dialog)
        lay_wav.addWidget(btn_load_wav)

        btn_export_wav = button_icon(QPushButton("Exportar buffer actual a .WAV…"), "save")
        btn_export_wav.clicked.connect(self._export_wav_file_dialog)
        lay_wav.addWidget(btn_export_wav)

        btn_play_buf = button_icon(QPushButton("Reproducir buffer de audio actual"), "volume-2")
        btn_play_buf.clicked.connect(self._play_current_buffer)
        lay_wav.addWidget(btn_play_buf)

        self.lbl_wav_info = QLabel("Buffer: vacío (genere o cargue audio)")
        self.lbl_wav_info.setObjectName("CardStatus")  # texto secundario del tema (D11)
        lay_wav.addWidget(self.lbl_wav_info)
        lay_wav.addStretch(1)
        self.stack_audio_ctrls.addWidget(page_wav)

        ctrl_lay.addWidget(self.stack_audio_ctrls)

        btn_stop = button_icon(QPushButton("Detener toda reproducción"), "square")
        btn_stop.setProperty("class", "danger")
        btn_stop.clicked.connect(AudioPlaybackService.stop)
        ctrl_lay.addWidget(btn_stop)
        ctrl_lay.addStretch(1)

        # Right Splitter: Graphic tabs on top, HTML report on bottom
        right_splitter = QSplitter(Qt.Orientation.Vertical)
        self.graph_tabs_audio = Tabs()

        self.plot_audio_osc = AudioOscilloscopeWidget("Osciloscopio de Audio (Dominio Temporal)")
        self.plot_audio_spec = AudioSpectrumPlotWidget("Espectro de Frecuencia FFT (Magnitud en dBFS)")
        self.plot_audio_dtmf = DTMFPowerPlotWidget("Espectro de Potencias DTMF (Algoritmo de Goertzel - ITU-T Q.23)")

        self.graph_tabs_audio.addTab(self.plot_audio_osc, "Osciloscopio / Forma de Onda")
        self.graph_tabs_audio.addTab(self.plot_audio_spec, "Espectro FFT (dBFS)")
        self.graph_tabs_audio.addTab(self.plot_audio_dtmf, "Potencias DTMF (Goertzel)")

        self.txt_audio_res = QTextBrowser()
        self.txt_audio_res.setOpenExternalLinks(True)

        right_splitter.addWidget(self.graph_tabs_audio)
        right_splitter.addWidget(self.txt_audio_res)
        right_splitter.setStretchFactor(0, 1)
        right_splitter.setStretchFactor(1, 1)

        lay.addWidget(ctrl_box, 1)
        lay.addWidget(right_splitter, 2)

        self._current_audio_buffer: List[float] = []
        self._current_audio_fs: int = 44100
        return w

    def _on_audio_mode_changed(self, idx: int) -> None:
        """Switch control pages and auto-select relevant graphical tab."""
        self.stack_audio_ctrls.setCurrentIndex(idx)
        if idx == 0:
            self.graph_tabs_audio.setCurrentIndex(2)  # DTMF powers
        elif idx == 1:
            self.graph_tabs_audio.setCurrentIndex(0)  # Oscilloscope
        elif idx in (2, 3):
            self.graph_tabs_audio.setCurrentIndex(1)  # Spectrum

    def _on_dtmf_key_clicked(self, key: str) -> None:
        """Play a single DTMF key and update detector immediately."""
        dur_s = self.spin_dtmf_tone_dur.value() / 1000.0
        fm = 8000.0
        sig = generate_dtmf_tone(key=key, duration_s=dur_s, fm=fm, amplitude=0.8)
        self._current_audio_buffer = list(sig.values)
        self._current_audio_fs = int(fm)
        AudioPlaybackService.play_samples(sig.values, sample_rate=int(fm))

        det = detect_dtmf_key(sig)
        self.plot_audio_dtmf.set_powers(
            low_powers=det.low_group_powers,
            high_powers=det.high_group_powers,
            detected_key=det.detected_key,
            twist_db=det.twist_db,
            is_valid=det.is_valid,
        )
        self.plot_audio_osc.set_audio(
            orig_samples=list(sig.values),
            sample_rate=int(fm),
            title=f"Forma de Onda DTMF - Tecla '{key}' [{det.detected_low_freq:.0f} Hz + {det.detected_high_freq:.0f} Hz]",
        )
        self.plot_audio_spec.set_audio(samples=sig.values, sample_rate=int(fm))

        fl, fh = DTMF_KEYPAD.get(key, (0.0, 0.0))
        valid_color = f"{_C.success_ink}" if det.is_valid else f"{_C.error_ink}"
        html_out = [
            f"<h3>Señalización DTMF ITU-T Q.23: Tecla '{key}'</h3>",
            f"<p><b>Frecuencia Grupo Bajo</b>: <b>{fl:.1f} Hz</b> | <b>Frecuencia Grupo Alto</b>: <b>{fh:.1f} Hz</b></p>",
            f"<p><b>Decodificación Goertzel</b>: Tecla detectada = <span style='color:{valid_color}; font-weight:bold;'>[{det.detected_key}]</span><br>",
            f"<b>Twist medido</b>: <b>{det.twist_db:+.2f} dB</b> (Conforme ITU-T si está en [-8 dB, +4 dB])<br>",
            f"<b>Estado de validación</b>: <span style='color:{valid_color}; font-weight:bold;'>{'VÁLIDO (Cumple norma)' if det.is_valid else 'NO VÁLIDO'}</span></p>",
        ]
        self.txt_audio_res.setHtml("".join(html_out))

    def _run_dtmf_sequence_analysis(self) -> None:
        """Dial a multi-digit DTMF sequence, play audio, and decode using streaming Goertzel."""
        seq = self.edit_dtmf_seq.text().strip()
        if not seq:
            return
        t_dur = self.spin_dtmf_tone_dur.value()
        p_dur = self.spin_dtmf_pause_dur.value()
        twist = self.spin_dtmf_twist.value()
        snr = self.spin_dtmf_snr.value()
        fm = 8000

        audio = DTMFSequenceDialer.dial_sequence(
            sequence=seq,
            tone_duration_ms=t_dur,
            pause_duration_ms=p_dur,
            sample_rate=fm,
            amplitude=0.8,
            twist_db=twist,
            snr_db=snr,
        )
        self._current_audio_buffer = audio
        self._current_audio_fs = fm

        bursts = DTMFStreamDecoder.decode_stream(audio, sample_rate=fm)
        decoded_str = "".join(b.symbol for b in bursts)

        self.plot_audio_osc.set_audio(audio, sample_rate=fm, title=f"Secuencia DTMF Marcada: '{seq}' (Decodificada: '{decoded_str}')")
        self.plot_audio_spec.set_audio(audio, sample_rate=fm)
        if bursts:
            last_burst = bursts[-1]
            tail_chunk = audio[-int(fm * (t_dur / 1000.0 + 0.05)):] if len(audio) > 100 else audio
            sig_chunk = Signal(kind=SignalKind.DIGITAL, axis=Axis(0, 1.0 / fm, len(tail_chunk)), values=tuple(tail_chunk), fm=float(fm))
            det = detect_dtmf_key(sig_chunk)
            self.plot_audio_dtmf.set_powers(det.low_group_powers, det.high_group_powers, last_burst.symbol, last_burst.twist_db, True)

        AudioPlaybackService.play_samples(audio, sample_rate=fm)

        expected_clean = seq.upper().replace("-", "").replace(" ", "").replace(",", "")
        match = decoded_str == expected_clean
        stat_col = f"{_C.success_ink}" if match else f"{_C.error_ink}"
        html_out = [
            f"<h3>Resultado de Decodificación de Secuencia DTMF</h3>",
            f"<p><b>Cadena Original</b>: <code>{seq}</code><br>",
            f"<b>Cadena Decodificada</b>: <span style='color:{stat_col}; font-weight:bold; font-size:14px;'><code>{decoded_str}</code></span><br>",
            f"<b>Concordancia</b>: <span style='color:{stat_col}; font-weight:bold;'>{'100% CORRECTA' if match else 'ERROR DE RECEPCIÓN'}</span> | <b>SNR Canal</b>: {snr:.1f} dB</p>",
            "<hr>",
            "<h4>Ráfagas Detectadas (Goertzel Streaming):</h4>",
            f"<table border='1' cellspacing='0' cellpadding='4' style='border-color:{_C.hairline}; border-collapse:collapse; width:100%; font-size:11px;'>",
            f"<tr style='background:{_C.card}; color:{_C.ink};'><th>Símbolo</th><th>Inicio (s)</th><th>Fin (s)</th><th>Duración (ms)</th><th>Twist (dB)</th><th>f_low (Hz)</th><th>f_high (Hz)</th></tr>",
        ]
        for b in bursts:
            html_out.append(
                f"<tr><td><b>{b.symbol}</b></td><td>{b.start_time_s:.3f}</td><td>{b.end_time_s:.3f}</td>"
                f"<td>{b.duration_ms:.1f}</td><td>{b.twist_db:+.1f}</td><td>{b.low_freq:.0f}</td><td>{b.high_freq:.0f}</td></tr>"
            )
        html_out.append("</table>")
        self.txt_audio_res.setHtml("".join(html_out))

    def _run_aliasing_audio_analysis(self, play_mode: str = "aliased") -> None:
        """Run acoustic aliasing simulation and play chosen buffer."""
        f0 = self.spin_alias_f0.value()
        fs = self.spin_alias_fs.value()
        res = AcousticAliasingEngine.simulate_aliasing(f0=f0, fs_decimated=int(fs), fs_nominal=44100, duration_s=1.2)

        self._current_audio_buffer = res.aliased_playback_samples if play_mode == "aliased" else res.original_samples
        self._current_audio_fs = 44100

        self.plot_audio_osc.set_audio(
            orig_samples=res.original_samples,
            proc_samples=res.aliased_playback_samples,
            sample_rate=44100,
            title=f"Aliasing Auditivo: f0 = {f0:.0f} Hz muestreada a fs = {fs:.0f} Hz (Alias dominante = {res.dominant_alias:.0f} Hz)",
        )
        self.plot_audio_spec.set_audio(self._current_audio_buffer, sample_rate=44100, peak_freq=res.dominant_alias if play_mode == "aliased" else f0)

        if play_mode == "aliased":
            AudioPlaybackService.play_samples(res.aliased_playback_samples, sample_rate=44100)
        else:
            AudioPlaybackService.play_samples(res.original_samples, sample_rate=44100)

        alias_col = f"{_C.error_ink}" if res.has_aliasing else f"{_C.success_ink}"
        alias_stat = "ALIASED (f0 > fs/2: Se produce repliegue espectral)" if res.has_aliasing else "SIN ALIASING (f0 < fs/2)"
        html_out = [
            f"<h3>Demostrador de Aliasing Acústico y Repliegue</h3>",
            f"<p><b>Estado Espectral</b>: <span style='color:{alias_col}; font-weight:bold;'>{alias_stat}</span><br>",
            f"<b>Frecuencia original f0</b>: {f0:.1f} Hz | <b>Frecuencia de Nyquist (fs/2)</b>: {res.nyquist_freq:.1f} Hz<br>",
            f"<b>Frecuencia percibida al reproducir</b>: <span style='color:{_C.accent}; font-weight:bold; font-size:14px;'>{res.dominant_alias:.1f} Hz</span></p>",
            "<hr>",
            "<h4>Réplicas Espectrales en Banda Base [0, fs/2]:</h4>",
            "<ul>" + "".join(f"<li>Frecuencia aparente: <b>{fa:.1f} Hz</b></li>" for fa in res.theoretical_aliases) + "</ul>",
            "<p><i>Comentario Acústico: Al reproducir con aliasing, el oído percibe físicamente el tono doblado hacia abajo en lugar de la frecuencia aguda original.</i></p>",
        ]
        self.txt_audio_res.setHtml("".join(html_out))

    def _get_dither_test_signal(self) -> List[float]:
        idx = self.combo_dither_sig.currentIndex()
        if idx == 1:
            return AudioSynthesizer.generate_chirp(100.0, 5000.0, duration_s=1.2, sample_rate=44100, amplitude=0.7)
        elif idx == 2:
            return AudioSynthesizer.generate_pink_noise(duration_s=1.2, sample_rate=44100, amplitude=0.6)
        elif idx == 3:
            return AudioSynthesizer.generate_multitone([440.0, 880.0, 1320.0], [1.0, 0.5, 0.25], duration_s=1.2, sample_rate=44100)
        return AudioSynthesizer.generate_sine(440.0, duration_s=1.2, sample_rate=44100, amplitude=0.7)

    def _play_dither_orig_audio(self) -> None:
        sig = self._get_dither_test_signal()
        self._current_audio_buffer = sig
        self._current_audio_fs = 44100
        AudioPlaybackService.play_samples(sig, sample_rate=44100)

    def _run_dither_audio_analysis(self, play: bool = False) -> None:
        orig = self._get_dither_test_signal()
        bits = self.spin_dither_bits.value()
        d_idx = self.combo_dither_mode.currentIndex()
        d_kinds = [DitherKind.NONE, DitherKind.RPDF, DitherKind.TPDF, DitherKind.NOISE_SHAPING]
        d_kind = d_kinds[min(d_idx, len(d_kinds) - 1)]

        res = AudioDitherQuantizer.quantize(orig, bits=bits, dither_kind=d_kind)
        self._current_audio_buffer = res.quantized_samples
        self._current_audio_fs = 44100

        self.plot_audio_osc.set_audio(
            orig_samples=orig,
            proc_samples=res.quantized_samples,
            sample_rate=44100,
            title=f"Cuantización Audio ({bits} bits, Dither: {d_kind.value})",
        )
        self.plot_audio_spec.set_audio(res.quantized_samples, sample_rate=44100, thd_pct=res.thd_pct)

        if play:
            AudioPlaybackService.play_samples(res.quantized_samples, sample_rate=44100)

        html_out = [
            f"<h3>Cuantización de Audio y Dithering ({bits} bits / {d_kind.value})</h3>",
            f"<p><b>SQNR Medida</b>: <b>{res.sqnr_db:.2f} dB</b> | <b>SQNR Teórica (6.02B+1.76)</b>: <b>{res.theoretical_sqnr_db:.2f} dB</b><br>",
            f"<b>Distorsión Armónica Total (THD)</b>: <b>{res.thd_pct:.2f}%</b></p>",
            "<hr>",
            "<h4>Efecto Psicoacústico:</h4>",
            f"<p>{'Sin Dither: El error está correlado con la señal armónica, produciendo granulación áspera y armónicos espurios.' if d_kind == DitherKind.NONE else 'Con Dither: El ruido triangular decorrelaciona completamente el error de la señal, transformando la distorsión áspera en ruido blanco benigno y suave.'}</p>",
        ]
        self.txt_audio_res.setHtml("".join(html_out))

    def _get_filter_test_signal(self) -> List[float]:
        idx = self.combo_filter_sig.currentIndex()
        if idx == 1:
            return AudioSynthesizer.generate_white_noise(duration_s=1.5, sample_rate=44100, amplitude=0.4)
        elif idx == 2:
            return AudioSynthesizer.generate_sine(1000.0, duration_s=1.5, sample_rate=44100, amplitude=0.7)
        return AudioSynthesizer.generate_chirp(100.0, 10000.0, duration_s=1.5, sample_rate=44100, amplitude=0.7)

    def _play_filter_orig_audio(self) -> None:
        sig = self._get_filter_test_signal()
        self._current_audio_buffer = sig
        self._current_audio_fs = 44100
        AudioPlaybackService.play_samples(sig, sample_rate=44100)

    def _run_filter_audio_analysis(self, play: bool = False) -> None:
        orig = self._get_filter_test_signal()
        fc = self.spin_filter_fc.value()
        q = self.spin_filter_q.value()
        kind_map = {0: "lowpass", 1: "highpass", 2: "bandpass", 3: "notch"}
        f_kind = kind_map.get(self.combo_filter_kind.currentIndex(), "lowpass")

        filtered = AudioFilterEngine.filter_audio(orig, filter_kind=f_kind, fc=fc, sample_rate=44100.0, q=q)
        self._current_audio_buffer = filtered
        self._current_audio_fs = 44100

        self.plot_audio_osc.set_audio(
            orig_samples=orig,
            proc_samples=filtered,
            sample_rate=44100,
            title=f"Filtrado Biquad {f_kind.upper()}: fc = {fc:.0f} Hz, Q = {q:.2f}",
        )
        self.plot_audio_spec.set_audio(filtered, sample_rate=44100)

        if play:
            AudioPlaybackService.play_samples(filtered, sample_rate=44100)

        html_out = [
            f"<h3>Filtrado Biquad SOS en Tiempo Real ({f_kind.upper()})</h3>",
            f"<p><b>Frecuencia de corte / sintonía fc</b>: <b>{fc:.1f} Hz</b> | <b>Factor Q</b>: <b>{q:.2f}</b><br>",
            f"<b>Topología</b>: Transposed Direct Form II (TDF2 de bajo ruido dinámico)</p>",
        ]
        self.txt_audio_res.setHtml("".join(html_out))

    def _load_wav_file_dialog(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Cargar Archivo WAV", "", "Archivos WAV (*.wav)")
        if not path:
            return
        try:
            samples, fs = load_wav_file(path)
            self._current_audio_buffer = samples
            self._current_audio_fs = fs
            dur_s = len(samples) / float(fs)
            self.lbl_wav_info.setText(f"Cargado: {dur_s:.2f} s, {fs} Hz ({len(samples)} muestras)")
            self.plot_audio_osc.set_audio(samples, sample_rate=fs, title=f"WAV: {path}")
            self.plot_audio_spec.set_audio(samples, sample_rate=fs)
            self.txt_audio_res.setHtml(f"<h3>Archivo WAV Cargado con Éxito</h3><p>Ruta: <code>{path}</code><br>Frecuencia de muestreo: <b>{fs} Hz</b> | Duración: <b>{dur_s:.2f} s</b></p>")
        except Exception as e:
            self.txt_audio_res.setHtml(f"<p style='color:{_C.error_ink};'>Error al cargar archivo WAV: {e}</p>")

    def _export_wav_file_dialog(self) -> None:
        if not self._current_audio_buffer:
            self.txt_audio_res.setHtml(f"<p style='color:{_C.error_ink};'>El buffer de audio está vacío. Genere o marque un tono primero.</p>")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Guardar Archivo WAV", "audio_export.wav", "Archivos WAV (*.wav)")
        if not path:
            return
        try:
            save_wav_file(path, self._current_audio_buffer, sample_rate=self._current_audio_fs)
            self.txt_audio_res.setHtml(f"<h3>Archivo WAV Exportado con Éxito</h3><p>Guardado en: <code>{path}</code></p>")
        except Exception as e:
            self.txt_audio_res.setHtml(f"<p style='color:{_C.error_ink};'>Error al exportar archivo WAV: {e}</p>")

    def _play_current_buffer(self) -> None:
        if self._current_audio_buffer:
            AudioPlaybackService.play_samples(self._current_audio_buffer, sample_rate=self._current_audio_fs)

    def _run_audio_lab_analysis(self) -> None:
        """Initial baseline analysis on panel startup (DTMF Key '5')."""
        if hasattr(self, "plot_audio_dtmf"):
            sig = generate_dtmf_tone(key="5", duration_s=0.08, fm=8000.0)
            det = detect_dtmf_key(sig)
            self.plot_audio_dtmf.set_powers(
                low_powers=det.low_group_powers,
                high_powers=det.high_group_powers,
                detected_key=det.detected_key,
                twist_db=det.twist_db,
                is_valid=det.is_valid,
            )
            self.plot_audio_osc.set_audio(list(sig.values), sample_rate=8000, title="Forma de Onda DTMF - Tecla '5' [770 Hz + 1336 Hz]")
            self.plot_audio_spec.set_audio(sig.values, sample_rate=8000)
            self._current_audio_buffer = list(sig.values)
            self._current_audio_fs = 8000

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
                nominal_plateau=1.0,
                overshoot_pct=report.measured_overshoot_pct,
                num_harmonics_K=K,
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



    # ---------------------------------------------------------------------------
    # Tab 13: Procesos estocasticos, deteccion y estimacion (TRS-1/2/3)
    # ---------------------------------------------------------------------------
    def _create_stochastic_tab(self) -> QWidget:
        w = QWidget()
        lay = QHBoxLayout(w)
        ctrl_box = QGroupBox("Parametros AR(1) y deteccion")
        ctrl_lay = QVBoxLayout(ctrl_box)
        ctrl_lay.addWidget(QLabel("Coeficiente AR(1) a:"))
        self.spin_stoch_a = QDoubleSpinBox()
        self.spin_stoch_a.setRange(-0.95, 0.95)
        self.spin_stoch_a.setValue(0.7)
        ctrl_lay.addWidget(self.spin_stoch_a)
        ctrl_lay.addWidget(QLabel("Sigma del ruido (deteccion):"))
        self.spin_stoch_sigma = QDoubleSpinBox()
        self.spin_stoch_sigma.setRange(0.05, 3.0)
        self.spin_stoch_sigma.setValue(0.7)
        ctrl_lay.addWidget(self.spin_stoch_sigma)
        btn = QPushButton("Ejecutar escena TRS")
        btn.setProperty("class", "primary")
        btn.clicked.connect(self._run_stochastic)
        ctrl_lay.addWidget(btn)
        ctrl_lay.addStretch(1)
        right = QSplitter(Qt.Orientation.Vertical)
        self.plot_stochastic = StemPlotWidget("Proceso AR(1) y autocorrelacion (teoria vs estimada)")
        self.txt_stochastic_res = QTextBrowser()
        right.addWidget(self.plot_stochastic)
        right.addWidget(self.txt_stochastic_res)
        right.setStretchFactor(0, 1)
        right.setStretchFactor(1, 1)
        lay.addWidget(ctrl_box, 1)
        lay.addWidget(right, 2)
        return w

    def _run_stochastic(self) -> None:
        try:
            a = self.spin_stoch_a.value()
            sigma = self.spin_stoch_sigma.value()
            scene = self.svc.stochastic_scene_ar1(a=a, sigma=1.0, n_samples=8192, seed=12345, max_lag=10)
            series = self.svc.generate_ar1(a, 1.0, 200, seed=12345)
            perf = self.svc.binary_performance([0.0] * 8, [1.0] * 8, sigma)
            self.plot_stochastic.set_discrete_series("AR(1)", list(range(len(series))), series)
            self.plot_stochastic.add_series("r teoria", scene.autocorr_lags, scene.autocorr_theory)
            self.plot_stochastic.add_series("r sesgada", scene.autocorr_lags, scene.autocorr_biased)
            self.txt_stochastic_res.setHtml(
                "<b>Escena AR(1)</b> a=" + html.escape(str(a)) + "<br/>"
                + "r[1] teoria=" + html.escape(f"{scene.autocorr_theory[1]:.4f}") + " estimada (sesgada)=" + html.escape(f"{scene.autocorr_biased[1]:.4f}") + "<br/>"
                + "Covarianza definida positiva: " + html.escape(str(scene.covariance.is_positive_semidefinite)) + "<br/>"
                + "<b>Deteccion binaria</b> (8 muestras, sigma=" + html.escape(str(sigma)) + "): Pd=" + html.escape(f"{perf.pd:.4f}") + ", Pfa=" + html.escape(f"{perf.pfa:.4f}") + ", Pe=" + html.escape(f"{perf.pe:.4f}")
            )
        except Exception as exc:
            self.txt_stochastic_res.setHtml("<b>Error:</b> " + html.escape(str(exc)))

    # ---------------------------------------------------------------------------
    # Tab 14: Wiener y filtrado adaptativo (TRS-4/5)
    # ---------------------------------------------------------------------------
    def _create_wiener_tab(self) -> QWidget:
        w = QWidget()
        lay = QHBoxLayout(w)
        ctrl_box = QGroupBox("Parametros Wiener / adaptativo")
        ctrl_lay = QVBoxLayout(ctrl_box)
        ctrl_lay.addWidget(QLabel("Longitud del filtro L:"))
        self.spin_wiener_len = QSpinBox()
        self.spin_wiener_len.setRange(2, 64)
        self.spin_wiener_len.setValue(16)
        ctrl_lay.addWidget(self.spin_wiener_len)
        ctrl_lay.addWidget(QLabel("Paso NLMS mu:"))
        self.spin_wiener_mu = QDoubleSpinBox()
        self.spin_wiener_mu.setRange(0.01, 1.5)
        self.spin_wiener_mu.setValue(0.3)
        ctrl_lay.addWidget(self.spin_wiener_mu)
        btn = QPushButton("Disenar Wiener y adaptar (NLMS)")
        btn.setProperty("class", "primary")
        btn.clicked.connect(self._run_wiener)
        ctrl_lay.addWidget(btn)
        ctrl_lay.addStretch(1)
        right = QSplitter(Qt.Orientation.Vertical)
        self.plot_wiener = StemPlotWidget("Salida Wiener vs senal deseada (denoising)")
        self.txt_wiener_res = QTextBrowser()
        right.addWidget(self.plot_wiener)
        right.addWidget(self.txt_wiener_res)
        right.setStretchFactor(0, 1)
        right.setStretchFactor(1, 1)
        lay.addWidget(ctrl_box, 1)
        lay.addWidget(right, 2)
        return w

    def _run_wiener(self) -> None:
        try:
            L = self.spin_wiener_len.value()
            mu = self.spin_wiener_mu.value()
            rng = random.Random(11)
            s = self.svc.generate_ar1(0.7, 1.0, 4096, seed=8)
            x = [v + rng.gauss(0, 0.5) for v in s]
            wien = self.svc.design_wiener(x, s, L)
            nlms = self.svc.adaptive_lms(x, s, L, mu, algorithm="nlms")
            tail_mse = sum(e * e for e in nlms.error[-1000:]) / 1000
            self.plot_wiener.set_discrete_series("Wiener", list(range(min(128, len(wien.output)))), wien.output[:128])
            self.plot_wiener.add_series("deseada", list(range(min(128, len(wien.output)))), s[L - 1:L - 1 + 128])
            self.txt_wiener_res.setHtml(
                "<b>Wiener</b> MMSE=" + html.escape(f"{wien.mmse_empirical:.4f}") + " (ruido de entrada 0.25)<br/>"
                + "Coeficientes: " + html.escape(", ".join(f"{c:.3f}" for c in wien.coeffs[:6])) + "<br/>"
                + "<b>NLMS</b> (mu=" + html.escape(str(mu)) + ") MSE en cola=" + html.escape(f"{tail_mse:.4f}")
                + ", coeficientes finales: " + html.escape(", ".join(f"{c:.3f}" for c in nlms.coeffs_final[:6]))
            )
        except Exception as exc:
            self.txt_wiener_res.setHtml("<b>Error:</b> " + html.escape(str(exc)))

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
            sig = [math.sin(2 * math.pi * 440 * n / 8000.0) + 0.5 * math.sin(2 * math.pi * 880 * n / 8000.0) for n in range(512)]
            coeffs = self.svc.wavelet_dwt(sig, wavelet, levels)
            rec = self.svc.wavelet_idwt(coeffs, wavelet, levels, original_length=len(sig))
            err_max = max(abs(a - b) for a, b in zip(sig, rec))
            img = [[float((r * 4 + c * 2 + (30 if (r // 8 + c // 8) % 2 else 0)) % 256) for c in range(32)] for r in range(24)]
            comp = self.svc.compress_image_grayscale(img, 75)
            dct_sig = self.svc.dct_transform(sig[:64])
            lpc = self.svc.lpc_encode(sig, 4)
            self.plot_transforms.set_discrete_series("DWT", list(range(len(coeffs))), coeffs)
            self.txt_transforms_res.setHtml(
                "<b>Wavelet " + html.escape(wavelet) + "</b> niveles=" + html.escape(str(levels)) + ", error max de reconstruccion=" + html.escape(f"{err_max:.2e}") + "<br/>"
                + "<b>Imagen DCT</b>: PSNR=" + html.escape(f"{comp.psnr_db:.2f}") + " dB, ratio=" + html.escape(f"{comp.compression_ratio:.1f}") + "x, bytes estimados=" + html.escape(str(comp.estimated_bytes)) + "<br/>"
                + "<b>LPC(4)</b> coeficientes: " + html.escape(", ".join(f"{c:.3f}" for c in lpc.predictor_coeffs)) + ", estable=" + html.escape(str(lpc.is_stable)) + "<br/>"
                + "DCT-II: primer coeficiente=" + html.escape(f"{dct_sig[0]:.3f}")
            )
        except Exception as exc:
            self.txt_transforms_res.setHtml("<b>Error:</b> " + html.escape(str(exc)))

    # ---------------------------------------------------------------------------
    # Tab 16: OFDM, codificacion de canal y MIMO
    # ---------------------------------------------------------------------------
    def _create_ofdm_tab(self) -> QWidget:
        w = QWidget()
        lay = QHBoxLayout(w)
        ctrl_box = QGroupBox("Parametros OFDM / FEC / MIMO")
        ctrl_lay = QVBoxLayout(ctrl_box)
        ctrl_lay.addWidget(QLabel("Modulacion:"))
        self.combo_ofdm_kind = QComboBox()
        self.combo_ofdm_kind.addItems(["bpsk", "qpsk", "16qam"])
        self.combo_ofdm_kind.setCurrentText("qpsk")
        ctrl_lay.addWidget(self.combo_ofdm_kind)
        ctrl_lay.addWidget(QLabel("SNR (dB):"))
        self.spin_ofdm_snr = QDoubleSpinBox()
        self.spin_ofdm_snr.setRange(-5.0, 40.0)
        self.spin_ofdm_snr.setValue(15.0)
        ctrl_lay.addWidget(self.spin_ofdm_snr)
        ctrl_lay.addWidget(QLabel("CSI:"))
        self.combo_ofdm_csi = QComboBox()
        self.combo_ofdm_csi.addItems(["perfect", "pilot_ls", "none"])
        ctrl_lay.addWidget(self.combo_ofdm_csi)
        btn = QPushButton("Simular OFDM y capacidad MIMO")
        btn.setProperty("class", "primary")
        btn.clicked.connect(self._run_ofdm)
        ctrl_lay.addWidget(btn)
        ctrl_lay.addStretch(1)
        right = QSplitter(Qt.Orientation.Vertical)
        self.plot_ofdm = StemPlotWidget("|Forma de onda OFDM| (primeros simbolos)")
        self.txt_ofdm_res = QTextBrowser()
        right.addWidget(self.plot_ofdm)
        right.addWidget(self.txt_ofdm_res)
        right.setStretchFactor(0, 1)
        right.setStretchFactor(1, 1)
        lay.addWidget(ctrl_box, 1)
        lay.addWidget(right, 2)
        return w

    def _run_ofdm(self) -> None:
        try:
            kind = self.combo_ofdm_kind.currentText()
            snr = self.spin_ofdm_snr.value()
            csi = self.combo_ofdm_csi.currentText()
            result = self.svc.simulate_ofdm_ber(kind=kind, n_sub=64, cp_len=16, channel_taps=[1.0, 0.4j, 0.2], snr_db=snr, n_symbols=40, seed=5, csi=csi)
            rng = random.Random(2)
            H = [[complex(rng.gauss(0, 1), rng.gauss(0, 1)) for _ in range(4)] for _ in range(2)]
            cap = self.svc.mimo_capacity(H, snr)
            cap_wf = self.svc.mimo_capacity_waterfilling(H, snr)
            syms = [[complex(rng.choice([-1.0, 1.0]), rng.choice([-1.0, 1.0])) for _ in range(16)] for _ in range(4)]
            wave = self.svc.ofdm_modulate(syms, 4)
            mags = [abs(v) for v in wave[:256]]
            self.plot_ofdm.set_discrete_series("|wave|", list(range(len(mags))), mags)
            self.txt_ofdm_res.setHtml(
                "<b>OFDM " + html.escape(kind) + "</b> SNR=" + html.escape(str(snr)) + " dB, CSI=" + html.escape(csi) + "<br/>"
                + "BER=" + html.escape(f"{result.ber:.5f}") + ", SER=" + html.escape(f"{result.ser:.5f}") + ", PAPR medio=" + html.escape(f"{result.papr_mean_db:.2f}") + " dB<br/>"
                + "<b>MIMO 2x4</b> (canal sembrado): capacidad=" + html.escape(f"{cap:.3f}") + " bit/s/Hz, con waterfilling=" + html.escape(f"{cap_wf:.3f}")
            )
        except Exception as exc:
            self.txt_ofdm_res.setHtml("<b>Error:</b> " + html.escape(str(exc)))

    # ---------------------------------------------------------------------------
    # Tab 17: Sincronizacion, sensores y punto fijo
    # ---------------------------------------------------------------------------
    def _create_sync_sensors_tab(self) -> QWidget:
        w = QWidget()
        lay = QHBoxLayout(w)
        ctrl_box = QGroupBox("Parametros de sincronizacion y sensores")
        ctrl_lay = QVBoxLayout(ctrl_box)
        ctrl_lay.addWidget(QLabel("CFO (ciclos/muestra):"))
        self.spin_sync_cfo = QDoubleSpinBox()
        self.spin_sync_cfo.setRange(-0.05, 0.05)
        self.spin_sync_cfo.setSingleStep(0.001)
        self.spin_sync_cfo.setValue(0.01)
        ctrl_lay.addWidget(self.spin_sync_cfo)
        ctrl_lay.addWidget(QLabel("Angulo de llegada (grados):"))
        self.spin_sensor_angle = QDoubleSpinBox()
        self.spin_sensor_angle.setRange(-180.0, 180.0)
        self.spin_sensor_angle.setValue(35.0)
        ctrl_lay.addWidget(self.spin_sensor_angle)
        btn = QPushButton("Sincronizar, conformar haz y cuantizar")
        btn.setProperty("class", "primary")
        btn.clicked.connect(self._run_sync_sensors)
        ctrl_lay.addWidget(btn)
        ctrl_lay.addStretch(1)
        right = QSplitter(Qt.Orientation.Vertical)
        self.plot_sync = StemPlotWidget("Salida DAS del array (seno reconstruido)")
        self.txt_sync_res = QTextBrowser()
        right.addWidget(self.plot_sync)
        right.addWidget(self.txt_sync_res)
        right.setStretchFactor(0, 1)
        right.setStretchFactor(1, 1)
        lay.addWidget(ctrl_box, 1)
        lay.addWidget(right, 2)
        return w

    def _run_sync_sensors(self) -> None:
        try:
            cfo_true = self.spin_sync_cfo.value()
            angle_deg = self.spin_sensor_angle.value()
            rng = random.Random(6)
            tone = [cmath.exp(complex(0, 2 * math.pi * cfo_true * n + 0.5)) + complex(rng.gauss(0, 0.03), rng.gauss(0, 0.03)) for n in range(1024)]
            cfo_est = self.svc.estimate_cfo_kay(tone)
            pll = self.svc.simulate_pll(tone, initial_freq_norm=0.0, kp=0.08, ki=0.002)
            dt = 1.0 / 8000.0
            wave_speed = 343.0
            positions = [(0.0, 0.0), (0.5, 0.0), (0.0, 0.5), (0.5, 0.5)]
            ang = math.radians(angle_deg)
            sig = [math.sin(2 * math.pi * 440 * n * dt) for n in range(512)]

            def delayed(p):
                advance = (p[0] * math.cos(ang) + p[1] * math.sin(ang)) / (wave_speed * dt)
                return [sig[min(len(sig) - 1, max(0, int(round(n + advance))))] for n in range(len(sig))]

            sensor_sigs = [delayed(p) for p in positions]
            y = self.svc.delay_and_sum_beamform(sensor_sigs, positions, ang, wave_speed, dt)
            self.plot_sync.set_discrete_series("DAS", list(range(256)), y[:256])
            from academic_core.domain.circuits.signals.fixed_point_dsp import FixedPointFormat

            fmt = FixedPointFormat(16, 14)
            fir = self.svc.fixed_point_fir(sig, [0.25, -0.5, 0.75], fmt, fmt, fmt)
            self.txt_sync_res.setHtml(
                "<b>CFO</b> verdadero=" + html.escape(str(cfo_true)) + ", Kay=" + html.escape(f"{cfo_est:.5f}") + ", PLL final=" + html.escape(f"{pll.estimated_freq_norm[-1]:.5f}") + " (convergido=" + html.escape(str(pll.converged)) + ")<br/>"
                + "<b>Array</b> DAS a " + html.escape(str(angle_deg)) + " grados: salida en fase en la direccion del control.<br/>"
                + "<b>Punto fijo FIR 16 bits</b>: error maximo frente a flotante=" + html.escape(f"{fir.max_abs_error_vs_float:.2e}") + ", desbordamientos=" + html.escape(str(fir.overflow_count))
            )
        except Exception as exc:
            self.txt_sync_res.setHtml("<b>Error:</b> " + html.escape(str(exc)))