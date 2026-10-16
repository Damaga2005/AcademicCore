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
from typing import Any, List, Optional, Tuple

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QSplitter,
    QTabWidget,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from academic_core.application.signals_service import SignalsService
from academic_core.domain.engineering.signals.conv import F_to_f, f_to_F, mag_to_db
from academic_core.domain.engineering.signals.fir_design import estimate_firpm_order
from academic_core.domain.engineering.signals.iir_design import (
    estimate_butterworth_order,
    estimate_cauer_order,
    estimate_chebyshev1_order,
)
from academic_core.domain.engineering.signals.model import Axis, Signal, SignalKind
from academic_core.domain.engineering.signals.modulation import FDMChannel, check_fdm_spectral_overlap
from academic_core.domain.engineering.signals.quantize import uniform_quantize
from academic_core.domain.engineering.signals.sampling import evaluate_sampling_nyquist
from academic_core.domain.engineering.signals.stft import compute_spectrogram, compute_stft
from academic_core.domain.engineering.signals.template import FilterTemplate, FilterType
from academic_core.domain.engineering.signals.transfer_function import TransferFunctionZ
from academic_core.domain.engineering.signals.windows import WindowKind
from academic_core.ui.signals_plots import (
    BodePlotWidget,
    ConvolutionRegimesPlotWidget,
    CorrelationRadarPlotWidget,
    FDMSpectrumPlotWidget,
    FrequencyResponsePlotWidget,
    PoleZeroPlotWidget,
    QuantizationPlotWidget,
    SamplingSpectrumPlotWidget,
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
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(12, 12, 12, 12)
        main_layout.setSpacing(10)

        # Header title
        header = QLabel("Laboratorio de Señales y Sistemas (ETSETB / UPC)")
        header.setStyleSheet("font-size: 16px; font-weight: bold; color: #1a73e8; margin-bottom: 4px;")
        main_layout.addWidget(header)

        # Tabs for laboratory experiments (7 comprehensive modules)
        self.tabs = QTabWidget()
        self.tabs.addTab(self._create_sampling_tab(), "1. Muestreo y Aliasing")
        self.tabs.addTab(self._create_lti_zplane_tab(), "2. Sistemas LTI y Plano Z")
        self.tabs.addTab(self._create_convolution_tab(), "3. Convolución")
        self.tabs.addTab(self._create_filter_design_tab(), "4. Diseño de Filtros")
        self.tabs.addTab(self._create_radar_tab(), "5. Radar y Filtro Adaptado")
        self.tabs.addTab(self._create_quantization_tab(), "6. Cuantización ADC")
        self.tabs.addTab(self._create_fdm_tab(), "7. Modulación y FDM")

        main_layout.addWidget(self.tabs)

        # Pre-populate all tabs with initial analytical curves
        self._run_sampling_analysis()
        self._run_lti_analysis()
        self._run_convolution()
        self._run_filter_design()
        self._run_radar_detection()
        self._run_quantization()
        self._run_fdm()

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

        btn_eval_sampling = QPushButton("Analizar Muestreo y Aliasing")
        btn_eval_sampling.setStyleSheet("background-color: #1a73e8; color: white; font-weight: bold; padding: 6px;")
        btn_eval_sampling.clicked.connect(self._run_sampling_analysis)
        ctrl_lay.addWidget(btn_eval_sampling)
        ctrl_lay.addStretch(1)

        # Right splitter: Graphic tabs on top, HTML report on bottom
        right_splitter = QSplitter(Qt.Orientation.Vertical)
        self.graph_tabs_sampling = QTabWidget()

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
            f"<span style='color: {'#188038' if is_clean else '#d93025'}; font-weight: bold;'>"
            f"{'SÍ (Sin Aliasing)' if is_clean else 'NO (Existe Aliasing)'}</span></p>",
            "<hr>",
            "<h4>Desglose por Frecuencia de Entrada:</h4>",
            "<ul>",
        ]

        from academic_core.domain.engineering.signals.conv import apparent_frequency
        for f_orig in freqs:
            f_app = apparent_frequency(f_orig, fs)
            F_norm = f_to_F(f_app, fs)
            aliased = (f_orig > fs / 2.0)
            html_out.append(
                f"<li><b>Frecuencia original {f_orig:.1f} Hz</b>: "
                f"Frecuencia aparente = <b>{f_app:.2f} Hz</b> | "
                f"Frecuencia normalizada F = <b>{F_norm:.4f}</b> "
                f"{'<span style=\"color:#d93025;\">(Repliegue)</span>' if aliased else '<span style=\"color:#188038;\">(Exacta)</span>'}</li>"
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

    # ---------------------------------------------------------------------------
    # Tab 2: Sistemas LTI y Plano Z (PoleZero + Bode Stacked)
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

        btn_eval_lti = QPushButton("Analizar Polos, Ceros y Estabilidad")
        btn_eval_lti.setStyleSheet("background-color: #1a73e8; color: white; font-weight: bold; padding: 6px;")
        btn_eval_lti.clicked.connect(self._run_lti_analysis)
        ctrl_lay.addWidget(btn_eval_lti)
        ctrl_lay.addStretch(1)

        right_splitter = QSplitter(Qt.Orientation.Vertical)
        self.graph_tabs_lti = QTabWidget()

        self.plot_lti_zplane = PoleZeroPlotWidget("Diagrama de Polos, Ceros y ROC (Plano Z)")
        self.plot_bode = BodePlotWidget("Diagrama de Bode (Magnitud y Fase)")
        self.graph_tabs_lti.addTab(self.plot_lti_zplane, "Plano Z (Polos/Ceros)")
        self.graph_tabs_lti.addTab(self.plot_bode, "Diagrama de Bode")

        self.txt_lti_res = QTextBrowser()
        right_splitter.addWidget(self.graph_tabs_lti)
        right_splitter.addWidget(self.txt_lti_res)
        right_splitter.setStretchFactor(0, 1)
        right_splitter.setStretchFactor(1, 1)

        lay.addWidget(ctrl_box, 1)
        lay.addWidget(right_splitter, 2)
        return w

    def _run_lti_analysis(self) -> None:
        try:
            b_vals = [float(x.strip()) for x in self.edit_b.text().split(",") if x.strip()]
            a_vals = [float(x.strip()) for x in self.edit_a.text().split(",") if x.strip()]
        except ValueError:
            self.txt_lti_res.setHtml("<p style='color:red;'>Error de formato en coeficientes numéricos.</p>")
            return

        fs = self.spin_lti_fs.value() if self.spin_lti_fs.value() > 0 else None
        tf = TransferFunctionZ(b=b_vals, a=a_vals, fm_hz=fs)

        poles = tf.poles()
        zeros = tf.zeros()
        is_stable = tf.is_stable
        roc = tf.roc_infimum

        h_preview = tf.impulse_response(12)

        html_out = [
            f"<h3>Análisis de Sistema Discreto H(z)</h3>",
            f"<p><b>Orden del Numerador M</b>: {tf.order_M} | <b>Orden del Denominador N</b>: {tf.order_N}</p>",
            f"<p><b>Estabilidad BIBO</b>: <span style='color: {'#188038' if is_stable else '#d93025'}; font-weight: bold;'>"
            f"{'ESTABLE (Todos los polos dentro del círculo unidad |p| < 1)' if is_stable else 'INESTABLE (Existen polos fuera o sobre |z| = 1)'}</span><br>",
            f"<b>Región de Convergencia Causal (ROC)</b>: {{z : |z| &gt; {roc:.4f}}}</p>",
            "<hr>",
            "<h4>Polos y Ceros en el Plano Z:</h4>",
            f"<p><b>Polos ({len(poles)})</b>: " + ", ".join(f"{p.real:.4f} + {p.imag:.4f}j (|p| = {abs(p):.4f})" for p in poles) + "<br>",
            f"<b>Ceros ({len(zeros)})</b>: " + (", ".join(f"{z.real:.4f} + {z.imag:.4f}j" for z in zeros) if zeros else "Ninguno finito") + "</p>",
            "<h4>Respuesta Impulsional h[n] (primeras 12 muestras):</h4>",
            "<p><code>" + ", ".join(f"h[{i}] = {val:.4f}" for i, val in enumerate(h_preview)) + "</code></p>",
        ]

        self.txt_lti_res.setHtml("".join(html_out))

        # Update pole-zero plot
        if hasattr(self, "plot_lti_zplane"):
            self.plot_lti_zplane.set_data(
                poles=poles,
                zeros=zeros,
                roc_radius=roc,
                is_z_plane=True,
            )

        # Update Bode plot
        if hasattr(self, "plot_bode"):
            bode = tf.frequency_response(num_points=128)
            phase_deg = [math.degrees(p) for p in bode.phase_rad]
            self.plot_bode.set_bode(freqs=bode.freqs_norm, mag_db=bode.mag_db, phase_deg=phase_deg)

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

        btn_conv = QPushButton("Calcular Convolución Lineal y Circular")
        btn_conv.setStyleSheet("background-color: #1a73e8; color: white; font-weight: bold; padding: 6px;")
        btn_conv.clicked.connect(self._run_convolution)
        ctrl_lay.addWidget(btn_conv)
        ctrl_lay.addStretch(1)

        right_splitter = QSplitter(Qt.Orientation.Vertical)
        self.graph_tabs_conv = QTabWidget()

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
            self.txt_conv_res.setHtml("<p style='color:red;'>Error de formato en las muestras.</p>")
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

        btn_design = QPushButton("Estimar Órdenes y Diseñar Filtro")
        btn_design.setStyleSheet("background-color: #1a73e8; color: white; font-weight: bold; padding: 6px;")
        btn_design.clicked.connect(self._run_filter_design)
        ctrl_lay.addWidget(btn_design)
        ctrl_lay.addStretch(1)

        right_splitter = QSplitter(Qt.Orientation.Vertical)
        self.graph_tabs_filter = QTabWidget()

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
            self.txt_filter_res.setHtml("<p style='color:red;'>Error: Fa debe ser mayor que Fp para paso bajo.</p>")
            return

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
            self.plot_window_spec.set_window_spectrum(
                freqs_F=freqs_F,
                mag_db=mag_db,
                window_name="Hamming",
                sidelobe_db=-42.7,
                null_F=2.0 / max(1, fir_res.length_L),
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

        btn_radar = QPushButton("Simular Eco y Detección de Retardo")
        btn_radar.setStyleSheet("background-color: #1a73e8; color: white; font-weight: bold; padding: 6px;")
        btn_radar.clicked.connect(self._run_radar_detection)
        ctrl_lay.addWidget(btn_radar)
        ctrl_lay.addStretch(1)

        right_splitter = QSplitter(Qt.Orientation.Vertical)
        self.graph_tabs_radar = QTabWidget()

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

        btn_eval_q = QPushButton("Analizar Cuantización y SQNR")
        btn_eval_q.setStyleSheet("background-color: #1a73e8; color: white; font-weight: bold; padding: 6px;")
        btn_eval_q.clicked.connect(self._run_quantization)
        ctrl_lay.addWidget(btn_eval_q)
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
            f"<p><b>Relación Señal a Ruido Teórica (SQNR)</b>: <span style='color:#188038; font-weight:bold; font-size:14px;'>"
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

        btn_eval_fdm = QPushButton("Verificar Solapamiento y Espectro FDM")
        btn_eval_fdm.setStyleSheet("background-color: #1a73e8; color: white; font-weight: bold; padding: 6px;")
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
            f"<p><b>Estado de Interferencia Intercanal (ICI)</b>: <span style='color: {'#d93025' if has_overlap else '#188038'}; font-weight: bold; font-size: 14px;'>"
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
