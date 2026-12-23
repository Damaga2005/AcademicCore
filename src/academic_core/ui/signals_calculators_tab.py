# SPDX-License-Identifier: MIT
"""Pestaña 18: Calculadoras C1–C25, Prototipo/Realización Analógica, Flat-top y Sonificación."""

from __future__ import annotations

import html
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
from academic_core.domain.signals.errors import SignalsError
from academic_core.domain.signals.windows import WindowKind


class SignalsCalculatorsTabMixin:
    """Pestaña 18: suite completa C1–C25 + piezas nuevas del motor (flat-top, sonificación, filtros analógicos)."""

    def _create_calculators_tab(self) -> QWidget:
        w = QWidget()
        lay = QHBoxLayout(w)

        ctrl_box = QGroupBox("Calculadoras C1–C25 y Herramientas Avanzadas")
        ctrl_lay = QVBoxLayout(ctrl_box)

        ctrl_lay.addWidget(QLabel("Calculadora (C1–C25):"))
        self.combo_calc_id = QComboBox()
        for cid, title in self.svc.list_calculators():
            self.combo_calc_id.addItem(f"{cid} — {title}", cid)
        ctrl_lay.addWidget(self.combo_calc_id)

        ctrl_lay.addWidget(QLabel("Parámetro principal (f, razón, bits, τ, a):"))
        self.spin_calc_p1 = QDoubleSpinBox()
        self.spin_calc_p1.setRange(-1e9, 1e9)
        self.spin_calc_p1.setDecimals(4)
        self.spin_calc_p1.setValue(520.0)
        ctrl_lay.addWidget(self.spin_calc_p1)

        ctrl_lay.addWidget(QLabel("Frecuencia de muestreo fm (Hz) o parámetro 2:"))
        self.spin_calc_p2 = QDoubleSpinBox()
        self.spin_calc_p2.setRange(0.0001, 1e9)
        self.spin_calc_p2.setDecimals(4)
        self.spin_calc_p2.setValue(1000.0)
        ctrl_lay.addWidget(self.spin_calc_p2)

        ctrl_lay.addWidget(QLabel("Entero N / L / orden:"))
        self.spin_calc_n = QSpinBox()
        self.spin_calc_n.setRange(1, 65536)
        self.spin_calc_n.setValue(1000)
        ctrl_lay.addWidget(self.spin_calc_n)

        btn_calc = QPushButton("Calcular con pasos")
        btn_calc.setProperty("class", "primary")
        btn_calc.clicked.connect(self._run_calculators)
        ctrl_lay.addWidget(btn_calc)

        ctrl_lay.addWidget(QLabel("Prototipo analógico (LP/HP/BP/BS + CircuitsLab):"))
        self.combo_analog_fam = QComboBox()
        for fam in ("butterworth", "chebyshev1", "chebyshev2", "eliptico", "bessel"):
            self.combo_analog_fam.addItem(fam, fam)
        ctrl_lay.addWidget(self.combo_analog_fam)

        btn_analog = QPushButton("Diseñar y realizar filtro analógico")
        btn_analog.clicked.connect(self._run_analog_prototype_demo)
        ctrl_lay.addWidget(btn_analog)

        btn_flattop = QPushButton("Analizar ventana Flat-top y sonificar")
        btn_flattop.clicked.connect(self._run_flattop_sonify_demo)
        ctrl_lay.addWidget(btn_flattop)

        ctrl_lay.addStretch(1)

        right_splitter = QSplitter(Qt.Orientation.Vertical)
        self.txt_calculators_res = QTextBrowser()
        right_splitter.addWidget(self.txt_calculators_res)

        lay.addWidget(ctrl_box, 1)
        lay.addWidget(right_splitter, 2)
        return w

    def _run_calculators(self) -> None:
        cid = self.combo_calc_id.currentData() or "C1"
        p1 = self.spin_calc_p1.value()
        p2 = self.spin_calc_p2.value()
        n_val = self.spin_calc_n.value()
        kwargs_map = {
            "C1": {"f_hz": p1, "fm_hz": p2, "N": n_val},
            "C2": {"tone_freqs_hz": [p1], "fm_hz": p2},
            "C3": {"frequencies": [p1, p2], "digital": False},
            "C4": {"ratio": p1},
            "C5": {"L": n_val, "fm_hz": p2, "window_kind": WindowKind.HAMMING},
            "C6": {"N": n_val, "k_peak": 250, "peak_mag": 110.0, "fm_hz": p2, "delta_k_first_null": 18.0},
            "C7": {"amplitude": p1, "L": n_val, "window_kind": WindowKind.RECTANGULAR},
            "C8": {"L1": n_val, "L2": n_val},
            "C9": {"x": [1.0, 2.0, 1.0], "n_x0": -1, "h": [1.0, 1.0], "n_h0": 0},
            "C10": {"alpha_p_db": 1.0, "alpha_a_db": 40.0},
            "C11": {"fp_hz": 3700.0, "fa_hz": 4000.0, "alpha_p_db": 1.0, "alpha_a_db": 60.0, "fm_hz": 16000.0},
            "C12": {"fp_hz": 3600.0, "fa_hz": 4000.0, "alpha_p_db": 1.0, "alpha_a_db": 40.0, "fm_hz": 16000.0},
            "C13": {"f_hz": 4000.0, "fm_hz": 16000.0},
            "C14": {"a": 0.5, "L": 10, "fm_hz": p2},
            "C15": {"f_band_hz": 4000.0, "fm_hz": 10000.0},
            "C16": {"channel_bandwidths_hz": [1000.0, 1000.0], "carrier_freqs_hz": [2000.0, 6000.0], "fm_hz": 20000.0},
            "C17": {"scheme": "FM", "message_bw_hz": 5000.0, "freq_dev_hz": 15000.0},
            "C18": {"bits": 8, "v_min": -1.0, "v_max": 1.0},
            "C19": {"fm_hz": p2, "L": 3, "M": 2},
            "C20": {"x_tx": [1.0, -1.0, 1.0, 0.0, 0.0], "y_rx": [0.0, 0.5, -0.5, 0.5, 0.0], "fm_hz": p2},
            "C21": {"midi_note": 69, "dtmf_key": "5"},
            "C22": {"samples": [1.0, -2.0, 3.0, -4.0]},
            "C23": {"tau_seconds": 10.0, "attenuation_ratio": 100.0},
            "C24": {"query": "fft"},
            "C25": {"b_s": [10.0], "a_s": [10.0, 1.0], "f_hz": 0.2},
        }
        try:
            res = self.svc.run_calculator(cid, **kwargs_map.get(cid, {}))
        except SignalsError as err:
            self.txt_calculators_res.setHtml(f"<p class='err'>Error en {html.escape(str(cid))}: {html.escape(err.message)}</p>")
            return

        steps_html = "".join(f"<li>{html.escape(s)}</li>" for s in res.steps)
        vals_html = "".join(f"<li><b>{html.escape(str(k))}:</b> {html.escape(str(v))}</li>" for k, v in res.values.items())
        warns_html = "".join(f"<p class='warn'>{html.escape(w)}</p>" for w in res.warnings)
        self.txt_calculators_res.setHtml(
            f"<h3>{html.escape(res.calc_id)} — {html.escape(res.title)}</h3>"
            f"<p class='ok'>Sello: {html.escape(res.seal)}</p>"
            f"{warns_html}"
            f"<h4>Resultados</h4><ul>{vals_html}</ul>"
            f"<h4>Pasos</h4><ol>{steps_html}</ol>"
        )

    def _run_analog_prototype_demo(self) -> None:
        fam = self.combo_analog_fam.currentData() or "butterworth"
        ord_arg = 4 if fam == "bessel" else None
        try:
            proto = self.svc.analog_filter_prototype(fam, 1000.0, 3000.0, 1.0, 30.0, order=ord_arg)
            real = self.svc.realize_analog_filter(proto, tecnologia="rc")
        except SignalsError as err:
            self.txt_calculators_res.setHtml(f"<p class='err'>Error analógico: {html.escape(err.message)}</p>")
            return
        stages_html = "".join(
            f"<li>Etapa {st.index}: {html.escape(st.topology)} ({html.escape(st.kind)}), "
            f"f₀ = {st.f0_hz:.2f} Hz, Q = {st.q if st.q is not None else '1er orden'}</li>"
            for st in real.stages
        )
        mna_cls = "ok" if real.mna_verified else "warn"
        self.txt_calculators_res.setHtml(
            f"<h3>Prototipo y Realización Analógica ({html.escape(proto.family)}, orden {proto.order})</h3>"
            f"<p class='{mna_cls}'>Verificación MNA (CircuitsLab): {'VERIFICADO' if real.mna_verified else 'REVISAR'}</p>"
            f"<p>Atenuación real: αp = {real.ap_real_db:.3f} dB, αa = {real.as_real_db:.2f} dB.</p>"
            f"<h4>Etapas activas ({len(real.stages)})</h4><ul>{stages_html}</ul>"
        )

    def _run_flattop_sonify_demo(self) -> None:
        try:
            ref = self.svc.window_reference(WindowKind.FLATTOP, 64, symmetric=True)
            son = self.svc.sonify_curve([0.0, 0.5, 1.0, 0.5, 0.0], duration_s=0.5, fm_hz=8000.0)
        except SignalsError as err:
            self.txt_calculators_res.setHtml(f"<p class='err'>Error flat-top/sonificación: {html.escape(err.message)}</p>")
            return
        self.txt_calculators_res.setHtml(
            f"<h3>Ventana Flat-top (L = 64) y Sonificación de Curva</h3>"
            f"<ul>"
            f"<li><b>Lóbulo lateral máximo:</b> {ref.sidelobe_db:.2f} dB</li>"
            f"<li><b>Ganancia coherente:</b> {ref.coherent_gain:.4f}</li>"
            f"<li><b>ENBW:</b> {ref.enbw:.3f} bins</li>"
            f"<li><b>Señal sonificada:</b> {len(son.values)} muestras a f_m = {son.fm:g} Hz</li>"
            f"</ul>"
        )
