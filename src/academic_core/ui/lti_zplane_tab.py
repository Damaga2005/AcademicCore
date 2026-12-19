"""Pestana 2: sistemas LTI y plano Z."""

from __future__ import annotations
import html
import math
from typing import List
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSplitter,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)
from academic_core.ui.theme import live as _C
from academic_core.ui.workspace import Tabs
from academic_core.domain.signals.biquad_sos import (
    BiquadCascade,
    CodeGenerator,
    FixedPointQuantizer,
)
from academic_core.domain.signals.errors import SignalsError
from academic_core.domain.signals.transfer_function import TransferFunctionZ
from academic_core.ui.signals_plots import (
    BodePlotWidget,
    PoleZeroPlotWidget,
)


class LtiZplaneTabMixin:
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

        # §19.3 animation: F around the unit circle of H(z)
        from academic_core.ui.plot_animation import AnimationControls
        from academic_core.ui.xy_curve_plots import XYCurvePlotWidget

        circle_page = QWidget()
        circle_lay = QVBoxLayout(circle_page)
        plots_row = QHBoxLayout()
        self.plot_lti_circle = PoleZeroPlotWidget("F sobre el círculo unidad de H(z)")
        self.plot_lti_circle.interactive = False
        self.plot_lti_circle_mag = XYCurvePlotWidget("|H(e^(j2πF))| al recorrer el círculo unidad")
        plots_row.addWidget(self.plot_lti_circle, 1)
        plots_row.addWidget(self.plot_lti_circle_mag, 1)
        circle_lay.addLayout(plots_row, 1)
        self.circle_controls = AnimationControls("F sobre el círculo unidad", self._show_circle_frame,
                                                 interval_ms=150, parent=circle_page)
        circle_lay.addLayout(self.circle_controls.row)
        self.graph_tabs_lti.addTab(circle_page, "F sobre el círculo")
        self.circle_sweep = None

        self.txt_lti_res = QTextBrowser()
        self.txt_lti_res.setOpenExternalLinks(True)
        right_splitter.addWidget(self.graph_tabs_lti)
        right_splitter.addWidget(self.txt_lti_res)
        right_splitter.setStretchFactor(0, 1)
        right_splitter.setStretchFactor(1, 1)

        lay.addWidget(ctrl_box, 1)
        lay.addWidget(right_splitter, 2)
        return w

    def _show_circle_frame(self, i: int) -> None:
        from academic_core.ui.signals_curve_specs import unit_circle_sweep_spec

        if not self.circle_sweep:
            return
        f = self.circle_sweep.frames[i]
        self.plot_lti_circle.set_probe(f.z, f"F = {f.F:.3f}")
        self.plot_lti_circle_mag.set_spec(unit_circle_sweep_spec(self.circle_sweep, i))
        self.circle_controls.label.setText(
            f"F = {f.F:.3f} ({i + 1}/{len(self.circle_sweep.frames)}) · |H| = {f.mag_db:.4g} dB")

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

        # Polinomios B(z), A(z) y ROC: los calcula el motor (falla si las raíces
        # complejas no van en pares conjugados en vez de quedarse con la parte real).
        try:
            tf_drag = self.svc.tf_from_poles_zeros(poles, zeros, 1.0, fs)
        except SignalsError as exc:
            self.txt_lti_res.setHtml(f"<p style='color:{_C.error_ink};'>{html.escape(str(exc))}</p>")
            return
        b_poly, a_poly = list(tf_drag.b), list(tf_drag.a)

        b_str = ", ".join(f"{complex(c).real:.4f}" for c in b_poly)
        a_str = ", ".join(f"{complex(c).real:.4f}" for c in a_poly)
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
        roc = tf_drag.roc_infimum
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

        # F around the unit circle (engine frames), shown from F = 0
        if hasattr(self, "plot_lti_circle"):
            self.circle_controls.animator.pause()
            self.circle_sweep = self.svc.unit_circle_sweep(b_vals, a_vals, n_frames=61)
            self.plot_lti_circle.set_data(poles=self.circle_sweep.poles, zeros=self.circle_sweep.zeros,
                                          roc_radius=roc, is_z_plane=True)
            self.circle_controls.animator.set_frame_count(len(self.circle_sweep.frames))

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

