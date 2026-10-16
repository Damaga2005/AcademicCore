# SPDX-License-Identifier: MIT
"""Laboratorio de Señales y Sistemas (SIGNALS_LAB): Interfaz gráfica y panel interactivo.

Proporciona un entorno visual interactivo para explorar, parametrizar y resolver
los problemas de la asignatura Senyals i Sistemes (UPC):
- 1. Muestreo, Aliasing y Reconstrucción (Nyquist, frecuencia aparente, sinc y ZOH).
- 2. Sistemas LTI, Plano Z y Polos/Ceros (Función de transferencia H(z), estabilidad, ROC, h[n]).
- 3. Convolución Temporal Continua y Discreta (Pulsos rectangulares, regímenes de convolución).
- 4. Síntesis y Diseño de Filtros Digitales (FIR enventanado/Parks-McClellan e IIR Butterworth/Chebyshev/Cauer).
- 5. Filtro Adaptado y Radar (Detección de eco, correlación cruzada, retardo y Doppler).
"""

from __future__ import annotations

import cmath
import html
import math
from typing import Any, List, Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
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
from academic_core.domain.engineering.signals.library import pulse_pL
from academic_core.domain.engineering.signals.model import Axis, Signal, SignalKind
from academic_core.domain.engineering.signals.modulation import FDMChannel, check_fdm_spectral_overlap
from academic_core.domain.engineering.signals.sampling import evaluate_sampling_nyquist
from academic_core.domain.engineering.signals.template import FilterTemplate, FilterType
from academic_core.domain.engineering.signals.transfer_function import TransferFunctionZ
from academic_core.domain.engineering.signals.windows import WindowKind
from academic_core.ui.signals_plots import (
    CorrelationRadarPlotWidget,
    FrequencyResponsePlotWidget,
    PoleZeroPlotWidget,
    StemPlotWidget,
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

        # Tabs for laboratory experiments
        self.tabs = QTabWidget()
        self.tabs.addTab(self._create_sampling_tab(), "1. Muestreo y Aliasing")
        self.tabs.addTab(self._create_lti_zplane_tab(), "2. Sistemas LTI y Plano Z")
        self.tabs.addTab(self._create_convolution_tab(), "3. Convolución")
        self.tabs.addTab(self._create_filter_design_tab(), "4. Diseño de Filtros")
        self.tabs.addTab(self._create_radar_tab(), "5. Radar y Filtro Adaptado")

        main_layout.addWidget(self.tabs)

        # Pre-populate plots with initial analytical curves
        self._run_sampling_analysis()
        self._run_lti_analysis()
        self._run_convolution()
        self._run_filter_design()
        self._run_radar_detection()

    # ---------------------------------------------------------------------------
    # Tab 1: Muestreo y Aliasing
    # ---------------------------------------------------------------------------
    def _create_sampling_tab(self) -> QWidget:
        w = QWidget()
        lay = QHBoxLayout(w)

        # Controls panel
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

        # Right splitter: Stem plot on top, HTML report on bottom
        right_splitter = QSplitter(Qt.Orientation.Vertical)
        self.plot_sampling = StemPlotWidget("Muestreo Discreto x[n] y Reconstrucción Continua x(t)")
        self.txt_sampling_res = QTextBrowser()
        self.txt_sampling_res.setOpenExternalLinks(True)
        right_splitter.addWidget(self.plot_sampling)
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

        # Update graphical stem plot with discrete samples and smooth continuous envelope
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

    # ---------------------------------------------------------------------------
    # Tab 2: Sistemas LTI y Plano Z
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

        # Right splitter: PoleZero plot on top, HTML report on bottom
        right_splitter = QSplitter(Qt.Orientation.Vertical)
        self.plot_lti_zplane = PoleZeroPlotWidget("Diagrama de Polos, Ceros y Región de Convergencia (Plano Z)")
        self.txt_lti_res = QTextBrowser()
        right_splitter.addWidget(self.plot_lti_zplane)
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

        # Update high-fidelity pole-zero plot
        if hasattr(self, "plot_lti_zplane"):
            self.plot_lti_zplane.set_data(
                poles=poles,
                zeros=zeros,
                roc_radius=roc,
                is_z_plane=True,
            )

    # ---------------------------------------------------------------------------
    # Tab 3: Convolución Temporal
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

        # Right splitter: Stem plot on top, HTML report on bottom
        right_splitter = QSplitter(Qt.Orientation.Vertical)
        self.plot_conv = StemPlotWidget("Resultado de Convolución Discreta y[n] = (x * h)[n]")
        self.txt_conv_res = QTextBrowser()
        right_splitter.addWidget(self.plot_conv)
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

        # Update graphical stem plot with convolution samples
        if hasattr(self, "plot_conv"):
            self.plot_conv.set_discrete_series(
                "y[n]",
                list(range(len(y_lin))),
                list(y_lin),
            )

    # ---------------------------------------------------------------------------
    # Tab 4: Diseño de Filtros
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

        # Right splitter: FrequencyResponse plot on top, HTML report on bottom
        right_splitter = QSplitter(Qt.Orientation.Vertical)
        self.plot_filter = FrequencyResponsePlotWidget("Respuesta en Frecuencia |H(F)| y Plantilla de Tolerancia")
        self.txt_filter_res = QTextBrowser()
        right_splitter.addWidget(self.plot_filter)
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

        # Evaluate |H(F)| in dB across 128 points
        if hasattr(self, "plot_filter"):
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

            self.plot_filter.set_response(
                freqs_F=freqs_F,
                mag_db=mag_db,
                template_bounds=(fp, fa, ap, aa),
            )

    # ---------------------------------------------------------------------------
    # Tab 5: Radar y Filtro Adaptado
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

        # Right splitter: CorrelationRadar plot on top, HTML report on bottom
        right_splitter = QSplitter(Qt.Orientation.Vertical)
        self.plot_radar = CorrelationRadarPlotWidget("Correlación Cruzada Radar r_xy[τ] y Detección de Blanco")
        self.txt_radar_res = QTextBrowser()
        right_splitter.addWidget(self.plot_radar)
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

        # Create biphase / Barker-like pulse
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

        # Compute cross-correlation r_xy[tau] for visualization
        if hasattr(self, "plot_radar"):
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
            self.plot_radar.set_correlation(
                tau_samples=tau_range,
                corr_values=r_xy,
                peak_delay=report.sample_delay,
                threshold=th_val,
            )

