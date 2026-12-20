"""Pestana 4: diseno de filtros."""

from __future__ import annotations

import html
from typing import List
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
from academic_core.ui.workspace import Tabs
from academic_core.domain.signals.model import Axis, Signal, SignalKind
from academic_core.domain.signals.errors import SignalsError
from academic_core.domain.signals.template import FilterType
from academic_core.domain.signals.windows import WindowKind
from academic_core.ui.xy_curve_plots import XYCurvePlotWidget
from academic_core.ui.signals_curve_specs import group_delay_spec
from academic_core.ui.signals_plots import (
    FrequencyResponsePlotWidget,
    WindowedSpectrumPlotWidget,
)


class FilterDesignTabMixin:
    # ---------------------------------------------------------------------------
    # Tab 4: Diseño de Filtros (Magnitude Mask + Window Spectral Reading)
    # ---------------------------------------------------------------------------
    def _create_filter_design_tab(self) -> QWidget:
        w = QWidget()
        lay = QHBoxLayout(w)

        ctrl_box = QGroupBox("Plantilla del Filtro Paso Bajo")
        ctrl_lay = QVBoxLayout(ctrl_box)

        ctrl_lay.addWidget(QLabel("Frecuencia banda paso Fp [0, 0.5]:"))
        self.spin_fp = QDoubleSpinBox()
        self.spin_fp.setRange(0.01, 0.49)
        self.spin_fp.setSingleStep(0.01)
        self.spin_fp.setValue(0.15)
        ctrl_lay.addWidget(self.spin_fp)

        ctrl_lay.addWidget(QLabel("Frecuencia banda eliminada Fa [0, 0.5]:"))
        self.spin_fa = QDoubleSpinBox()
        self.spin_fa.setRange(0.01, 0.49)
        self.spin_fa.setSingleStep(0.01)
        self.spin_fa.setValue(0.25)
        ctrl_lay.addWidget(self.spin_fa)

        ctrl_lay.addWidget(QLabel("Rizado en banda paso alpha_p (dB):"))
        self.spin_ap = QDoubleSpinBox()
        self.spin_ap.setRange(0.01, 10.0)
        self.spin_ap.setValue(0.5)
        ctrl_lay.addWidget(self.spin_ap)

        ctrl_lay.addWidget(QLabel("Atenuación mínima alpha_a (dB):"))
        self.spin_aa = QDoubleSpinBox()
        self.spin_aa.setRange(10.0, 100.0)
        self.spin_aa.setValue(40.0)
        ctrl_lay.addWidget(self.spin_aa)

        btn_design = QPushButton("Estimar órdenes y diseñar filtro")
        btn_design.setProperty("class", "primary")
        btn_design.clicked.connect(self._run_filter_design)
        ctrl_lay.addWidget(btn_design)
        ctrl_lay.addStretch(1)

        right_splitter = QSplitter(Qt.Orientation.Vertical)
        self.graph_tabs_filter = Tabs()

        self.plot_filter = FrequencyResponsePlotWidget("Respuesta en Frecuencia |H(F)| y Plantilla de Tolerancia")
        self.plot_window_spec = WindowedSpectrumPlotWidget("Lectura Espectral de Ventana (Lóbulos y Atenuación)")
        self.graph_tabs_filter.addTab(self.plot_filter, "Plantilla |H(F)|")
        self.graph_tabs_filter.addTab(self.plot_window_spec, "Ventana Espectral")
        # §19 (SIG-GAP-01): group delay of the designed FIR and IIR filters.
        self.plot_group_delay = XYCurvePlotWidget("Retardo de grupo τ_g(F) — FIR vs IIR")
        self.graph_tabs_filter.addTab(self.plot_group_delay, "Retardo de grupo")

        self.txt_filter_res = QTextBrowser()
        right_splitter.addWidget(self.graph_tabs_filter)
        right_splitter.addWidget(self.txt_filter_res)
        right_splitter.setStretchFactor(0, 1)
        right_splitter.setStretchFactor(1, 1)

        lay.addWidget(ctrl_box, 1)
        lay.addWidget(right_splitter, 2)
        return w

    def _run_filter_design(self) -> None:
        fp = self.spin_fp.value()
        fa = self.spin_fa.value()
        ap = self.spin_ap.value()
        aa = self.spin_aa.value()

        if fa <= fp:
            self.txt_filter_res.setHtml("<p class='err'>Error: Fa debe ser mayor que Fp para paso bajo.</p>")
            return

        try:
            tmpl = self.svc.filter_template_from_db(
                filter_type=FilterType.LOWPASS,
                Fp=fp,
                Fa=fa,
                alpha_p_db=ap,
                alpha_a_db=aa,
            )
            orders = self.svc.estimate_filter_orders(tmpl)
            iir_res = self.svc.design_iir_butterworth(tmpl)
        except SignalsError as err:
            self.txt_filter_res.setHtml(f"<p class='err'>Error al diseñar filtros: {err.message}</p>")
            return
        # window method sized for the template (the PM length does not meet it);
        # if Hamming cannot reach the template the engine says so (fails closed)
        try:
            fir_rep = self.svc.design_fir_window_for_template(tmpl, window_kind=WindowKind.HAMMING)
            fir_res = fir_rep.design
            fir_err = None
        except SignalsError as err:
            fir_rep = fir_res = None
            fir_err = err.message

        html_out = [
            "<h3>Síntesis de Filtro Paso Bajo Digital</h3>",
            f"<p><b>Banda de transición</b>: Delta_F = {tmpl.transition_band_F:.4f}<br>",
            f"<b>Tolerancias lineales</b>: delta_p = {tmpl.delta_p:.5f}, delta_a = {tmpl.delta_a:.5f}</p>",
            "<hr>",
            "<h4>Comparativa de Órdenes Requeridos:</h4>",
            "<ul>",
            f"<li><b>FIR Equiripple (Parks-McClellan Bellanger)</b>: Orden M = <b>{orders['fir_pm_order']}</b> (Longitud L = {orders['fir_pm_length']})</li>",
            f"<li><b>IIR Butterworth (Bilineal)</b>: Orden M = <b>{orders['butterworth_order']}</b></li>",
            f"<li><b>IIR Chebyshev Tipo 1</b>: Orden M = <b>{orders['chebyshev1_order']}</b></li>",
            f"<li><b>IIR Cauer / Elíptico</b>: Orden M = <b>{orders['cauer_order']}</b></li>",
            "</ul>",
            "<h4>Filtro FIR Ventana Hamming Diseñado:</h4>",
            (f"<p class='err'>Sin diseño FIR con ventana Hamming: {html.escape(fir_err)}</p>" if fir_res is None else
             f"<p>Longitud L = {fir_res.length_L} muestras (desde L = {fir_rep.start_length} por la anchura de transición de la ventana), "
             f"retardo de grupo constante tau = {fir_res.group_delay_samples:.1f} muestras.<br>"
             f"Medido: rizado de paso {fir_rep.passband_error:.5f} (≤ δp = {tmpl.delta_p:.5f}), "
             f"atenuación de parada {fir_rep.stopband_attenuation_db:.1f} dB (pedida {aa:.1f} dB): "
             f"{'cumple la plantilla' if fir_rep.meets_template else 'NO cumple la plantilla'}.</p>"),
            "<h4>Filtro IIR Butterworth Diseñado:</h4>",
            f"<p>Secciones SOS de segundo orden = {len(iir_res.sos)}, Polos z = {len(iir_res.poles)}.</p>",
        ]
        self.txt_filter_res.setHtml("".join(html_out))
        if fir_res is None:
            if hasattr(self, "plot_filter"):  # no stale curve next to the message: template only
                self.plot_filter.set_response(freqs_F=[], mag_db=[], template_bounds=(fp, fa, ap, aa))
            return

        num_eval = 128
        freqs_F = [i * 0.5 / (num_eval - 1) for i in range(num_eval)]
        mag_db: List[float] = self.svc.fir_magnitude_db(fir_res.b_coefficients, freqs_F, floor_db=-100.0)

        if hasattr(self, "plot_filter"):
            self.plot_filter.set_response(
                freqs_F=freqs_F,
                mag_db=mag_db,
                template_bounds=(fp, fa, ap, aa),
            )

        if hasattr(self, "plot_group_delay"):
            f_fir, gd_fir, _ = self.svc.group_delay(fir_res.b_coefficients, [1.0], num_points=256)
            f_iir, gd_iir, _ = self.svc.group_delay(iir_res.b_poly, iir_res.a_poly, num_points=256)
            self.plot_group_delay.set_spec(group_delay_spec(
                {f"FIR Hamming (L={fir_res.length_L})": (f_fir, gd_fir),
                 f"IIR Butterworth (M={iir_res.order_M})": (f_iir, gd_iir)},
                status=f"plantilla Fp={fp:g}, Fa={fa:g}, ap={ap:g} dB, aa={aa:g} dB · 256 frecuencias"))

        if hasattr(self, "plot_window_spec"):
            L_win = max(1, fir_res.length_L)
            w_samples = self.svc.window_samples(kind=WindowKind.HAMMING, L=L_win, symmetric=True)
            win_info = self.svc.window_reference(WindowKind.HAMMING, L_win)
            w_sig = Signal(
                kind=SignalKind.DIGITAL,
                axis=Axis(origin=0.0, step=1.0, count=len(w_samples), unit="samples"),
                values=tuple(w_samples),
            )
            spec_w = self.svc.compute_spectrum(w_sig, N=512)
            half_len = len(spec_w.F_frequencies) // 2 + 1
            self.plot_window_spec.set_window_spectrum(
                freqs_F=spec_w.F_frequencies[:half_len],
                mag_db=spec_w.magnitudes_db[:half_len],
                window_name="Hamming",
                sidelobe_db=win_info.sidelobe_db,  # motor: nivel de lóbulo secundario de referencia
                null_F=win_info.first_null_F,      # motor: primer nulo del lóbulo principal
            )

