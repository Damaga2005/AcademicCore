"""Pestana 17: sincronizacion, sensores y punto fijo."""

from __future__ import annotations
import cmath
import html
import math
import random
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
from academic_core.domain.signals.library import Tone
from academic_core.ui.plot_data_tables import attach_record
from academic_core.ui.signals_plots import (
    StemPlotWidget,
)


class SyncSensorsTabMixin:
    # ---------------------------------------------------------------------------
    # Tab 17: Sincronizacion, sensores y punto fijo
    # ---------------------------------------------------------------------------
    def _create_sync_sensors_tab(self) -> QWidget:
        w = QWidget()
        lay = QHBoxLayout(w)
        ctrl_box = QGroupBox("Parametros de sincronizacion y sensores")
        ctrl_lay = QVBoxLayout(ctrl_box)
        ctrl_lay.addWidget(QLabel("CFO (ciclos/muestra):"))
        self.spin_sync_cfo = QDoubleSpinBox()
        self.spin_sync_cfo.setRange(-0.05, 0.05)
        self.spin_sync_cfo.setSingleStep(0.001)
        self.spin_sync_cfo.setValue(0.01)
        ctrl_lay.addWidget(self.spin_sync_cfo)
        ctrl_lay.addWidget(QLabel("Angulo de llegada (grados):"))
        self.spin_sensor_angle = QDoubleSpinBox()
        self.spin_sensor_angle.setRange(-180.0, 180.0)
        self.spin_sensor_angle.setValue(35.0)
        ctrl_lay.addWidget(self.spin_sensor_angle)
        btn = QPushButton("Sincronizar, conformar haz y cuantizar")
        btn.setProperty("class", "primary")
        btn.clicked.connect(self._run_sync_sensors)
        ctrl_lay.addWidget(btn)
        ctrl_lay.addStretch(1)
        right = QSplitter(Qt.Orientation.Vertical)
        self.plot_sync = StemPlotWidget("Salida DAS del array (seno reconstruido)")
        self.txt_sync_res = QTextBrowser()
        right.addWidget(self.plot_sync)
        right.addWidget(self.txt_sync_res)
        right.setStretchFactor(0, 1)
        right.setStretchFactor(1, 1)
        lay.addWidget(ctrl_box, 1)
        lay.addWidget(right, 2)
        return w

    def _run_sync_sensors(self) -> None:
        try:
            cfo_true = self.spin_sync_cfo.value()
            angle_deg = self.spin_sensor_angle.value()
            rng = random.Random(6)
            tone = [cmath.exp(complex(0, 2 * math.pi * cfo_true * n + 0.5)) + complex(rng.gauss(0, 0.03), rng.gauss(0, 0.03)) for n in range(1024)]
            cfo_est = self.svc.estimate_cfo_kay(tone)
            pll = self.svc.simulate_pll(tone, initial_freq_norm=0.0, kp=0.08, ki=0.002)
            dt = 1.0 / 8000.0
            wave_speed = 343.0
            positions = [(0.0, 0.0), (0.5, 0.0), (0.0, 0.5), (0.5, 0.5)]
            ang = math.radians(angle_deg)
            # Estímulo: seno de 440 Hz muestreado por el motor a fs = 1/dt.
            sig = list(self.svc.sample_tones([Tone(1.0, 440.0, waveform="sin")], 1.0 / dt, 512).values)
            # Modelo de onda plana (retardos interpolados) en el motor, no en la UI.
            sensor_sigs = self.svc.apply_array_delays(sig, positions, ang, wave_speed, dt)
            y = self.svc.delay_and_sum_beamform(sensor_sigs, positions, ang, wave_speed, dt)
            self.plot_sync.set_discrete_series("DAS", list(range(256)), y[:256])
            attach_record(self.plot_sync, self.svc.experiment_record(  # SIG-GAP-05
                "sensor_array_processing.delay_and_sum_beamform", y, signals=sensor_sigs, positions=positions,
                angle_rad=ang, wave_speed=wave_speed, dt=dt))
            self.plot_sync.set_status(
                f"DAS, 4 sensores (cuadrado 0,5 m), c=343 m/s, fs 8000 Hz, θ={angle_deg:g}° · seno 440 Hz, 256 muestras")
            from academic_core.domain.signals.fixed_point_dsp import FixedPointFormat

            fmt = FixedPointFormat(16, 14)
            fir = self.svc.fixed_point_fir(sig, [0.25, -0.5, 0.75], fmt, fmt, fmt)
            self.txt_sync_res.setHtml(
                "<b>CFO</b> verdadero=" + html.escape(str(cfo_true)) + ", Kay=" + html.escape(f"{cfo_est:.5f}") + ", PLL final=" + html.escape(f"{pll.estimated_freq_norm[-1]:.5f}") + " (convergido=" + html.escape(str(pll.converged)) + ")<br/>"
                + "<b>Array</b> DAS a " + html.escape(str(angle_deg)) + " grados: salida en fase en la direccion del control.<br/>"
                + "<b>Punto fijo FIR 16 bits</b>: error maximo frente a flotante=" + html.escape(f"{fir.max_abs_error_vs_float:.2e}") + ", desbordamientos=" + html.escape(str(fir.overflow_count))
            )
        except Exception as exc:
            self.txt_sync_res.setHtml("<b>Error:</b> " + html.escape(str(exc)))

