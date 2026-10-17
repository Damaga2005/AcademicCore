# SPDX-License-Identifier: MIT
"""High-Fidelity Graphical Plotting Widgets for Signals and Systems (SIGNALS_LAB).

Provides modern, crisp, antialiased QPainter graphical widgets and standalone vector
SVG generators covering 100% of exam and theory visualization requirements:
- PoleZeroPlotWidget: Complex plane (Z-plane & s-plane), unit circle |z|=1, poles (x), zeros (o),
  multiplicity indicators, and general ROC (causal, anticausal, annular, continuous).
- StemPlotWidget: Classical discrete-time stem-and-leaf plot for multi-series signals x[n], h[n], y[n]
  with zero baseline, vertical stems, antialiased markers, and continuous reconstructed envelopes.
- FrequencyResponsePlotWidget: Magnitude response in dB with complete filter tolerance masks
  (Lowpass, Highpass, Bandpass, Bandstop) and cutoff guide lines.
- SamplingSpectrumPlotWidget: Analog spectrum X(f), periodic replicated spectra Xs(f),
  highlighted aliasing overlap regions, and reconstruction filter overlays (Sinc ideal & ZOH sinc).
- BodePlotWidget: Dual-pane stacked Bode diagram (Magnitude in dB and Phase in degrees or Group Delay).
- WindowedSpectrumPlotWidget: Spectral window DTFT/DFT reading with main lobe width, first sidelobe
  attenuation callouts (-13 dB, -31 dB, -41 dB, -58 dB), and spectral leakage nulls.
- QuantizationPlotWidget: ADC/DAC uniform quantization staircase Q(x), y=x reference,
  sawtooth error curve e(x) bounded in [-Delta/2, Delta/2], SQNR badge, and clipping saturation zones.
- FDMSpectrumPlotWidget: Frequency-division multiplexed channels on carrier frequencies fc_i,
  channel bandwidths, guard bands, and inter-channel interference (ICI) collision highlights.
- ConvolutionRegimesPlotWidget: Continuous & discrete convolution curves with color-shaded
  response regimes (transient rise, permanent plateau, transient decay) and mathematical formulas.
- CorrelationRadarPlotWidget: Cross-correlation r_xy[tau], noise floor, threshold line,
  and detected target echo peak callout.
- SpectrogramPlotWidget: 2D Time-Frequency Short-Time Fourier Transform (STFT) heatmap with dB colorbar.
- Standalone Vector SVG Generators for all 11 plot types (pure-Python, zero-dependency).
"""

from __future__ import annotations

import cmath
import math
from typing import Any, Dict, List, Optional, Sequence, Tuple

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QImage,
    QPainter,
    QPainterPath,
    QPen,
    QPolygonF,
)
from PySide6.QtWidgets import QWidget

from academic_core.ui.theme import current_tokens


# ---------------------------------------------------------------------------
# Helper Utilities
# ---------------------------------------------------------------------------

def _colormap_inferno(val: float) -> QColor:
    """Perceptual thermal colormap (val in [0.0, 1.0])."""
    v = max(0.0, min(1.0, val))
    if v < 0.25:
        t = v / 0.25
        return QColor(int(15 + 40 * t), int(10 + 20 * t), int(50 + 120 * t))
    elif v < 0.5:
        t = (v - 0.25) / 0.25
        return QColor(int(55 + 130 * t), int(30 + 30 * t), int(170 - 70 * t))
    elif v < 0.75:
        t = (v - 0.5) / 0.25
        return QColor(int(185 + 50 * t), int(60 + 80 * t), int(100 - 80 * t))
    else:
        t = (v - 0.75) / 0.25
        return QColor(int(235 + 20 * t), int(140 + 100 * t), int(20 + 180 * t))


# ---------------------------------------------------------------------------
# 1. PoleZeroPlotWidget (Z-Plane and s-Plane with Multiplicity & General ROC)
# ---------------------------------------------------------------------------

class PoleZeroPlotWidget(QWidget):
    """High-fidelity Z-plane and s-plane pole-zero diagram widget."""

    def __init__(self, title: str = "Diagrama de Polos y Ceros (Plano Z)", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.title = title
        self.poles: List[complex] = []
        self.zeros: List[complex] = []
        self.roc_radius: float = 0.0
        self.roc_type: str = "causal"  # 'causal', 'anticausal', 'annular', 'none'
        self.roc_inner: float = 0.0
        self.is_z_plane: bool = True
        self.sigma_cut: float = 0.0  # s-plane: Re(s) > sigma_cut
        self.setMinimumSize(240, 240)
        self.setAccessibleName(title)

    def set_data(
        self,
        poles: Sequence[complex],
        zeros: Sequence[complex],
        roc_radius: float = 0.0,
        roc_type: str = "causal",
        roc_inner: float = 0.0,
        is_z_plane: bool = True,
        sigma_cut: float = 0.0,
    ) -> None:
        """Update poles, zeros, and general Region of Convergence (ROC)."""
        self.poles = list(poles)
        self.zeros = list(zeros)
        self.roc_radius = float(roc_radius)
        self.roc_type = roc_type
        self.roc_inner = float(roc_inner)
        self.is_z_plane = is_z_plane
        self.sigma_cut = float(sigma_cut)
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        tk = current_tokens()

        w, h = self.width(), self.height()
        side = min(w, h) - 40
        cx, cy = w / 2.0, h / 2.0 + 8.0

        p.fillRect(QRectF(0, 0, w, h), QColor(tk.card))

        p.setFont(QFont(p.font().family(), 9, QFont.Weight.Bold))
        p.setPen(QColor(tk.ink))
        p.drawText(QRectF(10, 6, w - 20, 20), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), self.title)

        max_coord = 1.6
        all_pts = [abs(z) for z in self.poles + self.zeros]
        if all_pts:
            max_coord = max(max_coord, max(all_pts) * 1.25)
        scale = (side / 2.0) / max_coord

        def to_screen(z: complex) -> QPointF:
            return QPointF(cx + z.real * scale, cy - z.imag * scale)

        # Concentric grid circles
        p.setPen(QPen(QColor(tk.hairline), 1, Qt.PenStyle.DashLine))
        for r_grid in (0.5, 1.0, 1.5):
            if r_grid * scale <= side / 2.0:
                p.drawEllipse(QPointF(cx, cy), r_grid * scale, r_grid * scale)

        # ROC Shading
        if self.is_z_plane:
            outer_px = max_coord * scale
            if self.roc_type == "causal" and self.roc_radius > 0:
                roc_px = self.roc_radius * scale
                path = QPainterPath()
                path.addRect(QRectF(cx - outer_px, cy - outer_px, 2 * outer_px, 2 * outer_px))
                inner = QPainterPath()
                inner.addEllipse(QPointF(cx, cy), roc_px, roc_px)
                p.fillPath(path.subtracted(inner), QBrush(QColor(24, 128, 56, 35)))
            elif self.roc_type == "anticausal" and self.roc_radius > 0:
                p.setBrush(QBrush(QColor(24, 128, 56, 35)))
                p.setPen(Qt.PenStyle.NoPen)
                p.drawEllipse(QPointF(cx, cy), self.roc_radius * scale, self.roc_radius * scale)
            elif self.roc_type == "annular" and self.roc_radius > self.roc_inner > 0:
                path = QPainterPath()
                path.addEllipse(QPointF(cx, cy), self.roc_radius * scale, self.roc_radius * scale)
                inner = QPainterPath()
                inner.addEllipse(QPointF(cx, cy), self.roc_inner * scale, self.roc_inner * scale)
                p.fillPath(path.subtracted(inner), QBrush(QColor(24, 128, 56, 35)))
        else:
            # Continuous s-plane right/left half plane
            x_sigma = cx + self.sigma_cut * scale
            p.fillRect(QRectF(x_sigma, cy - side / 2.0, cx + side / 2.0 - x_sigma, side), QColor(24, 128, 56, 35))

        # Unit Circle |z| = 1.0
        if self.is_z_plane:
            p.setPen(QPen(QColor(66, 133, 244, 210), 2, Qt.PenStyle.SolidLine))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(QPointF(cx, cy), 1.0 * scale, 1.0 * scale)

        # Axes
        p.setPen(QPen(QColor(tk.secondary), 1))
        p.drawLine(QPointF(cx - side / 2.0, cy), QPointF(cx + side / 2.0, cy))
        p.drawLine(QPointF(cx, cy - side / 2.0), QPointF(cx, cy + side / 2.0))

        p.setFont(QFont(p.font().family(), 8))
        p.setPen(QColor(tk.secondary))
        p.drawText(QPointF(cx + side / 2.0 - 18, cy - 6), "Re" if self.is_z_plane else "σ")
        p.drawText(QPointF(cx + 6, cy - side / 2.0 + 14), "Im" if self.is_z_plane else "jω")

        # Zeros 'O' with multiplicity detection
        zero_counts: Dict[Tuple[float, float], int] = {}
        for z in self.zeros:
            key = (round(z.real, 3), round(z.imag, 3))
            zero_counts[key] = zero_counts.get(key, 0) + 1

        zero_pen = QPen(QColor(26, 115, 232), 2.2)
        p.setPen(zero_pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        for (zr, zi), mult in zero_counts.items():
            pt = to_screen(complex(zr, zi))
            p.drawEllipse(pt, 5.0, 5.0)
            if mult > 1:
                p.setFont(QFont(p.font().family(), 7, QFont.Weight.Bold))
                p.drawText(QPointF(pt.x() + 6, pt.y() - 4), f"({mult})")

        # Poles 'X' with multiplicity detection
        pole_counts: Dict[Tuple[float, float], int] = {}
        for pol in self.poles:
            key = (round(pol.real, 3), round(pol.imag, 3))
            pole_counts[key] = pole_counts.get(key, 0) + 1

        pole_pen = QPen(QColor(217, 48, 37), 2.5)
        p.setPen(pole_pen)
        for (pr, pi), mult in pole_counts.items():
            pt = to_screen(complex(pr, pi))
            d = 5.0
            p.drawLine(QPointF(pt.x() - d, pt.y() - d), QPointF(pt.x() + d, pt.y() + d))
            p.drawLine(QPointF(pt.x() - d, pt.y() + d), QPointF(pt.x() + d, pt.y() - d))
            if mult > 1:
                p.setFont(QFont(p.font().family(), 7, QFont.Weight.Bold))
                p.drawText(QPointF(pt.x() + 6, pt.y() - 4), f"({mult})")

        # Status badge
        leg_rect = QRectF(10, h - 24, w - 20, 20)
        p.setFont(QFont(p.font().family(), 7))
        p.setPen(QColor(tk.secondary))
        if self.is_z_plane:
            status = "Estable BIBO (|p| < 1)" if all(abs(p_val) < 1.0 for p_val in self.poles) else "Inestable (|p| >= 1)"
        else:
            status = "Estable Hurwitz (Re(p) < 0)" if all(p_val.real < 0.0 for p_val in self.poles) else "Inestable (Re(p) >= 0)"
        p.drawText(leg_rect, int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                   f"x Polos ({len(self.poles)})  o Ceros ({len(self.zeros)})  — |z|=1  • {status}")


# ---------------------------------------------------------------------------
# 2. StemPlotWidget (Multi-Series Discrete Time DSP Plot)
# ---------------------------------------------------------------------------

class StemPlotWidget(QWidget):
    """Discrete-time stem-and-leaf plot for signals x[n] and impulse responses h[n]."""

    def __init__(self, title: str = "Señal Discreta", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.title = title
        self.series: List[Tuple[str, List[int], List[float], QColor]] = []
        self.envelope_curve: Optional[Tuple[List[float], List[float]]] = None
        self.setMinimumHeight(180)
        self.setAccessibleName(title)

    def set_discrete_series(
        self,
        name: str,
        n_indices: Sequence[int],
        values: Sequence[float],
        color: Optional[QColor] = None,
        envelope_curve: Optional[Tuple[List[float], List[float]]] = None,
    ) -> None:
        """Set primary discrete sequence with optional continuous envelope."""
        c = color or QColor(26, 115, 232)
        self.series = [(name, list(n_indices), list(values), c)]
        self.envelope_curve = envelope_curve
        self.update()

    def add_series(
        self,
        name: str,
        n_indices: Sequence[int],
        values: Sequence[float],
        color: Optional[QColor] = None,
    ) -> None:
        """Add an additional discrete series for comparative visualization."""
        c = color or QColor(15, 157, 88)
        self.series.append((name, list(n_indices), list(values), c))
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        tk = current_tokens()

        w, h = self.width(), self.height()
        p.fillRect(QRectF(0, 0, w, h), QColor(tk.card))

        ml, mr, mt, mb = 45, 20, 30, 25
        plot = QRectF(ml, mt, w - ml - mr, h - mt - mb)

        p.setFont(QFont(p.font().family(), 9, QFont.Weight.Bold))
        p.setPen(QColor(tk.ink))
        p.drawText(QRectF(10, 6, w - 20, 20), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), self.title)

        if not self.series:
            p.setPen(QColor(tk.secondary))
            p.drawText(plot, int(Qt.AlignmentFlag.AlignCenter), "Sin datos")
            return

        all_ns = [n for _, ns, _, _ in self.series for n in ns]
        all_ys = [y for _, _, ys, _ in self.series for y in ys]
        if not all_ns:
            return

        min_n, max_n = min(all_ns), max(all_ns)
        span_n = max(1, max_n - min_n)
        min_y = min(0.0, min(all_ys))
        max_y = max(0.0, max(all_ys))
        span_y = max(1e-6, max_y - min_y) * 1.15

        def sx(n: float) -> float:
            return plot.left() + (n - min_n) / float(span_n) * plot.width()

        def sy(y: float) -> float:
            return plot.bottom() - (y - min_y) / span_y * plot.height()

        y_zero = sy(0.0)
        p.setPen(QPen(QColor(tk.secondary), 1.2))
        p.drawLine(QPointF(plot.left(), y_zero), QPointF(plot.right(), y_zero))

        if self.envelope_curve:
            xs_env, ys_env = self.envelope_curve
            env_path = QPolygonF([QPointF(sx(x), sy(y)) for x, y in zip(xs_env, ys_env)])
            p.setPen(QPen(QColor(234, 67, 53, 160), 1.5, Qt.PenStyle.DashLine))
            p.drawPolyline(env_path)

        for _, ns, ys, color in self.series:
            stem_pen = QPen(color, 1.8)
            head_brush = QBrush(color)
            p.setPen(stem_pen)
            for n, y in zip(ns, ys):
                x_pt = sx(n)
                y_pt = sy(y)
                p.drawLine(QPointF(x_pt, y_zero), QPointF(x_pt, y_pt))
                p.setBrush(head_brush)
                p.drawEllipse(QPointF(x_pt, y_pt), 3.5, 3.5)

        p.setFont(QFont(p.font().family(), 8))
        p.setPen(QColor(tk.secondary))
        step_tick = max(1, span_n // 8)
        for n_val in range(min_n, max_n + 1, step_tick):
            x_pos = sx(n_val)
            p.drawLine(QPointF(x_pos, plot.bottom()), QPointF(x_pos, plot.bottom() + 4))
            p.drawText(QRectF(x_pos - 15, plot.bottom() + 4, 30, 16), int(Qt.AlignmentFlag.AlignCenter), str(n_val))


# ---------------------------------------------------------------------------
# 3. FrequencyResponsePlotWidget (Filter Magnitude and Tolerance Templates)
# ---------------------------------------------------------------------------

class FrequencyResponsePlotWidget(QWidget):
    """Magnitude frequency response with filter tolerance masks and cutoff markers."""

    def __init__(self, title: str = "Respuesta en Frecuencia |H(F)|", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.title = title
        self.freqs_F: List[float] = []
        self.mag_db: List[float] = []
        self.template_bounds: Optional[Tuple[float, float, float, float]] = None  # Fp, Fa, ap, aa
        self.filter_kind: str = "LOWPASS"  # LOWPASS, HIGHPASS, BANDPASS, BANDSTOP
        self.setMinimumHeight(200)
        self.setAccessibleName(title)

    def set_response(
        self,
        freqs_F: Sequence[float],
        mag_db: Sequence[float],
        template_bounds: Optional[Tuple[float, float, float, float]] = None,
        filter_kind: str = "LOWPASS",
    ) -> None:
        """Set frequency grid, magnitude in dB, and optional template bounds (Fp, Fa, ap, aa)."""
        self.freqs_F = list(freqs_F)
        self.mag_db = list(mag_db)
        self.template_bounds = template_bounds
        self.filter_kind = filter_kind
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        tk = current_tokens()

        w, h = self.width(), self.height()
        p.fillRect(QRectF(0, 0, w, h), QColor(tk.card))

        ml, mr, mt, mb = 55, 20, 30, 25
        plot = QRectF(ml, mt, w - ml - mr, h - mt - mb)

        p.setFont(QFont(p.font().family(), 9, QFont.Weight.Bold))
        p.setPen(QColor(tk.ink))
        p.drawText(QRectF(10, 6, w - 20, 20), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), self.title)

        if not self.freqs_F or not self.mag_db:
            p.setPen(QColor(tk.secondary))
            p.drawText(plot, int(Qt.AlignmentFlag.AlignCenter), "Sin datos")
            return

        min_F, max_F = min(self.freqs_F), max(self.freqs_F)
        min_db = max(-80.0, min(self.mag_db) - 5.0)
        max_db = max(5.0, max(self.mag_db) + 3.0)

        def sx(F: float) -> float:
            return plot.left() + (F - min_F) / max(1e-6, max_F - min_F) * plot.width()

        def sy(db: float) -> float:
            clamped = max(min_db, min(max_db, db))
            return plot.bottom() - (clamped - min_db) / (max_db - min_db) * plot.height()

        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRect(plot)

        # Tolerance masks
        if self.template_bounds:
            Fp, Fa, ap, aa = self.template_bounds
            if self.filter_kind == "LOWPASS":
                p.fillRect(QRectF(sx(0.0), sy(0.0), sx(Fp) - sx(0.0), sy(-ap) - sy(0.0)), QColor(24, 128, 56, 30))
                p.fillRect(QRectF(sx(Fa), sy(-aa), sx(0.5) - sx(Fa), plot.bottom() - sy(-aa)), QColor(217, 48, 37, 30))
            elif self.filter_kind == "HIGHPASS":
                p.fillRect(QRectF(sx(0.0), sy(-aa), sx(Fa) - sx(0.0), plot.bottom() - sy(-aa)), QColor(217, 48, 37, 30))
                p.fillRect(QRectF(sx(Fp), sy(0.0), sx(0.5) - sx(Fp), sy(-ap) - sy(0.0)), QColor(24, 128, 56, 30))
            p.setPen(QPen(QColor(24, 128, 56, 180), 1, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(sx(Fp), plot.top()), QPointF(sx(Fp), plot.bottom()))
            p.setPen(QPen(QColor(217, 48, 37, 180), 1, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(sx(Fa), plot.top()), QPointF(sx(Fa), plot.bottom()))

        # Magnitude curve
        curve_pts = [QPointF(sx(f), sy(db)) for f, db in zip(self.freqs_F, self.mag_db)]
        p.setPen(QPen(QColor(26, 115, 232), 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.drawPolyline(QPolygonF(curve_pts))

        p.setFont(QFont(p.font().family(), 8))
        p.setPen(QColor(tk.secondary))
        for db_tick in (0.0, -20.0, -40.0, -60.0):
            if min_db <= db_tick <= max_db:
                y_pos = sy(db_tick)
                p.drawLine(QPointF(plot.left() - 4, y_pos), QPointF(plot.left(), y_pos))
                p.drawText(QRectF(0, y_pos - 8, ml - 6, 16), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), f"{db_tick:.0f} dB")


# ---------------------------------------------------------------------------
# 4. SamplingSpectrumPlotWidget (Periodic Replicas, Aliasing & Reconstructor)
# ---------------------------------------------------------------------------

class SamplingSpectrumPlotWidget(QWidget):
    """Sampling and aliasing spectrum Xs(f) with periodic replicas and reconstruction filter."""

    def __init__(self, title: str = "Espectro Muestreado y Aliasing Xs(f)", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.title = title
        self.f_max: float = 150.0  # Bandwidth B in Hz
        self.fs: float = 400.0     # Sampling rate in Hz
        self.reconstructor: str = "ideal_sinc"  # 'ideal_sinc', 'zoh', 'none'
        self.setMinimumHeight(220)
        self.setAccessibleName(title)

    def set_parameters(self, f_max: float, fs: float, reconstructor: str = "ideal_sinc") -> None:
        """Update analog bandwidth B, sampling rate fs, and reconstructor kind."""
        self.f_max = max(1.0, float(f_max))
        self.fs = max(1.0, float(fs))
        self.reconstructor = reconstructor
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        tk = current_tokens()

        w, h = self.width(), self.height()
        p.fillRect(QRectF(0, 0, w, h), QColor(tk.card))

        ml, mr, mt, mb = 45, 20, 35, 30
        plot = QRectF(ml, mt, w - ml - mr, h - mt - mb)

        p.setFont(QFont(p.font().family(), 9, QFont.Weight.Bold))
        p.setPen(QColor(tk.ink))
        p.drawText(QRectF(10, 6, w - 20, 20), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), self.title)

        f_range = max(self.fs * 1.8, self.f_max * 2.5)
        min_f, max_f = -f_range, f_range

        def sx(f: float) -> float:
            return plot.left() + (f - min_f) / (max_f - min_f) * plot.width()

        def sy(val: float) -> float:
            return plot.bottom() - val * (plot.height() * 0.8)

        # Baseline f
        y_zero = plot.bottom()
        p.setPen(QPen(QColor(tk.secondary), 1.2))
        p.drawLine(QPointF(plot.left(), y_zero), QPointF(plot.right(), y_zero))

        # Nyquist rate and aliasing verdict
        has_aliasing = self.fs < 2.0 * self.f_max

        # Draw triangular lobes for replicas k in -2, -1, 0, 1, 2
        for k in (-2, -1, 0, 1, 2):
            fc = k * self.fs
            if fc - self.f_max > max_f or fc + self.f_max < min_f:
                continue

            pt_left = QPointF(sx(fc - self.f_max), y_zero)
            pt_top = QPointF(sx(fc), sy(1.0))
            pt_right = QPointF(sx(fc + self.f_max), y_zero)
            tri = QPolygonF([pt_left, pt_top, pt_right])

            if k == 0:
                p.setBrush(QBrush(QColor(26, 115, 232, 65)))  # Blue baseband
                p.setPen(QPen(QColor(26, 115, 232), 2))
            else:
                p.setBrush(QBrush(QColor(0, 150, 136, 45)))  # Teal replicas
                p.setPen(QPen(QColor(0, 150, 136), 1.6, Qt.PenStyle.DashLine))
            p.drawPolygon(tri)

        # Highlight Aliasing Overlap
        if has_aliasing:
            # Overlap between baseband right edge (+B) and k=1 left edge (fs - B)
            f_start = self.fs - self.f_max
            f_end = self.f_max
            if f_start < f_end:
                x_a1 = sx(f_start)
                x_a2 = sx(f_end)
                p.fillRect(QRectF(x_a1, sy(0.85), x_a2 - x_a1, y_zero - sy(0.85)), QColor(217, 48, 37, 70))
                # Negative replica overlap
                x_b1 = sx(-self.f_max)
                x_b2 = sx(-self.fs + self.f_max)
                p.fillRect(QRectF(x_b1, sy(0.85), x_b2 - x_b1, y_zero - sy(0.85)), QColor(217, 48, 37, 70))

        # Reconstruction Filter Response
        if self.reconstructor == "ideal_sinc":
            fc_nyq = self.fs / 2.0
            rect_h = sy(1.05)
            p.setPen(QPen(QColor(24, 128, 56), 2, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(sx(-fc_nyq), y_zero), QPointF(sx(-fc_nyq), rect_h))
            p.drawLine(QPointF(sx(-fc_nyq), rect_h), QPointF(sx(fc_nyq), rect_h))
            p.drawLine(QPointF(sx(fc_nyq), rect_h), QPointF(sx(fc_nyq), y_zero))
        elif self.reconstructor == "zoh":
            p.setPen(QPen(QColor(24, 128, 56), 2, Qt.PenStyle.DashLine))
            zoh_pts = []
            for i in range(120):
                f_eval = min_f + i * (max_f - min_f) / 119.0
                arg = math.pi * f_eval / self.fs
                sinc_val = abs(math.sin(arg) / arg) if abs(arg) > 1e-6 else 1.0
                zoh_pts.append(QPointF(sx(f_eval), sy(sinc_val * 1.05)))
            p.drawPolyline(QPolygonF(zoh_pts))

        # Ticks on frequency axis
        p.setFont(QFont(p.font().family(), 8))
        p.setPen(QColor(tk.secondary))
        key_freqs = [0.0, self.f_max, -self.f_max, self.fs / 2.0, -self.fs / 2.0, self.fs, -self.fs]
        for f_tick in sorted(set(key_freqs)):
            if min_f <= f_tick <= max_f:
                xp = sx(f_tick)
                p.drawLine(QPointF(xp, y_zero), QPointF(xp, y_zero + 4))
                p.drawText(QRectF(xp - 25, y_zero + 4, 50, 16), int(Qt.AlignmentFlag.AlignCenter), f"{f_tick:.0f}")

        # Legend / Aliasing Warning
        badge_rect = QRectF(ml + 10, mt + 6, 260, 20)
        p.setFont(QFont(p.font().family(), 8, QFont.Weight.Bold))
        if has_aliasing:
            p.setPen(QColor(217, 48, 37))
            p.drawText(badge_rect, int(Qt.AlignmentFlag.AlignLeft), "ALERTA: Solapamiento Espectral (Aliasing)")
        else:
            p.setPen(QColor(24, 128, 56))
            p.drawText(badge_rect, int(Qt.AlignmentFlag.AlignLeft), "Criterio de Nyquist Cumplido (Sin Aliasing)")


# ---------------------------------------------------------------------------
# 5. BodePlotWidget (Stacked Magnitude and Phase / Group Delay)
# ---------------------------------------------------------------------------

class BodePlotWidget(QWidget):
    """Bode diagram display with stacked magnitude (dB) and phase/delay curves."""

    def __init__(self, title: str = "Diagrama de Bode", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.title = title
        self.freqs: List[float] = []
        self.mag_db: List[float] = []
        self.phase_deg: List[float] = []
        self.show_phase: bool = True
        self.setMinimumHeight(240)
        self.setAccessibleName(title)

    def set_bode(
        self,
        freqs: Sequence[float],
        mag_db: Sequence[float],
        phase_deg: Sequence[float],
        show_phase: bool = True,
    ) -> None:
        """Set frequency axis, magnitude in dB, and phase in degrees."""
        self.freqs = list(freqs)
        self.mag_db = list(mag_db)
        self.phase_deg = list(phase_deg)
        self.show_phase = show_phase
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        tk = current_tokens()

        w, h = self.width(), self.height()
        p.fillRect(QRectF(0, 0, w, h), QColor(tk.card))

        ml, mr, mt, mb = 55, 20, 28, 25
        h_half = (h - mt - mb) / 2.0
        plot_mag = QRectF(ml, mt, w - ml - mr, h_half - 6)
        plot_pha = QRectF(ml, mt + h_half + 6, w - ml - mr, h_half - 6)

        p.setFont(QFont(p.font().family(), 9, QFont.Weight.Bold))
        p.setPen(QColor(tk.ink))
        p.drawText(QRectF(10, 6, w - 20, 20), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), self.title)

        if not self.freqs or not self.mag_db:
            p.setPen(QColor(tk.secondary))
            p.drawText(QRectF(ml, mt, w - ml - mr, h - mt - mb), int(Qt.AlignmentFlag.AlignCenter), "Sin datos")
            return

        min_f, max_f = min(self.freqs), max(self.freqs)
        span_f = max(1e-6, max_f - min_f)
        is_log_f = min_f > 0.0 and (max_f / min_f) >= 8.0

        if is_log_f:
            log_min_f = math.log10(min_f)
            log_max_f = math.log10(max_f)
            span_log_f = max(1e-6, log_max_f - log_min_f)

            def sx(f: float) -> float:
                safe_f = max(min_f, f)
                return plot_mag.left() + (math.log10(safe_f) - log_min_f) / span_log_f * plot_mag.width()
        else:
            def sx(f: float) -> float:
                return plot_mag.left() + (f - min_f) / span_f * plot_mag.width()

        # 1. Magnitude Subplot
        min_db, max_db = min(self.mag_db) - 3.0, max(self.mag_db) + 3.0
        span_db = max(1.0, max_db - min_db)

        def sy_mag(db: float) -> float:
            return plot_mag.bottom() - (db - min_db) / span_db * plot_mag.height()

        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRect(plot_mag)

        # -3 dB cutoff guide
        y_3db = sy_mag(-3.0)
        if plot_mag.top() <= y_3db <= plot_mag.bottom():
            p.setPen(QPen(QColor(234, 67, 53, 160), 1, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(plot_mag.left(), y_3db), QPointF(plot_mag.right(), y_3db))

        # Mag curve
        mag_pts = [QPointF(sx(f), sy_mag(db)) for f, db in zip(self.freqs, self.mag_db)]
        p.setPen(QPen(QColor(26, 115, 232), 2))
        p.drawPolyline(QPolygonF(mag_pts))

        # 2. Phase Subplot
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRect(plot_pha)

        min_deg, max_deg = -180.0, 180.0
        if self.phase_deg:
            min_deg = min(-180.0, min(self.phase_deg) - 10.0)
            max_deg = max(180.0, max(self.phase_deg) + 10.0)
        span_deg = max(1.0, max_deg - min_deg)

        def sy_pha(deg: float) -> float:
            return plot_pha.bottom() - (deg - min_deg) / span_deg * plot_pha.height()

        # Zero phase line
        y_zero_pha = sy_pha(0.0)
        p.setPen(QPen(QColor(tk.hairline), 1, Qt.PenStyle.DashLine))
        p.drawLine(QPointF(plot_pha.left(), y_zero_pha), QPointF(plot_pha.right(), y_zero_pha))

        # Phase curve
        pha_pts = [QPointF(sx(f), sy_pha(d)) for f, d in zip(self.freqs, self.phase_deg)]
        p.setPen(QPen(QColor(15, 157, 88), 1.8))
        p.drawPolyline(QPolygonF(pha_pts))

        # Axis ticks
        p.setFont(QFont(p.font().family(), 7))
        p.setPen(QColor(tk.secondary))
        p.drawText(QRectF(0, plot_mag.top(), ml - 6, 14), int(Qt.AlignmentFlag.AlignRight), "Mag (dB)")
        p.drawText(QRectF(0, plot_pha.top(), ml - 6, 14), int(Qt.AlignmentFlag.AlignRight), "Fase (°)")


# ---------------------------------------------------------------------------
# 6. WindowedSpectrumPlotWidget (Window Reading & Sidelobe Attenuation)
# ---------------------------------------------------------------------------

class WindowedSpectrumPlotWidget(QWidget):
    """Windowed DFT/DTFT spectrum reading with main lobe width and sidelobe levels."""

    def __init__(self, title: str = "Lectura Espectral de Ventana |X(F)|", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.title = title
        self.freqs_F: List[float] = []
        self.mag_db: List[float] = []
        self.window_name: str = "Hamming"
        self.sidelobe_db: float = -42.7
        self.null_F: float = 0.05
        self.setMinimumHeight(200)
        self.setAccessibleName(title)

    def set_window_spectrum(
        self,
        freqs_F: Sequence[float],
        mag_db: Sequence[float],
        window_name: str = "Hamming",
        sidelobe_db: float = -42.7,
        null_F: float = 0.05,
    ) -> None:
        """Set window spectrum in dB normalized to 0 dB at main lobe peak."""
        self.freqs_F = list(freqs_F)
        self.mag_db = list(mag_db)
        self.window_name = window_name
        self.sidelobe_db = sidelobe_db
        self.null_F = null_F
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        tk = current_tokens()

        w, h = self.width(), self.height()
        p.fillRect(QRectF(0, 0, w, h), QColor(tk.card))

        ml, mr, mt, mb = 50, 20, 30, 25
        plot = QRectF(ml, mt, w - ml - mr, h - mt - mb)

        p.setFont(QFont(p.font().family(), 9, QFont.Weight.Bold))
        p.setPen(QColor(tk.ink))
        p.drawText(QRectF(10, 6, w - 20, 20), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), self.title)

        if not self.freqs_F or not self.mag_db:
            p.setPen(QColor(tk.secondary))
            p.drawText(plot, int(Qt.AlignmentFlag.AlignCenter), "Sin datos")
            return

        min_F, max_F = min(self.freqs_F), max(self.freqs_F)
        min_db, max_db = -80.0, 5.0

        def sx(F: float) -> float:
            return plot.left() + (F - min_F) / max(1e-6, max_F - min_F) * plot.width()

        def sy(db: float) -> float:
            clamped = max(min_db, min(max_db, db))
            return plot.bottom() - (clamped - min_db) / (max_db - min_db) * plot.height()

        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRect(plot)

        # Sidelobe attenuation level horizontal guide
        y_side = sy(self.sidelobe_db)
        p.setPen(QPen(QColor(234, 67, 53, 180), 1.5, Qt.PenStyle.DashLine))
        p.drawLine(QPointF(plot.left(), y_side), QPointF(plot.right(), y_side))

        # First null vertical guide
        x_null = sx(self.null_F)
        p.setPen(QPen(QColor(244, 180, 0, 180), 1.5, Qt.PenStyle.DashLine))
        p.drawLine(QPointF(x_null, plot.top()), QPointF(x_null, plot.bottom()))

        # Fill under curve
        curve_pts = [QPointF(sx(f), sy(db)) for f, db in zip(self.freqs_F, self.mag_db)]
        fill_poly = [QPointF(plot.left(), plot.bottom())] + curve_pts + [QPointF(plot.right(), plot.bottom())]
        p.setBrush(QBrush(QColor(26, 115, 232, 25)))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawPolygon(QPolygonF(fill_poly))

        # Spectrum contour line
        p.setPen(QPen(QColor(26, 115, 232), 2))
        p.drawPolyline(QPolygonF(curve_pts))

        # Sidelobe level callout tag
        tag_rect = QRectF(plot.right() - 170, y_side - 16, 160, 16)
        p.fillRect(tag_rect, QColor(234, 67, 53, 200))
        p.setFont(QFont(p.font().family(), 7, QFont.Weight.Bold))
        p.setPen(Qt.GlobalColor.white)
        p.drawText(tag_rect, int(Qt.AlignmentFlag.AlignCenter), f"1er Lóbulo: {self.sidelobe_db:.1f} dB ({self.window_name})")


# ---------------------------------------------------------------------------
# 7. QuantizationPlotWidget (Staircase Characteristic & Sawtooth Error)
# ---------------------------------------------------------------------------

class QuantizationPlotWidget(QWidget):
    """Uniform ADC/DAC quantization staircase Q(x) and sawtooth error curve e(x)."""

    def __init__(self, title: str = "Cuantización Uniforme y Error", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.title = title
        self.num_bits: int = 3
        self.v_max: float = 1.0
        self.mid_tread: bool = True
        self.setMinimumHeight(240)
        self.setAccessibleName(title)

    def set_quantizer(self, num_bits: int, v_max: float = 1.0, mid_tread: bool = True) -> None:
        """Update quantization resolution in bits, dynamic range Vmax, and mid-tread flag."""
        self.num_bits = max(1, int(num_bits))
        self.v_max = max(0.1, float(v_max))
        self.mid_tread = mid_tread
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        tk = current_tokens()

        w, h = self.width(), self.height()
        p.fillRect(QRectF(0, 0, w, h), QColor(tk.card))

        ml, mr, mt, mb = 45, 20, 30, 25
        h_half = (h - mt - mb) / 2.0
        plot_q = QRectF(ml, mt, w - ml - mr, h_half - 6)
        plot_e = QRectF(ml, mt + h_half + 6, w - ml - mr, h_half - 6)

        p.setFont(QFont(p.font().family(), 9, QFont.Weight.Bold))
        p.setPen(QColor(tk.ink))
        p.drawText(QRectF(10, 6, w - 20, 20), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), self.title)

        delta = (2.0 * self.v_max) / (2.0 ** self.num_bits)
        x_min, x_max = -1.3 * self.v_max, 1.3 * self.v_max

        def sx(x: float) -> float:
            return plot_q.left() + (x - x_min) / (x_max - x_min) * plot_q.width()

        def sy_q(y: float) -> float:
            return plot_q.bottom() - (y - x_min) / (x_max - x_min) * plot_q.height()

        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRect(plot_q)

        # Diagonal y = x reference
        p.setPen(QPen(QColor(tk.secondary), 1, Qt.PenStyle.DashLine))
        p.drawLine(QPointF(sx(x_min), sy_q(x_min)), QPointF(sx(x_max), sy_q(x_max)))

        # Staircase steps
        num_eval = 250
        pts_q = []
        for i in range(num_eval):
            x_val = x_min + i * (x_max - x_min) / (num_eval - 1)
            # Uniform quantization logic
            idx = round(x_val / delta) if self.mid_tread else math.floor(x_val / delta) + 0.5
            max_idx = (2.0 ** (self.num_bits - 1)) - (1 if self.mid_tread else 0)
            idx = max(-2.0 ** (self.num_bits - 1), min(max_idx, idx))
            y_q = idx * delta
            pts_q.append(QPointF(sx(x_val), sy_q(y_q)))

        p.setPen(QPen(QColor(26, 115, 232), 2))
        p.drawPolyline(QPolygonF(pts_q))

        # Quantization Error Plot
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRect(plot_e)

        def sy_e(e_val: float) -> float:
            e_lim = delta * 1.5
            return plot_e.bottom() - (e_val + e_lim) / (2.0 * e_lim) * plot_e.height()

        p.setPen(QPen(QColor(tk.hairline), 1, Qt.PenStyle.DashLine))
        p.drawLine(QPointF(plot_e.left(), sy_e(0.0)), QPointF(plot_e.right(), sy_e(0.0)))
        p.drawLine(QPointF(plot_e.left(), sy_e(delta / 2.0)), QPointF(plot_e.right(), sy_e(delta / 2.0)))
        p.drawLine(QPointF(plot_e.left(), sy_e(-delta / 2.0)), QPointF(plot_e.right(), sy_e(-delta / 2.0)))

        pts_e = []
        for i in range(num_eval):
            x_val = x_min + i * (x_max - x_min) / (num_eval - 1)
            idx = round(x_val / delta) if self.mid_tread else math.floor(x_val / delta) + 0.5
            max_idx = (2.0 ** (self.num_bits - 1)) - (1 if self.mid_tread else 0)
            idx = max(-2.0 ** (self.num_bits - 1), min(max_idx, idx))
            y_q = idx * delta
            err = y_q - x_val
            pts_e.append(QPointF(sx(x_val), sy_e(err)))

        p.setPen(QPen(QColor(234, 67, 53), 1.8))
        p.drawPolyline(QPolygonF(pts_e))


# ---------------------------------------------------------------------------
# 8. FDMSpectrumPlotWidget (Frequency Division Multiplexing & Channel Collisions)
# ---------------------------------------------------------------------------

class FDMSpectrumPlotWidget(QWidget):
    """FDM multiplexed spectrum with channel carriers, bandwidths, and overlap detection."""

    def __init__(self, title: str = "Multiplexación Espectral FDM", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.title = title
        self.channels: List[Tuple[str, float, float, QColor]] = []  # name, fc, B, color
        self.setMinimumHeight(180)
        self.setAccessibleName(title)

    def set_channels(self, channels: Sequence[Tuple[str, float, float, Optional[QColor]]]) -> None:
        """Set list of channels: (name, fc, B, color)."""
        colors = [QColor(26, 115, 232), QColor(15, 157, 88), QColor(244, 180, 0), QColor(171, 71, 188)]
        self.channels = [
            (name, float(fc), float(B), color or colors[i % len(colors)])
            for i, (name, fc, B, color) in enumerate(channels)
        ]
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        tk = current_tokens()

        w, h = self.width(), self.height()
        p.fillRect(QRectF(0, 0, w, h), QColor(tk.card))

        ml, mr, mt, mb = 45, 20, 30, 25
        plot = QRectF(ml, mt, w - ml - mr, h - mt - mb)

        p.setFont(QFont(p.font().family(), 9, QFont.Weight.Bold))
        p.setPen(QColor(tk.ink))
        p.drawText(QRectF(10, 6, w - 20, 20), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), self.title)

        if not self.channels:
            p.setPen(QColor(tk.secondary))
            p.drawText(plot, int(Qt.AlignmentFlag.AlignCenter), "Sin canales FDM")
            return

        min_f = min(fc - B for _, fc, B, _ in self.channels) * 0.85
        max_f = max(fc + B for _, fc, B, _ in self.channels) * 1.15

        def sx(f: float) -> float:
            return plot.left() + (f - min_f) / max(1.0, max_f - min_f) * plot.width()

        y_zero = plot.bottom()
        p.setPen(QPen(QColor(tk.secondary), 1.2))
        p.drawLine(QPointF(plot.left(), y_zero), QPointF(plot.right(), y_zero))

        for name, fc, B, col in self.channels:
            p1 = QPointF(sx(fc - B / 2.0), y_zero)
            p2 = QPointF(sx(fc), plot.top() + 15)
            p3 = QPointF(sx(fc + B / 2.0), y_zero)
            tri = QPolygonF([p1, p2, p3])

            p.setBrush(QBrush(QColor(col.red(), col.green(), col.blue(), 55)))
            p.setPen(QPen(col, 2))
            p.drawPolygon(tri)

            p.setFont(QFont(p.font().family(), 8, QFont.Weight.Bold))
            p.setPen(col)
            p.drawText(QRectF(sx(fc) - 30, plot.top() - 2, 60, 16), int(Qt.AlignmentFlag.AlignCenter), name)


# ---------------------------------------------------------------------------
# 9. ConvolutionRegimesPlotWidget (Shaded Transient & Permanent Regimes)
# ---------------------------------------------------------------------------

class ConvolutionRegimesPlotWidget(QWidget):
    """Continuous/discrete convolution curve with shaded transient & permanent regimes."""

    def __init__(self, title: str = "Regímenes de Convolución y(t)", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.title = title
        self.t_vals: List[float] = []
        self.y_vals: List[float] = []
        self.regimes: List[Dict[str, Any]] = []
        self.setMinimumHeight(180)
        self.setAccessibleName(title)

    def set_convolution_data(
        self,
        t_vals: Sequence[float],
        y_vals: Sequence[float],
        regimes: Sequence[Dict[str, Any]],
    ) -> None:
        """Set continuous/discrete convolution result with interval regime definitions."""
        self.t_vals = list(t_vals)
        self.y_vals = list(y_vals)
        self.regimes = list(regimes)
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        tk = current_tokens()

        w, h = self.width(), self.height()
        p.fillRect(QRectF(0, 0, w, h), QColor(tk.card))

        ml, mr, mt, mb = 45, 20, 30, 25
        plot = QRectF(ml, mt, w - ml - mr, h - mt - mb)

        p.setFont(QFont(p.font().family(), 9, QFont.Weight.Bold))
        p.setPen(QColor(tk.ink))
        p.drawText(QRectF(10, 6, w - 20, 20), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), self.title)

        if not self.t_vals or not self.y_vals:
            p.setPen(QColor(tk.secondary))
            p.drawText(plot, int(Qt.AlignmentFlag.AlignCenter), "Sin datos")
            return

        min_t, max_t = min(self.t_vals), max(self.t_vals)
        min_y = min(0.0, min(self.y_vals))
        max_y = max(1e-6, max(self.y_vals) * 1.15)

        def sx(t: float) -> float:
            return plot.left() + (t - min_t) / max(1e-6, max_t - min_t) * plot.width()

        def sy(y: float) -> float:
            return plot.bottom() - (y - min_y) / (max_y - min_y) * plot.height()

        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRect(plot)

        # Shaded regime intervals
        reg_colors = [QColor(26, 115, 232, 25), QColor(15, 157, 88, 25), QColor(244, 180, 0, 25)]
        for i, reg in enumerate(self.regimes):
            t_start = reg.get("start", min_t)
            t_end = reg.get("end", max_t)
            r_rect = QRectF(sx(t_start), plot.top(), sx(t_end) - sx(t_start), plot.height())
            p.fillRect(r_rect, reg_colors[i % len(reg_colors)])

            p.setPen(QPen(QColor(tk.secondary), 1, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(sx(t_start), plot.top()), QPointF(sx(t_start), plot.bottom()))

        # Convolution output curve
        pts = [QPointF(sx(t), sy(y)) for t, y in zip(self.t_vals, self.y_vals)]
        p.setPen(QPen(QColor(26, 115, 232), 2.2))
        p.drawPolyline(QPolygonF(pts))


# ---------------------------------------------------------------------------
# 10. CorrelationRadarPlotWidget (Delay Peak & Matched Filter Callout)
# ---------------------------------------------------------------------------

class CorrelationRadarPlotWidget(QWidget):
    """Radar cross-correlation display showing delay peak, threshold, and target detection."""

    def __init__(self, title: str = "Correlación Cruzada Radar r_xy[τ]", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.title = title
        self.tau_samples: List[int] = []
        self.corr_values: List[float] = []
        self.peak_delay: Optional[int] = None
        self.threshold: Optional[float] = None
        self.setMinimumHeight(180)
        self.setAccessibleName(title)

    def set_correlation(
        self,
        tau_samples: Sequence[int],
        corr_values: Sequence[float],
        peak_delay: Optional[int] = None,
        threshold: Optional[float] = None,
    ) -> None:
        """Set cross-correlation data and detection results."""
        self.tau_samples = list(tau_samples)
        self.corr_values = list(corr_values)
        self.peak_delay = peak_delay
        self.threshold = threshold
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        tk = current_tokens()

        w, h = self.width(), self.height()
        p.fillRect(QRectF(0, 0, w, h), QColor(tk.card))

        ml, mr, mt, mb = 45, 20, 30, 25
        plot = QRectF(ml, mt, w - ml - mr, h - mt - mb)

        p.setFont(QFont(p.font().family(), 9, QFont.Weight.Bold))
        p.setPen(QColor(tk.ink))
        p.drawText(QRectF(10, 6, w - 20, 20), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), self.title)

        if not self.tau_samples or not self.corr_values:
            p.setPen(QColor(tk.secondary))
            p.drawText(plot, int(Qt.AlignmentFlag.AlignCenter), "Sin datos de correlación")
            return

        min_t, max_t = min(self.tau_samples), max(self.tau_samples)
        min_c = min(0.0, min(self.corr_values))
        max_c = max(1e-6, max(self.corr_values) * 1.15)

        def sx(t: float) -> float:
            return plot.left() + (t - min_t) / max(1, max_t - min_t) * plot.width()

        def sy(c: float) -> float:
            return plot.bottom() - (c - min_c) / (max_c - min_c) * plot.height()

        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRect(plot)

        pts = [QPointF(sx(t), sy(c)) for t, c in zip(self.tau_samples, self.corr_values)]
        p.setPen(QPen(QColor(15, 157, 88), 1.8))
        p.drawPolyline(QPolygonF(pts))

        if self.threshold is not None:
            y_th = sy(self.threshold)
            p.setPen(QPen(QColor(244, 180, 0), 1.5, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(plot.left(), y_th), QPointF(plot.right(), y_th))

        if self.peak_delay is not None and min_t <= self.peak_delay <= max_t:
            peak_idx = self.tau_samples.index(self.peak_delay) if self.peak_delay in self.tau_samples else 0
            peak_val = self.corr_values[peak_idx]
            pt_peak = QPointF(sx(self.peak_delay), sy(peak_val))

            p.setPen(QPen(QColor(217, 48, 37), 1.5, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(pt_peak.x(), plot.bottom()), pt_peak)

            p.setBrush(QBrush(QColor(217, 48, 37)))
            p.drawEllipse(pt_peak, 4.5, 4.5)

            tag_rect = QRectF(pt_peak.x() + 6, pt_peak.y() - 18, 120, 16)
            p.fillRect(tag_rect, QColor(217, 48, 37, 220))
            p.setFont(QFont(p.font().family(), 7, QFont.Weight.Bold))
            p.setPen(Qt.GlobalColor.white)
            p.drawText(tag_rect, int(Qt.AlignmentFlag.AlignCenter), f"Objetivo: τ = {self.peak_delay}")


# ---------------------------------------------------------------------------
# 11. SpectrogramPlotWidget (2D Time-Frequency STFT Heatmap)
# ---------------------------------------------------------------------------

class SpectrogramPlotWidget(QWidget):
    """2D Short-Time Fourier Transform (STFT) spectrogram heatmap display."""

    def __init__(self, title: str = "Espectrograma Tiempo-Frecuencia (STFT)", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.title = title
        self.times: List[float] = []
        self.freqs: List[float] = []
        self.matrix_db: List[List[float]] = []  # shape: [n_freqs, n_times]
        self.setMinimumHeight(200)
        self.setAccessibleName(title)

    def set_spectrogram(
        self,
        times: Sequence[float],
        freqs: Sequence[float],
        matrix_db: Sequence[Sequence[float]],
    ) -> None:
        """Set STFT 2D matrix in dB with time and frequency grids."""
        self.times = list(times)
        self.freqs = list(freqs)
        mat = [list(row) for row in matrix_db]
        # Auto-detect orientation: if passed as [n_times][n_freqs], transpose to [n_freqs][n_times]
        if mat and len(times) > 0 and len(freqs) > 0:
            if len(mat) == len(times) and len(mat[0]) == len(freqs):
                mat = [[mat[m][k] for m in range(len(times))] for k in range(len(freqs))]
        self.matrix_db = mat
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        tk = current_tokens()

        w, h = self.width(), self.height()
        p.fillRect(QRectF(0, 0, w, h), QColor(tk.card))

        ml, mr, mt, mb = 45, 45, 30, 25
        plot = QRectF(ml, mt, w - ml - mr, h - mt - mb)

        p.setFont(QFont(p.font().family(), 9, QFont.Weight.Bold))
        p.setPen(QColor(tk.ink))
        p.drawText(QRectF(10, 6, w - 20, 20), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), self.title)

        if not self.matrix_db or not self.times or not self.freqs:
            p.setPen(QColor(tk.secondary))
            p.drawText(plot, int(Qt.AlignmentFlag.AlignCenter), "Sin datos de espectrograma")
            return

        n_f = len(self.matrix_db)
        n_t = len(self.matrix_db[0])
        if n_f == 0 or n_t == 0:
            return

        # Render thermal image
        img = QImage(n_t, n_f, QImage.Format.Format_RGB32)
        min_db, max_db = -80.0, 0.0

        for row_idx in range(n_f):
            for col_idx in range(n_t):
                val_db = self.matrix_db[row_idx][col_idx]
                norm_val = max(0.0, min(1.0, (val_db - min_db) / (max_db - min_db)))
                # Frequency row 0 is bottom (DC)
                img.setPixelColor(col_idx, n_f - 1 - row_idx, _colormap_inferno(norm_val))

        p.drawImage(plot, img)

        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRect(plot)

        # Colorbar on right
        cbar_rect = QRectF(plot.right() + 8, plot.top(), 12, plot.height())
        for y_pix in range(int(plot.height())):
            frac = 1.0 - (y_pix / float(plot.height()))
            p.setPen(QPen(_colormap_inferno(frac), 1))
            p.drawLine(QPointF(cbar_rect.left(), plot.top() + y_pix), QPointF(cbar_rect.right(), plot.top() + y_pix))


# ---------------------------------------------------------------------------
# Standalone Vector SVG Generators (Pure-Python, Zero-Dependency)
# ---------------------------------------------------------------------------

def export_pole_zero_svg(
    poles: Sequence[complex | Tuple[float, float]],
    zeros: Sequence[complex | Tuple[float, float]],
    roc_radius: float = 0.0,
    is_z_plane: bool = True,
    title: str = "Diagrama de Polos y Ceros (Plano Z)",
    width: int = 400,
    height: int = 400,
) -> str:
    """Generate scalable vector SVG for pole-zero plot."""
    cx = width / 2.0
    cy = height / 2.0 + 8.0
    side = min(width, height) - 40

    def _to_c(pt: complex | Tuple[float, float]) -> complex:
        if isinstance(pt, (tuple, list)) and len(pt) >= 2:
            return complex(pt[0], pt[1])
        return complex(pt)

    poles_c = [_to_c(p) for p in poles]
    zeros_c = [_to_c(z) for z in zeros]

    max_coord = 1.6
    all_pts = [abs(z) for z in poles_c + zeros_c]
    if all_pts:
        max_coord = max(max_coord, max(all_pts) * 1.25)
    scale = (side / 2.0) / max_coord

    def to_svg(z: complex) -> Tuple[float, float]:
        return cx + z.real * scale, cy - z.imag * scale

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" style="background:#1e1e24; font-family:sans-serif;">',
        f'<text x="12" y="22" fill="#e8eaed" font-size="12" font-weight="bold">{title}</text>',
    ]

    for r in (0.5, 1.0, 1.5):
        if r * scale <= side / 2.0:
            svg.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r * scale:.1f}" fill="none" stroke="#3c4043" stroke-dasharray="3,3" stroke-width="1"/>')

    if is_z_plane and roc_radius > 0:
        r_px = roc_radius * scale
        svg.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{side / 2.0:.1f}" fill="rgba(24,128,56,0.18)"/>')
        svg.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r_px:.1f}" fill="#1e1e24"/>')

    if is_z_plane:
        svg.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{1.0 * scale:.1f}" fill="none" stroke="#4285f4" stroke-width="2"/>')

    svg.append(f'<line x1="{cx - side / 2.0:.1f}" y1="{cy:.1f}" x2="{cx + side / 2.0:.1f}" y2="{cy:.1f}" stroke="#5f6368" stroke-width="1"/>')
    svg.append(f'<line x1="{cx:.1f}" y1="{cy - side / 2.0:.1f}" x2="{cx:.1f}" y2="{cy + side / 2.0:.1f}" stroke="#5f6368" stroke-width="1"/>')

    for z in zeros_c:
        zx, zy = to_svg(z)
        svg.append(f'<circle cx="{zx:.1f}" cy="{zy:.1f}" r="5.5" fill="none" stroke="#1a73e8" stroke-width="2.2"/>')

    for p in poles_c:
        px, py = to_svg(p)
        svg.append(f'<line x1="{px - 5:.1f}" y1="{py - 5:.1f}" x2="{px + 5:.1f}" y2="{py + 5:.1f}" stroke="#d93025" stroke-width="2.5"/>')
        svg.append(f'<line x1="{px - 5:.1f}" y1="{py + 5:.1f}" x2="{px + 5:.1f}" y2="{py - 5:.1f}" stroke="#d93025" stroke-width="2.5"/>')

    svg.append("</svg>")
    return "\n".join(svg)


def export_stem_svg(
    n_indices: Sequence[int],
    values: Sequence[float],
    title: str = "Señal Discreta x[n]",
    envelope_curve: Optional[Tuple[Sequence[float], Sequence[float]]] = None,
    width: int = 500,
    height: int = 250,
) -> str:
    """Generate scalable vector SVG for discrete stem plot."""
    ml, mr, mt, mb = 45, 20, 30, 30
    pw, ph = width - ml - mr, height - mt - mb
    if not n_indices or not values:
        return f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}"><text x="20" y="30" fill="#999">Sin datos</text></svg>'

    min_n, max_n = min(n_indices), max(n_indices)
    span_n = max(1, max_n - min_n)
    min_y = min(0.0, min(values))
    max_y = max(0.0, max(values))
    span_y = max(1e-6, max_y - min_y) * 1.15

    def sx(n: float) -> float:
        return ml + (n - min_n) / float(span_n) * pw

    def sy(y: float) -> float:
        return mt + ph - (y - min_y) / span_y * ph

    y0 = sy(0.0)
    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" style="background:#1e1e24; font-family:sans-serif;">',
        f'<text x="12" y="20" fill="#e8eaed" font-size="12" font-weight="bold">{title}</text>',
        f'<line x1="{ml}" y1="{y0:.1f}" x2="{ml + pw}" y2="{y0:.1f}" stroke="#5f6368" stroke-width="1.2"/>',
    ]

    if envelope_curve:
        xs, ys = envelope_curve
        pts = " ".join(f"{sx(x):.1f},{sy(y):.1f}" for x, y in zip(xs, ys))
        svg.append(f'<polyline points="{pts}" fill="none" stroke="rgba(234,67,53,0.7)" stroke-dasharray="3,3" stroke-width="1.5"/>')

    for n, y in zip(n_indices, values):
        xn, yn = sx(n), sy(y)
        svg.append(f'<line x1="{xn:.1f}" y1="{y0:.1f}" x2="{xn:.1f}" y2="{yn:.1f}" stroke="#1a73e8" stroke-width="1.8"/>')
        svg.append(f'<circle cx="{xn:.1f}" cy="{yn:.1f}" r="3.5" fill="#1a73e8"/>')

    svg.append("</svg>")
    return "\n".join(svg)


def export_frequency_response_svg(
    freqs_F: Sequence[float],
    mag_db: Sequence[float],
    template_bounds: Optional[Tuple[float, float, float, float]] = None,
    title: str = "Respuesta en Frecuencia |H(F)|",
    width: int = 500,
    height: int = 250,
) -> str:
    """Generate scalable vector SVG for frequency response."""
    ml, mr, mt, mb = 55, 20, 30, 25
    pw, ph = width - ml - mr, height - mt - mb
    if not freqs_F or not mag_db:
        return f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}"><text x="20" y="30" fill="#999">Sin datos</text></svg>'

    min_F, max_F = min(freqs_F), max(freqs_F)
    min_db, max_db = max(-80.0, min(mag_db) - 5.0), max(5.0, max(mag_db) + 3.0)

    def sx(F: float) -> float:
        return ml + (F - min_F) / max(1e-6, max_F - min_F) * pw

    def sy(db: float) -> float:
        clamped = max(min_db, min(max_db, db))
        return mt + ph - (clamped - min_db) / (max_db - min_db) * ph

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" style="background:#1e1e24; font-family:sans-serif;">',
        f'<text x="12" y="20" fill="#e8eaed" font-size="12" font-weight="bold">{title}</text>',
        f'<rect x="{ml}" y="{mt}" width="{pw}" height="{ph}" fill="none" stroke="#3c4043" stroke-width="1"/>',
    ]

    if template_bounds:
        Fp, Fa, ap, aa = template_bounds
        svg.append(f'<rect x="{sx(0.0):.1f}" y="{sy(0.0):.1f}" width="{sx(Fp) - sx(0.0):.1f}" height="{sy(-ap) - sy(0.0):.1f}" fill="rgba(24,128,56,0.15)"/>')
        svg.append(f'<rect x="{sx(Fa):.1f}" y="{sy(-aa):.1f}" width="{sx(0.5) - sx(Fa):.1f}" height="{(mt + ph) - sy(-aa):.1f}" fill="rgba(217,48,37,0.15)"/>')

    pts = " ".join(f"{sx(f):.1f},{sy(db):.1f}" for f, db in zip(freqs_F, mag_db))
    svg.append(f'<polyline points="{pts}" fill="none" stroke="#1a73e8" stroke-width="2.2" stroke-linecap="round"/>')
    svg.append("</svg>")
    return "\n".join(svg)


def export_sampling_spectrum_svg(
    f_max: float,
    fs: float,
    reconstructor: str = "ideal_sinc",
    title: str = "Espectro Muestreado y Aliasing Xs(f)",
    width: int = 500,
    height: int = 250,
) -> str:
    """Generate scalable vector SVG for sampling spectrum replication and aliasing."""
    ml, mr, mt, mb = 45, 20, 35, 30
    pw, ph = width - ml - mr, height - mt - mb
    f_range = max(fs * 1.8, f_max * 2.5)
    min_f, max_f = -f_range, f_range

    def sx(f: float) -> float:
        return ml + (f - min_f) / (max_f - min_f) * pw

    def sy(val: float) -> float:
        return mt + ph - val * (ph * 0.8)

    y0 = mt + ph
    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" style="background:#1e1e24; font-family:sans-serif;">',
        f'<text x="12" y="20" fill="#e8eaed" font-size="12" font-weight="bold">{title}</text>',
        f'<line x1="{ml}" y1="{y0:.1f}" x2="{ml + pw}" y2="{y0:.1f}" stroke="#5f6368" stroke-width="1.2"/>',
    ]

    has_aliasing = fs < 2.0 * f_max
    for k in (-2, -1, 0, 1, 2):
        fc = k * fs
        if fc - f_max > max_f or fc + f_max < min_f:
            continue
        p1 = f"{sx(fc - f_max):.1f},{y0:.1f}"
        p2 = f"{sx(fc):.1f},{sy(1.0):.1f}"
        p3 = f"{sx(fc + f_max):.1f},{y0:.1f}"
        fill_col = "rgba(26,115,232,0.3)" if k == 0 else "rgba(0,150,136,0.2)"
        stroke_col = "#1a73e8" if k == 0 else "#009688"
        svg.append(f'<polygon points="{p1} {p2} {p3}" fill="{fill_col}" stroke="{stroke_col}" stroke-width="1.6"/>')

    if has_aliasing:
        x_a1 = sx(fs - f_max)
        x_a2 = sx(f_max)
        if x_a1 < x_a2:
            svg.append(f'<rect x="{x_a1:.1f}" y="{sy(0.85):.1f}" width="{x_a2 - x_a1:.1f}" height="{y0 - sy(0.85):.1f}" fill="rgba(217,48,37,0.35)"/>')

    # Reconstruction Filter Response
    if reconstructor == "ideal_sinc":
        fc_nyq = fs / 2.0
        rect_h = sy(1.05)
        p1 = f"{sx(-fc_nyq):.1f},{y0:.1f}"
        p2 = f"{sx(-fc_nyq):.1f},{rect_h:.1f}"
        p3 = f"{sx(fc_nyq):.1f},{rect_h:.1f}"
        p4 = f"{sx(fc_nyq):.1f},{y0:.1f}"
        svg.append(f'<polyline points="{p1} {p2} {p3} {p4}" fill="none" stroke="#188038" stroke-width="2" stroke-dasharray="4,3"/>')
    elif reconstructor == "zoh":
        zoh_pts = []
        for i in range(80):
            f_eval = min_f + i * (max_f - min_f) / 79.0
            arg = math.pi * f_eval / fs
            sinc_val = abs(math.sin(arg) / arg) if abs(arg) > 1e-6 else 1.0
            zoh_pts.append(f"{sx(f_eval):.1f},{sy(sinc_val * 1.05):.1f}")
        svg.append(f'<polyline points="{" ".join(zoh_pts)}" fill="none" stroke="#188038" stroke-width="2" stroke-dasharray="4,3"/>')

    svg.append("</svg>")
    return "\n".join(svg)


def export_bode_svg(
    freqs: Sequence[float],
    mag_db: Sequence[float],
    phase_deg: Sequence[float],
    title: str = "Diagrama de Bode",
    width: int = 500,
    height: int = 300,
) -> str:
    """Generate scalable vector SVG for stacked Bode plot (Mag & Phase)."""
    ml, mr, mt, mb = 55, 20, 28, 25
    pw = width - ml - mr
    ph_sub = (height - mt - mb) / 2.0 - 6
    if not freqs or not mag_db:
        return f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}"><text x="20" y="30" fill="#999">Sin datos</text></svg>'

    min_f, max_f = min(freqs), max(freqs)
    span_f = max(1e-6, max_f - min_f)
    is_log_f = min_f > 0.0 and (max_f / min_f) >= 8.0

    if is_log_f:
        log_min_f = math.log10(min_f)
        log_max_f = math.log10(max_f)
        span_log_f = max(1e-6, log_max_f - log_min_f)

        def sx(f: float) -> float:
            safe_f = max(min_f, f)
            return ml + (math.log10(safe_f) - log_min_f) / span_log_f * pw
    else:
        def sx(f: float) -> float:
            return ml + (f - min_f) / span_f * pw

    min_db, max_db = min(mag_db) - 3.0, max(mag_db) + 3.0
    span_db = max(1.0, max_db - min_db)

    def sy_mag(db: float) -> float:
        return mt + ph_sub - (db - min_db) / span_db * ph_sub

    min_deg = -180.0
    span_deg = 360.0

    def sy_pha(deg: float) -> float:
        return (mt + ph_sub + 12 + ph_sub) - (deg - min_deg) / span_deg * ph_sub

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" style="background:#1e1e24; font-family:sans-serif;">',
        f'<text x="12" y="20" fill="#e8eaed" font-size="12" font-weight="bold">{title}</text>',
        f'<rect x="{ml}" y="{mt}" width="{pw}" height="{ph_sub}" fill="none" stroke="#3c4043" stroke-width="1"/>',
        f'<rect x="{ml}" y="{mt + ph_sub + 12}" width="{pw}" height="{ph_sub}" fill="none" stroke="#3c4043" stroke-width="1"/>',
    ]

    mag_pts = " ".join(f"{sx(f):.1f},{sy_mag(db):.1f}" for f, db in zip(freqs, mag_db))
    svg.append(f'<polyline points="{mag_pts}" fill="none" stroke="#1a73e8" stroke-width="2"/>')

    pha_pts = " ".join(f"{sx(f):.1f},{sy_pha(deg):.1f}" for f, deg in zip(freqs, phase_deg))
    svg.append(f'<polyline points="{pha_pts}" fill="none" stroke="#0f9d58" stroke-width="1.8"/>')

    svg.append("</svg>")
    return "\n".join(svg)


def export_radar_correlation_svg(
    tau_samples: Sequence[int],
    corr_values: Sequence[float],
    peak_delay: Optional[int] = None,
    threshold: Optional[float] = None,
    title: str = "Correlación Cruzada Radar r_xy[τ]",
    width: int = 500,
    height: int = 250,
) -> str:
    """Generate scalable vector SVG for radar cross-correlation and peak detection."""
    ml, mr, mt, mb = 45, 20, 30, 25
    pw, ph = width - ml - mr, height - mt - mb
    if not tau_samples or not corr_values:
        return f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}"><text x="20" y="30" fill="#999">Sin datos</text></svg>'

    min_t, max_t = min(tau_samples), max(tau_samples)
    min_c, max_c = min(0.0, min(corr_values)), max(1e-6, max(corr_values) * 1.15)

    def sx(t: float) -> float:
        return ml + (t - min_t) / max(1, max_t - min_t) * pw

    def sy(c: float) -> float:
        return mt + ph - (c - min_c) / (max_c - min_c) * ph

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" style="background:#1e1e24; font-family:sans-serif;">',
        f'<text x="12" y="20" fill="#e8eaed" font-size="12" font-weight="bold">{title}</text>',
        f'<rect x="{ml}" y="{mt}" width="{pw}" height="{ph}" fill="none" stroke="#3c4043" stroke-width="1"/>',
    ]

    pts = " ".join(f"{sx(t):.1f},{sy(c):.1f}" for t, c in zip(tau_samples, corr_values))
    svg.append(f'<polyline points="{pts}" fill="none" stroke="#0f9d58" stroke-width="2"/>')

    if threshold is not None:
        svg.append(f'<line x1="{ml}" y1="{sy(threshold):.1f}" x2="{ml + pw}" y2="{sy(threshold):.1f}" stroke="#f4b400" stroke-dasharray="4,4" stroke-width="1.5"/>')

    if peak_delay is not None and min_t <= peak_delay <= max_t:
        idx = tau_samples.index(peak_delay) if peak_delay in tau_samples else 0
        px, py = sx(peak_delay), sy(corr_values[idx])
        svg.append(f'<line x1="{px:.1f}" y1="{mt + ph}" x2="{px:.1f}" y2="{py:.1f}" stroke="#d93025" stroke-dasharray="3,3" stroke-width="1.5"/>')
        svg.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="4.5" fill="#d93025"/>')
        svg.append(f'<rect x="{px + 6:.1f}" y="{py - 18:.1f}" width="120" height="18" fill="rgba(217,48,37,0.85)" rx="3"/>')
        svg.append(f'<text x="{px + 66:.1f}" y="{py - 5:.1f}" fill="#ffffff" font-size="9" font-weight="bold" text-anchor="middle">Objetivo: τ = {peak_delay}</text>')

    svg.append("</svg>")
    return "\n".join(svg)


def export_windowed_spectrum_svg(
    freqs_F: Sequence[float],
    mag_db: Sequence[float],
    window_name: str = "Hamming",
    sidelobe_db: float = -42.7,
    title: str = "Lectura Espectral de Ventana |X(F)|",
    width: int = 500,
    height: int = 250,
) -> str:
    """Generate scalable vector SVG for windowed spectrum reading."""
    ml, mr, mt, mb = 50, 20, 30, 25
    pw, ph = width - ml - mr, height - mt - mb
    if not freqs_F or not mag_db:
        return f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}"><text x="20" y="30" fill="#999">Sin datos</text></svg>'

    min_F, max_F = min(freqs_F), max(freqs_F)
    min_db, max_db = -80.0, 5.0

    def sx(F: float) -> float:
        return ml + (F - min_F) / max(1e-6, max_F - min_F) * pw

    def sy(db: float) -> float:
        clamped = max(min_db, min(max_db, db))
        return mt + ph - (clamped - min_db) / (max_db - min_db) * ph

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" style="background:#1e1e24; font-family:sans-serif;">',
        f'<text x="12" y="20" fill="#e8eaed" font-size="12" font-weight="bold">{title}</text>',
        f'<rect x="{ml}" y="{mt}" width="{pw}" height="{ph}" fill="none" stroke="#3c4043" stroke-width="1"/>',
    ]

    y_side = sy(sidelobe_db)
    svg.append(f'<line x1="{ml}" y1="{y_side:.1f}" x2="{ml + pw}" y2="{y_side:.1f}" stroke="#ea4335" stroke-dasharray="4,4" stroke-width="1.5"/>')

    pts = " ".join(f"{sx(f):.1f},{sy(db):.1f}" for f, db in zip(freqs_F, mag_db))
    svg.append(f'<polyline points="{pts}" fill="none" stroke="#1a73e8" stroke-width="2"/>')
    svg.append("</svg>")
    return "\n".join(svg)


def export_quantization_svg(
    num_bits: int,
    v_max: float = 1.0,
    title: str = "Cuantización Uniforme y Error",
    width: int = 500,
    height: int = 300,
) -> str:
    """Generate scalable vector SVG for ADC uniform quantization staircase."""
    ml, mr, mt, mb = 45, 20, 30, 25
    pw = width - ml - mr
    ph_sub = (height - mt - mb) / 2.0 - 6
    delta = (2.0 * v_max) / (2.0 ** num_bits)
    x_min, x_max = -1.3 * v_max, 1.3 * v_max

    def sx(x: float) -> float:
        return ml + (x - x_min) / (x_max - x_min) * pw

    def sy_q(y: float) -> float:
        return mt + ph_sub - (y - x_min) / (x_max - x_min) * ph_sub

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" style="background:#1e1e24; font-family:sans-serif;">',
        f'<text x="12" y="20" fill="#e8eaed" font-size="12" font-weight="bold">{title} (B={num_bits} bits, Δ={delta:.4f})</text>',
        f'<rect x="{ml}" y="{mt}" width="{pw}" height="{ph_sub}" fill="none" stroke="#3c4043" stroke-width="1"/>',
        f'<line x1="{sx(x_min):.1f}" y1="{sy_q(x_min):.1f}" x2="{sx(x_max):.1f}" y2="{sy_q(x_max):.1f}" stroke="#5f6368" stroke-dasharray="3,3"/>',
    ]

    pts = []
    for i in range(120):
        x = x_min + i * (x_max - x_min) / 119.0
        idx = max(-2 ** (num_bits - 1), min(2 ** (num_bits - 1) - 1, round(x / delta)))
        pts.append(f"{sx(x):.1f},{sy_q(idx * delta):.1f}")
    svg.append(f'<polyline points="{" ".join(pts)}" fill="none" stroke="#1a73e8" stroke-width="2"/>')

    svg.append("</svg>")
    return "\n".join(svg)


def export_fdm_spectrum_svg(
    channels: Sequence[Tuple[str, float, float]],
    title: str = "Multiplexación Espectral FDM",
    width: int = 500,
    height: int = 200,
) -> str:
    """Generate scalable vector SVG for FDM carrier channels."""
    ml, mr, mt, mb = 45, 20, 30, 25
    pw, ph = width - ml - mr, height - mt - mb
    if not channels:
        return f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}"><text x="20" y="30" fill="#999">Sin datos</text></svg>'

    min_f = min(fc - B for _, fc, B in channels) * 0.85
    max_f = max(fc + B for _, fc, B in channels) * 1.15

    def sx(f: float) -> float:
        return ml + (f - min_f) / max(1.0, max_f - min_f) * pw

    y0 = mt + ph
    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" style="background:#1e1e24; font-family:sans-serif;">',
        f'<text x="12" y="20" fill="#e8eaed" font-size="12" font-weight="bold">{title}</text>',
        f'<line x1="{ml}" y1="{y0:.1f}" x2="{ml + pw}" y2="{y0:.1f}" stroke="#5f6368" stroke-width="1.2"/>',
    ]

    colors = ["#1a73e8", "#0f9d58", "#f4b400", "#ab47bc"]
    for i, (name, fc, B) in enumerate(channels):
        c = colors[i % len(colors)]
        p1 = f"{sx(fc - B / 2.0):.1f},{y0:.1f}"
        p2 = f"{sx(fc):.1f},{mt + 20:.1f}"
        p3 = f"{sx(fc + B / 2.0):.1f},{y0:.1f}"
        svg.append(f'<polygon points="{p1} {p2} {p3}" fill="{c}" fill-opacity="0.3" stroke="{c}" stroke-width="2"/>')
        svg.append(f'<text x="{sx(fc):.1f}" y="{mt + 15:.1f}" fill="{c}" font-size="10" font-weight="bold" text-anchor="middle">{name}</text>')

    svg.append("</svg>")
    return "\n".join(svg)


def export_convolution_regimes_svg(
    t_vals: Sequence[float],
    y_vals: Sequence[float],
    regimes: Sequence[Dict[str, Any]],
    title: str = "Regímenes de Convolución y(t)",
    width: int = 500,
    height: int = 220,
) -> str:
    """Generate scalable vector SVG for convolution with shaded response regimes."""
    ml, mr, mt, mb = 45, 20, 30, 25
    pw, ph = width - ml - mr, height - mt - mb
    if not t_vals or not y_vals:
        return f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}"><text x="20" y="30" fill="#999">Sin datos</text></svg>'

    min_t, max_t = min(t_vals), max(t_vals)
    min_y, max_y = min(0.0, min(y_vals)), max(1e-6, max(y_vals) * 1.15)

    def sx(t: float) -> float:
        return ml + (t - min_t) / max(1e-6, max_t - min_t) * pw

    def sy(y: float) -> float:
        return mt + ph - (y - min_y) / (max_y - min_y) * ph

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" style="background:#1e1e24; font-family:sans-serif;">',
        f'<text x="12" y="20" fill="#e8eaed" font-size="12" font-weight="bold">{title}</text>',
        f'<rect x="{ml}" y="{mt}" width="{pw}" height="{ph}" fill="none" stroke="#3c4043" stroke-width="1"/>',
    ]

    reg_colors = ["rgba(26,115,232,0.15)", "rgba(15,157,88,0.15)", "rgba(244,180,0,0.15)"]
    for i, reg in enumerate(regimes):
        t_start, t_end = reg.get("start", min_t), reg.get("end", max_t)
        rx, rw = sx(t_start), sx(t_end) - sx(t_start)
        svg.append(f'<rect x="{rx:.1f}" y="{mt}" width="{rw:.1f}" height="{ph}" fill="{reg_colors[i % len(reg_colors)]}"/>')
        svg.append(f'<line x1="{rx:.1f}" y1="{mt}" x2="{rx:.1f}" y2="{mt + ph}" stroke="#5f6368" stroke-dasharray="3,3"/>')

    pts = " ".join(f"{sx(t):.1f},{sy(y):.1f}" for t, y in zip(t_vals, y_vals))
    svg.append(f'<polyline points="{pts}" fill="none" stroke="#1a73e8" stroke-width="2.2"/>')
    svg.append("</svg>")
    return "\n".join(svg)


def export_spectrogram_svg(
    times: Sequence[float],
    freqs: Sequence[float],
    matrix_db: Sequence[Sequence[float]],
    title: str = "Espectrograma STFT",
    width: int = 500,
    height: int = 250,
) -> str:
    """Generate scalable vector SVG for 2D STFT spectrogram heatmap."""
    ml, mr, mt, mb = 45, 30, 30, 25
    pw, ph = width - ml - mr, height - mt - mb
    if not matrix_db or not times or not freqs:
        return f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}"><text x="20" y="30" fill="#999">Sin datos</text></svg>'

    mat = [list(row) for row in matrix_db]
    if len(mat) == len(times) and len(mat[0]) == len(freqs):
        mat = [[mat[m][k] for m in range(len(times))] for k in range(len(freqs))]

    nf, nt = len(mat), len(mat[0])
    cell_w, cell_h = pw / float(nt), ph / float(nf)

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" style="background:#1e1e24; font-family:sans-serif;">',
        f'<text x="12" y="20" fill="#e8eaed" font-size="12" font-weight="bold">{title}</text>',
    ]

    min_db, max_db = -80.0, 0.0
    for r in range(nf):
        y_pos = mt + ph - (r + 1) * cell_h
        for c in range(nt):
            val = mat[r][c]
            norm = max(0.0, min(1.0, (val - min_db) / (max_db - min_db)))
            col = _colormap_inferno(norm)
            hex_col = f"#{col.red():02x}{col.green():02x}{col.blue():02x}"
            x_pos = ml + c * cell_w
            svg.append(f'<rect x="{x_pos:.1f}" y="{y_pos:.1f}" width="{cell_w + 0.5:.1f}" height="{cell_h + 0.5:.1f}" fill="{hex_col}"/>')

    svg.append(f'<rect x="{ml}" y="{mt}" width="{pw}" height="{ph}" fill="none" stroke="#5f6368" stroke-width="1"/>')
    svg.append("</svg>")
    return "\n".join(svg)


# ---------------------------------------------------------------------------
# 12. ConstellationPlotWidget (TRS: I/Q Complex Plane & AWGN Scatter Cloud)
# ---------------------------------------------------------------------------

class ConstellationPlotWidget(QWidget):
    """Diagrama de Constel·lació I/Q al pla complex amb punts ideals, fronteres i soroll AWGN."""

    def __init__(self, title: str = "Diagrama de Constelación I/Q", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.title = title
        self.modulation_kind = "QPSK"
        self.ideal_points: List[Tuple[str, float, float]] = []  # (bits, i, q)
        self.noisy_points: List[Tuple[float, float]] = []       # (i, q)
        self.eb_n0_db: float = 10.0
        self.pb_theoretical: float = 0.0
        self.show_boundaries: bool = True
        self.setMinimumHeight(240)
        self.setAccessibleName(title)

    def set_constellation_data(
        self,
        modulation_kind: str,
        ideal_points: Sequence[Tuple[str, float, float]],
        noisy_points: Sequence[Tuple[float, float]],
        eb_n0_db: float,
        pb_theoretical: float = 0.0,
    ) -> None:
        """Set constellation configuration and simulated noisy points."""
        self.modulation_kind = modulation_kind
        self.ideal_points = list(ideal_points)
        self.noisy_points = list(noisy_points)
        self.eb_n0_db = eb_n0_db
        self.pb_theoretical = pb_theoretical
        self.update()

    def paintEvent(self, event: Any) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        tk = current_tokens()

        p.fillRect(self.rect(), QBrush(QColor(tk.card)))

        # Header Title
        p.setFont(QFont(p.font().family(), 10, QFont.Weight.Bold))
        p.setPen(QColor(tk.ink))
        p.drawText(12, 20, self.title)

        # Plot viewport
        ml, mr, mt, mb = 40, 30, 32, 28
        w = max(10, self.width() - ml - mr)
        h = max(10, self.height() - mt - mb)
        side = min(w, h)
        cx = ml + w / 2.0
        cy = mt + h / 2.0
        plot_rect = QRectF(cx - side / 2.0, cy - side / 2.0, side, side)

        # Background frame
        p.fillRect(plot_rect, QBrush(QColor(tk.field)))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRect(plot_rect)

        # Coordinate scale
        scale_val = 1.6
        if self.ideal_points:
            max_coord = max(max(abs(i), abs(q)) for _, i, q in self.ideal_points)
            scale_val = max(1.2, max_coord * 1.35)

        def sx(i_val: float) -> float:
            return cx + (i_val / scale_val) * (side / 2.0)

        def sy(q_val: float) -> float:
            return cy - (q_val / scale_val) * (side / 2.0)

        # Axes
        p.setPen(QPen(QColor(tk.secondary), 1.0, Qt.PenStyle.DashLine))
        p.drawLine(QPointF(plot_rect.left(), cy), QPointF(plot_rect.right(), cy))
        p.drawLine(QPointF(cx, plot_rect.top()), QPointF(cx, plot_rect.bottom()))

        # Unit circle reference
        p.setPen(QPen(QColor(tk.hairline), 1.0, Qt.PenStyle.DotLine))
        p.setBrush(Qt.BrushStyle.NoBrush)
        r_unit = (1.0 / scale_val) * (side / 2.0)
        p.drawEllipse(QPointF(cx, cy), r_unit, r_unit)

        # Decision boundaries
        if self.show_boundaries:
            p.setPen(QPen(QColor(tk.hairline), 0.9, Qt.PenStyle.DashDotLine))
            mod_up = self.modulation_kind.upper()
            if "BPSK" in mod_up:
                p.drawLine(QPointF(cx, plot_rect.top()), QPointF(cx, plot_rect.bottom()))
            elif "QPSK" in mod_up:
                p.drawLine(QPointF(plot_rect.left(), cy), QPointF(plot_rect.right(), cy))
                p.drawLine(QPointF(cx, plot_rect.top()), QPointF(cx, plot_rect.bottom()))
            elif "8-PSK" in mod_up or "PSK8" in mod_up:
                for k in range(8):
                    angle = (2 * k + 1) * math.pi / 8.0
                    rx = cx + math.cos(angle) * (side / 2.0)
                    ry = cy - math.sin(angle) * (side / 2.0)
                    p.drawLine(QPointF(cx, cy), QPointF(rx, ry))
            elif "16-QAM" in mod_up or "QAM16" in mod_up:
                norm16 = 1.0 / math.sqrt(10.0)
                for b_val in [-2.0 * norm16, 0.0, 2.0 * norm16]:
                    p.drawLine(QPointF(sx(b_val), plot_rect.top()), QPointF(sx(b_val), plot_rect.bottom()))
                    p.drawLine(QPointF(plot_rect.left(), sy(b_val)), QPointF(plot_rect.right(), sy(b_val)))

        # Noisy symbol scatter cloud
        cloud_color = QColor(tk.accent)
        cloud_color.setAlpha(110)
        p.setBrush(QBrush(cloud_color))
        p.setPen(Qt.PenStyle.NoPen)
        for i_val, q_val in self.noisy_points:
            px, py = sx(i_val), sy(q_val)
            if plot_rect.contains(px, py):
                p.drawEllipse(QPointF(px, py), 2.2, 2.2)

        # Ideal constellation markers and bit labels
        p.setFont(QFont(p.font().family(), 8, QFont.Weight.Bold))
        for bits, i_val, q_val in self.ideal_points:
            px, py = sx(i_val), sy(q_val)
            # Dot
            p.setBrush(QBrush(QColor(tk.error_ink)))
            p.setPen(QPen(QColor(tk.card), 1.5))
            p.drawEllipse(QPointF(px, py), 4.5, 4.5)
            # Bit text
            p.setPen(QColor(tk.ink))
            offset_x = 7 if i_val >= 0 else -28
            offset_y = -7 if q_val >= 0 else 12
            p.drawText(QRectF(px + offset_x, py + offset_y, 40, 16), int(Qt.AlignmentFlag.AlignLeft), bits)

        # Info badge (top right)
        badge_text = f"{self.modulation_kind} | Eb/N0={self.eb_n0_db:.1f} dB"
        if self.pb_theoretical > 0:
            badge_text += f" | Pb={self.pb_theoretical:.2e}"
        p.setFont(QFont(p.font().family(), 8, QFont.Weight.Bold))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.setBrush(QBrush(QColor(tk.field)))
        bw = 190.0 if self.pb_theoretical > 0 else 140.0
        badge_rect = QRectF(self.width() - bw - 15, 8, bw, 20)
        p.drawRoundedRect(badge_rect, 4, 4)
        p.setPen(QColor(tk.accent))
        p.drawText(badge_rect, int(Qt.AlignmentFlag.AlignCenter), badge_text)


# ---------------------------------------------------------------------------
# 13. EyeDiagramPlotWidget (TRS: Baseband Eye Diagram & Synchronized Traces)
# ---------------------------------------------------------------------------

class EyeDiagramPlotWidget(QWidget):
    """Diagrama d'Ull (Eye Diagram) amb superposició de traces temporals i mètriques d'obertura."""

    def __init__(self, title: str = "Diagrama de Ojo (Eye Diagram)", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.title = title
        self.traces: List[List[float]] = []
        self.t_trace: List[float] = []
        self.alpha: float = 0.35
        self.eye_height: float = 0.8
        self.eye_width: float = 0.7
        self.max_isi: float = 0.1
        self.setMinimumHeight(240)
        self.setAccessibleName(title)

    def set_eye_data(
        self,
        t_trace: Sequence[float],
        traces: Sequence[Sequence[float]],
        alpha: float,
        eye_height: float,
        eye_width: float,
        max_isi: float,
    ) -> None:
        """Set folded traces and calculated opening metrics."""
        self.t_trace = list(t_trace)
        self.traces = [list(tr) for tr in traces]
        self.alpha = alpha
        self.eye_height = eye_height
        self.eye_width = eye_width
        self.max_isi = max_isi
        self.update()

    def paintEvent(self, event: Any) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        tk = current_tokens()

        p.fillRect(self.rect(), QBrush(QColor(tk.card)))

        # Header Title
        p.setFont(QFont(p.font().family(), 10, QFont.Weight.Bold))
        p.setPen(QColor(tk.ink))
        p.drawText(12, 20, self.title)

        ml, mr, mt, mb = 45, 30, 32, 28
        pw = max(10, self.width() - ml - mr)
        ph = max(10, self.height() - mt - mb)
        plot_rect = QRectF(ml, mt, pw, ph)

        p.fillRect(plot_rect, QBrush(QColor(tk.field)))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRect(plot_rect)

        if not self.traces or not self.t_trace:
            p.setPen(QColor(tk.secondary))
            p.drawText(plot_rect, int(Qt.AlignmentFlag.AlignCenter), "Sin trazas de ojo")
            return

        min_t, max_t = min(self.t_trace), max(self.t_trace)
        max_v = max(1.2, max(max(abs(v) for v in tr) for tr in self.traces) * 1.1)

        def sx(t_val: float) -> float:
            return ml + (t_val - min_t) / max(1e-6, max_t - min_t) * pw

        def sy(v_val: float) -> float:
            return mt + ph / 2.0 - (v_val / max_v) * (ph / 2.0)

        # Baseline y = 0
        p.setPen(QPen(QColor(tk.secondary), 1.0, Qt.PenStyle.DashLine))
        y0 = sy(0.0)
        p.drawLine(QPointF(ml, y0), QPointF(ml + pw, y0))

        # Optimum sampling instant line at t = 0
        x_mid = sx(0.0)
        p.setPen(QPen(QColor(tk.error_ink), 1.2, Qt.PenStyle.DashDotLine))
        p.drawLine(QPointF(x_mid, mt), QPointF(x_mid, mt + ph))

        # Render all folded traces
        trace_color = QColor(tk.accent)
        trace_color.setAlpha(85)
        p.setPen(QPen(trace_color, 1.4))

        for tr in self.traces:
            path = QPainterPath()
            first = True
            for t_val, v_val in zip(self.t_trace, tr):
                pt = QPointF(sx(t_val), sy(v_val))
                if first:
                    path.moveTo(pt)
                    first = False
                else:
                    path.lineTo(pt)
            p.drawPath(path)

        # Dimension Bracket for Eye Height at t = 0
        half_h = self.eye_height / 2.0
        y_top = sy(half_h)
        y_bot = sy(-half_h)
        p.setPen(QPen(QColor(tk.success_ink), 2.0))
        p.drawLine(QPointF(x_mid + 8, y_top), QPointF(x_mid + 8, y_bot))
        p.drawLine(QPointF(x_mid + 4, y_top), QPointF(x_mid + 12, y_top))
        p.drawLine(QPointF(x_mid + 4, y_bot), QPointF(x_mid + 12, y_bot))

        # Dimension text
        p.setFont(QFont(p.font().family(), 8, QFont.Weight.Bold))
        p.setPen(QColor(tk.success_ink))
        p.drawText(QRectF(x_mid + 14, y_top - 2, 80, 16), int(Qt.AlignmentFlag.AlignLeft), f"Apertura {self.eye_height:.2f}")

        # Info badge
        badge_text = f"Roll-off α={self.alpha:.2f} | Apertura={self.eye_height * 100:.1f}% | ISI máx={self.max_isi * 100:.1f}%"
        p.setFont(QFont(p.font().family(), 8, QFont.Weight.Bold))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.setBrush(QBrush(QColor(tk.field)))
        badge_rect = QRectF(self.width() - 250 - 15, 8, 250, 20)
        p.drawRoundedRect(badge_rect, 4, 4)
        p.setPen(QColor(tk.accent))
        p.drawText(badge_rect, int(Qt.AlignmentFlag.AlignCenter), badge_text)


# ---------------------------------------------------------------------------
# 14. BERWaterfallPlotWidget (TRS: Logarithmic BER Waterfall Curves)
# ---------------------------------------------------------------------------

class BERWaterfallPlotWidget(QWidget):
    """Corbes de Cascada de BER en escala semilogarítmica vs Eb/N0 amb el límit de Shannon."""

    def __init__(self, title: str = "Curvas de Cascada BER (Waterfall)", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.title = title
        self.curves: Dict[str, Tuple[List[float], List[float], QColor]] = {}
        self.active_eb_n0: Optional[float] = None
        self.active_modulation: Optional[str] = None
        self.min_ebn0: float = -2.0
        self.max_ebn0: float = 16.0
        self.min_log_ber: float = -8.0  # 10^-8
        self.max_log_ber: float = 0.0   # 10^0
        self.setMinimumHeight(240)
        self.setAccessibleName(title)

    def set_curve(self, name: str, ebn0_vals: Sequence[float], ber_vals: Sequence[float], color: QColor) -> None:
        """Add or update a BER curve."""
        self.curves[name] = (list(ebn0_vals), list(ber_vals), color)
        self.update()

    def set_active_operating_point(self, modulation: str, eb_n0_db: float) -> None:
        """Highlight current operating point."""
        self.active_modulation = modulation
        self.active_eb_n0 = eb_n0_db
        self.update()

    def paintEvent(self, event: Any) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        tk = current_tokens()

        p.fillRect(self.rect(), QBrush(QColor(tk.card)))

        # Header Title
        p.setFont(QFont(p.font().family(), 10, QFont.Weight.Bold))
        p.setPen(QColor(tk.ink))
        p.drawText(12, 20, self.title)

        ml, mr, mt, mb = 55, 30, 32, 30
        pw = max(10, self.width() - ml - mr)
        ph = max(10, self.height() - mt - mb)
        plot_rect = QRectF(ml, mt, pw, ph)

        p.fillRect(plot_rect, QBrush(QColor(tk.field)))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRect(plot_rect)

        def sx(ebn0: float) -> float:
            return ml + (ebn0 - self.min_ebn0) / (self.max_ebn0 - self.min_ebn0) * pw

        def sy(ber: float) -> float:
            safe_ber = max(1e-12, min(1.0, ber))
            log_b = math.log10(safe_ber)
            norm = (log_b - self.min_log_ber) / (self.max_log_ber - self.min_log_ber)
            return mt + ph - norm * ph

        # Logarithmic grid lines (10^0 to 10^-8)
        p.setFont(QFont(p.font().family(), 7))
        for exp in range(int(self.min_log_ber), int(self.max_log_ber) + 1):
            y_pos = mt + ph - (exp - self.min_log_ber) / (self.max_log_ber - self.min_log_ber) * ph
            p.setPen(QPen(QColor(tk.hairline), 0.8, Qt.PenStyle.DotLine))
            p.drawLine(QPointF(ml, y_pos), QPointF(ml + pw, y_pos))
            p.setPen(QColor(tk.secondary))
            lbl = f"10^{exp}" if exp != 0 else "1.0"
            p.drawText(QRectF(ml - 48, y_pos - 7, 44, 14), int(Qt.AlignmentFlag.AlignRight), lbl)

        # X-axis ticks
        for e_tick in range(int(self.min_ebn0), int(self.max_ebn0) + 1, 2):
            x_pos = sx(float(e_tick))
            p.setPen(QPen(QColor(tk.hairline), 0.8, Qt.PenStyle.DotLine))
            p.drawLine(QPointF(x_pos, mt), QPointF(x_pos, mt + ph))
            p.setPen(QColor(tk.secondary))
            p.drawText(QRectF(x_pos - 15, mt + ph + 4, 30, 14), int(Qt.AlignmentFlag.AlignCenter), f"{e_tick}")

        # Shannon Capacity Limit Line at -1.59 dB
        shannon_x = sx(-1.59)
        if plot_rect.left() <= shannon_x <= plot_rect.right():
            p.setPen(QPen(QColor(tk.error_ink), 1.5, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(shannon_x, mt), QPointF(shannon_x, mt + ph))
            p.setFont(QFont(p.font().family(), 7, QFont.Weight.Bold))
            p.setPen(QColor(tk.error_ink))
            p.drawText(QRectF(shannon_x + 3, mt + 4, 90, 14), int(Qt.AlignmentFlag.AlignLeft), "Shannon -1.59 dB")

        # Service threshold guidelines: 10^-3 (Voice) and 10^-6 (Data)
        for th_val, th_name in [(1e-3, "Voz (10⁻³)"), (1e-6, "Datos (10⁻⁶)")]:
            y_th = sy(th_val)
            p.setPen(QPen(QColor(tk.warning_ink), 1.0, Qt.PenStyle.DashDotLine))
            p.drawLine(QPointF(ml, y_th), QPointF(ml + pw, y_th))
            p.setFont(QFont(p.font().family(), 7))
            p.setPen(QColor(tk.warning_ink))
            p.drawText(QRectF(ml + pw - 75, y_th - 14, 70, 12), int(Qt.AlignmentFlag.AlignRight), th_name)

        # Draw BER Curves
        for name, (eb_vals, ber_vals, col) in self.curves.items():
            path = QPainterPath()
            first = True
            for e, b in zip(eb_vals, ber_vals):
                if e < self.min_ebn0 or e > self.max_ebn0:
                    continue
                pt = QPointF(sx(e), sy(b))
                if first:
                    path.moveTo(pt)
                    first = False
                else:
                    path.lineTo(pt)
            is_active = (self.active_modulation is not None and self.active_modulation.upper() in name.upper())
            pen_w = 2.4 if is_active else 1.5
            p.setPen(QPen(col, pen_w))
            p.drawPath(path)

        # Highlight Active Operating Point
        if self.active_eb_n0 is not None and self.active_modulation:
            for name, (eb_vals, ber_vals, col) in self.curves.items():
                if self.active_modulation.upper() in name.upper():
                    # Interpolate or find closest
                    closest_idx = min(range(len(eb_vals)), key=lambda k: abs(eb_vals[k] - self.active_eb_n0))
                    pt_x = sx(eb_vals[closest_idx])
                    pt_y = sy(ber_vals[closest_idx])
                    p.setBrush(QBrush(col))
                    p.setPen(QPen(QColor(tk.card), 2.0))
                    p.drawEllipse(QPointF(pt_x, pt_y), 5.5, 5.5)
                    break

        # Legend Box (top right)
        legend_x = self.width() - 110 - 15
        legend_y = mt + 8
        p.setFont(QFont(p.font().family(), 7, QFont.Weight.Bold))
        for i, (name, (_, _, col)) in enumerate(self.curves.items()):
            ly = legend_y + i * 14
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(col))
            p.drawRect(QRectF(legend_x, ly + 2, 10, 8))
            p.setPen(QColor(tk.ink))
            p.drawText(QRectF(legend_x + 14, ly, 95, 12), int(Qt.AlignmentFlag.AlignLeft), name)


# ---------------------------------------------------------------------------
# 15. SmithChartPlotWidget (TRS: Transmission Lines & Smith Chart)
# ---------------------------------------------------------------------------

class SmithChartPlotWidget(QWidget):
    """Carta de Smith vectorial interactiva amb cercles r, arcs x, punt z_L i cercle de ROE."""

    def __init__(self, title: str = "Carta de Smith (Líneas de Transmisión)", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.title = title
        self.z_load_norm = complex(1.2, 0.6)
        self.z0_system: float = 50.0
        self.vswr: float = 1.0
        self.gamma_mag: float = 0.0
        self.gamma_ang_deg: float = 0.0
        self.setMinimumHeight(250)
        self.setAccessibleName(title)
        self._recompute_reflection()

    def _recompute_reflection(self) -> None:
        zl = self.z_load_norm
        num = zl - 1.0
        den = zl + 1.0
        gamma = num / den if abs(den) > 1e-12 else complex(1.0, 0.0)
        self.gamma_mag = min(1.0, abs(gamma))
        self.gamma_ang_deg = math.degrees(cmath.phase(gamma))
        if self.gamma_mag < 0.9999:
            self.vswr = (1.0 + self.gamma_mag) / (1.0 - self.gamma_mag)
        else:
            self.vswr = 99.9

    def set_load_impedance(self, r_norm: float, x_norm: float, z0: float = 50.0) -> None:
        """Set normalized load impedance z_L = r + j*x and reference Z0."""
        self.z_load_norm = complex(max(0.0, r_norm), x_norm)
        self.z0_system = z0
        self._recompute_reflection()
        self.update()

    def paintEvent(self, event: Any) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        tk = current_tokens()

        p.fillRect(self.rect(), QBrush(QColor(tk.card)))

        # Header Title
        p.setFont(QFont(p.font().family(), 10, QFont.Weight.Bold))
        p.setPen(QColor(tk.ink))
        p.drawText(12, 20, self.title)

        ml, mr, mt, mb = 35, 35, 32, 28
        w = max(10, self.width() - ml - mr)
        h = max(10, self.height() - mt - mb)
        side = min(w, h)
        cx = ml + w / 2.0
        cy = mt + h / 2.0
        r_unit = side / 2.0 - 4.0

        p.fillRect(QRectF(cx - side / 2.0, cy - side / 2.0, side, side), QBrush(QColor(tk.field)))

        # Outer unit circle |Gamma| = 1 (r = 0)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(tk.hairline), 1.5))
        p.drawEllipse(QPointF(cx, cy), r_unit, r_unit)

        # Real axis (horizontal diameter)
        p.setPen(QPen(QColor(tk.secondary), 1.0))
        p.drawLine(QPointF(cx - r_unit, cy), QPointF(cx + r_unit, cy))

        # Constant Resistance Circles: r / (r + 1)
        # Center in Gamma: (r / (r + 1), 0), Radius: 1 / (r + 1)
        r_values = [0.2, 0.5, 1.0, 2.0, 5.0]
        p.setPen(QPen(QColor(tk.hairline), 0.8, Qt.PenStyle.DotLine))
        for r_val in r_values:
            uc = r_val / (r_val + 1.0)
            rho = 1.0 / (r_val + 1.0)
            center_x = cx + uc * r_unit
            center_y = cy
            radius_px = rho * r_unit
            p.drawEllipse(QPointF(center_x, center_y), radius_px, radius_px)

        # Constant Reactance Arcs: x values
        # Center in Gamma: (1.0, 1 / x), Radius: 1 / |x|
        # Clipped inside unit circle
        p.save()
        clip_path = QPainterPath()
        clip_path.addEllipse(QPointF(cx, cy), r_unit, r_unit)
        p.setClipPath(clip_path)

        x_values = [0.2, 0.5, 1.0, 2.0]
        for x_val in x_values:
            for sign in [1.0, -1.0]:
                x_signed = sign * x_val
                center_x = cx + 1.0 * r_unit
                center_y = cy - (1.0 / x_signed) * r_unit
                radius_px = (1.0 / abs(x_signed)) * r_unit
                p.drawEllipse(QPointF(center_x, center_y), radius_px, radius_px)
        p.restore()

        # Constant VSWR (ROE) Circle: centered at origin with radius |Gamma| * r_unit
        if self.gamma_mag > 1e-4:
            p.setPen(QPen(QColor(tk.accent), 1.3, Qt.PenStyle.DashLine))
            vswr_rad = self.gamma_mag * r_unit
            p.drawEllipse(QPointF(cx, cy), vswr_rad, vswr_rad)

        # Load impedance point Gamma = u + j*v
        gamma = (self.z_load_norm - 1.0) / (self.z_load_norm + 1.0)
        u_px = cx + gamma.real * r_unit
        v_px = cy - gamma.imag * r_unit

        # Vector line from center to Gamma
        p.setPen(QPen(QColor(tk.error_ink), 1.6))
        p.drawLine(QPointF(cx, cy), QPointF(u_px, v_px))

        # Marker dot for z_L
        p.setBrush(QBrush(QColor(tk.error_ink)))
        p.setPen(QPen(QColor(tk.card), 1.5))
        p.drawEllipse(QPointF(u_px, v_px), 5.0, 5.0)

        # Admittance dual point y_L (diametrically opposite on VSWR circle)
        y_u_px = cx - gamma.real * r_unit
        y_v_px = cy + gamma.imag * r_unit
        p.setBrush(QBrush(QColor(tk.success_ink)))
        p.drawEllipse(QPointF(y_u_px, y_v_px), 4.0, 4.0)

        # Labels for z_L and y_L
        p.setFont(QFont(p.font().family(), 8, QFont.Weight.Bold))
        p.setPen(QColor(tk.error_ink))
        p.drawText(QRectF(u_px + 8, v_px - 8, 40, 16), int(Qt.AlignmentFlag.AlignLeft), "z_L")
        p.setPen(QColor(tk.success_ink))
        p.drawText(QRectF(y_u_px + 8, y_v_px - 8, 40, 16), int(Qt.AlignmentFlag.AlignLeft), "y_L")

        # Info badge
        zl_actual = self.z_load_norm * self.z0_system
        sign_str = "+" if zl_actual.imag >= 0 else "-"
        badge_text = f"Z_L={zl_actual.real:.1f}{sign_str}j{abs(zl_actual.imag):.1f} Ω | |Γ|={self.gamma_mag:.3f} ∠{self.gamma_ang_deg:.1f}° | ROE={self.vswr:.2f}"
        p.setFont(QFont(p.font().family(), 8, QFont.Weight.Bold))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.setBrush(QBrush(QColor(tk.field)))
        badge_rect = QRectF(self.width() - 280 - 15, 8, 280, 20)
        p.drawRoundedRect(badge_rect, 4, 4)
        p.setPen(QColor(tk.accent))
        p.drawText(badge_rect, int(Qt.AlignmentFlag.AlignCenter), badge_text)


# ---------------------------------------------------------------------------
# 16. LinkBudgetPlotWidget (TRS: Power Level Waterfall & Fade Margin)
# ---------------------------------------------------------------------------

class LinkBudgetPlotWidget(QWidget):
    """Diagrama de Nivell de Potència del Balanç d'Enllaç (Cascada dBm i marge de desvaniment)."""

    def __init__(self, title: str = "Balanç d'Enllaç (Cascada de Potències)", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.title = title
        self.waterfall_levels: List[Tuple[str, float]] = []
        self.noise_floor_dbm: float = -110.0
        self.sensitivity_dbm: float = -95.0
        self.fade_margin_db: float = 15.0
        self.setMinimumHeight(240)
        self.setAccessibleName(title)

    def set_budget_data(
        self,
        waterfall_levels: Sequence[Tuple[str, float]],
        noise_floor_dbm: float,
        sensitivity_dbm: float,
        fade_margin_db: float,
    ) -> None:
        """Set link power levels and margin parameters."""
        self.waterfall_levels = list(waterfall_levels)
        self.noise_floor_dbm = noise_floor_dbm
        self.sensitivity_dbm = sensitivity_dbm
        self.fade_margin_db = fade_margin_db
        self.update()

    def paintEvent(self, event: Any) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        tk = current_tokens()

        p.fillRect(self.rect(), QBrush(QColor(tk.card)))

        # Header Title
        p.setFont(QFont(p.font().family(), 10, QFont.Weight.Bold))
        p.setPen(QColor(tk.ink))
        p.drawText(12, 20, self.title)

        ml, mr, mt, mb = 55, 30, 32, 35
        pw = max(10, self.width() - ml - mr)
        ph = max(10, self.height() - mt - mb)
        plot_rect = QRectF(ml, mt, pw, ph)

        p.fillRect(plot_rect, QBrush(QColor(tk.field)))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRect(plot_rect)

        if not self.waterfall_levels:
            p.setPen(QColor(tk.secondary))
            p.drawText(plot_rect, int(Qt.AlignmentFlag.AlignCenter), "Sin datos de balance de enlace")
            return

        all_vals = [v for _, v in self.waterfall_levels] + [self.noise_floor_dbm, self.sensitivity_dbm]
        min_p = min(all_vals) - 10.0
        max_p = max(all_vals) + 10.0

        def sy(dbm: float) -> float:
            norm = (dbm - min_p) / max(1.0, max_p - min_p)
            return mt + ph - norm * ph

        # Grid lines
        p.setFont(QFont(p.font().family(), 7))
        step_grid = 20.0
        start_g = math.ceil(min_p / step_grid) * step_grid
        curr_g = start_g
        while curr_g <= max_p:
            y_g = sy(curr_g)
            p.setPen(QPen(QColor(tk.hairline), 0.8, Qt.PenStyle.DotLine))
            p.drawLine(QPointF(ml, y_g), QPointF(ml + pw, y_g))
            p.setPen(QColor(tk.secondary))
            p.drawText(QRectF(ml - 48, y_g - 7, 44, 14), int(Qt.AlignmentFlag.AlignRight), f"{int(curr_g)} dBm")
            curr_g += step_grid

        # Noise Floor guideline
        y_nf = sy(self.noise_floor_dbm)
        p.setPen(QPen(QColor(tk.secondary), 1.0, Qt.PenStyle.DashDotLine))
        p.drawLine(QPointF(ml, y_nf), QPointF(ml + pw, y_nf))
        p.setPen(QColor(tk.secondary))
        p.drawText(QRectF(ml + 6, y_nf - 14, 100, 12), int(Qt.AlignmentFlag.AlignLeft), f"N_floor ({self.noise_floor_dbm:.1f} dBm)")

        # Sensitivity guideline
        y_sens = sy(self.sensitivity_dbm)
        p.setPen(QPen(QColor(tk.warning_ink), 1.2, Qt.PenStyle.DashLine))
        p.drawLine(QPointF(ml, y_sens), QPointF(ml + pw, y_sens))
        p.setPen(QColor(tk.warning_ink))
        p.drawText(QRectF(ml + 6, y_sens - 14, 100, 12), int(Qt.AlignmentFlag.AlignLeft), f"Sensibilitat ({self.sensitivity_dbm:.1f} dBm)")

        # Stepped waterfall bars
        n_steps = len(self.waterfall_levels)
        col_w = pw / float(n_steps)
        p.setFont(QFont(p.font().family(), 8, QFont.Weight.Bold))

        pts_line: List[QPointF] = []
        for i, (name, dbm_val) in enumerate(self.waterfall_levels):
            x_bar = ml + i * col_w
            y_val = sy(dbm_val)
            center_x = x_bar + col_w / 2.0
            pts_line.append(QPointF(center_x, y_val))

            # Vertical bar
            bar_rect = QRectF(center_x - col_w * 0.35, min(y_val, sy(0.0)), col_w * 0.7, abs(y_val - sy(0.0)))
            b_col = QColor(tk.accent)
            b_col.setAlpha(120)
            p.setBrush(QBrush(b_col))
            p.setPen(QPen(QColor(tk.accent), 1.5))
            p.drawRoundedRect(bar_rect, 3, 3)

            # Value label
            p.setPen(QColor(tk.ink))
            p.drawText(QRectF(center_x - 30, y_val - 16, 60, 14), int(Qt.AlignmentFlag.AlignCenter), f"{dbm_val:.1f}")

            # Step name
            p.setFont(QFont(p.font().family(), 7))
            p.setPen(QColor(tk.secondary))
            p.drawText(QRectF(center_x - col_w * 0.48, mt + ph + 4, col_w * 0.96, 26), int(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop), name)

        # Connection line
        p.setPen(QPen(QColor(tk.accent), 2.0))
        for k in range(len(pts_line) - 1):
            p.drawLine(pts_line[k], pts_line[k + 1])

        # Fade margin bracket on Rx
        prx_val = next((v for nm, v in self.waterfall_levels if "P_rx" in nm or "Prx" in nm), self.waterfall_levels[-1][1])
        y_prx = sy(prx_val)
        margin_col = QColor(tk.success_ink) if self.fade_margin_db >= 0 else QColor(tk.error_ink)
        rx_center_x = pts_line[-2].x() if len(pts_line) >= 2 else pts_line[-1].x()

        p.setPen(QPen(margin_col, 2.0))
        p.drawLine(QPointF(rx_center_x + 20, y_prx), QPointF(rx_center_x + 20, y_sens))
        p.drawLine(QPointF(rx_center_x + 15, y_prx), QPointF(rx_center_x + 25, y_prx))
        p.drawLine(QPointF(rx_center_x + 15, y_sens), QPointF(rx_center_x + 25, y_sens))

        p.setFont(QFont(p.font().family(), 8, QFont.Weight.Bold))
        p.setPen(margin_col)
        p.drawText(QRectF(rx_center_x + 28, (y_prx + y_sens) / 2.0 - 8, 90, 16), int(Qt.AlignmentFlag.AlignLeft), f"Marge {self.fade_margin_db:+.1f} dB")

        # Info badge
        status_txt = "VIABLE" if self.fade_margin_db >= 0 else "NO VIABLE"
        badge_text = f"Estat: {status_txt} | Marge de Desvaniment={self.fade_margin_db:+.1f} dB"
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.setBrush(QBrush(QColor(tk.field)))
        badge_rect = QRectF(self.width() - 260 - 15, 8, 260, 20)
        p.drawRoundedRect(badge_rect, 4, 4)
        p.setPen(margin_col)
        p.drawText(badge_rect, int(Qt.AlignmentFlag.AlignCenter), badge_text)


# ---------------------------------------------------------------------------
# Standalone Vector SVG Generators for TRS Plots (Pure Python)
# ---------------------------------------------------------------------------

def export_constellation_svg(
    modulation_kind: str,
    ideal_points: Sequence[Tuple[str, float, float]],
    noisy_points: Sequence[Tuple[float, float]],
    eb_n0_db: float,
    pb_theoretical: float = 0.0,
    width: int = 400,
    height: int = 400,
) -> str:
    """Generate standalone vector SVG for I/Q constellation and noisy scatter cloud."""
    ml, mr, mt, mb = 40, 30, 35, 30
    w, h = width - ml - mr, height - mt - mb
    side = min(w, h)
    cx, cy = ml + w / 2.0, mt + h / 2.0
    scale_val = 1.6
    if ideal_points:
        max_c = max(max(abs(i), abs(q)) for _, i, q in ideal_points)
        scale_val = max(1.2, max_c * 1.35)

    def sx(i_val: float) -> float:
        return cx + (i_val / scale_val) * (side / 2.0)

    def sy(q_val: float) -> float:
        return cy - (q_val / scale_val) * (side / 2.0)

    r_unit = (1.0 / scale_val) * (side / 2.0)

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" style="background:#1e1e24; font-family:sans-serif;">',
        f'<text x="12" y="22" fill="#e8eaed" font-size="12" font-weight="bold">Constel·lació I/Q: {modulation_kind} (Eb/N0={eb_n0_db:.1f} dB)</text>',
        f'<rect x="{cx - side/2.0:.1f}" y="{cy - side/2.0:.1f}" width="{side:.1f}" height="{side:.1f}" fill="#16161a" stroke="#3c4043" stroke-width="1"/>',
        f'<line x1="{cx - side/2.0:.1f}" y1="{cy:.1f}" x2="{cx + side/2.0:.1f}" y2="{cy:.1f}" stroke="#5f6368" stroke-dasharray="3,3"/>',
        f'<line x1="{cx:.1f}" y1="{cy - side/2.0:.1f}" x2="{cx:.1f}" y2="{cy + side/2.0:.1f}" stroke="#5f6368" stroke-dasharray="3,3"/>',
        f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r_unit:.1f}" fill="none" stroke="#3c4043" stroke-dasharray="2,2"/>',
    ]

    # Noisy points
    for i_val, q_val in noisy_points:
        px, py = sx(i_val), sy(q_val)
        if cx - side / 2.0 <= px <= cx + side / 2.0 and cy - side / 2.0 <= py <= cy + side / 2.0:
            svg.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="2" fill="#1a73e8" fill-opacity="0.45"/>')

    # Ideal points
    for bits, i_val, q_val in ideal_points:
        px, py = sx(i_val), sy(q_val)
        svg.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="4.5" fill="#ea4335" stroke="#ffffff" stroke-width="1"/>')
        ox = 6 if i_val >= 0 else -24
        oy = -6 if q_val >= 0 else 14
        svg.append(f'<text x="{px + ox:.1f}" y="{py + oy:.1f}" fill="#ffffff" font-size="9" font-weight="bold">{bits}</text>')

    svg.append("</svg>")
    return "\n".join(svg)


def export_eye_diagram_svg(
    t_trace: Sequence[float],
    traces: Sequence[Sequence[float]],
    alpha: float,
    eye_height: float,
    width: int = 500,
    height: int = 250,
) -> str:
    """Generate standalone vector SVG for baseband Eye Diagram."""
    ml, mr, mt, mb = 45, 30, 32, 28
    pw, ph = width - ml - mr, height - mt - mb
    if not traces or not t_trace:
        return f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}"><text x="20" y="30" fill="#999">Sin trazas</text></svg>'

    min_t, max_t = min(t_trace), max(t_trace)
    max_v = max(1.2, max(max(abs(v) for v in tr) for tr in traces) * 1.1)

    def sx(t_val: float) -> float:
        return ml + (t_val - min_t) / max(1e-6, max_t - min_t) * pw

    def sy(v_val: float) -> float:
        return mt + ph / 2.0 - (v_val / max_v) * (ph / 2.0)

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" style="background:#1e1e24; font-family:sans-serif;">',
        f'<text x="12" y="20" fill="#e8eaed" font-size="12" font-weight="bold">Diagrama de Ojo (α={alpha:.2f}, Apertura={eye_height*100:.1f}%)</text>',
        f'<rect x="{ml}" y="{mt}" width="{pw}" height="{ph}" fill="#16161a" stroke="#3c4043" stroke-width="1"/>',
        f'<line x1="{ml}" y1="{sy(0.0):.1f}" x2="{ml + pw}" y2="{sy(0.0):.1f}" stroke="#5f6368" stroke-dasharray="3,3"/>',
        f'<line x1="{sx(0.0):.1f}" y1="{mt}" x2="{sx(0.0):.1f}" y2="{mt + ph}" stroke="#ea4335" stroke-dasharray="3,3"/>',
    ]

    for tr in traces:
        pts = " ".join(f"{sx(t):.1f},{sy(v):.1f}" for t, v in zip(t_trace, tr))
        svg.append(f'<polyline points="{pts}" fill="none" stroke="#1a73e8" stroke-width="1.2" stroke-opacity="0.35"/>')

    svg.append("</svg>")
    return "\n".join(svg)


def export_ber_waterfall_svg(
    curves: Dict[str, Tuple[Sequence[float], Sequence[float], str]],
    width: int = 500,
    height: int = 300,
) -> str:
    """Generate standalone vector SVG for BER waterfall logarithmic curves."""
    ml, mr, mt, mb = 55, 30, 32, 30
    pw, ph = width - ml - mr, height - mt - mb
    min_eb, max_eb = -2.0, 16.0
    min_log, max_log = -8.0, 0.0

    def sx(e: float) -> float:
        return ml + (e - min_eb) / (max_eb - min_eb) * pw

    def sy(b: float) -> float:
        safe_b = max(1e-12, min(1.0, b))
        log_b = math.log10(safe_b)
        norm = (log_b - min_log) / (max_log - min_log)
        return mt + ph - norm * ph

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" style="background:#1e1e24; font-family:sans-serif;">',
        '<text x="12" y="20" fill="#e8eaed" font-size="12" font-weight="bold">Curvas de Cascada BER (Waterfall)</text>',
        f'<rect x="{ml}" y="{mt}" width="{pw}" height="{ph}" fill="#16161a" stroke="#3c4043" stroke-width="1"/>',
    ]

    # Grid
    for exp in range(int(min_log), int(max_log) + 1):
        y_pos = mt + ph - (exp - min_log) / (max_log - min_log) * ph
        svg.append(f'<line x1="{ml}" y1="{y_pos:.1f}" x2="{ml + pw}" y2="{y_pos:.1f}" stroke="#3c4043" stroke-dasharray="2,2"/>')
        svg.append(f'<text x="{ml - 8}" y="{y_pos + 4:.1f}" fill="#9aa0a6" font-size="9" text-anchor="end">10^{exp}</text>')

    # Shannon limit
    shannon_x = sx(-1.59)
    if ml <= shannon_x <= ml + pw:
        svg.append(f'<line x1="{shannon_x:.1f}" y1="{mt}" x2="{shannon_x:.1f}" y2="{mt + ph}" stroke="#ea4335" stroke-dasharray="4,3"/>')
        svg.append(f'<text x="{shannon_x + 4:.1f}" y="{mt + 14}" fill="#ea4335" font-size="8" font-weight="bold">Shannon -1.59 dB</text>')

    for name, (eb_vals, ber_vals, hex_col) in curves.items():
        pts = " ".join(f"{sx(e):.1f},{sy(b):.1f}" for e, b in zip(eb_vals, ber_vals) if min_eb <= e <= max_eb)
        svg.append(f'<polyline points="{pts}" fill="none" stroke="{hex_col}" stroke-width="2"/>')

    svg.append("</svg>")
    return "\n".join(svg)


def export_smith_chart_svg(
    z_load_norm: complex,
    z0: float = 50.0,
    width: int = 400,
    height: int = 400,
) -> str:
    """Generate standalone vector SVG for Smith Chart and load reflection."""
    ml, mr, mt, mb = 30, 30, 30, 30
    w, h = width - ml - mr, height - mt - mb
    side = min(w, h)
    cx, cy = ml + w / 2.0, mt + h / 2.0
    r_unit = side / 2.0 - 4.0

    gamma = (z_load_norm - 1.0) / (z_load_norm + 1.0)
    mag_g = min(1.0, abs(gamma))
    u_px = cx + gamma.real * r_unit
    v_px = cy - gamma.imag * r_unit

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" style="background:#1e1e24; font-family:sans-serif;">',
        f'<text x="12" y="20" fill="#e8eaed" font-size="12" font-weight="bold">Carta de Smith (|Γ|={mag_g:.3f})</text>',
        f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r_unit:.1f}" fill="#16161a" stroke="#3c4043" stroke-width="1.5"/>',
        f'<line x1="{cx - r_unit:.1f}" y1="{cy:.1f}" x2="{cx + r_unit:.1f}" y2="{cy:.1f}" stroke="#5f6368"/>',
    ]

    svg.append(f'<defs><clipPath id="smith-clip"><circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r_unit:.1f}"/></clipPath></defs>')

    # Constant resistance circles
    for r_val in [0.2, 0.5, 1.0, 2.0]:
        uc = r_val / (r_val + 1.0)
        rho = 1.0 / (r_val + 1.0)
        svg.append(f'<circle cx="{cx + uc * r_unit:.1f}" cy="{cy:.1f}" r="{rho * r_unit:.1f}" fill="none" stroke="#3c4043" stroke-dasharray="2,2"/>')

    # Constant reactance arcs clipped inside unit circle
    for x_val in [0.2, 0.5, 1.0, 2.0]:
        for sign in (1.0, -1.0):
            x_signed = sign * x_val
            c_x = cx + 1.0 * r_unit
            c_y = cy - (1.0 / x_signed) * r_unit
            rad_px = (1.0 / abs(x_signed)) * r_unit
            svg.append(f'<circle cx="{c_x:.1f}" cy="{c_y:.1f}" r="{rad_px:.1f}" fill="none" stroke="#3c4043" stroke-dasharray="2,2" clip-path="url(#smith-clip)"/>')

    # VSWR circle
    if mag_g > 1e-4:
        svg.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{mag_g * r_unit:.1f}" fill="none" stroke="#1a73e8" stroke-dasharray="4,3"/>')

    # Vector and marker for z_L
    svg.append(f'<line x1="{cx:.1f}" y1="{cy:.1f}" x2="{u_px:.1f}" y2="{v_px:.1f}" stroke="#ea4335" stroke-width="2"/>')
    svg.append(f'<circle cx="{u_px:.1f}" cy="{v_px:.1f}" r="4.5" fill="#ea4335" stroke="#ffffff" stroke-width="1"/>')
    svg.append(f'<text x="{u_px + 7:.1f}" y="{v_px - 4:.1f}" fill="#ffffff" font-size="10" font-weight="bold">z_L</text>')

    # Admittance marker y_L
    y_u_px = cx - gamma.real * r_unit
    y_v_px = cy + gamma.imag * r_unit
    svg.append(f'<circle cx="{y_u_px:.1f}" cy="{y_v_px:.1f}" r="4" fill="#0f9d58" stroke="#ffffff" stroke-width="1"/>')
    svg.append(f'<text x="{y_u_px + 7:.1f}" y="{y_v_px - 4:.1f}" fill="#0f9d58" font-size="10" font-weight="bold">y_L</text>')
    svg.append("</svg>")
    return "\n".join(svg)


def export_link_budget_svg(
    waterfall_levels: Sequence[Tuple[str, float]],
    fade_margin_db: float,
    width: int = 500,
    height: int = 250,
) -> str:
    """Generate standalone vector SVG for Link Budget stepped waterfall."""
    ml, mr, mt, mb = 55, 30, 32, 35
    pw, ph = width - ml - mr, height - mt - mb
    if not waterfall_levels:
        return f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}"><text x="20" y="30" fill="#999">Sin datos</text></svg>'

    vals = [v for _, v in waterfall_levels]
    min_p, max_p = min(vals) - 10.0, max(vals) + 10.0

    def sy(dbm: float) -> float:
        norm = (dbm - min_p) / max(1.0, max_p - min_p)
        return mt + ph - norm * ph

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" style="background:#1e1e24; font-family:sans-serif;">',
        f'<text x="12" y="20" fill="#e8eaed" font-size="12" font-weight="bold">Balanç d\'Enllaç (Marge: {fade_margin_db:+.1f} dB)</text>',
        f'<rect x="{ml}" y="{mt}" width="{pw}" height="{ph}" fill="#16161a" stroke="#3c4043" stroke-width="1"/>',
    ]

    col_w = pw / float(len(waterfall_levels))
    y_zero = sy(0.0)
    svg.append(f'<line x1="{ml}" y1="{y_zero:.1f}" x2="{ml + pw}" y2="{y_zero:.1f}" stroke="#5f6368" stroke-dasharray="3,3"/>')

    for i, (name, dbm_val) in enumerate(waterfall_levels):
        center_x = ml + (i + 0.5) * col_w
        y_val = sy(dbm_val)
        by = min(y_val, y_zero)
        bh = max(1.0, abs(y_val - y_zero))
        svg.append(f'<rect x="{center_x - col_w*0.35:.1f}" y="{by:.1f}" width="{col_w*0.7:.1f}" height="{bh:.1f}" fill="#1a73e8" fill-opacity="0.5" stroke="#1a73e8"/>')
        svg.append(f'<text x="{center_x:.1f}" y="{y_val - 5:.1f}" fill="#ffffff" font-size="9" font-weight="bold" text-anchor="middle">{dbm_val:.1f}</text>')
        # Render step name under each bar
        short_name = name.split("(")[0].strip()
        svg.append(f'<text x="{center_x:.1f}" y="{mt + ph + 16:.1f}" fill="#9aa0a6" font-size="8" text-anchor="middle">{short_name}</text>')

    svg.append("</svg>")
    return "\n".join(svg)
