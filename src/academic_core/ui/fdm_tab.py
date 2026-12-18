"""Pestana 7: modulacion y FDM."""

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
from academic_core.domain.signals.modulation import FDMChannel, check_fdm_spectral_overlap
from academic_core.ui.signals_plots import (
    FDMSpectrumPlotWidget,
)


class FdmTabMixin:
    # ---------------------------------------------------------------------------
    # Tab 7: Modulación y FDM (Carrier Channels + Guard Bands)
    # ---------------------------------------------------------------------------
    def _create_fdm_tab(self) -> QWidget:
        w = QWidget()
        lay = QHBoxLayout(w)

        ctrl_box = QGroupBox("Parámetros Canales FDM")
        ctrl_lay = QVBoxLayout(ctrl_box)

        ctrl_lay.addWidget(QLabel("Canal 1: Portadora fc1 (kHz) y ancho de banda del mensaje B1 (kHz, canal DSB = 2·B):"))
        self.spin_fc1 = QDoubleSpinBox()
        self.spin_fc1.setRange(10.0, 500.0)
        self.spin_fc1.setValue(50.0)
        self.spin_b1 = QDoubleSpinBox()
        self.spin_b1.setRange(1.0, 50.0)
        self.spin_b1.setValue(10.0)
        ctrl_lay.addWidget(self.spin_fc1)
        ctrl_lay.addWidget(self.spin_b1)

        ctrl_lay.addWidget(QLabel("Canal 2: Portadora fc2 (kHz) y ancho de banda del mensaje B2 (kHz, canal DSB = 2·B):"))
        self.spin_fc2 = QDoubleSpinBox()
        self.spin_fc2.setRange(10.0, 500.0)
        self.spin_fc2.setValue(75.0)
        self.spin_b2 = QDoubleSpinBox()
        self.spin_b2.setRange(1.0, 50.0)
        self.spin_b2.setValue(12.0)
        ctrl_lay.addWidget(self.spin_fc2)
        ctrl_lay.addWidget(self.spin_b2)

        ctrl_lay.addWidget(QLabel("Canal 3: Portadora fc3 (kHz) y ancho de banda del mensaje B3 (kHz, canal DSB = 2·B):"))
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
            "<p><i>Condición de no interferencia:</i> Para cada par de canales adyacentes i, j se debe cumplir <code>|fc_i - fc_j| &ge; B_i + B_j</code> (cada canal DSB ocupa [fc - B, fc + B]; con fc = 0 ocupa [0, B]).</p>",
        ]
        self.txt_fdm_res.setHtml("".join(html_out))

        if hasattr(self, "plot_fdm"):
            ch_data = [
                ("Ch 1", self.spin_fc1.value(), self.spin_b1.value(), None),
                ("Ch 2", self.spin_fc2.value(), self.spin_b2.value(), None),
                ("Ch 3", self.spin_fc3.value(), self.spin_b3.value(), None),
            ]
            self.plot_fdm.set_channels(ch_data)

