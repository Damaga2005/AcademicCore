"""Pestana 3: convolucion."""

from __future__ import annotations
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSplitter,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)
from academic_core.ui.theme import live as _C
from academic_core.ui.workspace import Tabs
from academic_core.domain.circuits.signals.model import Axis, Signal, SignalKind
from academic_core.ui.signals_plots import (
    ConvolutionRegimesPlotWidget,
    StemPlotWidget,
)


class ConvolutionTabMixin:
    # ---------------------------------------------------------------------------
    # Tab 3: Convolución Temporal (Stem + Regimes Shading)
    # ---------------------------------------------------------------------------
    def _create_convolution_tab(self) -> QWidget:
        w = QWidget()
        lay = QHBoxLayout(w)

        ctrl_box = QGroupBox("Parámetros de Señales")
        ctrl_lay = QVBoxLayout(ctrl_box)

        ctrl_lay.addWidget(QLabel("Señal x[n] (valores separados por coma):"))
        self.edit_conv_x = QLineEdit("1.0, 2.0, 3.0, 2.0, 1.0")
        ctrl_lay.addWidget(self.edit_conv_x)

        ctrl_lay.addWidget(QLabel("Respuesta h[n] (valores separados por coma):"))
        self.edit_conv_h = QLineEdit("0.5, 0.5")
        ctrl_lay.addWidget(self.edit_conv_h)

        btn_conv = QPushButton("Calcular convolución lineal y circular")
        btn_conv.setProperty("class", "primary")
        btn_conv.clicked.connect(self._run_convolution)
        ctrl_lay.addWidget(btn_conv)
        ctrl_lay.addStretch(1)

        right_splitter = QSplitter(Qt.Orientation.Vertical)
        self.graph_tabs_conv = Tabs()

        self.plot_conv = StemPlotWidget("Resultado de Convolución Discreta y[n] = (x * h)[n]")
        self.plot_conv_regimes = ConvolutionRegimesPlotWidget("Regímenes de Respuesta Temporal")
        self.graph_tabs_conv.addTab(self.plot_conv, "Muestras y[n] (Stem)")
        self.graph_tabs_conv.addTab(self.plot_conv_regimes, "Regímenes de Convolución")

        self.txt_conv_res = QTextBrowser()
        right_splitter.addWidget(self.graph_tabs_conv)
        right_splitter.addWidget(self.txt_conv_res)
        right_splitter.setStretchFactor(0, 1)
        right_splitter.setStretchFactor(1, 1)

        lay.addWidget(ctrl_box, 1)
        lay.addWidget(right_splitter, 2)
        return w

    def _run_convolution(self) -> None:
        try:
            x_vals = [float(v.strip()) for v in self.edit_conv_x.text().split(",") if v.strip()]
            h_vals = [float(v.strip()) for v in self.edit_conv_h.text().split(",") if v.strip()]
        except ValueError:
            self.txt_conv_res.setHtml(f"<p style='color:{_C.error_ink};'>Error de formato en las muestras.</p>")
            return

        sig_x = Signal(
            kind=SignalKind.DIGITAL,
            axis=Axis(origin=0.0, step=1.0, count=len(x_vals), unit="sample"),
            values=tuple(x_vals),
        )
        sig_h = Signal(
            kind=SignalKind.DIGITAL,
            axis=Axis(origin=0.0, step=1.0, count=len(h_vals), unit="sample"),
            values=tuple(h_vals),
        )

        res = self.svc.convolve_discrete(sig_x, sig_h, mode="linear")
        y_lin = list(res.signal.values)
        L_lin = res.length

        circ_res = self.svc.convolve_discrete(
            sig_x, sig_h, mode="circular", circular_N=max(len(x_vals), len(h_vals))
        )
        circ_vals = circ_res.circular_values
        N_circ = circ_res.N

        html_out = [
            f"<h3>Resultados de Convolución Discreta</h3>",
            f"<p><b>Longitud de x[n]</b>: {len(x_vals)} | <b>Longitud de h[n]</b>: {len(h_vals)}</p>",
            f"<p><b>Longitud de convolución lineal</b>: L_y = L_x + L_h - 1 = <b>{L_lin} muestras</b></p>",
            f"<h4>Salida Lineal y[n] = x[n] * h[n]:</h4>",
            f"<p><code>{y_lin}</code></p>",
            f"<h4>Convolución Circular (N = {N_circ}):</h4>",
            f"<p><code>{circ_vals}</code></p>",
            f"<p><i>Nota: Para evitar solapamiento circular (aliasing en tiempo), N_dft debe ser &ge; {L_lin}.</i></p>",
        ]
        self.txt_conv_res.setHtml("".join(html_out))

        if hasattr(self, "plot_conv"):
            self.plot_conv.set_discrete_series(
                "y[n]",
                list(range(len(y_lin))),
                list(y_lin),
            )

        if hasattr(self, "plot_conv_regimes"):
            l_min = min(len(x_vals), len(h_vals))
            l_max = max(len(x_vals), len(h_vals))
            regimes = [
                {"start": 0, "end": max(0, l_min - 1), "name": "Transitorio Entrada"},
                {"start": max(0, l_min - 1), "end": max(0, l_max - 1), "name": "Meseta / Solapamiento Pleno"},
                {"start": max(0, l_max - 1), "end": max(0, L_lin - 1), "name": "Transitorio Salida"},
            ]
            self.plot_conv_regimes.set_convolution_data(
                t_vals=list(range(len(y_lin))),
                y_vals=y_lin,
                regimes=regimes,
            )

