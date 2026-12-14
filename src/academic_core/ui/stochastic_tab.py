"""Pestana 13: procesos, deteccion y estimacion (TRS)."""

from __future__ import annotations
import html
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
from academic_core.ui.signals_plots import (
    StemPlotWidget,
)


class StochasticTabMixin:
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

