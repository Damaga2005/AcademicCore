"""Pestana 13: procesos, deteccion y estimacion (TRS)."""

from __future__ import annotations
import html

from academic_core.ui.plot_data_tables import attach_record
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
from academic_core.ui.workspace import Tabs
from academic_core.ui.xy_curve_plots import XYCurvePlotWidget
from academic_core.ui.signals_curve_specs import estimator_error_spec, histogram_spec, roc_curve_spec, detection_densities_spec, roc_operating_point, snr_grid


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
        # §19 curve plots (SIG-GAP-01): ROC of the binary detector and the
        # ML amplitude estimator's variance against the CRB.
        self.plot_stochastic_roc = XYCurvePlotWidget("Curva ROC del detector óptimo")
        self.plot_stochastic_crb = XYCurvePlotWidget("Varianza del estimador frente a la CRB")
        self.graph_tabs_stochastic = Tabs()
        self.graph_tabs_stochastic.addTab(self.plot_stochastic, "Proceso y autocorrelación")
        self.graph_tabs_stochastic.addTab(self.plot_stochastic_roc, "ROC")
        self.graph_tabs_stochastic.addTab(self.plot_stochastic_crb, "Error vs CRB")
        self.plot_stochastic_hist = XYCurvePlotWidget("Histograma del proceso AR(1)")
        self.graph_tabs_stochastic.addTab(self.plot_stochastic_hist, "Histograma")
        self.plot_stochastic_pdfs = XYCurvePlotWidget("Densidades condicionadas del estadístico")
        self.graph_tabs_stochastic.addTab(self.plot_stochastic_pdfs, "Pfa y Pd")
        self.txt_stochastic_res = QTextBrowser()
        right.addWidget(self.graph_tabs_stochastic)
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
            self.plot_stochastic.set_status(
                f"AR(1) a={a:g}, σ_w=1 · 200 muestras, semilla 12345 · r[k]: 8192 muestras, retardo ≤ 10")
            attach_record(self.plot_stochastic, self.svc.experiment_record(  # SIG-GAP-05
                "stochastic_processes.generate_ar1_process", series, a=a, sigma=1.0, n_samples=200, seed=12345))
            pfa_grid = [10 ** (-4 + 4 * k / 40) for k in range(40)] + [0.5 + 0.49 * k / 10 for k in range(1, 11)]
            roc = self.svc.roc_binary([0.0] * 8, [1.0] * 8, sigma, sorted(set(pfa_grid)))
            self.plot_stochastic_roc.set_spec(roc_operating_point(roc_curve_spec(
                roc, status=f"8 muestras, σ={sigma:.3g}: Pd={perf.pd:.3f} @ Pfa={perf.pfa:.3f}"), perf.pfa, perf.pd))
            # §19.2 shaded Pfa/Pd: areas of p(z|H0), p(z|H1) above the threshold
            dens = self.svc.binary_statistic_densities([0.0] * 8, [1.0] * 8, sigma)
            self.plot_stochastic_pdfs.set_spec(detection_densities_spec(
                dens, self.svc.gaussian_pdf,
                status=f"8 muestras, σ={sigma:.3g}, P(H1)=0,5 · umbral z={dens.threshold_z:.3g}"))
            # §19.2 histogram: AR(1) samples against N(0, σ_w²/(1-a²)) (stationary variance)
            samples = self.svc.generate_ar1(a, 1.0, 8192, seed=12345)
            var = scene.autocorr_theory[0]  # r[0] teórica del motor = σ_w²/(1-a²)
            half = 4.0 * var ** 0.5  # rango de presentación: ±4σ
            hist = self.svc.histogram_density(samples, 40, -half, half)
            xs_th = [-half + 2 * half * k / 200 for k in range(201)]
            self.plot_stochastic_hist.set_spec(histogram_spec(
                hist, (xs_th, [self.svc.gaussian_pdf(v, 0.0, var) for v in xs_th], f"N(0, {var:.3g}) teórica"),
                title="Histograma del proceso AR(1)", x_label="x[n]", status=f"a={a:g}, σ_w=1 · 8192 muestras, semilla 12345"))
            attach_record(self.plot_stochastic_hist, self.svc.experiment_record(
                "stochastic_processes.generate_ar1_process", samples, a=a, sigma=1.0, n_samples=8192, seed=12345))
            template = [1.0] * 8
            snrs = snr_grid(-10.0, 20.0, 5.0)
            mc_var, crb = [], []
            for snr in snrs:
                sig_n = self.svc.noise_sigma_for_snr_db(1.0, snr)  # SNR = A²/σ² por muestra, A = 1
                mc_var.append(self.svc.amplitude_estimation_mc(template, 1.0, sig_n, 400, seed=7).variance)
                crb.append(self.svc.crlb_amplitude(template, sig_n))
            self.plot_stochastic_crb.set_spec(estimator_error_spec(
                snrs, mc_var, crb, status="ML de amplitud, 8 muestras · MC 400 ensayos, semilla 7"))
            self.txt_stochastic_res.setHtml(
                "<b>Escena AR(1)</b> a=" + html.escape(str(a)) + "<br/>"
                + "r[1] teoria=" + html.escape(f"{scene.autocorr_theory[1]:.4f}") + " estimada (sesgada)=" + html.escape(f"{scene.autocorr_biased[1]:.4f}") + "<br/>"
                + "Covarianza definida positiva: " + html.escape(str(scene.covariance.is_positive_semidefinite)) + "<br/>"
                + "<b>Deteccion binaria</b> (8 muestras, sigma=" + html.escape(str(sigma)) + "): Pd=" + html.escape(f"{perf.pd:.4f}") + ", Pfa=" + html.escape(f"{perf.pfa:.4f}") + ", Pe=" + html.escape(f"{perf.pe:.4f}")
            )
        except Exception as exc:
            self.txt_stochastic_res.setHtml("<b>Error:</b> " + html.escape(str(exc)))

