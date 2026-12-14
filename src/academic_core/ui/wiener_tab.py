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
        self.txt_wiener_res = QTextBrowser()
        right.addWidget(self.plot_wiener)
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
            tail_mse = sum(e * e for e in nlms.error[-1000:]) / 1000
            self.plot_wiener.set_discrete_series("Wiener", list(range(min(128, len(wien.output)))), wien.output[:128])
            self.plot_wiener.add_series("deseada", list(range(min(128, len(wien.output)))), s[L - 1:L - 1 + 128])
            self.txt_wiener_res.setHtml(
                "<b>Wiener</b> MMSE=" + html.escape(f"{wien.mmse_empirical:.4f}") + " (ruido de entrada 0.25)<br/>"
                + "Coeficientes: " + html.escape(", ".join(f"{c:.3f}" for c in wien.coeffs[:6])) + "<br/>"
                + "<b>NLMS</b> (mu=" + html.escape(str(mu)) + ") MSE en cola=" + html.escape(f"{tail_mse:.4f}")
                + ", coeficientes finales: " + html.escape(", ".join(f"{c:.3f}" for c in nlms.coeffs_final[:6]))
            )
        except Exception as exc:
            self.txt_wiener_res.setHtml("<b>Error:</b> " + html.escape(str(exc)))

