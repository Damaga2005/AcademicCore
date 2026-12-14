"""Pestana 10 (parte enlace): presupuesto de enlace y Friis."""

from __future__ import annotations
from typing import Optional
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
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
)
from academic_core.ui.signals_plots import (
    LinkBudgetPlotWidget,
    SParameterPlotWidget,
    SmithChartPlotWidget,
)


class TrsLinkBudgetTabMixin:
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

