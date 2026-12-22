"""Pestana 16: OFDM, FEC y MIMO."""

from __future__ import annotations
import html
import random
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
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
from academic_core.ui.plot_data_tables import attach_record
from academic_core.ui.workspace import Tabs
from academic_core.ui.xy_curve_plots import XYCurvePlotWidget
from academic_core.ui.signals_curve_specs import ber_vs_snr_spec, iq_time_spec, snr_grid
from academic_core.ui.signals_plots import (
    StemPlotWidget,
)


class OfdmTabMixin:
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
        # §19 (SIG-GAP-01): complex I/Q trace in time and BER against SNR.
        self.plot_ofdm_iq = XYCurvePlotWidget("Forma de onda OFDM compleja I/Q")
        self.plot_ofdm_ber = XYCurvePlotWidget("BER OFDM frente a SNR")
        self.graph_tabs_ofdm = Tabs()
        self.graph_tabs_ofdm.addTab(self.plot_ofdm, "|x[n]|")
        self.graph_tabs_ofdm.addTab(self.plot_ofdm_iq, "I/Q en el tiempo")
        self.graph_tabs_ofdm.addTab(self.plot_ofdm_ber, "BER vs SNR")
        self.txt_ofdm_res = QTextBrowser()
        right.addWidget(self.graph_tabs_ofdm)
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
            self.plot_ofdm.set_status("4 símbolos × 16 subport. QPSK, semilla 2 · CP 4 · primeras 256 muestras")
            self.plot_ofdm_iq.set_spec(iq_time_spec(
                wave[:256], status="4 símbolos × 16 subport. QPSK, semilla 2 · CP 4 · primeras 256 muestras"))
            record = self.svc.experiment_record(  # SIG-GAP-05: symbols stored, not the seed
                "ofdm_modulation.ofdm_modulate", wave, symbols=syms, cp_len=4)
            attach_record(self.plot_ofdm, record)
            attach_record(self.plot_ofdm_iq, record)
            snrs = snr_grid(0.0, 30.0, 5.0)
            bers = [self.svc.simulate_ofdm_ber(kind=kind, n_sub=64, cp_len=16, channel_taps=[1.0, 0.4j, 0.2],
                                               snr_db=v, n_symbols=40, seed=5, csi=csi).ber for v in snrs]
            self.plot_ofdm_ber.set_spec(ber_vs_snr_spec(
                snrs, bers, f"OFDM {kind}, CSI={csi}",
                status="64 subport., CP 16, canal [1, 0.4j, 0.2] · 40 símbolos, semilla 5"))
            self.txt_ofdm_res.setHtml(
                "<b>OFDM " + html.escape(kind) + "</b> SNR=" + html.escape(str(snr)) + " dB, CSI=" + html.escape(csi) + "<br/>"
                + "BER=" + html.escape(f"{result.ber:.5f}") + ", SER=" + html.escape(f"{result.ser:.5f}") + ", PAPR medio=" + html.escape(f"{result.papr_mean_db:.2f}") + " dB<br/>"
                + "<b>MIMO 2x4</b> (canal sembrado): capacidad=" + html.escape(f"{cap:.3f}") + " bit/s/Hz, con waterfilling=" + html.escape(f"{cap_wf:.3f}")
            )
        except Exception as exc:
            self.txt_ofdm_res.setHtml("<b>Error:</b> " + html.escape(str(exc)))

