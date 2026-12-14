"""Pestana 8: constelaciones I/Q y BER."""

from __future__ import annotations
import math
import random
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
from academic_core.ui.signals_plots import _tok
from academic_core.ui.workspace import Tabs
from academic_core.domain.circuits.signals.trs_digital import (
    ModulationKind,
    compute_ber,
    compute_ber_curve,
    get_constellation_ideal_points,
    shannon_spectral_efficiency,
)
from academic_core.domain.circuits.signals.trs_advanced import (
    ChannelImpairments,
    MappingScheme,
    apply_channel_impairments,
    calculate_evm_mer,
    generate_apsk16_points,
    generate_qam256_points,
    simulate_monte_carlo_ber,
)
from academic_core.ui.signals_plots import (
    BERWaterfallPlotWidget,
    ConstellationPlotWidget,
)


class TrsConstellationTabMixin:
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

