"""Pestana 9: banda base y diagrama de ojo."""

from __future__ import annotations
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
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
from academic_core.ui.signals_plots import _tok
from academic_core.ui.workspace import Tabs
from academic_core.domain.signals.trs_digital import (
    LineCodeType,
    generate_eye_diagram_traces,
    generate_line_code_waveform,
    raised_cosine_bandwidth,
)
from academic_core.domain.signals.trs_advanced import (
    generate_eye_persistence,
    get_standard_eye_mask,
)
from academic_core.ui.signals_plots import (
    EyeDiagramPlotWidget,
    StemPlotWidget,
)


class TrsEyeTabMixin:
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

        rc_bw = raised_cosine_bandwidth(rb_hz, alpha)  # motor: B = (1+α)Rb/2
        bw_nyquist = rc_bw.bandwidth_hz
        bw_min = rc_bw.nyquist_min_bandwidth_hz
        tb_ns = rc_bw.symbol_period_s * 1e9  # conversión de unidades para mostrar

        mask_color = f"{_C.success_ink}" if p_data.mask_pass else f"{_C.error_ink}"
        mask_text = "CONFORME (0 Violaciones de Máscara)" if p_data.mask_pass else f"NO CONFORME ({p_data.mask_violations_count} Violaciones detectadas)"

        html_out = [
            f"<h3>Diagrama de Ojo DSO e Instrumentación Temporal: {code_str}</h3>",
            f"<p><b>Prueba de Conformidad de Máscara ITU-T G.957</b>: <span style='color: {mask_color}; font-weight: bold; font-size: 14px;'>{mask_text}</span></p>",
            f"<p><b>Apertura Vertical del Ojo (Margen de Ruido)</b>: <span style='color: {_C.success_ink}; font-weight: bold; font-size: 15px;'>{p_data.eye_height:.3f}</span> (amplitud normalizada; {p_data.eye_height / 2.0 * 100:.1f}% del ojo ideal ±1) | <b>Apertura Horizontal</b>: <b>{p_data.eye_width * 100:.1f}% de Tb</b></p>",
            f"<p><b>Jitter RMS</b>: <b>{p_data.jitter_rms_sec * tb_ns * 1000.0:.2f} ps</b> ({p_data.jitter_rms_sec:.3f} UI) | <b>Jitter Peak-to-Peak</b>: <b>{p_data.jitter_pp_sec * tb_ns * 1000.0:.2f} ps</b> ({p_data.jitter_pp_sec:.3f} UI) (Tb = {tb_ns:.1f} ns)</p>",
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

