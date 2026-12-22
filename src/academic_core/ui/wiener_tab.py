"""Pestana 14: Wiener y filtrado adaptativo."""

from __future__ import annotations
import html
import random
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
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
from academic_core.ui.plot_data_tables import attach_record
from academic_core.ui.workspace import Tabs
from academic_core.ui.xy_curve_plots import XYCurvePlotWidget
from academic_core.ui.signals_curve_specs import error_surface_spec, learning_curve_spec
from academic_core.ui.signals_plots import (
    StemPlotWidget,
)


class WienerTabMixin:
    # ---------------------------------------------------------------------------
    # Tab 14: Wiener y filtrado adaptativo (TRS-4/5)
    # ---------------------------------------------------------------------------
    def _create_wiener_tab(self) -> QWidget:
        w = QWidget()
        lay = QHBoxLayout(w)
        ctrl_box = QGroupBox("Parametros Wiener / adaptativo")
        ctrl_lay = QVBoxLayout(ctrl_box)
        ctrl_lay.addWidget(QLabel("Longitud del filtro L:"))
        self.spin_wiener_len = QSpinBox()
        self.spin_wiener_len.setRange(2, 64)
        self.spin_wiener_len.setValue(16)
        ctrl_lay.addWidget(self.spin_wiener_len)
        ctrl_lay.addWidget(QLabel("Paso NLMS mu:"))
        self.spin_wiener_mu = QDoubleSpinBox()
        self.spin_wiener_mu.setRange(0.01, 1.5)
        self.spin_wiener_mu.setValue(0.3)
        ctrl_lay.addWidget(self.spin_wiener_mu)
        btn = QPushButton("Disenar Wiener y adaptar (NLMS)")
        btn.setProperty("class", "primary")
        btn.clicked.connect(self._run_wiener)
        ctrl_lay.addWidget(btn)
        ctrl_lay.addStretch(1)
        right = QSplitter(Qt.Orientation.Vertical)
        self.plot_wiener = StemPlotWidget("Salida Wiener vs senal deseada (denoising)")
        # §19 (SIG-GAP-01): LMS/RLS learning curves against the Wiener MMSE.
        self.plot_wiener_learning = XYCurvePlotWidget("Curvas de aprendizaje NLMS / RLS")
        self.graph_tabs_wiener = Tabs()
        self.graph_tabs_wiener.addTab(self.plot_wiener, "Salida Wiener")
        self.graph_tabs_wiener.addTab(self.plot_wiener_learning, "Curva de aprendizaje")
        self.plot_wiener_surface = XYCurvePlotWidget("Superficie de error J(w) y trayectoria LMS")
        self.graph_tabs_wiener.addTab(self.plot_wiener_surface, "Superficie de error")
        self.txt_wiener_res = QTextBrowser()
        right.addWidget(self.graph_tabs_wiener)
        right.addWidget(self.txt_wiener_res)
        right.setStretchFactor(0, 1)
        right.setStretchFactor(1, 1)
        lay.addWidget(ctrl_box, 1)
        lay.addWidget(right, 2)
        return w

    def _run_wiener(self) -> None:
        try:
            L = self.spin_wiener_len.value()
            mu = self.spin_wiener_mu.value()
            rng = random.Random(11)
            s = self.svc.generate_ar1(0.7, 1.0, 4096, seed=8)
            x = [v + rng.gauss(0, 0.5) for v in s]
            wien = self.svc.design_wiener(x, s, L)
            nlms = self.svc.adaptive_lms(x, s, L, mu, algorithm="nlms")
            tail_mse = self.svc.steady_state_mse(nlms.error, 1000)
            rls = self.svc.adaptive_rls(x, s, L, forgetting_factor=0.995)
            self.plot_wiener_learning.set_spec(learning_curve_spec(
                {f"NLMS μ={mu:g}": self.svc.learning_curve_mse(nlms.error, window=64),
                 "RLS λ=0.995": self.svc.learning_curve_mse(rls.error, window=64)},
                reference=(wien.mmse_empirical, f"MMSE Wiener = {wien.mmse_empirical:.4g}"),
                status=f"AR(1) a=0.7, semilla 8 · ruido semilla 11 · L={L} · ventana MSE 64"))
            # §19.2 error surface: 2-tap J(w) contours (closed form) and the LMS path
            R2, p2, rdd2 = self.svc.sample_mse_statistics(x, s, 2)
            surf0 = self.svc.error_surface(R2, p2, rdd2, [], num_points=8)
            levels = [surf0.j_min * f for f in (1.25, 2.0, 4.0, 8.0)]
            surf = self.svc.error_surface(R2, p2, rdd2, levels)
            traj = self.svc.adaptive_lms_trajectory(x, s, 2, 0.01, algorithm="lms", snapshot_every=16)
            path = [[0.0, 0.0]] + [list(w) for w in traj.weight_snapshots]
            self.plot_wiener_surface.set_spec(error_surface_spec(
                surf, path, status="L=2 · LMS μ=0.01 desde w=0, cada 16 muestras · AR(1) semilla 8, ruido semilla 11"))
            self.plot_wiener.set_discrete_series("Wiener", list(range(min(128, len(wien.output)))), wien.output[:128])
            self.plot_wiener.add_series("deseada", list(range(min(128, len(wien.output)))), s[L - 1:L - 1 + 128])
            self.plot_wiener.set_status(f"AR(1) a=0.7, semilla 8 · ruido semilla 11 · L={L} · 128 primeras muestras")
            attach_record(self.plot_wiener, self.svc.experiment_record(  # SIG-GAP-05: stimulus stored, not the seed
                "wiener_filtering.design_wiener_filter", wien, x=x, d=s, filter_len=L))
            self.txt_wiener_res.setHtml(
                "<b>Wiener</b> MMSE=" + html.escape(f"{wien.mmse_empirical:.4f}") + " (ruido de entrada 0.25)<br/>"
                + "Coeficientes: " + html.escape(", ".join(f"{c:.3f}" for c in wien.coeffs[:6])) + "<br/>"
                + "<b>NLMS</b> (mu=" + html.escape(str(mu)) + ") MSE en cola=" + html.escape(f"{tail_mse:.4f}")
                + ", coeficientes finales: " + html.escape(", ".join(f"{c:.3f}" for c in nlms.coeffs_final[:6]))
            )
        except Exception as exc:
            self.txt_wiener_res.setHtml("<b>Error:</b> " + html.escape(str(exc)))

