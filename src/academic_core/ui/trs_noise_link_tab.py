"""Pestana 10: ruido, enlace RF y stubs."""

from __future__ import annotations
import cmath
import math
from typing import Optional
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSplitter,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)
from academic_core.ui.theme import live as _C
from academic_core.ui.workspace import Tabs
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
from academic_core.ui.signals_plots import (
    LinkBudgetPlotWidget,
    SParameterPlotWidget,
    SmithChartPlotWidget,
)


class TrsNoiseLinkTabMixin:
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

