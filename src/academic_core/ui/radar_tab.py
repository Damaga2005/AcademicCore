"""Pestana 5: radar y filtro adaptado."""

from __future__ import annotations
from typing import List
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
from academic_core.ui.workspace import Tabs
from academic_core.domain.signals.model import Axis, Signal, SignalKind
from academic_core.domain.signals.stft import compute_spectrogram
from academic_core.ui.xy_curve_plots import XYCurvePlotWidget
from academic_core.ui.signals_curve_specs import welch_psd_spec
from academic_core.ui.signals_plot_common import SPECTROGRAM_COLORMAPS
from academic_core.ui.signals_plots import (
    CorrelationRadarPlotWidget,
    SpectrogramPlotWidget,
)


class RadarTabMixin:
    # ---------------------------------------------------------------------------
    # Tab 5: Radar y Filtro Adaptado (Cross-Correlation + STFT Spectrogram)
    # ---------------------------------------------------------------------------
    def _create_radar_tab(self) -> QWidget:
        w = QWidget()
        lay = QHBoxLayout(w)

        ctrl_box = QGroupBox("Parámetros del Sistema Radar")
        ctrl_lay = QVBoxLayout(ctrl_box)

        ctrl_lay.addWidget(QLabel("Longitud del pulso transmitido s[n]:"))
        self.spin_pulse_len = QSpinBox()
        self.spin_pulse_len.setRange(4, 128)
        self.spin_pulse_len.setValue(16)
        ctrl_lay.addWidget(self.spin_pulse_len)

        ctrl_lay.addWidget(QLabel("Retardo de canal simulado (muestras D):"))
        self.spin_delay = QSpinBox()
        self.spin_delay.setRange(0, 200)
        self.spin_delay.setValue(35)
        ctrl_lay.addWidget(self.spin_delay)

        ctrl_lay.addWidget(QLabel("Frecuencia de muestreo fs (kHz):"))
        self.spin_radar_fs = QDoubleSpinBox()
        self.spin_radar_fs.setRange(1.0, 10000.0)
        self.spin_radar_fs.setValue(100.0)
        ctrl_lay.addWidget(self.spin_radar_fs)

        # §19.2 (SIG-GAP-01): colour-map alternatives for the spectrogram.
        ctrl_lay.addWidget(QLabel("Mapa de color del espectrograma:"))
        self.combo_spec_cmap = QComboBox()
        self.combo_spec_cmap.setAccessibleName("Mapa de color del espectrograma")
        for key, (label, _fn) in SPECTROGRAM_COLORMAPS.items():
            self.combo_spec_cmap.addItem(label, key)
        ctrl_lay.addWidget(self.combo_spec_cmap)

        btn_radar = QPushButton("Simular eco y detección de retardo")
        btn_radar.setProperty("class", "primary")
        btn_radar.clicked.connect(self._run_radar_detection)
        ctrl_lay.addWidget(btn_radar)
        ctrl_lay.addStretch(1)

        right_splitter = QSplitter(Qt.Orientation.Vertical)
        self.graph_tabs_radar = Tabs()

        self.plot_radar = CorrelationRadarPlotWidget("Correlación Cruzada Radar r_xy[τ] y Detección de Blanco")
        self.plot_spectrogram = SpectrogramPlotWidget("Espectrograma STFT del Eco Radar")
        self.graph_tabs_radar.addTab(self.plot_radar, "Correlación r_xy[τ]")
        self.graph_tabs_radar.addTab(self.plot_spectrogram, "Espectrograma STFT")
        self.combo_spec_cmap.currentIndexChanged.connect(
            lambda _i: self.plot_spectrogram.set_colormap(self.combo_spec_cmap.currentData())
        )
        # §19 (SIG-GAP-01): Welch PSD of the received echo.
        self.plot_radar_psd = XYCurvePlotWidget("PSD del eco recibido (Welch)")
        self.graph_tabs_radar.addTab(self.plot_radar_psd, "PSD Welch")
        # §19.3 (SIG-GAP-01): synchronised frequency axes (PSD f ↔ spectrogram f, both Hz).
        from academic_core.ui.plot_interaction import AxisLink

        self.radar_f_link = AxisLink()
        self.radar_f_link.add(self.plot_radar_psd, self.plot_radar_psd.set_x_view)
        self.radar_f_link.add(self.plot_spectrogram, self.plot_spectrogram.set_freq_view)
        self.plot_radar_psd.x_view_changed.connect(
            lambda r: self.radar_f_link.changed(self.plot_radar_psd, r))
        self.plot_spectrogram.f_view_changed.connect(
            lambda r: self.radar_f_link.changed(self.plot_spectrogram, r))

        self.txt_radar_res = QTextBrowser()
        right_splitter.addWidget(self.graph_tabs_radar)
        right_splitter.addWidget(self.txt_radar_res)
        right_splitter.setStretchFactor(0, 1)
        right_splitter.setStretchFactor(1, 1)

        lay.addWidget(ctrl_box, 1)
        lay.addWidget(right_splitter, 2)
        return w

    def _run_radar_detection(self) -> None:
        L_pulse = self.spin_pulse_len.value()
        D = self.spin_delay.value()
        fs_khz = self.spin_radar_fs.value()
        fs_hz = fs_khz * 1000.0

        s_vals = [1.0 if i % 2 == 0 else -1.0 for i in range(L_pulse)]
        alpha = 0.65

        tx = Signal(
            kind=SignalKind.DIGITAL,
            axis=Axis(origin=0.0, step=1.0 / fs_hz, count=L_pulse, unit="s"),
            values=tuple(s_vals),
            fm=fs_hz,
            name="tx_pulse",
        )

        rx_vals = [0.0] * D + [alpha * v for v in s_vals] + [0.0] * 20
        rx = Signal(
            kind=SignalKind.DIGITAL,
            axis=Axis(origin=0.0, step=1.0 / fs_hz, count=len(rx_vals), unit="s"),
            values=tuple(rx_vals),
            fm=fs_hz,
            name="rx_echo",
        )

        report = self.svc.estimate_radar(transmitted=tx, received=rx)

        html_out = [
            f"<h3>Detección Radar por Filtro Adaptado (fs = {fs_khz:.1f} kHz)</h3>",
            f"<p><b>Retardo detectado</b>: <b>{report.sample_delay} muestras</b><br>",
            f"<b>Tiempo de propagación de ida y vuelta (tau)</b>: {report.time_delay_seconds * 1e6:.2f} µs<br>",
            f"<b>Distancia al blanco (d = c · tau / 2)</b>: <b>{report.distance_meters:.2f} metros</b> ({report.distance_meters/1000.0:.3f} km)</p>",
            f"<p><b>Pico de correlación normalizado</b>: {report.correlation_peak:.4f}</p>",
            "<hr>",
            "<p><i>Principio: La correlación cruzada con el pulso transmitido concentra la energía en el instante exacto de llegada, maximizando la relación señal a ruido (SNR).</i></p>",
        ]
        self.txt_radar_res.setHtml("".join(html_out))

        tau_range = list(range(len(rx_vals)))
        r_xy: List[float] = []
        for tau in tau_range:
            corr_val = sum(
                rx_vals[tau + i] * s_vals[i]
                for i in range(len(s_vals))
                if tau + i < len(rx_vals)
            )
            r_xy.append(corr_val)

        th_val = 0.5 * max(r_xy) if r_xy else 1.0
        if hasattr(self, "plot_radar"):
            self.plot_radar.set_correlation(
                tau_samples=tau_range,
                corr_values=r_xy,
                peak_delay=report.sample_delay,
                threshold=th_val,
            )

        if hasattr(self, "plot_radar_psd"):
            seg = max(8, min(32, len(rx_vals) // 2))
            self.plot_radar_psd.set_spec(welch_psd_spec(self.svc.estimate_psd_welch(rx, segment_length=seg)))

        if hasattr(self, "plot_spectrogram"):
            spec_data = compute_spectrogram(rx, window_length=min(16, len(rx_vals)), hop_size=4)
            n_frames = len(spec_data.power_db_matrix)
            n_freqs = len(spec_data.freqs_hz)
            mat_f_t = [
                [spec_data.power_db_matrix[m][k] for m in range(n_frames)]
                for k in range(n_freqs)
            ]
            self.plot_spectrogram.set_spectrogram(
                times=spec_data.time_points_sec,
                freqs=spec_data.freqs_hz,
                matrix_db=mat_f_t,
                layout="freq_time",
            )

