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
from academic_core.domain.signals.model import Axis, Signal, SignalKind
from academic_core.ui.signals_plots import (
    ConvolutionRegimesPlotWidget,
    StemPlotWidget,
)
from academic_core.ui.plot_animation import FrameAnimator
from academic_core.ui.signals_curve_specs import convolution_animation_specs
from academic_core.ui.xy_curve_plots import XYCurvePlotWidget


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
        # §19.2/§19.3 (SIG-GAP-01): animated convolution with play, pause and step.
        anim_page = QWidget()
        anim_lay = QVBoxLayout(anim_page)
        self.plot_conv_anim_k = XYCurvePlotWidget("x[k], h[n−k] y producto")
        self.plot_conv_anim_n = XYCurvePlotWidget("Salida y[n] acumulada")
        anim_lay.addWidget(self.plot_conv_anim_k, 1)
        anim_lay.addWidget(self.plot_conv_anim_n, 1)
        btn_row = QHBoxLayout()
        self.btn_conv_back = QPushButton("Paso atrás")
        self.btn_conv_play = QPushButton("Reproducir")
        self.btn_conv_fwd = QPushButton("Paso adelante")
        for b in (self.btn_conv_back, self.btn_conv_play, self.btn_conv_fwd):
            b.setAccessibleName(b.text() + " (animación de la convolución)")
            btn_row.addWidget(b)
        self.lbl_conv_frame = QLabel("")
        self.lbl_conv_frame.setAccessibleName("Fotograma de la animación")
        btn_row.addWidget(self.lbl_conv_frame, 1)
        anim_lay.addLayout(btn_row)
        self.graph_tabs_conv.addTab(anim_page, "Convolución animada")
        self.conv_frames = []
        self.conv_animator = FrameAnimator(self._show_conv_frame, interval_ms=500, parent=anim_page)
        self.conv_animator.state_changed.connect(
            lambda playing: self.btn_conv_play.setText("Pausa" if playing else "Reproducir"))
        self.btn_conv_play.clicked.connect(self.conv_animator.toggle)
        self.btn_conv_back.clicked.connect(lambda: self.conv_animator.step(-1))
        self.btn_conv_fwd.clicked.connect(lambda: self.conv_animator.step(1))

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
            # Regimes come from the engine (ConvolutionRegime, inclusive
            # sample indices); the UI no longer recomputes their limits.
            self.plot_conv_regimes.set_convolution_data(
                t_vals=[res.n_ini + k for k in range(len(y_lin))],
                y_vals=y_lin,
                regimes=list(res.regimes),
            )

        if hasattr(self, "conv_animator"):
            self.conv_frames = self.svc.convolution_frames(x_vals, h_vals)
            self.conv_animator.set_frame_count(len(self.conv_frames))

    def _show_conv_frame(self, i: int) -> None:
        if not self.conv_frames:
            return
        top, bottom = convolution_animation_specs(self.conv_frames, i)
        self.plot_conv_anim_k.set_spec(top)
        self.plot_conv_anim_n.set_spec(bottom)
        f = self.conv_frames[i]
        self.lbl_conv_frame.setText(f"n = {f.n} ({i + 1}/{len(self.conv_frames)}) · y[n] = {f.y_n:.6g}")
