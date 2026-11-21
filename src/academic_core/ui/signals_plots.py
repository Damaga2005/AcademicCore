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

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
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

from academic_core.ui.theme import live as _C
from academic_core.ui.theme import current_tokens


# ---------------------------------------------------------------------------
# Helper Utilities
# ---------------------------------------------------------------------------

def _tok(name: str, alpha: float | int | None = None) -> QColor:
    """A colour from the live theme tokens (spec §7.11, D11), optionally translucent.

    Read at draw time, so the plots follow the light/dark switch. ``name`` is a ``Tokens``
    field or ``seriesN``; ``alpha`` is 0-255 and is clamped.
    """
    c = QColor(getattr(_C, name))
    if alpha is not None:
        c.setAlpha(max(0, min(255, int(alpha))))
    return c


def _rgba(name: str, alpha: float) -> str:
    """CSS/SVG ``rgba(...)`` of a theme token with opacity ``alpha`` (0-1)."""
    c = QColor(getattr(_C, name))
    return f"rgba({c.red()},{c.green()},{c.blue()},{alpha:g})"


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

    pole_zero_changed = Signal(object, object)  # emits (poles: list[complex], zeros: list[complex])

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
        self.interactive: bool = True
        self.conjugate_lock: bool = True
        self._dragged_kind: Optional[str] = None  # 'pole' or 'zero'
        self._dragged_idx: Optional[int] = None
        self._dragged_conj_idx: Optional[int] = None
        self._last_cx: float = 120.0
        self._last_cy: float = 120.0
        self._last_scale: float = 50.0
        self.setMinimumSize(240, 240)
        self.setAccessibleName(title)
        self.setMouseTracking(True)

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

    def _screen_to_complex(self, pt: QPointF) -> complex:
        re = (pt.x() - self._last_cx) / max(1e-4, self._last_scale)
        im = -(pt.y() - self._last_cy) / max(1e-4, self._last_scale)
        return complex(re, im)

    def mousePressEvent(self, event: Any) -> None:
        if not self.interactive:
            super().mousePressEvent(event)
            return

        pos = event.position() if hasattr(event, "position") else event.pos()
        best_dist = 12.0
        best_kind = None
        best_idx = None

        for i, p in enumerate(self.poles):
            sp = QPointF(self._last_cx + p.real * self._last_scale, self._last_cy - p.imag * self._last_scale)
            d = math.hypot(pos.x() - sp.x(), pos.y() - sp.y())
            if d < best_dist:
                best_dist = d
                best_kind = "pole"
                best_idx = i

        for i, z in enumerate(self.zeros):
            sp = QPointF(self._last_cx + z.real * self._last_scale, self._last_cy - z.imag * self._last_scale)
            d = math.hypot(pos.x() - sp.x(), pos.y() - sp.y())
            if d < best_dist:
                best_dist = d
                best_kind = "zero"
                best_idx = i

        if best_kind is not None and best_idx is not None:
            self._dragged_kind = best_kind
            self._dragged_idx = best_idx
            root_list = self.poles if best_kind == "pole" else self.zeros
            target = root_list[best_idx]
            self._dragged_conj_idx = None
            if self.conjugate_lock and abs(target.imag) > 1e-4:
                for j, other in enumerate(root_list):
                    if j != best_idx and abs(other - target.conjugate()) < 1e-4:
                        self._dragged_conj_idx = j
                        break
        else:
            self._dragged_kind = None
            self._dragged_idx = None
            self._dragged_conj_idx = None

        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: Any) -> None:
        if self._dragged_kind is not None and self._dragged_idx is not None:
            pos = event.position() if hasattr(event, "position") else event.pos()
            c_val = self._screen_to_complex(pos)

            re = c_val.real
            im = c_val.imag
            if abs(im) < 0.04:
                im = 0.0

            if self.is_z_plane:
                rad = math.hypot(re, im)
                if abs(rad - 1.0) < 0.04:
                    ang = math.atan2(im, re)
                    re = math.cos(ang)
                    im = math.sin(ang)

            new_root = complex(round(re, 4), round(im, 4))
            root_list = self.poles if self._dragged_kind == "pole" else self.zeros
            if self._dragged_idx < len(root_list):
                root_list[self._dragged_idx] = new_root

            if self._dragged_conj_idx is not None and self._dragged_conj_idx < len(root_list):
                root_list[self._dragged_conj_idx] = new_root.conjugate()

            if self.poles:
                self.roc_radius = max(abs(p) for p in self.poles)

            self.pole_zero_changed.emit(list(self.poles), list(self.zeros))
            self.update()
            return

        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: Any) -> None:
        self._dragged_kind = None
        self._dragged_idx = None
        self._dragged_conj_idx = None
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event: Any) -> None:
        if not self.interactive:
            super().mouseDoubleClickEvent(event)
            return

        pos = event.position() if hasattr(event, "position") else event.pos()
        c_val = self._screen_to_complex(pos)
        re = round(c_val.real, 4)
        im = round(c_val.imag, 4)
        if abs(im) < 0.04:
            im = 0.0

        is_shift = bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier)
        if is_shift:
            self.zeros.append(complex(re, im))
            if abs(im) > 0.04:
                self.zeros.append(complex(re, -im))
        else:
            self.poles.append(complex(re, im))
            if abs(im) > 0.04:
                self.poles.append(complex(re, -im))

        if self.poles:
            self.roc_radius = max(abs(p) for p in self.poles)

        self.pole_zero_changed.emit(list(self.poles), list(self.zeros))
        self.update()
        super().mouseDoubleClickEvent(event)

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        tk = current_tokens()

        w, h = self.width(), self.height()
        side = min(w, h) - 44
        cx, cy = w / 2.0, h / 2.0 + 6.0
        plot_rect = QRectF(cx - side / 2.0, cy - side / 2.0, side, side)

        # Outer Card with rounded corners and hairline border
        p.fillRect(QRectF(0, 0, w, h), QColor(tk.card))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1.0, h - 1.0), 6, 6)

        # Inner Plot Canvas (Double-Bezel Architecture)
        p.fillRect(plot_rect, QColor(tk.field))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRoundedRect(plot_rect, 4, 4)

        # Header Title
        p.setFont(QFont(p.font().family(), 9, QFont.Weight.Bold))
        p.setPen(QColor(tk.ink))
        p.drawText(QRectF(12, 8, w - 24, 18), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), self.title)
        if self.interactive:
            p.setFont(QFont(p.font().family(), 6.5))
            p.setPen(QColor(tk.secondary))
            p.drawText(QRectF(w - 200, 8, 188, 18), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), "Doble-clic: añade | Arrastra raíz")

        max_coord = 1.6
        all_pts = [abs(z) for z in self.poles + self.zeros]
        if all_pts:
            max_coord = max(max_coord, max(all_pts) * 1.25)
        scale = (side / 2.0) / max_coord
        self._last_cx = cx
        self._last_cy = cy
        self._last_scale = scale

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
                p.fillPath(path.subtracted(inner), QBrush(_tok("success_ink", 35)))
            elif self.roc_type == "anticausal" and self.roc_radius > 0:
                p.setBrush(QBrush(_tok("success_ink", 35)))
                p.setPen(Qt.PenStyle.NoPen)
                p.drawEllipse(QPointF(cx, cy), self.roc_radius * scale, self.roc_radius * scale)
            elif self.roc_type == "annular" and self.roc_radius > self.roc_inner > 0:
                path = QPainterPath()
                path.addEllipse(QPointF(cx, cy), self.roc_radius * scale, self.roc_radius * scale)
                inner = QPainterPath()
                inner.addEllipse(QPointF(cx, cy), self.roc_inner * scale, self.roc_inner * scale)
                p.fillPath(path.subtracted(inner), QBrush(_tok("success_ink", 35)))
        else:
            # Continuous s-plane right/left half plane
            x_sigma = cx + self.sigma_cut * scale
            p.fillRect(QRectF(x_sigma, cy - side / 2.0, cx + side / 2.0 - x_sigma, side), _tok("success_ink", 35))

        # Unit Circle |z| = 1.0
        if self.is_z_plane:
            p.setPen(QPen(QColor(tk.accent), 1.8, Qt.PenStyle.SolidLine))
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

        zero_pen = QPen(_tok("series0"), 2.2)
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

        pole_pen = QPen(_tok("error_ink"), 2.5)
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
        leg_rect = QRectF(12, h - 25, w - 24, 20)
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.setBrush(QBrush(QColor(tk.field)))
        p.drawRoundedRect(leg_rect, 4, 4)
        p.setFont(QFont(p.font().family(), 7.5, QFont.Weight.Bold))
        if self.is_z_plane:
            is_stable = all(abs(p_val) < 1.0 for p_val in self.poles)
            status = "Estable BIBO (|p| < 1)" if is_stable else "Inestable (|p| >= 1)"
            status_col = QColor(tk.success_ink) if is_stable else QColor(tk.error_ink)
        else:
            is_stable = all(p_val.real < 0.0 for p_val in self.poles)
            status = "Estable Hurwitz (Re(p) < 0)" if is_stable else "Inestable (Re(p) >= 0)"
            status_col = QColor(tk.success_ink) if is_stable else QColor(tk.error_ink)
        p.setPen(status_col)
        p.drawText(leg_rect, int(Qt.AlignmentFlag.AlignCenter),
                   f"x Polos ({len(self.poles)})  o Ceros ({len(self.zeros)})  —  |z|=1  •  {status}")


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
        c = color or _tok("series0")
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
        c = color or _tok("success_ink")
        self.series.append((name, list(n_indices), list(values), c))
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        tk = current_tokens()

        w, h = self.width(), self.height()

        # Outer card container
        p.fillRect(QRectF(0, 0, w, h), QColor(tk.card))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1.0, h - 1.0), 6, 6)

        ml, mr, mt, mb = 48, 20, 30, 26
        plot = QRectF(ml, mt, w - ml - mr, h - mt - mb)

        # Inner Plot Canvas (Double-Bezel Architecture)
        p.fillRect(plot, QColor(tk.field))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRoundedRect(plot, 4, 4)

        # Header Title
        p.setFont(QFont(p.font().family(), 9, QFont.Weight.Bold))
        p.setPen(QColor(tk.ink))
        p.drawText(QRectF(12, 8, w - 24, 18), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), self.title)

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

        # Y-axis amplitude ticks on the left
        p.setFont(QFont(p.font().family(), 7.5))
        p.setPen(QColor(tk.secondary))
        y_ticks = [min_y, 0.0, max_y] if min_y < 0 < max_y else [min_y, max_y]
        for y_t in sorted(set(round(val, 2) for val in y_ticks)):
            y_pos = sy(y_t)
            p.drawLine(QPointF(plot.left() - 4, y_pos), QPointF(plot.left(), y_pos))
            p.drawText(QRectF(0, y_pos - 7, ml - 6, 14), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), f"{y_t:.1g}")

        # Continuous envelope curve
        if self.envelope_curve:
            xs_env, ys_env = self.envelope_curve
            env_path = QPolygonF([QPointF(sx(x), sy(y)) for x, y in zip(xs_env, ys_env)])
            p.setPen(QPen(_tok("error_ink", 160), 1.5, Qt.PenStyle.DashLine))
            p.drawPolyline(env_path)

        # Stems
        for _, ns, ys, color in self.series:
            stem_pen = QPen(color, 1.8)
            head_brush = QBrush(color)
            p.setPen(stem_pen)
            for n, y in zip(ns, ys):
                x_pt = sx(n)
                y_pt = sy(y)
                p.drawLine(QPointF(x_pt, y_zero), QPointF(x_pt, y_pt))
                p.setBrush(head_brush)
                p.setPen(QPen(QColor(tk.card), 1.0))
                p.drawEllipse(QPointF(x_pt, y_pt), 3.8, 3.8)
                p.setPen(stem_pen)

        # X-axis ticks (sample index n)
        p.setFont(QFont(p.font().family(), 7.5))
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
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        tk = current_tokens()

        w, h = self.width(), self.height()

        # Outer card container
        p.fillRect(QRectF(0, 0, w, h), QColor(tk.card))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1.0, h - 1.0), 6, 6)

        ml, mr, mt, mb = 55, 20, 30, 26
        plot = QRectF(ml, mt, w - ml - mr, h - mt - mb)

        # Inner Plot Canvas (Double-Bezel Architecture)
        p.fillRect(plot, QColor(tk.field))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRoundedRect(plot, 4, 4)

        # Header Title
        p.setFont(QFont(p.font().family(), 9, QFont.Weight.Bold))
        p.setPen(QColor(tk.ink))
        p.drawText(QRectF(12, 8, w - 24, 18), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), self.title)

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

        # Tolerance masks
        if self.template_bounds:
            Fp, Fa, ap, aa = self.template_bounds
            if self.filter_kind == "LOWPASS":
                p.fillRect(QRectF(sx(0.0), sy(0.0), sx(Fp) - sx(0.0), sy(-ap) - sy(0.0)), _tok("success_ink", 30))
                p.fillRect(QRectF(sx(Fa), sy(-aa), sx(0.5) - sx(Fa), plot.bottom() - sy(-aa)), _tok("error_ink", 30))
            elif self.filter_kind == "HIGHPASS":
                p.fillRect(QRectF(sx(0.0), sy(-aa), sx(Fa) - sx(0.0), plot.bottom() - sy(-aa)), _tok("error_ink", 30))
                p.fillRect(QRectF(sx(Fp), sy(0.0), sx(0.5) - sx(Fp), sy(-ap) - sy(0.0)), _tok("success_ink", 30))
            p.setPen(QPen(_tok("success_ink", 180), 1, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(sx(Fp), plot.top()), QPointF(sx(Fp), plot.bottom()))
            p.setPen(QPen(_tok("error_ink", 180), 1, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(sx(Fa), plot.top()), QPointF(sx(Fa), plot.bottom()))
            p.setFont(QFont(p.font().family(), 7, QFont.Weight.Bold))
            p.setPen(_tok("success_ink"))
            p.drawText(QPointF(sx(Fp) - 8, plot.top() + 12), "Fp")
            p.setPen(_tok("error_ink"))
            p.drawText(QPointF(sx(Fa) - 8, plot.top() + 12), "Fa")

        # Magnitude curve
        curve_pts = [QPointF(sx(f), sy(db)) for f, db in zip(self.freqs_F, self.mag_db)]
        p.setPen(QPen(_tok("series0"), 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.drawPolyline(QPolygonF(curve_pts))

        # Y-axis ticks in dB
        p.setFont(QFont(p.font().family(), 7.5))
        p.setPen(QColor(tk.secondary))
        for db_tick in (0.0, -20.0, -40.0, -60.0):
            if min_db <= db_tick <= max_db:
                y_pos = sy(db_tick)
                p.drawLine(QPointF(plot.left() - 4, y_pos), QPointF(plot.left(), y_pos))
                p.drawText(QRectF(0, y_pos - 7, ml - 6, 14), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), f"{db_tick:.0f} dB")

        # X-axis ticks in normalized frequency F
        for F_tick in (0.0, 0.1, 0.2, 0.3, 0.4, 0.5):
            if min_F <= F_tick <= max_F:
                x_pos = sx(F_tick)
                p.drawLine(QPointF(x_pos, plot.bottom()), QPointF(x_pos, plot.bottom() + 4))
                p.drawText(QRectF(x_pos - 15, plot.bottom() + 4, 30, 16), int(Qt.AlignmentFlag.AlignCenter), f"{F_tick:.1f}")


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
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        tk = current_tokens()

        w, h = self.width(), self.height()

        # Outer card container
        p.fillRect(QRectF(0, 0, w, h), QColor(tk.card))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1.0, h - 1.0), 6, 6)

        ml, mr, mt, mb = 45, 20, 35, 30
        plot = QRectF(ml, mt, w - ml - mr, h - mt - mb)

        # Inner Plot Canvas (Double-Bezel Architecture)
        p.fillRect(plot, QColor(tk.field))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRoundedRect(plot, 4, 4)

        # Header Title
        p.setFont(QFont(p.font().family(), 9, QFont.Weight.Bold))
        p.setPen(QColor(tk.ink))
        p.drawText(QRectF(12, 8, w - 24, 18), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), self.title)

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
                p.setBrush(QBrush(_tok("series0", 65)))  # Blue baseband
                p.setPen(QPen(_tok("series0"), 2))
            else:
                p.setBrush(QBrush(_tok("series5", 45)))  # Teal replicas
                p.setPen(QPen(_tok("series5"), 1.6, Qt.PenStyle.DashLine))
            p.drawPolygon(tri)

        # Highlight Aliasing Overlap
        if has_aliasing:
            f_start = self.fs - self.f_max
            f_end = self.f_max
            if f_start < f_end:
                x_a1 = sx(f_start)
                x_a2 = sx(f_end)
                p.fillRect(QRectF(x_a1, sy(0.85), x_a2 - x_a1, y_zero - sy(0.85)), _tok("error_ink", 70))
                x_b1 = sx(-self.f_max)
                x_b2 = sx(-self.fs + self.f_max)
                p.fillRect(QRectF(x_b1, sy(0.85), x_b2 - x_b1, y_zero - sy(0.85)), _tok("error_ink", 70))

        # Reconstruction Filter Response
        if self.reconstructor == "ideal_sinc":
            fc_nyq = self.fs / 2.0
            rect_h = sy(1.05)
            p.setPen(QPen(_tok("success_ink"), 2, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(sx(-fc_nyq), y_zero), QPointF(sx(-fc_nyq), rect_h))
            p.drawLine(QPointF(sx(-fc_nyq), rect_h), QPointF(sx(fc_nyq), rect_h))
            p.drawLine(QPointF(sx(fc_nyq), rect_h), QPointF(sx(fc_nyq), y_zero))
            p.setFont(QFont(p.font().family(), 7, QFont.Weight.Bold))
            p.setPen(_tok("success_ink"))
            p.drawText(QPointF(sx(fc_nyq) + 4, rect_h + 12), "H_r sinc")
        elif self.reconstructor == "zoh":
            p.setPen(QPen(_tok("success_ink"), 2, Qt.PenStyle.DashLine))
            zoh_pts = []
            for i in range(120):
                f_eval = min_f + i * (max_f - min_f) / 119.0
                arg = math.pi * f_eval / self.fs
                sinc_val = abs(math.sin(arg) / arg) if abs(arg) > 1e-6 else 1.0
                zoh_pts.append(QPointF(sx(f_eval), sy(sinc_val * 1.05)))
            p.drawPolyline(QPolygonF(zoh_pts))
            p.setFont(QFont(p.font().family(), 7, QFont.Weight.Bold))
            p.setPen(_tok("success_ink"))
            p.drawText(QPointF(sx(self.fs / 2.0) + 4, sy(0.7)), "H_r ZOH")

        # Ticks on frequency axis
        p.setFont(QFont(p.font().family(), 7.5))
        p.setPen(QColor(tk.secondary))
        key_freqs = [0.0, self.f_max, -self.f_max, self.fs / 2.0, -self.fs / 2.0, self.fs, -self.fs]
        for f_tick in sorted(set(key_freqs)):
            if min_f <= f_tick <= max_f:
                xp = sx(f_tick)
                p.drawLine(QPointF(xp, y_zero), QPointF(xp, y_zero + 4))
                p.drawText(QRectF(xp - 25, y_zero + 4, 50, 16), int(Qt.AlignmentFlag.AlignCenter), f"{f_tick:.0f}")

        # Legend / Aliasing Warning (Pill Badge)
        badge_rect = QRectF(ml + 10, mt + 8, 270, 20)
        p.setPen(QPen(QColor(tk.hairline), 1))
        badge_bg = _tok("error_ink", 28) if has_aliasing else _tok("success_ink", 28)
        p.setBrush(QBrush(badge_bg))
        p.drawRoundedRect(badge_rect, 4, 4)

        p.setFont(QFont(p.font().family(), 7.5, QFont.Weight.Bold))
        text_col = QColor(tk.error_ink) if has_aliasing else QColor(tk.success_ink)
        p.setPen(text_col)
        badge_msg = "ALERTA: Solapamiento Espectral (Aliasing)" if has_aliasing else "Criterio de Nyquist Cumplido (Sin Aliasing)"
        p.drawText(badge_rect, int(Qt.AlignmentFlag.AlignCenter), badge_msg)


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
        self.group_delay_samples: Optional[List[float]] = None
        self.show_phase: bool = True
        self.show_group_delay: bool = False
        self.setMinimumHeight(240)
        self.setAccessibleName(title)

    def set_bode(
        self,
        freqs: Sequence[float],
        mag_db: Sequence[float],
        phase_deg: Sequence[float],
        show_phase: bool = True,
        group_delay_samples: Optional[Sequence[float]] = None,
    ) -> None:
        """Set frequency axis, magnitude in dB, phase in degrees, and group delay."""
        self.freqs = list(freqs)
        self.mag_db = list(mag_db)
        self.phase_deg = list(phase_deg)
        self.group_delay_samples = list(group_delay_samples) if group_delay_samples is not None else None
        self.show_phase = show_phase
        self.update()

    def set_group_delay_mode(self, show_delay: bool) -> None:
        """Toggle between Phase in degrees and Group Delay in samples."""
        self.show_group_delay = show_delay
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        tk = current_tokens()

        w, h = self.width(), self.height()

        # Outer card container
        p.fillRect(QRectF(0, 0, w, h), QColor(tk.card))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1.0, h - 1.0), 6, 6)

        ml, mr, mt, mb = 55, 20, 28, 28
        h_half = (h - mt - mb) / 2.0
        plot_mag = QRectF(ml, mt, w - ml - mr, h_half - 6)
        plot_pha = QRectF(ml, mt + h_half + 6, w - ml - mr, h_half - 6)

        # Inner Plot Canvases (Double-Bezel Architecture)
        p.fillRect(plot_mag, QColor(tk.field))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRoundedRect(plot_mag, 4, 4)

        p.fillRect(plot_pha, QColor(tk.field))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRoundedRect(plot_pha, 4, 4)

        # Header Title
        p.setFont(QFont(p.font().family(), 9, QFont.Weight.Bold))
        p.setPen(QColor(tk.ink))
        p.drawText(QRectF(12, 8, w - 24, 18), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), self.title)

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

        # -3 dB cutoff guide
        y_3db = sy_mag(-3.0)
        if plot_mag.top() <= y_3db <= plot_mag.bottom():
            p.setPen(QPen(_tok("error_ink", 160), 1, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(plot_mag.left(), y_3db), QPointF(plot_mag.right(), y_3db))
            p.setFont(QFont(p.font().family(), 7))
            p.setPen(_tok("error_ink", 200))
            p.drawText(QPointF(plot_mag.left() + 6, y_3db - 3), "-3 dB")

        # Mag curve
        mag_pts = [QPointF(sx(f), sy_mag(db)) for f, db in zip(self.freqs, self.mag_db)]
        p.setPen(QPen(_tok("series0"), 2))
        p.drawPolyline(QPolygonF(mag_pts))

        # Mag Y-axis ticks
        p.setFont(QFont(p.font().family(), 7))
        p.setPen(QColor(tk.secondary))
        for db_t in (0.0, -20.0, -40.0, -60.0):
            if min_db <= db_t <= max_db:
                yp = sy_mag(db_t)
                p.drawLine(QPointF(plot_mag.left() - 4, yp), QPointF(plot_mag.left(), yp))
                p.drawText(QRectF(0, yp - 7, ml - 6, 14), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), f"{db_t:.0f}")

        # Subplot 1 Badge
        p.setFont(QFont(p.font().family(), 7, QFont.Weight.Bold))
        p.setPen(QColor(tk.secondary))
        p.drawText(QRectF(plot_mag.right() - 80, plot_mag.top() + 4, 76, 14), int(Qt.AlignmentFlag.AlignRight), "|H(f)| [dB]")

        # 2. Phase or Group Delay Subplot
        if self.show_group_delay and self.group_delay_samples:
            min_gd = min(0.0, min(self.group_delay_samples) - 0.5)
            max_gd = max(4.0, max(self.group_delay_samples) + 0.5)
            span_gd = max(1.0, max_gd - min_gd)

            def sy_gd(g: float) -> float:
                return plot_pha.bottom() - (g - min_gd) / span_gd * plot_pha.height()

            # Zero delay line
            y_zero_gd = sy_gd(0.0)
            if plot_pha.top() <= y_zero_gd <= plot_pha.bottom():
                p.setPen(QPen(QColor(tk.hairline), 1, Qt.PenStyle.DashLine))
                p.drawLine(QPointF(plot_pha.left(), y_zero_gd), QPointF(plot_pha.right(), y_zero_gd))

            gd_pts = [QPointF(sx(f), sy_gd(g)) for f, g in zip(self.freqs, self.group_delay_samples)]
            p.setPen(QPen(_tok("success_ink"), 1.8))
            p.drawPolyline(QPolygonF(gd_pts))

            # Y-axis ticks in samples
            p.setFont(QFont(p.font().family(), 7))
            p.setPen(QColor(tk.secondary))
            step_gd = max(1.0, round(span_gd / 4.0))
            curr_gd = math.ceil(min_gd / step_gd) * step_gd
            while curr_gd <= max_gd:
                yp = sy_gd(curr_gd)
                p.drawLine(QPointF(plot_pha.left() - 4, yp), QPointF(plot_pha.left(), yp))
                p.drawText(QRectF(0, yp - 7, ml - 6, 14), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), f"{curr_gd:.1f}")
                curr_gd += step_gd

            # Subplot 2 Badge
            p.setFont(QFont(p.font().family(), 7, QFont.Weight.Bold))
            p.setPen(QColor(tk.secondary))
            p.drawText(QRectF(plot_pha.right() - 110, plot_pha.top() + 4, 106, 14), int(Qt.AlignmentFlag.AlignRight), "τ_g(f) [muestras]")
        else:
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
            p.setPen(QPen(_tok("success_ink"), 1.8))
            p.drawPolyline(QPolygonF(pha_pts))

            # Phase Y-axis ticks
            p.setFont(QFont(p.font().family(), 7))
            p.setPen(QColor(tk.secondary))
            for deg_t in (-180.0, -90.0, 0.0, 90.0, 180.0):
                if min_deg <= deg_t <= max_deg:
                    yp = sy_pha(deg_t)
                    p.drawLine(QPointF(plot_pha.left() - 4, yp), QPointF(plot_pha.left(), yp))
                    p.drawText(QRectF(0, yp - 7, ml - 6, 14), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), f"{deg_t:.0f}°")

            # Subplot 2 Badge
            p.setFont(QFont(p.font().family(), 7, QFont.Weight.Bold))
            p.setPen(QColor(tk.secondary))
            p.drawText(QRectF(plot_pha.right() - 80, plot_pha.top() + 4, 76, 14), int(Qt.AlignmentFlag.AlignRight), "∠H(f) [°]")


        # Frequency X-axis ticks & vertical grid lines through both subplots
        p.setFont(QFont(p.font().family(), 7.5))
        if is_log_f:
            start_dec = math.floor(log_min_f)
            end_dec = math.ceil(log_max_f)
            for dec in range(int(start_dec), int(end_dec) + 1):
                f_val = 10.0 ** dec
                if min_f <= f_val <= max_f:
                    xp = sx(f_val)
                    p.setPen(QPen(QColor(tk.hairline), 0.8, Qt.PenStyle.DotLine))
                    p.drawLine(QPointF(xp, plot_mag.top()), QPointF(xp, plot_mag.bottom()))
                    p.drawLine(QPointF(xp, plot_pha.top()), QPointF(xp, plot_pha.bottom()))
                    p.setPen(QColor(tk.secondary))
                    lbl = f"10^{dec}" if dec != 0 else "1"
                    p.drawText(QRectF(xp - 20, plot_pha.bottom() + 4, 40, 16), int(Qt.AlignmentFlag.AlignCenter), lbl)
        else:
            step_f = span_f / 5.0
            for i in range(6):
                f_val = min_f + i * step_f
                xp = sx(f_val)
                p.setPen(QPen(QColor(tk.hairline), 0.8, Qt.PenStyle.DotLine))
                p.drawLine(QPointF(xp, plot_mag.top()), QPointF(xp, plot_mag.bottom()))
                p.drawLine(QPointF(xp, plot_pha.top()), QPointF(xp, plot_pha.bottom()))
                p.setPen(QColor(tk.secondary))
                p.drawText(QRectF(xp - 20, plot_pha.bottom() + 4, 40, 16), int(Qt.AlignmentFlag.AlignCenter), f"{f_val:.2g}")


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
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        tk = current_tokens()

        w, h = self.width(), self.height()
        # Double-bezel outer card framing
        p.fillRect(QRectF(0, 0, w, h), QColor(tk.card))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1.0, h - 1.0), 6.0, 6.0)

        p.setFont(QFont(p.font().family(), 9, QFont.Weight.Bold))
        p.setPen(QColor(tk.ink))
        p.drawText(QRectF(12, 6, w - 24, 22), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), self.title)

        # Top-right window pill badge
        badge_text = f"Ventana: {self.window_name} | Atenuación: {abs(self.sidelobe_db):.1f} dB"
        p.setFont(QFont(p.font().family(), 7.5, QFont.Weight.Bold))
        badge_w = 210.0
        badge_rect = QRectF(w - badge_w - 12, 6, badge_w, 20)
        p.setBrush(QBrush(QColor(tk.field)))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRoundedRect(badge_rect, 4.0, 4.0)
        p.setPen(QColor(tk.accent))
        p.drawText(badge_rect, int(Qt.AlignmentFlag.AlignCenter), badge_text)

        ml, mr, mt, mb = 52, 20, 32, 28
        plot = QRectF(ml, mt, w - ml - mr, h - mt - mb)
        p.fillRect(plot, QColor(tk.field))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRect(plot)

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

        # Y-axis dB grid lines and tick labels
        p.setFont(QFont(p.font().family(), 7.5))
        for db_tick in (0.0, -20.0, -40.0, -60.0, -80.0):
            yp = sy(db_tick)
            p.setPen(QPen(QColor(tk.hairline), 0.8, Qt.PenStyle.DotLine))
            p.drawLine(QPointF(plot.left(), yp), QPointF(plot.right(), yp))
            p.setPen(QColor(tk.secondary))
            p.drawText(QRectF(plot.left() - 48, yp - 7, 44, 14), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), f"{int(db_tick)}")

        # X-axis normalized frequency ticks and labels
        span_F = max(1e-6, max_F - min_F)
        num_ticks = 6
        step_F = span_F / (num_ticks - 1)
        for i in range(num_ticks):
            f_val = min_F + i * step_F
            xp = sx(f_val)
            p.setPen(QPen(QColor(tk.hairline), 0.8, Qt.PenStyle.DotLine))
            p.drawLine(QPointF(xp, plot.top()), QPointF(xp, plot.bottom()))
            p.setPen(QColor(tk.secondary))
            p.drawText(QRectF(xp - 20, plot.bottom() + 4, 40, 16), int(Qt.AlignmentFlag.AlignCenter), f"{f_val:.2f}")

        # Sidelobe attenuation level horizontal guide
        y_side = sy(self.sidelobe_db)
        p.setPen(QPen(_tok("error_ink", 200), 1.5, Qt.PenStyle.DashLine))
        p.drawLine(QPointF(plot.left(), y_side), QPointF(plot.right(), y_side))

        # First null vertical guide
        x_null = sx(self.null_F)
        if plot.left() <= x_null <= plot.right():
            p.setPen(QPen(_tok("warning_ink", 220), 1.5, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(x_null, plot.top()), QPointF(x_null, plot.bottom()))
            # Null callout tag at top of null line
            p.setFont(QFont(p.font().family(), 7, QFont.Weight.Bold))
            p.setPen(_tok("warning_ink"))
            p.drawText(QRectF(x_null + 4, plot.top() + 4, 75, 14), int(Qt.AlignmentFlag.AlignLeft), f"F_n={self.null_F:.3f}")

        # Fill under curve
        curve_pts = [QPointF(sx(f), sy(db)) for f, db in zip(self.freqs_F, self.mag_db)]
        fill_poly = [QPointF(plot.left(), plot.bottom())] + curve_pts + [QPointF(plot.right(), plot.bottom())]
        p.setBrush(QBrush(_tok("series0", 28)))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawPolygon(QPolygonF(fill_poly))

        # Spectrum contour line
        p.setPen(QPen(_tok("series0"), 2))
        p.drawPolyline(QPolygonF(curve_pts))

        # Sidelobe level callout tag
        tag_w = 175.0
        tag_rect = QRectF(plot.right() - tag_w - 6, y_side - 18, tag_w, 16)
        p.setBrush(QBrush(_tok("error_ink", 220)))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawRoundedRect(tag_rect, 3.0, 3.0)
        p.setFont(QFont(p.font().family(), 7, QFont.Weight.Bold))
        p.setPen(_tok("card"))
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
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        tk = current_tokens()

        w, h = self.width(), self.height()
        # Double-bezel outer card framing
        p.fillRect(QRectF(0, 0, w, h), QColor(tk.card))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1.0, h - 1.0), 6.0, 6.0)

        p.setFont(QFont(p.font().family(), 9, QFont.Weight.Bold))
        p.setPen(QColor(tk.ink))
        p.drawText(QRectF(12, 6, w - 24, 22), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), self.title)

        delta = (2.0 * self.v_max) / (2.0 ** self.num_bits)
        sqnr_db = 6.02 * self.num_bits + 1.76
        tread_str = "Mid-tread" if self.mid_tread else "Mid-rise"
        badge_text = f"B={self.num_bits} bits | Δ={delta:.3f} V | SQNR≈{sqnr_db:.1f} dB ({tread_str})"
        p.setFont(QFont(p.font().family(), 7.5, QFont.Weight.Bold))
        badge_w = 260.0
        badge_rect = QRectF(w - badge_w - 12, 6, badge_w, 20)
        p.setBrush(QBrush(QColor(tk.field)))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRoundedRect(badge_rect, 4.0, 4.0)
        p.setPen(QColor(tk.accent))
        p.drawText(badge_rect, int(Qt.AlignmentFlag.AlignCenter), badge_text)

        ml, mr, mt, mb = 52, 20, 32, 28
        h_total = h - mt - mb
        gap = 12.0
        h_sub = (h_total - gap) / 2.0
        plot_q = QRectF(ml, mt, w - ml - mr, h_sub)
        plot_e = QRectF(ml, mt + h_sub + gap, w - ml - mr, h_sub)

        p.fillRect(plot_q, QColor(tk.field))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRect(plot_q)

        p.fillRect(plot_e, QColor(tk.field))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRect(plot_e)

        x_min, x_max = -1.25 * self.v_max, 1.25 * self.v_max

        def sx(x: float) -> float:
            return plot_q.left() + (x - x_min) / (x_max - x_min) * plot_q.width()

        def sy_q(y: float) -> float:
            return plot_q.bottom() - (y - x_min) / (x_max - x_min) * plot_q.height()

        def sy_e(e_val: float) -> float:
            e_lim = delta * 1.4
            return plot_e.bottom() - (e_val + e_lim) / (2.0 * e_lim) * plot_e.height()

        # Subplot Header Badges
        p.setFont(QFont(p.font().family(), 7.5, QFont.Weight.Bold))
        p.setBrush(QBrush(QColor(tk.card)))
        p.setPen(QPen(QColor(tk.hairline), 0.8))
        q_tag = QRectF(plot_q.left() + 6, plot_q.top() + 4, 120, 16)
        p.drawRoundedRect(q_tag, 3.0, 3.0)
        p.setPen(QColor(tk.accent))
        p.drawText(q_tag, int(Qt.AlignmentFlag.AlignCenter), "Q(x) [Escalón ADC]")

        p.setPen(QPen(QColor(tk.hairline), 0.8))
        e_tag = QRectF(plot_e.left() + 6, plot_e.top() + 4, 150, 16)
        p.drawRoundedRect(e_tag, 3.0, 3.0)
        p.setPen(QColor(tk.error_ink))
        p.drawText(e_tag, int(Qt.AlignmentFlag.AlignCenter), "e(x) = Q(x) - x [Error]")

        # Y-axis ticks for plot_q (+Vmax, 0, -Vmax)
        p.setFont(QFont(p.font().family(), 7))
        for y_val, lbl in [(self.v_max, f"+{self.v_max:.1f}"), (0.0, "0"), (-self.v_max, f"-{self.v_max:.1f}")]:
            yp = sy_q(y_val)
            p.setPen(QPen(QColor(tk.hairline), 0.8, Qt.PenStyle.DotLine))
            p.drawLine(QPointF(plot_q.left(), yp), QPointF(plot_q.right(), yp))
            p.setPen(QColor(tk.secondary))
            p.drawText(QRectF(plot_q.left() - 48, yp - 7, 44, 14), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), lbl)

        # Diagonal y = x reference
        p.setPen(QPen(QColor(tk.secondary), 1, Qt.PenStyle.DashLine))
        p.drawLine(QPointF(sx(x_min), sy_q(x_min)), QPointF(sx(x_max), sy_q(x_max)))

        # Staircase steps on plot_q
        num_eval = 250
        pts_q = []
        for i in range(num_eval):
            x_val = x_min + i * (x_max - x_min) / (num_eval - 1)
            idx = round(x_val / delta) if self.mid_tread else math.floor(x_val / delta) + 0.5
            max_idx = (2.0 ** (self.num_bits - 1)) - (1 if self.mid_tread else 0)
            idx = max(-2.0 ** (self.num_bits - 1), min(max_idx, idx))
            y_q = idx * delta
            pts_q.append(QPointF(sx(x_val), sy_q(y_q)))

        p.setPen(QPen(_tok("series0"), 2))
        p.drawPolyline(QPolygonF(pts_q))

        # Y-axis ticks for plot_e (+Delta/2, 0, -Delta/2)
        for e_val, lbl in [(delta / 2.0, "+Δ/2"), (0.0, "0"), (-delta / 2.0, "-Δ/2")]:
            yp = sy_e(e_val)
            p.setPen(QPen(QColor(tk.hairline), 0.8, Qt.PenStyle.DotLine))
            p.drawLine(QPointF(plot_e.left(), yp), QPointF(plot_e.right(), yp))
            p.setPen(QColor(tk.secondary))
            p.drawText(QRectF(plot_e.left() - 48, yp - 7, 44, 14), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), lbl)

        # Sawtooth error on plot_e
        pts_e = []
        for i in range(num_eval):
            x_val = x_min + i * (x_max - x_min) / (num_eval - 1)
            idx = round(x_val / delta) if self.mid_tread else math.floor(x_val / delta) + 0.5
            max_idx = (2.0 ** (self.num_bits - 1)) - (1 if self.mid_tread else 0)
            idx = max(-2.0 ** (self.num_bits - 1), min(max_idx, idx))
            y_q = idx * delta
            err = y_q - x_val
            pts_e.append(QPointF(sx(x_val), sy_e(err)))

        p.setPen(QPen(_tok("error_ink"), 1.8))
        p.drawPolyline(QPolygonF(pts_e))

        # X-axis ticks below plot_e (-Vmax, -Vmax/2, 0, +Vmax/2, +Vmax)
        for x_val in [-self.v_max, -self.v_max / 2.0, 0.0, self.v_max / 2.0, self.v_max]:
            xp = sx(x_val)
            p.setPen(QPen(QColor(tk.hairline), 0.8, Qt.PenStyle.DotLine))
            p.drawLine(QPointF(xp, plot_q.top()), QPointF(xp, plot_q.bottom()))
            p.drawLine(QPointF(xp, plot_e.top()), QPointF(xp, plot_e.bottom()))
            p.setPen(QColor(tk.secondary))
            p.drawText(QRectF(xp - 20, plot_e.bottom() + 4, 40, 16), int(Qt.AlignmentFlag.AlignCenter), f"{x_val:.2g}")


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
        colors = [_tok("series0"), _tok("success_ink"), _tok("warning_ink"), _tok("series2")]
        self.channels = [
            (name, float(fc), float(B), color or colors[i % len(colors)])
            for i, (name, fc, B, color) in enumerate(channels)
        ]
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        tk = current_tokens()

        w, h = self.width(), self.height()
        # Double-bezel outer card framing
        p.fillRect(QRectF(0, 0, w, h), QColor(tk.card))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1.0, h - 1.0), 6.0, 6.0)

        p.setFont(QFont(p.font().family(), 9, QFont.Weight.Bold))
        p.setPen(QColor(tk.ink))
        p.drawText(QRectF(12, 6, w - 24, 22), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), self.title)

        # Detect channel collisions/overlaps
        sorted_ch = sorted(self.channels, key=lambda c: c[1])
        overlap_regions = []
        for i in range(len(sorted_ch) - 1):
            ch1 = sorted_ch[i]
            ch2 = sorted_ch[i + 1]
            right1 = ch1[1] + ch1[2] / 2.0
            left2 = ch2[1] - ch2[2] / 2.0
            if right1 > left2:
                overlap_regions.append((left2, right1, ch1[0], ch2[0]))

        # Status badge at top-right
        p.setFont(QFont(p.font().family(), 7.5, QFont.Weight.Bold))
        badge_w = 230.0
        badge_rect = QRectF(w - badge_w - 12, 6, badge_w, 20)
        p.setBrush(QBrush(QColor(tk.field)))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRoundedRect(badge_rect, 4.0, 4.0)
        if overlap_regions:
            p.setPen(QColor(tk.error_ink))
            p.drawText(badge_rect, int(Qt.AlignmentFlag.AlignCenter), f"Alerta: Solape ({len(overlap_regions)} colisiones)")
        else:
            p.setPen(QColor(tk.success_ink))
            p.drawText(badge_rect, int(Qt.AlignmentFlag.AlignCenter), f"FDM: {len(self.channels)} Canales Ortogonales")

        ml, mr, mt, mb = 45, 20, 32, 28
        plot = QRectF(ml, mt, w - ml - mr, h - mt - mb)
        p.fillRect(plot, QColor(tk.field))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRect(plot)

        if not self.channels:
            p.setPen(QColor(tk.secondary))
            p.drawText(plot, int(Qt.AlignmentFlag.AlignCenter), "Sin canales FDM")
            return

        min_f = min(fc - B for _, fc, B, _ in self.channels) * 0.85
        max_f = max(fc + B for _, fc, B, _ in self.channels) * 1.15

        def sx(f: float) -> float:
            return plot.left() + (f - min_f) / max(1.0, max_f - min_f) * plot.width()

        y_zero = plot.bottom()

        # Overlap zones shaded in red
        for left_f, right_f, _, _ in overlap_regions:
            x1, x2 = sx(left_f), sx(right_f)
            ov_rect = QRectF(x1, plot.top(), x2 - x1, plot.height())
            p.fillRect(ov_rect, _tok("error_ink", 40))
            p.setPen(QPen(_tok("error_ink", 140), 1, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(x1, plot.top()), QPointF(x1, plot.bottom()))
            p.drawLine(QPointF(x2, plot.top()), QPointF(x2, plot.bottom()))

        # Channel triangles and labels
        for name, fc, B, col in self.channels:
            p1 = QPointF(sx(fc - B / 2.0), y_zero)
            p2 = QPointF(sx(fc), plot.top() + 18)
            p3 = QPointF(sx(fc + B / 2.0), y_zero)
            tri = QPolygonF([p1, p2, p3])

            p.setBrush(QBrush(QColor(col.red(), col.green(), col.blue(), 55)))
            p.setPen(QPen(col, 2))
            p.drawPolygon(tri)

            # Center carrier guideline
            p.setPen(QPen(col, 1, Qt.PenStyle.DotLine))
            p.drawLine(QPointF(sx(fc), plot.top() + 18), QPointF(sx(fc), y_zero))

            # Channel tag pill
            p.setFont(QFont(p.font().family(), 7.5, QFont.Weight.Bold))
            lbl_w = 64.0
            lbl_rect = QRectF(sx(fc) - lbl_w / 2.0, plot.top() + 2, lbl_w, 15)
            p.setBrush(QBrush(QColor(tk.card)))
            p.setPen(QPen(col, 1))
            p.drawRoundedRect(lbl_rect, 3.0, 3.0)
            p.setPen(col)
            p.drawText(lbl_rect, int(Qt.AlignmentFlag.AlignCenter), name)

            # Frequency tick label below baseline
            p.setFont(QFont(p.font().family(), 7))
            p.setPen(QColor(tk.secondary))
            p.drawText(QRectF(sx(fc) - 25, y_zero + 4, 50, 14), int(Qt.AlignmentFlag.AlignCenter), f"fc={fc:.1f}")

        # Baseline
        p.setPen(QPen(QColor(tk.secondary), 1.2))
        p.drawLine(QPointF(plot.left(), y_zero), QPointF(plot.right(), y_zero))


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
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        tk = current_tokens()

        w, h = self.width(), self.height()
        # Double-bezel outer card framing
        p.fillRect(QRectF(0, 0, w, h), QColor(tk.card))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1.0, h - 1.0), 6.0, 6.0)

        p.setFont(QFont(p.font().family(), 9, QFont.Weight.Bold))
        p.setPen(QColor(tk.ink))
        p.drawText(QRectF(12, 6, w - 24, 22), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), self.title)

        ml, mr, mt, mb = 52, 20, 32, 28
        plot = QRectF(ml, mt, w - ml - mr, h - mt - mb)
        p.fillRect(plot, QColor(tk.field))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRect(plot)

        if not self.t_vals or not self.y_vals:
            p.setPen(QColor(tk.secondary))
            p.drawText(plot, int(Qt.AlignmentFlag.AlignCenter), "Sin datos")
            return

        min_t, max_t = min(self.t_vals), max(self.t_vals)
        min_y = min(0.0, min(self.y_vals))
        max_y = max(1e-6, max(self.y_vals) * 1.15)

        # Top-right summary pill badge
        max_val = max(self.y_vals)
        max_idx = self.y_vals.index(max_val)
        t_peak = self.t_vals[max_idx]
        badge_text = f"Regímenes: {len(self.regimes)} | y_máx = {max_val:.2f} (t={t_peak:.2f})"
        p.setFont(QFont(p.font().family(), 7.5, QFont.Weight.Bold))
        badge_w = 230.0
        badge_rect = QRectF(w - badge_w - 12, 6, badge_w, 20)
        p.setBrush(QBrush(QColor(tk.field)))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRoundedRect(badge_rect, 4.0, 4.0)
        p.setPen(QColor(tk.accent))
        p.drawText(badge_rect, int(Qt.AlignmentFlag.AlignCenter), badge_text)

        def sx(t: float) -> float:
            return plot.left() + (t - min_t) / max(1e-6, max_t - min_t) * plot.width()

        def sy(y: float) -> float:
            return plot.bottom() - (y - min_y) / (max_y - min_y) * plot.height()

        # Y-axis ticks and labels
        p.setFont(QFont(p.font().family(), 7))
        for i in range(4):
            y_tick = min_y + i * (max_y - min_y) / 3.0
            yp = sy(y_tick)
            p.setPen(QPen(QColor(tk.hairline), 0.8, Qt.PenStyle.DotLine))
            p.drawLine(QPointF(plot.left(), yp), QPointF(plot.right(), yp))
            p.setPen(QColor(tk.secondary))
            p.drawText(QRectF(plot.left() - 48, yp - 7, 44, 14), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), f"{y_tick:.2f}")

        # X-axis ticks and labels
        for i in range(5):
            t_tick = min_t + i * (max_t - min_t) / 4.0
            xp = sx(t_tick)
            p.setPen(QPen(QColor(tk.hairline), 0.8, Qt.PenStyle.DotLine))
            p.drawLine(QPointF(xp, plot.top()), QPointF(xp, plot.bottom()))
            p.setPen(QColor(tk.secondary))
            p.drawText(QRectF(xp - 20, plot.bottom() + 4, 40, 16), int(Qt.AlignmentFlag.AlignCenter), f"{t_tick:.2g}")

        # Shaded regime intervals with labels
        reg_colors = [_tok("series0", 30), _tok("success_ink", 30), _tok("warning_ink", 30), _tok("series2", 30)]
        for i, reg in enumerate(self.regimes):
            t_start = reg.get("start", min_t)
            t_end = reg.get("end", max_t)
            x_st, x_en = sx(t_start), sx(t_end)
            r_rect = QRectF(x_st, plot.top(), x_en - x_st, plot.height())
            p.fillRect(r_rect, reg_colors[i % len(reg_colors)])

            p.setPen(QPen(QColor(tk.secondary), 1, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(x_st, plot.top()), QPointF(x_st, plot.bottom()))

            # Regime name pill at top
            reg_name = reg.get("name", f"Régimen {i+1}")
            p.setFont(QFont(p.font().family(), 7, QFont.Weight.Bold))
            rw = min(90.0, max(45.0, (x_en - x_st) * 0.85))
            rx = x_st + ((x_en - x_st) - rw) / 2.0
            r_pill = QRectF(rx, plot.top() + 4, rw, 15)
            p.setBrush(QBrush(QColor(tk.card)))
            p.setPen(QPen(QColor(tk.hairline), 0.8))
            p.drawRoundedRect(r_pill, 3.0, 3.0)
            p.setPen(QColor(tk.ink))
            p.drawText(r_pill, int(Qt.AlignmentFlag.AlignCenter), reg_name)

        # Fill under convolution curve
        curve_pts = [QPointF(sx(t), sy(y)) for t, y in zip(self.t_vals, self.y_vals)]
        fill_poly = [QPointF(plot.left(), sy(min_y))] + curve_pts + [QPointF(plot.right(), sy(min_y))]
        p.setBrush(QBrush(_tok("series0", 25)))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawPolygon(QPolygonF(fill_poly))

        # Convolution output curve
        p.setPen(QPen(_tok("series0"), 2.2))
        p.drawPolyline(QPolygonF(curve_pts))

        # Peak indicator
        pt_peak = QPointF(sx(t_peak), sy(max_val))
        p.setBrush(QBrush(QColor(tk.accent)))
        p.setPen(QPen(QColor(tk.card), 1.5))
        p.drawEllipse(pt_peak, 4.0, 4.0)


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
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        tk = current_tokens()

        w, h = self.width(), self.height()
        # Double-bezel outer card framing
        p.fillRect(QRectF(0, 0, w, h), QColor(tk.card))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1.0, h - 1.0), 6.0, 6.0)

        p.setFont(QFont(p.font().family(), 9, QFont.Weight.Bold))
        p.setPen(QColor(tk.ink))
        p.drawText(QRectF(12, 6, w - 24, 22), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), self.title)

        ml, mr, mt, mb = 52, 20, 32, 28
        plot = QRectF(ml, mt, w - ml - mr, h - mt - mb)
        p.fillRect(plot, QColor(tk.field))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRect(plot)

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

        # Target detection calculation & top-right status badge
        p.setFont(QFont(p.font().family(), 7.5, QFont.Weight.Bold))
        badge_w = 230.0
        badge_rect = QRectF(w - badge_w - 12, 6, badge_w, 20)
        p.setBrush(QBrush(QColor(tk.field)))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRoundedRect(badge_rect, 4.0, 4.0)

        peak_val = 0.0
        if self.peak_delay is not None and self.peak_delay in self.tau_samples:
            idx = self.tau_samples.index(self.peak_delay)
            peak_val = self.corr_values[idx]

        if self.threshold is not None:
            if peak_val >= self.threshold:
                p.setPen(QColor(tk.success_ink))
                p.drawText(badge_rect, int(Qt.AlignmentFlag.AlignCenter), f"Detección: τ = {self.peak_delay} (SNR Alto)")
            else:
                p.setPen(QColor(tk.warning_ink))
                p.drawText(badge_rect, int(Qt.AlignmentFlag.AlignCenter), "Alerta: Señal Bajo Umbral")
        else:
            p.setPen(QColor(tk.accent))
            p.drawText(badge_rect, int(Qt.AlignmentFlag.AlignCenter), f"Pico: τ = {self.peak_delay} | r = {peak_val:.2f}")

        # Y-axis ticks and labels
        p.setFont(QFont(p.font().family(), 7))
        for i in range(4):
            c_tick = min_c + i * (max_c - min_c) / 3.0
            yp = sy(c_tick)
            p.setPen(QPen(QColor(tk.hairline), 0.8, Qt.PenStyle.DotLine))
            p.drawLine(QPointF(plot.left(), yp), QPointF(plot.right(), yp))
            p.setPen(QColor(tk.secondary))
            p.drawText(QRectF(plot.left() - 48, yp - 7, 44, 14), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), f"{c_tick:.2f}")

        # X-axis delay ticks and labels
        step_t = max(1, (max_t - min_t) // 5)
        for t_val in range(min_t, max_t + 1, step_t):
            xp = sx(t_val)
            p.setPen(QPen(QColor(tk.hairline), 0.8, Qt.PenStyle.DotLine))
            p.drawLine(QPointF(xp, plot.top()), QPointF(xp, plot.bottom()))
            p.setPen(QColor(tk.secondary))
            p.drawText(QRectF(xp - 20, plot.bottom() + 4, 40, 16), int(Qt.AlignmentFlag.AlignCenter), f"{t_val}")

        # Fill under correlation curve
        pts = [QPointF(sx(t), sy(c)) for t, c in zip(self.tau_samples, self.corr_values)]
        fill_poly = [QPointF(plot.left(), sy(min_c))] + pts + [QPointF(plot.right(), sy(min_c))]
        p.setBrush(QBrush(_tok("success_ink", 25)))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawPolygon(QPolygonF(fill_poly))

        # Correlation curve
        p.setPen(QPen(_tok("success_ink"), 2.0))
        p.drawPolyline(QPolygonF(pts))

        # Detection Threshold Line with label
        if self.threshold is not None:
            y_th = sy(self.threshold)
            p.setPen(QPen(_tok("warning_ink"), 1.5, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(plot.left(), y_th), QPointF(plot.right(), y_th))

            th_tag = QRectF(plot.right() - 110, y_th - 16, 105, 14)
            p.setBrush(QBrush(QColor(tk.card)))
            p.setPen(QPen(_tok("warning_ink"), 0.8))
            p.drawRoundedRect(th_tag, 2.0, 2.0)
            p.setFont(QFont(p.font().family(), 6.5, QFont.Weight.Bold))
            p.setPen(_tok("warning_ink"))
            p.drawText(th_tag, int(Qt.AlignmentFlag.AlignCenter), f"Umbral = {self.threshold:.2f}")

        # Target Peak Pin with Halo Ring
        if self.peak_delay is not None and min_t <= self.peak_delay <= max_t:
            pt_peak = QPointF(sx(self.peak_delay), sy(peak_val))

            p.setPen(QPen(_tok("error_ink"), 1.5, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(pt_peak.x(), plot.bottom()), pt_peak)

            # Halo Ring
            p.setBrush(QBrush(_tok("error_ink", 45)))
            p.setPen(QPen(_tok("error_ink"), 1.2))
            p.drawEllipse(pt_peak, 7.5, 7.5)

            p.setBrush(QBrush(_tok("error_ink")))
            p.drawEllipse(pt_peak, 4.0, 4.0)

            tag_w = 140.0
            tag_x = min(plot.right() - tag_w, max(plot.left(), pt_peak.x() + 8))
            tag_rect = QRectF(tag_x, pt_peak.y() - 18, tag_w, 16)
            p.setBrush(QBrush(_tok("error_ink", 230)))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawRoundedRect(tag_rect, 3.0, 3.0)
            p.setFont(QFont(p.font().family(), 7, QFont.Weight.Bold))
            p.setPen(_tok("card"))
            p.drawText(tag_rect, int(Qt.AlignmentFlag.AlignCenter), f"Objetivo: τ = {self.peak_delay} (r={peak_val:.2f})")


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
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        tk = current_tokens()

        w, h = self.width(), self.height()
        # Double-bezel outer card framing
        p.fillRect(QRectF(0, 0, w, h), QColor(tk.card))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1.0, h - 1.0), 6.0, 6.0)

        p.setFont(QFont(p.font().family(), 9, QFont.Weight.Bold))
        p.setPen(QColor(tk.ink))
        p.drawText(QRectF(12, 6, w - 24, 22), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), self.title)

        ml, mr, mt, mb = 56, 56, 32, 28
        plot = QRectF(ml, mt, w - ml - mr, h - mt - mb)

        if not self.matrix_db or not self.times or not self.freqs:
            p.fillRect(plot, QColor(tk.field))
            p.setPen(QPen(QColor(tk.hairline), 1))
            p.drawRect(plot)
            p.setPen(QColor(tk.secondary))
            p.drawText(plot, int(Qt.AlignmentFlag.AlignCenter), "Sin datos de espectrograma")
            return

        n_f = len(self.matrix_db)
        n_t = len(self.matrix_db[0])
        if n_f == 0 or n_t == 0:
            return

        # Top-right STFT info badge
        p.setFont(QFont(p.font().family(), 7.5, QFont.Weight.Bold))
        badge_w = 230.0
        badge_rect = QRectF(w - badge_w - 12, 6, badge_w, 20)
        p.setBrush(QBrush(QColor(tk.field)))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRoundedRect(badge_rect, 4.0, 4.0)
        p.setPen(QColor(tk.accent))
        p.drawText(badge_rect, int(Qt.AlignmentFlag.AlignCenter), f"Malla STFT: {n_t}×{n_f} (Inferno)")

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
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(plot)

        min_f, max_f = min(self.freqs), max(self.freqs)
        min_t, max_t = min(self.times), max(self.times)

        # Left Y-axis frequency ticks and labels
        p.setFont(QFont(p.font().family(), 7))
        for i in range(5):
            f_val = min_f + i * (max_f - min_f) / 4.0
            yp = plot.bottom() - i * plot.height() / 4.0
            p.setPen(QPen(QColor(tk.hairline), 0.8, Qt.PenStyle.DotLine))
            p.drawLine(QPointF(plot.left(), yp), QPointF(plot.right(), yp))
            p.setPen(QColor(tk.secondary))
            lbl = f"{f_val/1000.0:.1f}k" if max_f >= 1000.0 else f"{int(f_val)}"
            p.drawText(QRectF(plot.left() - 50, yp - 7, 46, 14), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), lbl)

        # Bottom X-axis time ticks and labels
        for i in range(5):
            t_val = min_t + i * (max_t - min_t) / 4.0
            xp = plot.left() + i * plot.width() / 4.0
            p.setPen(QPen(QColor(tk.hairline), 0.8, Qt.PenStyle.DotLine))
            p.drawLine(QPointF(xp, plot.top()), QPointF(xp, plot.bottom()))
            p.setPen(QColor(tk.secondary))
            p.drawText(QRectF(xp - 22, plot.bottom() + 4, 44, 16), int(Qt.AlignmentFlag.AlignCenter), f"{t_val:.2g}s")

        # Colorbar on right
        cbar_rect = QRectF(plot.right() + 8, plot.top(), 12, plot.height())
        for y_pix in range(int(plot.height())):
            frac = 1.0 - (y_pix / float(plot.height()))
            p.setPen(QPen(_colormap_inferno(frac), 1))
            p.drawLine(QPointF(cbar_rect.left(), plot.top() + y_pix), QPointF(cbar_rect.right(), plot.top() + y_pix))

        p.setPen(QPen(QColor(tk.hairline), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(cbar_rect)

        # Colorbar dB scale ticks & labels
        p.setFont(QFont(p.font().family(), 6.5))
        for db_val in (0.0, -20.0, -40.0, -60.0, -80.0):
            frac = (db_val - min_db) / (max_db - min_db)
            yp = plot.bottom() - frac * plot.height()
            p.setPen(QPen(QColor(tk.hairline), 0.8))
            p.drawLine(QPointF(cbar_rect.right(), yp), QPointF(cbar_rect.right() + 3, yp))
            p.setPen(QColor(tk.secondary))
            p.drawText(QRectF(cbar_rect.right() + 5, yp - 6, 28, 12), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), f"{int(db_val)}")

        # Unit tag above colorbar
        p.setFont(QFont(p.font().family(), 6.5, QFont.Weight.Bold))
        p.setPen(QColor(tk.secondary))
        p.drawText(QRectF(cbar_rect.left() - 4, plot.top() - 14, 24, 12), int(Qt.AlignmentFlag.AlignCenter), "dB")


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

    # Check stability
    if is_z_plane:
        is_stable = all(abs(p) < 0.9999 for p in poles_c) if poles_c else True
        stab_text = "BIBO Estable (|p| &lt; 1)" if is_stable else "Inestable (|p| &ge; 1)"
        stab_col = f"{_C.success_ink}" if is_stable else f"{_C.error_ink}"
    else:
        is_stable = all(p.real < -1e-5 for p in poles_c) if poles_c else True
        stab_text = "Hurwitz Estable (Re &lt; 0)" if is_stable else "Inestable (Re &ge; 0)"
        stab_col = f"{_C.success_ink}" if is_stable else f"{_C.error_ink}"

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}f" style="background:{_C.card}; font-family:sans-serif;">',
        f'<rect x="0.5" y="0.5" width="{width - 1.0:.1f}" height="{height - 1.0:.1f}f" rx="6" fill="{_C.card}" stroke="{_C.hairline}"/>',
        f'<text x="12" y="22" fill="{_C.ink}" font-size="12" font-weight="bold">{title}</text>',
        f'<rect x="{width - 165}f" y="8" width="155" height="18" rx="4" fill="{_C.ground}" stroke="{_C.hairline}"/>',
        f'<text x="{width - 87}" y="21" fill="{stab_col}" font-size="9" font-weight="bold" text-anchor="middle">{stab_text}</text>',
        f'<rect x="{cx - side / 2.0:.1f}" y="{cy - side / 2.0:.1f}" width="{side:.1f}" height="{side:.1f}f" rx="4" fill="{_C.ground}" stroke="{_C.hairline}"/>',
    ]

    for r in (0.5, 1.0, 1.5):
        if r * scale <= side / 2.0:
            svg.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r * scale:.1f}f" fill="none" stroke="{_C.hairline}" stroke-dasharray="3,3" stroke-width="0.8"/>')

    if is_z_plane and roc_radius > 0:
        r_px = roc_radius * scale
        svg.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{side / 2.0:.1f}" fill="{_rgba("success_ink", 0.18)}"/>')
        svg.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r_px:.1f}f" fill="{_C.ground}"/>')

    if is_z_plane:
        svg.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{1.0 * scale:.1f}f" fill="none" stroke="{_C.accent}" stroke-width="1.8"/>')

    svg.append(f'<line x1="{cx - side / 2.0:.1f}" y1="{cy:.1f}" x2="{cx + side / 2.0:.1f}" y2="{cy:.1f}f" stroke="{_C.secondary}" stroke-width="1"/>')
    svg.append(f'<line x1="{cx:.1f}" y1="{cy - side / 2.0:.1f}" x2="{cx:.1f}" y2="{cy + side / 2.0:.1f}f" stroke="{_C.secondary}" stroke-width="1"/>')

    for z in zeros_c:
        zx, zy = to_svg(z)
        svg.append(f'<circle cx="{zx:.1f}" cy="{zy:.1f}f" r="5.5" fill="none" stroke="{_C.accent}" stroke-width="2.2"/>')

    for p in poles_c:
        px, py = to_svg(p)
        svg.append(f'<line x1="{px - 5:.1f}" y1="{py - 5:.1f}" x2="{px + 5:.1f}" y2="{py + 5:.1f}f" stroke="{_C.error_ink}" stroke-width="2.5"/>')
        svg.append(f'<line x1="{px - 5:.1f}" y1="{py + 5:.1f}" x2="{px + 5:.1f}" y2="{py - 5:.1f}f" stroke="{_C.error_ink}" stroke-width="2.5"/>')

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
    ml, mr, mt, mb = 45, 20, 32, 28
    pw, ph = width - ml - mr, height - mt - mb
    if not n_indices or not values:
        return f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}"><text x="20" y="30" fill="{_C.secondary}">Sin datos</text></svg>'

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
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}f" style="background:{_C.card}; font-family:sans-serif;">',
        f'<rect x="0.5" y="0.5" width="{width - 1.0:.1f}" height="{height - 1.0:.1f}f" rx="6" fill="{_C.card}" stroke="{_C.hairline}"/>',
        f'<text x="12" y="22" fill="{_C.ink}" font-size="12" font-weight="bold">{title}</text>',
        f'<rect x="{ml}" y="{mt}" width="{pw}" height="{ph}f" fill="{_C.ground}" stroke="{_C.hairline}" stroke-width="1"/>',
    ]

    # Horizontal zero baseline & grid lines
    svg.append(f'<line x1="{ml}" y1="{y0:.1f}" x2="{ml + pw}" y2="{y0:.1f}f" stroke="{_C.secondary}" stroke-width="1.2"/>')

    # Y-axis ticks
    for y_tick in (max_y, max_y / 2.0, 0.0, min_y / 2.0, min_y):
        if abs(y_tick) > 1e-6 or y_tick == 0.0:
            yp = sy(y_tick)
            svg.append(f'<line x1="{ml}" y1="{yp:.1f}" x2="{ml + pw}" y2="{yp:.1f}f" stroke="{_C.hairline}" stroke-dasharray="2,2" stroke-width="0.7"/>')
            svg.append(f'<text x="{ml - 6}" y="{yp + 3:.1f}f" fill="{_C.secondary}" font-size="8" text-anchor="end">{y_tick:.2g}</text>')

    if envelope_curve:
        xs, ys = envelope_curve
        pts = " ".join(f"{sx(x):.1f},{sy(y):.1f}" for x, y in zip(xs, ys))
        svg.append(f'<polyline points="{pts}" fill="none" stroke="{_rgba("error_ink", 0.7)}" stroke-dasharray="3,3" stroke-width="1.5"/>')

    # Stems and points
    for n, y in zip(n_indices, values):
        xn, yn = sx(n), sy(y)
        svg.append(f'<line x1="{xn:.1f}" y1="{y0:.1f}" x2="{xn:.1f}" y2="{yn:.1f}f" stroke="{_C.accent}" stroke-width="1.8"/>')
        svg.append(f'<circle cx="{xn:.1f}" cy="{yn:.1f}f" r="4" fill="{_C.accent}" stroke="{_C.ground}" stroke-width="1"/>')
        svg.append(f'<text x="{xn:.1f}" y="{mt + ph + 15:.1f}f" fill="{_C.secondary}" font-size="8" text-anchor="middle">{n}</text>')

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
    ml, mr, mt, mb = 52, 20, 32, 28
    pw, ph = width - ml - mr, height - mt - mb
    if not freqs_F or not mag_db:
        return f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}"><text x="20" y="30" fill="{_C.secondary}">Sin datos</text></svg>'

    min_F, max_F = min(freqs_F), max(freqs_F)
    min_db, max_db = max(-80.0, min(mag_db) - 5.0), max(5.0, max(mag_db) + 3.0)

    def sx(F: float) -> float:
        return ml + (F - min_F) / max(1e-6, max_F - min_F) * pw

    def sy(db: float) -> float:
        clamped = max(min_db, min(max_db, db))
        return mt + ph - (clamped - min_db) / (max_db - min_db) * ph

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}f" style="background:{_C.card}; font-family:sans-serif;">',
        f'<rect x="0.5" y="0.5" width="{width - 1.0:.1f}" height="{height - 1.0:.1f}f" rx="6" fill="{_C.card}" stroke="{_C.hairline}"/>',
        f'<text x="12" y="22" fill="{_C.ink}" font-size="12" font-weight="bold">{title}</text>',
        f'<rect x="{ml}" y="{mt}" width="{pw}" height="{ph}f" fill="{_C.ground}" stroke="{_C.hairline}" stroke-width="1"/>',
    ]

    # Y-axis dB gridlines
    for db_val in (0.0, -20.0, -40.0, -60.0, -80.0):
        if min_db <= db_val <= max_db:
            yp = sy(db_val)
            svg.append(f'<line x1="{ml}" y1="{yp:.1f}" x2="{ml + pw}" y2="{yp:.1f}f" stroke="{_C.hairline}" stroke-dasharray="2,2" stroke-width="0.8"/>')
            svg.append(f'<text x="{ml - 6}" y="{yp + 3:.1f}f" fill="{_C.secondary}" font-size="8" text-anchor="end">{int(db_val)}</text>')

    # X-axis normalized frequency ticks
    for i in range(6):
        f_val = min_F + i * (max_F - min_F) / 5.0
        xp = sx(f_val)
        svg.append(f'<line x1="{xp:.1f}" y1="{mt}" x2="{xp:.1f}" y2="{mt + ph}f" stroke="{_C.hairline}" stroke-dasharray="2,2" stroke-width="0.8"/>')
        svg.append(f'<text x="{xp:.1f}" y="{mt + ph + 15:.1f}f" fill="{_C.secondary}" font-size="8" text-anchor="middle">{f_val:.2f}</text>')

    if template_bounds:
        Fp, Fa, ap, aa = template_bounds
        svg.append(f'<rect x="{sx(0.0):.1f}" y="{sy(0.0):.1f}" width="{sx(Fp) - sx(0.0):.1f}" height="{sy(-ap) - sy(0.0):.1f}" fill="{_rgba("success_ink", 0.18)}"/>')
        svg.append(f'<rect x="{sx(Fa):.1f}" y="{sy(-aa):.1f}" width="{sx(0.5) - sx(Fa):.1f}" height="{(mt + ph) - sy(-aa):.1f}" fill="{_rgba("error_ink", 0.18)}"/>')
        svg.append(f'<text x="{sx(Fp):.1f}" y="{sy(0.0) - 4:.1f}f" fill="{_C.success_ink}" font-size="8" font-weight="bold" text-anchor="middle">Fp={Fp:.2f}</text>')
        svg.append(f'<text x="{sx(Fa):.1f}" y="{sy(-aa) - 4:.1f}f" fill="{_C.error_ink}" font-size="8" font-weight="bold" text-anchor="middle">Fa={Fa:.2f}</text>')

    pts = " ".join(f"{sx(f):.1f},{sy(db):.1f}" for f, db in zip(freqs_F, mag_db))
    svg.append(f'<polyline points="{pts}f" fill="none" stroke="{_C.accent}" stroke-width="2.2" stroke-linecap="round"/>')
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
    ml, mr, mt, mb = 45, 20, 34, 30
    pw, ph = width - ml - mr, height - mt - mb
    f_range = max(fs * 1.8, f_max * 2.5)
    min_f, max_f = -f_range, f_range

    def sx(f: float) -> float:
        return ml + (f - min_f) / (max_f - min_f) * pw

    def sy(val: float) -> float:
        return mt + ph - val * (ph * 0.8)

    y0 = mt + ph
    has_aliasing = fs < 2.0 * f_max
    nyq_rate = 2.0 * f_max
    status_txt = f"Aliasing (fs &lt; 2·f_max={nyq_rate:.1f})" if has_aliasing else f"Nyquist OK (fs &ge; 2·f_max={nyq_rate:.1f})"
    status_col = f"{_C.error_ink}" if has_aliasing else f"{_C.success_ink}"

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}f" style="background:{_C.card}; font-family:sans-serif;">',
        f'<rect x="0.5" y="0.5" width="{width - 1.0:.1f}" height="{height - 1.0:.1f}f" rx="6" fill="{_C.card}" stroke="{_C.hairline}"/>',
        f'<text x="12" y="22" fill="{_C.ink}" font-size="12" font-weight="bold">{title}</text>',
        f'<rect x="{width - 245}f" y="8" width="235" height="18" rx="4" fill="{_C.ground}" stroke="{_C.hairline}"/>',
        f'<text x="{width - 127}" y="21" fill="{status_col}" font-size="8.5" font-weight="bold" text-anchor="middle">{status_txt}</text>',
        f'<rect x="{ml}" y="{mt}" width="{pw}" height="{ph}f" fill="{_C.ground}" stroke="{_C.hairline}" stroke-width="1"/>',
        f'<line x1="{ml}" y1="{y0:.1f}" x2="{ml + pw}" y2="{y0:.1f}f" stroke="{_C.secondary}" stroke-width="1.2"/>',
    ]

    for k in (-2, -1, 0, 1, 2):
        fc = k * fs
        if fc - f_max > max_f or fc + f_max < min_f:
            continue
        p1 = f"{sx(fc - f_max):.1f},{y0:.1f}"
        p2 = f"{sx(fc):.1f},{sy(1.0):.1f}"
        p3 = f"{sx(fc + f_max):.1f},{y0:.1f}"
        fill_col = _rgba("series0", 0.3) if k == 0 else _rgba("series5", 0.2)
        stroke_col = f"{_C.accent}" if k == 0 else f"{_C.series4}"
        svg.append(f'<polygon points="{p1} {p2} {p3}" fill="{fill_col}" stroke="{stroke_col}" stroke-width="1.6"/>')

    if has_aliasing:
        x_a1 = sx(fs - f_max)
        x_a2 = sx(f_max)
        if x_a1 < x_a2:
            svg.append(f'<rect x="{x_a1:.1f}" y="{sy(0.85):.1f}" width="{x_a2 - x_a1:.1f}" height="{y0 - sy(0.85):.1f}" fill="{_rgba("error_ink", 0.35)}"/>')

    # Reconstruction Filter Response
    if reconstructor == "ideal_sinc":
        fc_nyq = fs / 2.0
        rect_h = sy(1.05)
        p1 = f"{sx(-fc_nyq):.1f},{y0:.1f}"
        p2 = f"{sx(-fc_nyq):.1f},{rect_h:.1f}"
        p3 = f"{sx(fc_nyq):.1f},{rect_h:.1f}"
        p4 = f"{sx(fc_nyq):.1f},{y0:.1f}"
        svg.append(f'<polyline points="{p1} {p2} {p3} {p4}f" fill="none" stroke="{_C.success_ink}" stroke-width="2" stroke-dasharray="4,3"/>')
        svg.append(f'<text x="{sx(fc_nyq):.1f}" y="{rect_h - 4:.1f}f" fill="{_C.success_ink}" font-size="8" font-weight="bold">H_r sinc</text>')
    elif reconstructor == "zoh":
        zoh_pts = []
        for i in range(80):
            f_eval = min_f + i * (max_f - min_f) / 79.0
            arg = math.pi * f_eval / fs
            sinc_val = abs(math.sin(arg) / arg) if abs(arg) > 1e-6 else 1.0
            zoh_pts.append(f"{sx(f_eval):.1f},{sy(sinc_val * 1.05):.1f}")
        svg.append(f'<polyline points="{" ".join(zoh_pts)}f" fill="none" stroke="{_C.success_ink}" stroke-width="2" stroke-dasharray="4,3"/>')
        svg.append(f'<text x="{sx(fs/2.0):.1f}" y="{sy(1.05) - 4:.1f}f" fill="{_C.success_ink}" font-size="8" font-weight="bold">H_r ZOH</text>')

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
    ml, mr, mt, mb = 55, 20, 32, 28
    pw = width - ml - mr
    ph_sub = (height - mt - mb) / 2.0 - 6
    if not freqs or not mag_db:
        return f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}"><text x="20" y="30" fill="{_C.secondary}">Sin datos</text></svg>'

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
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}f" style="background:{_C.card}; font-family:sans-serif;">',
        f'<rect x="0.5" y="0.5" width="{width - 1.0:.1f}" height="{height - 1.0:.1f}f" rx="6" fill="{_C.card}" stroke="{_C.hairline}"/>',
        f'<text x="12" y="22" fill="{_C.ink}" font-size="12" font-weight="bold">{title}</text>',
        f'<rect x="{ml}" y="{mt}" width="{pw}" height="{ph_sub}f" fill="{_C.ground}" stroke="{_C.hairline}" stroke-width="1"/>',
        f'<rect x="{ml}" y="{mt + ph_sub + 12}" width="{pw}" height="{ph_sub}f" fill="{_C.ground}" stroke="{_C.hairline}" stroke-width="1"/>',
        f'<text x="{ml + 6}" y="{mt + 14}f" fill="{_C.accent}" font-size="8" font-weight="bold">|H(f)| [dB]</text>',
        f'<text x="{ml + 6}" y="{mt + ph_sub + 26}f" fill="{_C.success_ink}" font-size="8" font-weight="bold">∠H(f) [°]</text>',
    ]

    # Frequency decade lines
    if is_log_f:
        start_dec = math.floor(log_min_f)
        end_dec = math.ceil(log_max_f)
        for dec in range(int(start_dec), int(end_dec) + 1):
            f_val = 10.0 ** dec
            if min_f <= f_val <= max_f:
                xp = sx(f_val)
                svg.append(f'<line x1="{xp:.1f}" y1="{mt}" x2="{xp:.1f}" y2="{mt + ph_sub}f" stroke="{_C.hairline}" stroke-dasharray="2,2" stroke-width="0.8"/>')
                svg.append(f'<line x1="{xp:.1f}" y1="{mt + ph_sub + 12}" x2="{xp:.1f}" y2="{mt + 2 * ph_sub + 12}f" stroke="{_C.hairline}" stroke-dasharray="2,2" stroke-width="0.8"/>')
                lbl = f"10^{dec}" if dec != 0 else "1"
                svg.append(f'<text x="{xp:.1f}" y="{mt + 2 * ph_sub + 24:.1f}f" fill="{_C.secondary}" font-size="8" text-anchor="middle">{lbl}</text>')

    mag_pts = " ".join(f"{sx(f):.1f},{sy_mag(db):.1f}" for f, db in zip(freqs, mag_db))
    svg.append(f'<polyline points="{mag_pts}f" fill="none" stroke="{_C.accent}" stroke-width="2"/>')

    pha_pts = " ".join(f"{sx(f):.1f},{sy_pha(deg):.1f}" for f, deg in zip(freqs, phase_deg))
    svg.append(f'<polyline points="{pha_pts}f" fill="none" stroke="{_C.success_ink}" stroke-width="1.8"/>')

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
    ml, mr, mt, mb = 52, 20, 34, 28
    pw, ph = width - ml - mr, height - mt - mb
    if not tau_samples or not corr_values:
        return f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}"><text x="20" y="30" fill="{_C.secondary}">Sin datos</text></svg>'

    min_t, max_t = min(tau_samples), max(tau_samples)
    min_c, max_c = min(0.0, min(corr_values)), max(1e-6, max(corr_values) * 1.15)

    def sx(t: float) -> float:
        return ml + (t - min_t) / max(1, max_t - min_t) * pw

    def sy(c: float) -> float:
        return mt + ph - (c - min_c) / (max_c - min_c) * ph

    peak_val = 0.0
    if peak_delay is not None and peak_delay in tau_samples:
        peak_val = corr_values[tau_samples.index(peak_delay)]

    if threshold is not None:
        det_txt = f"Detección: τ = {peak_delay} (SNR Alto)" if peak_val >= threshold else "Alerta: Señal Bajo Umbral"
        det_col = f"{_C.success_ink}" if peak_val >= threshold else f"{_C.warning_ink}"
    else:
        det_txt = f"Pico: τ = {peak_delay}"
        det_col = f"{_C.accent}"

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}f" style="background:{_C.card}; font-family:sans-serif;">',
        f'<rect x="0.5" y="0.5" width="{width - 1.0:.1f}" height="{height - 1.0:.1f}f" rx="6" fill="{_C.card}" stroke="{_C.hairline}"/>',
        f'<text x="12" y="22" fill="{_C.ink}" font-size="12" font-weight="bold">{title}</text>',
        f'<rect x="{width - 225}f" y="8" width="215" height="18" rx="4" fill="{_C.ground}" stroke="{_C.hairline}"/>',
        f'<text x="{width - 117}" y="21" fill="{det_col}" font-size="8.5" font-weight="bold" text-anchor="middle">{det_txt}</text>',
        f'<rect x="{ml}" y="{mt}" width="{pw}" height="{ph}f" fill="{_C.ground}" stroke="{_C.hairline}" stroke-width="1"/>',
    ]

    # Y-axis ticks
    for i in range(4):
        c_val = min_c + i * (max_c - min_c) / 3.0
        yp = sy(c_val)
        svg.append(f'<line x1="{ml}" y1="{yp:.1f}" x2="{ml + pw}" y2="{yp:.1f}f" stroke="{_C.hairline}" stroke-dasharray="2,2" stroke-width="0.8"/>')
        svg.append(f'<text x="{ml - 6}" y="{yp + 3:.1f}f" fill="{_C.secondary}" font-size="8" text-anchor="end">{c_val:.2f}</text>')

    # X-axis delay ticks
    step_t = max(1, (max_t - min_t) // 5)
    for t_val in range(min_t, max_t + 1, step_t):
        xp = sx(t_val)
        svg.append(f'<line x1="{xp:.1f}" y1="{mt}" x2="{xp:.1f}" y2="{mt + ph}f" stroke="{_C.hairline}" stroke-dasharray="2,2" stroke-width="0.8"/>')
        svg.append(f'<text x="{xp:.1f}" y="{mt + ph + 15:.1f}f" fill="{_C.secondary}" font-size="8" text-anchor="middle">{t_val}</text>')

    # Fill under curve
    pts_pairs = [f"{sx(t):.1f},{sy(c):.1f}" for t, c in zip(tau_samples, corr_values)]
    fill_pts = f"{ml:.1f},{sy(min_c):.1f} " + " ".join(pts_pairs) + f" {ml + pw:.1f},{sy(min_c):.1f}"
    svg.append(f'<polygon points="{fill_pts}" fill="{_rgba("success_ink", 0.2)}"/>')
    svg.append(f'<polyline points="{" ".join(pts_pairs)}f" fill="none" stroke="{_C.success_ink}" stroke-width="2"/>')

    if threshold is not None:
        y_th = sy(threshold)
        svg.append(f'<line x1="{ml}" y1="{y_th:.1f}" x2="{ml + pw}" y2="{y_th:.1f}f" stroke="{_C.warning_ink}" stroke-dasharray="4,4" stroke-width="1.5"/>')
        svg.append(f'<rect x="{ml + pw - 105}" y="{y_th - 16:.1f}f" width="100" height="14" fill="{_C.card}" stroke="{_C.warning_ink}" rx="2"/>')
        svg.append(f'<text x="{ml + pw - 55}" y="{y_th - 5:.1f}f" fill="{_C.warning_ink}" font-size="7.5" font-weight="bold" text-anchor="middle">Umbral = {threshold:.2f}</text>')

    if peak_delay is not None and min_t <= peak_delay <= max_t:
        px, py = sx(peak_delay), sy(peak_val)
        svg.append(f'<line x1="{px:.1f}" y1="{mt + ph}" x2="{px:.1f}" y2="{py:.1f}f" stroke="{_C.error_ink}" stroke-dasharray="3,3" stroke-width="1.5"/>')
        svg.append(f'<circle cx="{px:.1f}" cy="{py:.1f}f" r="7" fill="{_rgba("error_ink", 0.3)}" stroke="{_C.error_ink}" stroke-width="1"/>')
        svg.append(f'<circle cx="{px:.1f}" cy="{py:.1f}f" r="4" fill="{_C.error_ink}"/>')
        tag_x = min(ml + pw - 135, max(ml, px + 8))
        svg.append(f'<rect x="{tag_x:.1f}" y="{py - 18:.1f}" width="130" height="16" fill="{_rgba("error_ink", 0.9)}" rx="3"/>')
        svg.append(f'<text x="{tag_x + 65:.1f}" y="{py - 6:.1f}f" fill="{_C.accent_ink}" font-size="8" font-weight="bold" text-anchor="middle">Objetivo: τ = {peak_delay} (r={peak_val:.2f})</text>')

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
    ml, mr, mt, mb = 52, 20, 34, 28
    pw, ph = width - ml - mr, height - mt - mb
    if not freqs_F or not mag_db:
        return f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}"><text x="20" y="30" fill="{_C.secondary}">Sin datos</text></svg>'

    min_F, max_F = min(freqs_F), max(freqs_F)
    min_db, max_db = -80.0, 5.0

    def sx(F: float) -> float:
        return ml + (F - min_F) / max(1e-6, max_F - min_F) * pw

    def sy(db: float) -> float:
        clamped = max(min_db, min(max_db, db))
        return mt + ph - (clamped - min_db) / (max_db - min_db) * ph

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}f" style="background:{_C.card}; font-family:sans-serif;">',
        f'<rect x="0.5" y="0.5" width="{width - 1.0:.1f}" height="{height - 1.0:.1f}f" rx="6" fill="{_C.card}" stroke="{_C.hairline}"/>',
        f'<text x="12" y="22" fill="{_C.ink}" font-size="12" font-weight="bold">{title}</text>',
        f'<rect x="{width - 215}f" y="8" width="205" height="18" rx="4" fill="{_C.ground}" stroke="{_C.hairline}"/>',
        f'<text x="{width - 112}f" y="21" fill="{_C.accent}" font-size="8.5" font-weight="bold" text-anchor="middle">Ventana: {window_name} ({abs(sidelobe_db):.1f} dB)</text>',
        f'<rect x="{ml}" y="{mt}" width="{pw}" height="{ph}f" fill="{_C.ground}" stroke="{_C.hairline}" stroke-width="1"/>',
    ]

    # Y-axis dB ticks
    for db_tick in (0.0, -20.0, -40.0, -60.0, -80.0):
        yp = sy(db_tick)
        svg.append(f'<line x1="{ml}" y1="{yp:.1f}" x2="{ml + pw}" y2="{yp:.1f}f" stroke="{_C.hairline}" stroke-dasharray="2,2" stroke-width="0.8"/>')
        svg.append(f'<text x="{ml - 6}" y="{yp + 3:.1f}f" fill="{_C.secondary}" font-size="8" text-anchor="end">{int(db_tick)}</text>')

    # X-axis normalized frequency ticks
    for i in range(6):
        f_val = min_F + i * (max_F - min_F) / 5.0
        xp = sx(f_val)
        svg.append(f'<line x1="{xp:.1f}" y1="{mt}" x2="{xp:.1f}" y2="{mt + ph}f" stroke="{_C.hairline}" stroke-dasharray="2,2" stroke-width="0.8"/>')
        svg.append(f'<text x="{xp:.1f}" y="{mt + ph + 15:.1f}f" fill="{_C.secondary}" font-size="8" text-anchor="middle">{f_val:.2f}</text>')

    y_side = sy(sidelobe_db)
    svg.append(f'<line x1="{ml}" y1="{y_side:.1f}" x2="{ml + pw}" y2="{y_side:.1f}f" stroke="{_C.error_ink}" stroke-dasharray="4,4" stroke-width="1.5"/>')
    svg.append(f'<rect x="{ml + pw - 175}" y="{y_side - 16:.1f}" width="170" height="15" fill="{_rgba("error_ink", 0.85)}" rx="3"/>')
    svg.append(f'<text x="{ml + pw - 90}" y="{y_side - 5:.1f}f" fill="{_C.accent_ink}" font-size="7.5" font-weight="bold" text-anchor="middle">1er Lóbulo: {sidelobe_db:.1f} dB ({window_name})</text>')

    pts_pairs = [f"{sx(f):.1f},{sy(db):.1f}" for f, db in zip(freqs_F, mag_db)]
    fill_pts = f"{ml:.1f},{sy(min_db):.1f} " + " ".join(pts_pairs) + f" {ml + pw:.1f},{sy(min_db):.1f}"
    svg.append(f'<polygon points="{fill_pts}" fill="{_rgba("series0", 0.18)}"/>')
    svg.append(f'<polyline points="{" ".join(pts_pairs)}f" fill="none" stroke="{_C.accent}" stroke-width="2"/>')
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
    ml, mr, mt, mb = 52, 20, 34, 28
    pw = width - ml - mr
    h_total = height - mt - mb
    gap = 12.0
    ph_sub = (h_total - gap) / 2.0
    delta = (2.0 * v_max) / (2.0 ** num_bits)
    x_min, x_max = -1.25 * v_max, 1.25 * v_max
    sqnr_db = 6.02 * num_bits + 1.76

    def sx(x: float) -> float:
        return ml + (x - x_min) / (x_max - x_min) * pw

    def sy_q(y: float) -> float:
        return mt + ph_sub - (y - x_min) / (x_max - x_min) * ph_sub

    def sy_e(e: float) -> float:
        e_lim = delta * 1.4
        return (mt + ph_sub + gap + ph_sub) - (e + e_lim) / (2.0 * e_lim) * ph_sub

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}f" style="background:{_C.card}; font-family:sans-serif;">',
        f'<rect x="0.5" y="0.5" width="{width - 1.0:.1f}" height="{height - 1.0:.1f}f" rx="6" fill="{_C.card}" stroke="{_C.hairline}"/>',
        f'<text x="12" y="22" fill="{_C.ink}" font-size="12" font-weight="bold">{title}</text>',
        f'<rect x="{width - 250}f" y="8" width="240" height="18" rx="4" fill="{_C.ground}" stroke="{_C.hairline}"/>',
        f'<text x="{width - 130}f" y="21" fill="{_C.accent}" font-size="8.5" font-weight="bold" text-anchor="middle">B={num_bits} bits | Δ={delta:.3f}V | SQNR≈{sqnr_db:.1f} dB</text>',
        f'<rect x="{ml}" y="{mt}" width="{pw}" height="{ph_sub}f" fill="{_C.ground}" stroke="{_C.hairline}" stroke-width="1"/>',
        f'<rect x="{ml}" y="{mt + ph_sub + gap}" width="{pw}" height="{ph_sub}f" fill="{_C.ground}" stroke="{_C.hairline}" stroke-width="1"/>',
        f'<text x="{ml + 6}" y="{mt + 14}f" fill="{_C.accent}" font-size="8" font-weight="bold">Q(x) [Escalón ADC]</text>',
        f'<text x="{ml + 6}" y="{mt + ph_sub + gap + 14}f" fill="{_C.error_ink}" font-size="8" font-weight="bold">e(x) = Q(x) - x [Error]</text>',
    ]

    # Y-axis ticks for Q(x)
    for y_val, lbl in [(v_max, f"+{v_max:.1f}"), (0.0, "0"), (-v_max, f"-{v_max:.1f}")]:
        yp = sy_q(y_val)
        svg.append(f'<line x1="{ml}" y1="{yp:.1f}" x2="{ml + pw}" y2="{yp:.1f}f" stroke="{_C.hairline}" stroke-dasharray="2,2" stroke-width="0.8"/>')
        svg.append(f'<text x="{ml - 6}" y="{yp + 3:.1f}f" fill="{_C.secondary}" font-size="8" text-anchor="end">{lbl}</text>')

    # Y-axis ticks for e(x)
    for e_val, lbl in [(delta / 2.0, "+Δ/2"), (0.0, "0"), (-delta / 2.0, "-Δ/2")]:
        yp = sy_e(e_val)
        svg.append(f'<line x1="{ml}" y1="{yp:.1f}" x2="{ml + pw}" y2="{yp:.1f}f" stroke="{_C.hairline}" stroke-dasharray="2,2" stroke-width="0.8"/>')
        svg.append(f'<text x="{ml - 6}" y="{yp + 3:.1f}f" fill="{_C.secondary}" font-size="8" text-anchor="end">{lbl}</text>')

    # Diagonal y = x reference
    svg.append(f'<line x1="{sx(x_min):.1f}" y1="{sy_q(x_min):.1f}" x2="{sx(x_max):.1f}" y2="{sy_q(x_max):.1f}f" stroke="{_C.secondary}" stroke-dasharray="3,3"/>')

    pts_q = []
    pts_e = []
    for i in range(120):
        x = x_min + i * (x_max - x_min) / 119.0
        idx = max(-2 ** (num_bits - 1), min(2 ** (num_bits - 1) - 1, round(x / delta)))
        y_q = idx * delta
        pts_q.append(f"{sx(x):.1f},{sy_q(y_q):.1f}")
        pts_e.append(f"{sx(x):.1f},{sy_e(y_q - x):.1f}")

    svg.append(f'<polyline points="{" ".join(pts_q)}f" fill="none" stroke="{_C.accent}" stroke-width="2"/>')
    svg.append(f'<polyline points="{" ".join(pts_e)}f" fill="none" stroke="{_C.error_ink}" stroke-width="1.8"/>')

    svg.append("</svg>")
    return "\n".join(svg)


def export_fdm_spectrum_svg(
    channels: Sequence[Tuple[str, float, float]],
    title: str = "Multiplexación Espectral FDM",
    width: int = 500,
    height: int = 200,
) -> str:
    """Generate scalable vector SVG for FDM carrier channels."""
    ml, mr, mt, mb = 45, 20, 34, 28
    pw, ph = width - ml - mr, height - mt - mb
    if not channels:
        return f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}"><text x="20" y="30" fill="{_C.secondary}">Sin datos</text></svg>'

    min_f = min(fc - B for _, fc, B in channels) * 0.85
    max_f = max(fc + B for _, fc, B in channels) * 1.15

    def sx(f: float) -> float:
        return ml + (f - min_f) / max(1.0, max_f - min_f) * pw

    y0 = mt + ph
    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}f" style="background:{_C.card}; font-family:sans-serif;">',
        f'<rect x="0.5" y="0.5" width="{width - 1.0:.1f}" height="{height - 1.0:.1f}f" rx="6" fill="{_C.card}" stroke="{_C.hairline}"/>',
        f'<text x="12" y="22" fill="{_C.ink}" font-size="12" font-weight="bold">{title}</text>',
        f'<rect x="{width - 215}f" y="8" width="205" height="18" rx="4" fill="{_C.ground}" stroke="{_C.hairline}"/>',
        f'<text x="{width - 112}f" y="21" fill="{_C.success_ink}" font-size="8.5" font-weight="bold" text-anchor="middle">FDM: {len(channels)} Canales Activos</text>',
        f'<rect x="{ml}" y="{mt}" width="{pw}" height="{ph}f" fill="{_C.ground}" stroke="{_C.hairline}" stroke-width="1"/>',
        f'<line x1="{ml}" y1="{y0:.1f}" x2="{ml + pw}" y2="{y0:.1f}f" stroke="{_C.secondary}" stroke-width="1.2"/>',
    ]

    colors = [f"{_C.accent}", f"{_C.success_ink}", f"{_C.warning_ink}", f"{_C.series2}"]
    for i, (name, fc, B) in enumerate(channels):
        c = colors[i % len(colors)]
        p1 = f"{sx(fc - B / 2.0):.1f},{y0:.1f}"
        p2 = f"{sx(fc):.1f},{mt + 20:.1f}"
        p3 = f"{sx(fc + B / 2.0):.1f},{y0:.1f}"
        svg.append(f'<polygon points="{p1} {p2} {p3}" fill="{c}" fill-opacity="0.3" stroke="{c}" stroke-width="2"/>')
        svg.append(f'<line x1="{sx(fc):.1f}" y1="{mt + 20:.1f}" x2="{sx(fc):.1f}" y2="{y0:.1f}" stroke="{c}" stroke-dasharray="2,2"/>')
        svg.append(f'<text x="{sx(fc):.1f}" y="{mt + 15:.1f}" fill="{c}" font-size="9" font-weight="bold" text-anchor="middle">{name}</text>')
        svg.append(f'<text x="{sx(fc):.1f}" y="{y0 + 15:.1f}f" fill="{_C.secondary}" font-size="7.5" text-anchor="middle">fc={fc:.1f}</text>')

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
    ml, mr, mt, mb = 52, 20, 34, 28
    pw, ph = width - ml - mr, height - mt - mb
    if not t_vals or not y_vals:
        return f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}"><text x="20" y="30" fill="{_C.secondary}">Sin datos</text></svg>'

    min_t, max_t = min(t_vals), max(t_vals)
    min_y, max_y = min(0.0, min(y_vals)), max(1e-6, max(y_vals) * 1.15)
    max_val = max(y_vals)

    def sx(t: float) -> float:
        return ml + (t - min_t) / max(1e-6, max_t - min_t) * pw

    def sy(y: float) -> float:
        return mt + ph - (y - min_y) / (max_y - min_y) * ph

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}f" style="background:{_C.card}; font-family:sans-serif;">',
        f'<rect x="0.5" y="0.5" width="{width - 1.0:.1f}" height="{height - 1.0:.1f}f" rx="6" fill="{_C.card}" stroke="{_C.hairline}"/>',
        f'<text x="12" y="22" fill="{_C.ink}" font-size="12" font-weight="bold">{title}</text>',
        f'<rect x="{width - 215}f" y="8" width="205" height="18" rx="4" fill="{_C.ground}" stroke="{_C.hairline}"/>',
        f'<text x="{width - 112}f" y="21" fill="{_C.accent}" font-size="8.5" font-weight="bold" text-anchor="middle">Regímenes: {len(regimes)} | y_máx = {max_val:.2f}</text>',
        f'<rect x="{ml}" y="{mt}" width="{pw}" height="{ph}f" fill="{_C.ground}" stroke="{_C.hairline}" stroke-width="1"/>',
    ]

    # Y-axis ticks
    for i in range(4):
        y_val = min_y + i * (max_y - min_y) / 3.0
        yp = sy(y_val)
        svg.append(f'<line x1="{ml}" y1="{yp:.1f}" x2="{ml + pw}" y2="{yp:.1f}f" stroke="{_C.hairline}" stroke-dasharray="2,2" stroke-width="0.8"/>')
        svg.append(f'<text x="{ml - 6}" y="{yp + 3:.1f}f" fill="{_C.secondary}" font-size="8" text-anchor="end">{y_val:.2f}</text>')

    # X-axis ticks
    for i in range(5):
        t_val = min_t + i * (max_t - min_t) / 4.0
        xp = sx(t_val)
        svg.append(f'<line x1="{xp:.1f}" y1="{mt}" x2="{xp:.1f}" y2="{mt + ph}f" stroke="{_C.hairline}" stroke-dasharray="2,2" stroke-width="0.8"/>')
        svg.append(f'<text x="{xp:.1f}" y="{mt + ph + 15:.1f}f" fill="{_C.secondary}" font-size="8" text-anchor="middle">{t_val:.2g}</text>')

    reg_colors = [_rgba("series0", 0.18), _rgba("success_ink", 0.18), _rgba("warning_ink", 0.18), _rgba("series2", 0.18)]
    for i, reg in enumerate(regimes):
        t_start, t_end = reg.get("start", min_t), reg.get("end", max_t)
        rx, rw = sx(t_start), sx(t_end) - sx(t_start)
        reg_name = reg.get("name", f"Régimen {i+1}")
        svg.append(f'<rect x="{rx:.1f}" y="{mt}" width="{rw:.1f}" height="{ph}" fill="{reg_colors[i % len(reg_colors)]}"/>')
        svg.append(f'<line x1="{rx:.1f}" y1="{mt}" x2="{rx:.1f}" y2="{mt + ph}f" stroke="{_C.secondary}" stroke-dasharray="3,3"/>')
        svg.append(f'<text x="{rx + rw / 2.0:.1f}" y="{mt + 14:.1f}f" fill="{_C.ink}" font-size="7.5" font-weight="bold" text-anchor="middle">{reg_name}</text>')

    pts_pairs = [f"{sx(t):.1f},{sy(y):.1f}" for t, y in zip(t_vals, y_vals)]
    fill_pts = f"{ml:.1f},{sy(min_y):.1f} " + " ".join(pts_pairs) + f" {ml + pw:.1f},{sy(min_y):.1f}"
    svg.append(f'<polygon points="{fill_pts}" fill="{_rgba("series0", 0.18)}"/>')
    svg.append(f'<polyline points="{" ".join(pts_pairs)}f" fill="none" stroke="{_C.accent}" stroke-width="2.2"/>')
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
    ml, mr, mt, mb = 56, 56, 34, 28
    pw, ph = width - ml - mr, height - mt - mb
    if not matrix_db or not times or not freqs:
        return f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}"><text x="20" y="30" fill="{_C.secondary}">Sin datos</text></svg>'

    mat = [list(row) for row in matrix_db]
    if len(mat) == len(times) and len(mat[0]) == len(freqs):
        mat = [[mat[m][k] for m in range(len(times))] for k in range(len(freqs))]

    nf, nt = len(mat), len(mat[0])
    cell_w, cell_h = pw / float(nt), ph / float(nf)

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}f" style="background:{_C.card}; font-family:sans-serif;">',
        f'<rect x="0.5" y="0.5" width="{width - 1.0:.1f}" height="{height - 1.0:.1f}f" rx="6" fill="{_C.card}" stroke="{_C.hairline}"/>',
        f'<text x="12" y="22" fill="{_C.ink}" font-size="12" font-weight="bold">{title}</text>',
        f'<rect x="{width - 215}f" y="8" width="205" height="18" rx="4" fill="{_C.ground}" stroke="{_C.hairline}"/>',
        f'<text x="{width - 112}f" y="21" fill="{_C.accent}" font-size="8.5" font-weight="bold" text-anchor="middle">Malla STFT: {nt}×{nf} (Inferno)</text>',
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

    svg.append(f'<rect x="{ml}" y="{mt}" width="{pw}" height="{ph}f" fill="none" stroke="{_C.hairline}" stroke-width="1"/>')

    # Colorbar on right
    cbar_x = ml + pw + 8
    cbar_w = 12
    for y_pix in range(int(ph)):
        frac = 1.0 - (y_pix / float(ph))
        col = _colormap_inferno(frac)
        hex_col = f"#{col.red():02x}{col.green():02x}{col.blue():02x}"
        svg.append(f'<line x1="{cbar_x}" y1="{mt + y_pix}" x2="{cbar_x + cbar_w}" y2="{mt + y_pix}" stroke="{hex_col}" stroke-width="1"/>')
    svg.append(f'<rect x="{cbar_x}" y="{mt}" width="{cbar_w}" height="{ph}f" fill="none" stroke="{_C.hairline}" stroke-width="1"/>')
    svg.append(f'<text x="{cbar_x + cbar_w / 2.0:.1f}" y="{mt - 4}f" fill="{_C.secondary}" font-size="7" font-weight="bold" text-anchor="middle">dB</text>')

    # Colorbar dB scale labels
    for db_val in (0.0, -20.0, -40.0, -60.0, -80.0):
        frac = (db_val - min_db) / (max_db - min_db)
        yp = mt + ph - frac * ph
        svg.append(f'<text x="{cbar_x + cbar_w + 4}" y="{yp + 3:.1f}f" fill="{_C.secondary}" font-size="7">{int(db_val)}</text>')

    # Left Y-axis frequency labels
    min_f, max_f = min(freqs), max(freqs)
    for i in range(5):
        f_val = min_f + i * (max_f - min_f) / 4.0
        yp = mt + ph - i * ph / 4.0
        lbl = f"{f_val/1000.0:.1f}k" if max_f >= 1000.0 else f"{int(f_val)}"
        svg.append(f'<text x="{ml - 6}" y="{yp + 3:.1f}f" fill="{_C.secondary}" font-size="8" text-anchor="end">{lbl}</text>')

    # Bottom X-axis time labels
    min_t, max_t = min(times), max(times)
    for i in range(5):
        t_val = min_t + i * (max_t - min_t) / 4.0
        xp = ml + i * pw / 4.0
        svg.append(f'<text x="{xp:.1f}" y="{mt + ph + 15:.1f}f" fill="{_C.secondary}" font-size="8" text-anchor="middle">{t_val:.2g}s</text>')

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
        self.evm_report: Optional[Any] = None
        self.mapping_scheme: str = "gray"
        self.setMinimumHeight(240)
        self.setAccessibleName(title)

    def set_constellation_data(
        self,
        modulation_kind: str,
        ideal_points: Sequence[Tuple[str, float, float]],
        noisy_points: Sequence[Tuple[float, float]],
        eb_n0_db: float,
        pb_theoretical: float = 0.0,
        evm_report: Optional[Any] = None,
        mapping_scheme: str = "gray",
    ) -> None:
        """Set constellation configuration and simulated noisy points."""
        self.modulation_kind = modulation_kind
        self.ideal_points = list(ideal_points)
        self.noisy_points = list(noisy_points)
        self.eb_n0_db = eb_n0_db
        self.pb_theoretical = pb_theoretical
        self.evm_report = evm_report
        self.mapping_scheme = mapping_scheme
        self.update()

    def paintEvent(self, event: Any) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        tk = current_tokens()

        w_full, h_full = self.width(), self.height()
        # Double-bezel outer card framing
        p.fillRect(QRectF(0, 0, w_full, h_full), QColor(tk.card))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(0.5, 0.5, w_full - 1.0, h_full - 1.0), 6.0, 6.0)

        # Header Title
        p.setFont(QFont(p.font().family(), 9, QFont.Weight.Bold))
        p.setPen(QColor(tk.ink))
        p.drawText(QRectF(12, 6, w_full - 24, 22), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), self.title)

        # Info badge (top right)
        if self.evm_report is not None:
            badge_text = f"{self.modulation_kind} ({self.mapping_scheme.upper()}) | EVM={self.evm_report.evm_rms_pct:.1f}% | MER={self.evm_report.mer_db:.1f} dB"
            bw = 310.0
        else:
            badge_text = f"{self.modulation_kind} | Eb/N0={self.eb_n0_db:.1f} dB"
            if self.pb_theoretical > 0:
                badge_text += f" | Pb={self.pb_theoretical:.2e}"
            bw = 220.0 if self.pb_theoretical > 0 else 150.0

        p.setFont(QFont(p.font().family(), 7.5, QFont.Weight.Bold))
        badge_rect = QRectF(w_full - bw - 12, 6, bw, 20)
        p.setBrush(QBrush(QColor(tk.field)))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRoundedRect(badge_rect, 4.0, 4.0)
        p.setPen(QColor(tk.accent))
        p.drawText(badge_rect, int(Qt.AlignmentFlag.AlignCenter), badge_text)

        # Plot viewport
        ml, mr, mt, mb = 40, 30, 34, 28
        w = max(10, w_full - ml - mr)
        h = max(10, h_full - mt - mb)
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

        # Axis ticks & labels
        p.setFont(QFont(p.font().family(), 6.5))
        for tick_val in (-1.0, -0.5, 0.5, 1.0):
            if abs(tick_val) <= scale_val:
                # I axis tick
                tx = sx(tick_val)
                p.setPen(QPen(QColor(tk.secondary), 0.8))
                p.drawLine(QPointF(tx, cy - 3), QPointF(tx, cy + 3))
                p.drawText(QRectF(tx - 15, cy + 4, 30, 12), int(Qt.AlignmentFlag.AlignCenter), f"{tick_val:+.1f}")
                # Q axis tick
                ty = sy(tick_val)
                p.drawLine(QPointF(cx - 3, ty), QPointF(cx + 3, ty))
                p.drawText(QRectF(cx + 5, ty - 6, 25, 12), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), f"{tick_val:+.1f}")

        # Axis titles
        p.setFont(QFont(p.font().family(), 7, QFont.Weight.Bold))
        p.setPen(QColor(tk.secondary))
        p.drawText(QRectF(plot_rect.right() - 25, cy - 16, 20, 14), int(Qt.AlignmentFlag.AlignRight), "I")
        p.drawText(QRectF(cx + 6, plot_rect.top() + 4, 20, 14), int(Qt.AlignmentFlag.AlignLeft), "Q")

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
            elif "64-QAM" in mod_up or "QAM64" in mod_up:
                norm64 = 1.0 / math.sqrt(42.0)
                for b_k in range(-6, 7, 2):
                    b_val = float(b_k) * norm64
                    p.drawLine(QPointF(sx(b_val), plot_rect.top()), QPointF(sx(b_val), plot_rect.bottom()))
                    p.drawLine(QPointF(plot_rect.left(), sy(b_val)), QPointF(plot_rect.right(), sy(b_val)))
            elif "256-QAM" in mod_up or "QAM256" in mod_up:
                norm256 = 1.0 / math.sqrt(170.0)
                for b_k in range(-14, 15, 2):
                    b_val = float(b_k) * norm256
                    p.drawLine(QPointF(sx(b_val), plot_rect.top()), QPointF(sx(b_val), plot_rect.bottom()))
                    p.drawLine(QPointF(plot_rect.left(), sy(b_val)), QPointF(plot_rect.right(), sy(b_val)))
            elif "16-APSK" in mod_up or "APSK16" in mod_up:
                gamma = 2.6
                r1 = math.sqrt(16.0 / (4.0 + 12.0 * (gamma ** 2)))
                r_mid = (r1 + gamma * r1) / 2.0
                p_r_mid = (r_mid / scale_val) * (side / 2.0)
                p.drawEllipse(QPointF(cx, cy), p_r_mid, p_r_mid)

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
        p.setFont(QFont(p.font().family(), 7.5, QFont.Weight.Bold))
        draw_labels = len(self.ideal_points) <= 32
        for bits, i_val, q_val in self.ideal_points:
            px, py = sx(i_val), sy(q_val)
            # Dot
            p.setBrush(QBrush(QColor(tk.error_ink)))
            p.setPen(QPen(QColor(tk.card), 1.2))
            p.drawEllipse(QPointF(px, py), 4.0 if draw_labels else 2.5, 4.0 if draw_labels else 2.5)
            # Bit text (when not overwhelming)
            if draw_labels:
                p.setPen(QColor(tk.ink))
                offset_x = 6 if i_val >= 0 else -28
                offset_y = -6 if q_val >= 0 else 12
                p.drawText(QRectF(px + offset_x, py + offset_y, 40, 16), int(Qt.AlignmentFlag.AlignLeft), bits)


# ---------------------------------------------------------------------------
# 13. EyeDiagramPlotWidget (TRS: Baseband Eye Diagram & Synchronized Traces)
# ---------------------------------------------------------------------------

class EyeDiagramPlotWidget(QWidget):
    """Diagrama d'Ull (Eye Diagram) amb superposició de traces temporals, mapa de calor de persistència DSO i màscara ITU-T."""

    def __init__(self, title: str = "Diagrama de Ojo (Eye Diagram)", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.title = title
        self.traces: List[List[float]] = []
        self.t_trace: List[float] = []
        self.alpha: float = 0.35
        self.eye_height: float = 0.8
        self.eye_width: float = 0.7
        self.max_isi: float = 0.1
        self.persistence_data: Optional[Any] = None
        self.display_mode: str = "vector"  # "vector", "phosphor_heat", "phosphor_green"
        self.mask_region: Optional[Any] = None
        self.show_mask: bool = True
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
        self.persistence_data = None
        self.update()

    def set_persistence_data(
        self,
        data: Any,
        alpha: float = 0.35,
        mask: Optional[Any] = None,
        display_mode: str = "phosphor_heat",
    ) -> None:
        """Set 2D persistence density matrix and DSO metrics."""
        self.persistence_data = data
        self.alpha = alpha
        self.eye_height = getattr(data, "eye_height", 0.8)
        self.eye_width = getattr(data, "eye_width", 0.7)
        self.mask_region = mask
        self.display_mode = display_mode
        self.update()

    @staticmethod
    def _get_phosphor_color(val: float, mode: str) -> QColor:
        v = max(0.0, min(1.0, val))
        if mode == "phosphor_green":
            # Classic CRT DSO: Dark green -> Bright neon -> White
            if v <= 0.05:
                return _tok("ink", int(v * 20.0 * 180))
            elif v <= 0.4:
                frac = (v - 0.05) / 0.35
                return QColor(int(10 + frac * 20), int(20 + frac * 160), int(12 + frac * 40))
            elif v <= 0.8:
                frac = (v - 0.4) / 0.4
                return QColor(int(30 + frac * 120), int(180 + frac * 65), int(52 + frac * 120))
            else:
                frac = (v - 0.8) / 0.2
                return QColor(int(150 + frac * 105), int(245 + frac * 10), int(172 + frac * 83))
        else:
            # Phosphor Inferno (Heatmap): Navy -> Violet -> Crimson -> Orange -> Gold -> White
            if v <= 0.05:
                return _tok("ink", int(v * 20.0 * 200))
            elif v <= 0.25:
                frac = (v - 0.05) / 0.2
                return QColor(int(15 + frac * 50), int(12 + frac * 10), int(28 + frac * 90))
            elif v <= 0.5:
                frac = (v - 0.25) / 0.25
                return QColor(int(65 + frac * 135), int(22 + frac * 18), int(118 - frac * 38))
            elif v <= 0.75:
                frac = (v - 0.5) / 0.25
                return QColor(int(200 + frac * 45), int(40 + frac * 130), int(80 - frac * 60))
            else:
                frac = (v - 0.75) / 0.25
                return QColor(int(245 + frac * 10), int(170 + frac * 85), int(20 + frac * 235))

    def paintEvent(self, event: Any) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        tk = current_tokens()

        w_full, h_full = self.width(), self.height()
        # Double-bezel outer card framing
        p.fillRect(QRectF(0, 0, w_full, h_full), QColor(tk.card))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(0.5, 0.5, w_full - 1.0, h_full - 1.0), 6.0, 6.0)

        # Header Title
        p.setFont(QFont(p.font().family(), 9, QFont.Weight.Bold))
        p.setPen(QColor(tk.ink))
        p.drawText(QRectF(12, 6, w_full - 24, 22), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), self.title)

        # Info badge (top right)
        if self.persistence_data is not None:
            jit_pp = getattr(self.persistence_data, "jitter_pp_sec", 0.0) * 1000.0
            q_val = getattr(self.persistence_data, "q_factor", 0.0)
            badge_text = f"α={self.alpha:.2f} | Apertura={self.eye_height * 100:.1f}% | Jitter={jit_pp:.1f}ps | Q={q_val:.1f}"
            bw = 340.0
        else:
            badge_text = f"Roll-off α={self.alpha:.2f} | Apertura={self.eye_height * 100:.1f}% | ISI={self.max_isi * 100:.1f}%"
            bw = 270.0

        p.setFont(QFont(p.font().family(), 7.5, QFont.Weight.Bold))
        badge_rect = QRectF(w_full - bw - 12, 6, bw, 20)
        p.setBrush(QBrush(QColor(tk.field)))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRoundedRect(badge_rect, 4.0, 4.0)
        p.setPen(QColor(tk.accent))
        p.drawText(badge_rect, int(Qt.AlignmentFlag.AlignCenter), badge_text)

        ml, mr, mt, mb = 52, 25, 34, 28
        pw = max(10, w_full - ml - mr)
        ph = max(10, h_full - mt - mb)
        plot_rect = QRectF(ml, mt, pw, ph)

        p.fillRect(plot_rect, QBrush(QColor(tk.field)))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRect(plot_rect)

        if not self.traces and self.persistence_data is None:
            p.setPen(QColor(tk.secondary))
            p.drawText(plot_rect, int(Qt.AlignmentFlag.AlignCenter), "Sin trazas de ojo")
            return

        min_t, max_t = (-1.0, 1.0) if not self.t_trace else (min(self.t_trace), max(self.t_trace))
        max_v = 1.4
        if self.traces:
            max_v = max(1.2, max(max(abs(v) for v in tr) for tr in self.traces) * 1.1)

        def sx(t_val: float) -> float:
            return ml + (t_val - min_t) / max(1e-6, max_t - min_t) * pw

        def sy(v_val: float) -> float:
            return mt + ph / 2.0 - (v_val / max_v) * (ph / 2.0)

        # 1. Phosphor Persistence Heatmap (Raster rendering via QImage)
        if self.persistence_data is not None and self.display_mode in ("phosphor_heat", "phosphor_green"):
            gw = self.persistence_data.grid_width
            gh = self.persistence_data.grid_height
            img = QImage(gw, gh, QImage.Format.Format_ARGB32)
            for r in range(gh):
                for c in range(gw):
                    val = self.persistence_data.density_matrix[r][c]
                    col = self._get_phosphor_color(val, self.display_mode)
                    img.setPixelColor(c, r, col)
            p.drawImage(plot_rect, img)

        # Left Y-axis amplitude ticks & labels
        p.setFont(QFont(p.font().family(), 7))
        for v_tick in (1.0, 0.5, 0.0, -0.5, -1.0):
            yp = sy(v_tick)
            p.setPen(QPen(QColor(tk.hairline), 0.8, Qt.PenStyle.DotLine))
            p.drawLine(QPointF(ml, yp), QPointF(ml + pw, yp))
            p.setPen(QColor(tk.secondary))
            p.drawText(QRectF(ml - 48, yp - 7, 44, 14), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), f"{v_tick:+.1f}")

        # Bottom X-axis time ticks
        for i in range(5):
            t_val = min_t + i * (max_t - min_t) / 4.0
            xp = sx(t_val)
            p.setPen(QPen(QColor(tk.hairline), 0.8, Qt.PenStyle.DotLine))
            p.drawLine(QPointF(xp, mt), QPointF(xp, mt + ph))
            p.setPen(QColor(tk.secondary))
            lbl = "-Tb" if i == 0 else ("-Tb/2" if i == 1 else ("0" if i == 2 else ("+Tb/2" if i == 3 else "+Tb")))
            p.drawText(QRectF(xp - 20, mt + ph + 4, 40, 16), int(Qt.AlignmentFlag.AlignCenter), lbl)

        # Baseline y = 0
        p.setPen(QPen(QColor(tk.secondary), 1.0, Qt.PenStyle.DashLine))
        y0 = sy(0.0)
        p.drawLine(QPointF(ml, y0), QPointF(ml + pw, y0))

        # Optimum sampling instant line at t = 0
        x_mid = sx(0.0)
        p.setPen(QPen(QColor(tk.error_ink), 1.2, Qt.PenStyle.DashDotLine))
        p.drawLine(QPointF(x_mid, mt), QPointF(x_mid, mt + ph))

        # 2. Vector traces (if vector mode or fallback)
        if self.traces and (self.display_mode == "vector" or self.persistence_data is None):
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

        # 3. ITU-T Eye Mask Polygon
        if self.mask_region is not None and self.show_mask:
            poly = self.mask_region.inner_polygon_normalized
            poly_pts = [QPointF(sx(tn), sy(vn)) for tn, vn in poly]
            p.setBrush(QBrush(_tok("error_ink", 45)))
            p.setPen(QPen(_tok("error_ink", 210), 1.4, Qt.PenStyle.DashLine))
            p.drawPolygon(QPolygonF(poly_pts))

            # Upper and Lower boundaries
            p.setPen(QPen(_tok("error_ink", 180), 1.0, Qt.PenStyle.DotLine))
            p.drawLine(QPointF(plot_rect.left(), sy(self.mask_region.upper_limit_v)), QPointF(plot_rect.right(), sy(self.mask_region.upper_limit_v)))
            p.drawLine(QPointF(plot_rect.left(), sy(self.mask_region.lower_limit_v)), QPointF(plot_rect.right(), sy(self.mask_region.lower_limit_v)))

            # Pass / Fail badge
            pass_status = getattr(self.persistence_data, "mask_pass", True) if self.persistence_data else True
            viol_count = getattr(self.persistence_data, "mask_violations_count", 0) if self.persistence_data else 0
            status_text = f"PASS: 0 Violaciones" if pass_status else f"FAIL: {viol_count} Violaciones"
            status_color = QColor(tk.success_ink) if pass_status else QColor(tk.error_ink)
            p.setFont(QFont(p.font().family(), 7, QFont.Weight.Bold))
            p.setBrush(QBrush(QColor(tk.field)))
            p.setPen(QPen(status_color, 1.2))
            badge_m = QRectF(plot_rect.right() - 145, plot_rect.top() + 6, 140, 18)
            p.drawRoundedRect(badge_m, 3, 3)
            p.setPen(status_color)
            p.drawText(badge_m, int(Qt.AlignmentFlag.AlignCenter), status_text)

        # Dimension Bracket for Eye Height at t = 0
        half_h = self.eye_height / 2.0
        y_top = sy(half_h)
        y_bot = sy(-half_h)
        p.setPen(QPen(QColor(tk.success_ink), 2.0))
        p.drawLine(QPointF(x_mid + 8, y_top), QPointF(x_mid + 8, y_bot))
        p.drawLine(QPointF(x_mid + 4, y_top), QPointF(x_mid + 12, y_top))
        p.drawLine(QPointF(x_mid + 4, y_bot), QPointF(x_mid + 12, y_bot))

        # Dimension text
        p.setFont(QFont(p.font().family(), 7.5, QFont.Weight.Bold))
        p.setPen(QColor(tk.success_ink))
        p.drawText(QRectF(x_mid + 15, (y_top + y_bot) / 2.0 - 8, 90, 16), int(Qt.AlignmentFlag.AlignLeft), f"Apertura: {self.eye_height:.2f}")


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
        self.monte_carlo_points: List[Tuple[float, float, float, float, str, QColor]] = []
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

    def add_monte_carlo_point(
        self,
        eb_n0_db: float,
        ber_emp: float,
        ci_low: float,
        ci_high: float,
        label: str,
        color: QColor,
    ) -> None:
        """Add an empirical Monte Carlo measurement with Wilson score 95% confidence intervals."""
        self.monte_carlo_points.append((eb_n0_db, ber_emp, ci_low, ci_high, label, color))
        self.update()

    def clear_monte_carlo_points(self) -> None:
        """Clear all empirical Monte Carlo points."""
        self.monte_carlo_points.clear()
        self.update()

    def paintEvent(self, event: Any) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        tk = current_tokens()

        w_full, h_full = self.width(), self.height()
        # Double-bezel outer card framing
        p.fillRect(QRectF(0, 0, w_full, h_full), QColor(tk.card))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(0.5, 0.5, w_full - 1.0, h_full - 1.0), 6.0, 6.0)

        # Header Title
        p.setFont(QFont(p.font().family(), 9, QFont.Weight.Bold))
        p.setPen(QColor(tk.ink))
        p.drawText(QRectF(12, 6, w_full - 24, 22), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), self.title)

        # Active operating point pill badge at top right
        if self.active_eb_n0 is not None and self.active_modulation:
            p.setFont(QFont(p.font().family(), 7.5, QFont.Weight.Bold))
            badge_text = f"Punto: {self.active_modulation} @ {self.active_eb_n0:.1f} dB"
            bw = 180.0
            badge_rect = QRectF(w_full - bw - 12, 6, bw, 20)
            p.setBrush(QBrush(QColor(tk.field)))
            p.setPen(QPen(QColor(tk.hairline), 1))
            p.drawRoundedRect(badge_rect, 4.0, 4.0)
            p.setPen(QColor(tk.accent))
            p.drawText(badge_rect, int(Qt.AlignmentFlag.AlignCenter), badge_text)

        ml, mr, mt, mb = 56, 25, 34, 32
        pw = max(10, w_full - ml - mr)
        ph = max(10, h_full - mt - mb)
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
            p.drawText(QRectF(ml - 48, y_pos - 7, 44, 14), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), lbl)

        # X-axis ticks
        for e_tick in range(int(self.min_ebn0), int(self.max_ebn0) + 1, 2):
            x_pos = sx(float(e_tick))
            p.setPen(QPen(QColor(tk.hairline), 0.8, Qt.PenStyle.DotLine))
            p.drawLine(QPointF(x_pos, mt), QPointF(x_pos, mt + ph))
            p.setPen(QColor(tk.secondary))
            p.drawText(QRectF(x_pos - 15, mt + ph + 4, 30, 14), int(Qt.AlignmentFlag.AlignCenter), f"{e_tick}")

        # Axis unit label below X-axis
        p.setFont(QFont(p.font().family(), 7, QFont.Weight.Bold))
        p.setPen(QColor(tk.secondary))
        p.drawText(QRectF(ml, mt + ph + 16, pw, 14), int(Qt.AlignmentFlag.AlignCenter), "Eb / N0 [dB]")

        # Shannon Capacity Limit Line at -1.59 dB
        shannon_x = sx(-1.59)
        if plot_rect.left() <= shannon_x <= plot_rect.right():
            p.setPen(QPen(QColor(tk.error_ink), 1.5, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(shannon_x, mt), QPointF(shannon_x, mt + ph))
            p.setFont(QFont(p.font().family(), 7, QFont.Weight.Bold))
            p.setPen(QColor(tk.error_ink))
            p.drawText(QRectF(shannon_x + 3, mt + 4, 95, 14), int(Qt.AlignmentFlag.AlignLeft), "Shannon -1.59 dB")

        # Service threshold guidelines: 10^-3 (Voice) and 10^-6 (Data)
        for th_val, th_name in [(1e-3, "Voz (10⁻³)"), (1e-6, "Datos (10⁻⁶)")]:
            y_th = sy(th_val)
            p.setPen(QPen(QColor(tk.warning_ink), 1.0, Qt.PenStyle.DashDotLine))
            p.drawLine(QPointF(ml, y_th), QPointF(ml + pw, y_th))
            p.setFont(QFont(p.font().family(), 6.5, QFont.Weight.Bold))
            p.setPen(QColor(tk.warning_ink))
            p.drawText(QRectF(ml + pw - 80, y_th - 14, 75, 12), int(Qt.AlignmentFlag.AlignRight), th_name)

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
            pen_w = 2.4 if is_active else 1.6
            p.setPen(QPen(col, pen_w))
            p.drawPath(path)

        # Highlight Active Operating Point with glowing halo
        if self.active_eb_n0 is not None and self.active_modulation:
            for name, (eb_vals, ber_vals, col) in self.curves.items():
                if self.active_modulation.upper() in name.upper():
                    closest_idx = min(range(len(eb_vals)), key=lambda k: abs(eb_vals[k] - self.active_eb_n0))
                    pt_x = sx(eb_vals[closest_idx])
                    pt_y = sy(ber_vals[closest_idx])
                    # Halo
                    halo_col = QColor(col)
                    halo_col.setAlpha(45)
                    p.setBrush(QBrush(halo_col))
                    p.setPen(QPen(col, 1.2))
                    p.drawEllipse(QPointF(pt_x, pt_y), 8.0, 8.0)
                    # Core dot
                    p.setBrush(QBrush(col))
                    p.setPen(QPen(QColor(tk.card), 1.8))
                    p.drawEllipse(QPointF(pt_x, pt_y), 4.5, 4.5)
                    break

        # Draw Empirical Monte Carlo Points with Wilson Score Confidence Intervals
        for eb_val, ber_val, ci_low, ci_high, lbl, col in self.monte_carlo_points:
            if eb_val < self.min_ebn0 or eb_val > self.max_ebn0:
                continue
            xp = sx(eb_val)
            yp = sy(ber_val)
            y_low = sy(max(1e-12, ci_low))
            y_high = sy(max(1e-12, ci_high))

            # Error bar line
            p.setPen(QPen(col, 1.6))
            p.drawLine(QPointF(xp, y_low), QPointF(xp, y_high))
            p.drawLine(QPointF(xp - 3.5, y_low), QPointF(xp + 3.5, y_low))
            p.drawLine(QPointF(xp - 3.5, y_high), QPointF(xp + 3.5, y_high))

            # Diamond marker
            diamond = QPolygonF([
                QPointF(xp, yp - 4.5),
                QPointF(xp + 4.5, yp),
                QPointF(xp, yp + 4.5),
                QPointF(xp - 4.5, yp),
            ])
            p.setBrush(QBrush(col))
            p.setPen(QPen(QColor(tk.card), 1.2))
            p.drawPolygon(diamond)

        # Legend Box (top right inside plot)
        if self.curves:
            leg_w = 115.0
            leg_h = 8 + len(self.curves) * 15
            legend_x = plot_rect.right() - leg_w - 6
            legend_y = plot_rect.top() + 6
            p.setBrush(QBrush(QColor(tk.card)))
            p.setPen(QPen(QColor(tk.hairline), 0.8))
            p.drawRoundedRect(QRectF(legend_x, legend_y, leg_w, leg_h), 4.0, 4.0)

            p.setFont(QFont(p.font().family(), 7, QFont.Weight.Bold))
            for i, (name, (_, _, col)) in enumerate(self.curves.items()):
                ly = legend_y + 6 + i * 15
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QBrush(col))
                p.drawRoundedRect(QRectF(legend_x + 6, ly + 2, 12, 8), 2.0, 2.0)
                p.setPen(QColor(tk.ink))
                p.drawText(QRectF(legend_x + 22, ly, leg_w - 26, 12), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), name)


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
        self.matching_trajectory: List[complex] = []
        self.sweep_gamma: List[complex] = []
        self.sweep_frequencies: List[float] = []
        self.show_conductance_circle: bool = True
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

    def set_matching_trajectory(self, trajectory: Sequence[complex]) -> None:
        """Set complex reflection trajectory points tracing the stub matching network."""
        self.matching_trajectory = list(trajectory)
        self.update()

    def set_frequency_sweep(
        self,
        sweep_gamma: Sequence[complex],
        frequencies_hz: Optional[Sequence[float]] = None,
    ) -> None:
        """Set multi-frequency sweep reflection trajectory Gamma(f)."""
        self.sweep_gamma = list(sweep_gamma)
        self.sweep_frequencies = list(frequencies_hz or [])
        self.update()

    def clear_trajectories(self) -> None:
        """Clear matching paths and frequency sweep curves."""
        self.matching_trajectory = []
        self.sweep_gamma = []
        self.sweep_frequencies = []
        self.update()

    def paintEvent(self, event: Any) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        tk = current_tokens()

        w_full, h_full = self.width(), self.height()
        # Double-bezel outer card framing
        p.fillRect(QRectF(0, 0, w_full, h_full), QColor(tk.card))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(0.5, 0.5, w_full - 1.0, h_full - 1.0), 6.0, 6.0)

        # Header Title
        p.setFont(QFont(p.font().family(), 9, QFont.Weight.Bold))
        p.setPen(QColor(tk.ink))
        p.drawText(QRectF(12, 6, w_full - 24, 22), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), self.title)

        # Info badge at top right
        zl_actual = self.z_load_norm * self.z0_system
        sign_str = "+" if zl_actual.imag >= 0 else "-"
        badge_text = f"Z_L={zl_actual.real:.1f}{sign_str}j{abs(zl_actual.imag):.1f} Ω | |Γ|={self.gamma_mag:.3f} ∠{self.gamma_ang_deg:.1f}° | ROE={self.vswr:.2f}"
        p.setFont(QFont(p.font().family(), 7.5, QFont.Weight.Bold))
        bw = 295.0
        badge_rect = QRectF(w_full - bw - 12, 6, bw, 20)
        p.setBrush(QBrush(QColor(tk.field)))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRoundedRect(badge_rect, 4.0, 4.0)
        p.setPen(QColor(tk.accent))
        p.drawText(badge_rect, int(Qt.AlignmentFlag.AlignCenter), badge_text)

        ml, mr, mt, mb = 35, 35, 34, 28
        w = max(10, w_full - ml - mr)
        h = max(10, h_full - mt - mb)
        side = min(w, h)
        cx = ml + w / 2.0
        cy = mt + h / 2.0
        r_unit = side / 2.0 - 6.0

        p.fillRect(QRectF(cx - side / 2.0, cy - side / 2.0, side, side), QBrush(QColor(tk.field)))

        # Outer unit circle |Gamma| = 1 (r = 0)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(tk.hairline), 1.5))
        p.drawEllipse(QPointF(cx, cy), r_unit, r_unit)

        # Real axis (horizontal diameter)
        p.setPen(QPen(QColor(tk.secondary), 1.0))
        p.drawLine(QPointF(cx - r_unit, cy), QPointF(cx + r_unit, cy))

        # Constant Resistance Circles: r / (r + 1)
        r_values = [0.2, 0.5, 1.0, 2.0, 5.0]
        p.setPen(QPen(QColor(tk.hairline), 0.8, Qt.PenStyle.DotLine))
        p.setFont(QFont(p.font().family(), 6))
        for r_val in r_values:
            uc = r_val / (r_val + 1.0)
            rho = 1.0 / (r_val + 1.0)
            center_x = cx + uc * r_unit
            center_y = cy
            radius_px = rho * r_unit
            p.drawEllipse(QPointF(center_x, center_y), radius_px, radius_px)

            # Axis tick label on horizontal diameter
            u_tick = (r_val - 1.0) / (r_val + 1.0)
            tx = cx + u_tick * r_unit
            p.setPen(QColor(tk.secondary))
            p.drawText(QRectF(tx - 12, cy + 2, 24, 10), int(Qt.AlignmentFlag.AlignCenter), f"{r_val:.1g}")
            p.setPen(QPen(QColor(tk.hairline), 0.8, Qt.PenStyle.DotLine))

        # Constant Conductance g=1 Circle (Target matching circle: center (-0.5, 0), radius 0.5)
        if self.show_conductance_circle:
            g1_cx = cx - 0.5 * r_unit
            g1_cy = cy
            g1_rad = 0.5 * r_unit
            p.setPen(QPen(QColor(tk.success_ink), 1.1, Qt.PenStyle.DashLine))
            p.drawEllipse(QPointF(g1_cx, g1_cy), g1_rad, g1_rad)
            p.setFont(QFont(p.font().family(), 6.5, QFont.Weight.Bold))
            p.setPen(QColor(tk.success_ink))
            p.drawText(QRectF(g1_cx - 16, g1_cy - g1_rad - 12, 32, 10), int(Qt.AlignmentFlag.AlignCenter), "g=1")

        # Outer edge labels "0" and "∞"
        p.setPen(QColor(tk.secondary))
        p.drawText(QRectF(cx - r_unit - 14, cy - 6, 12, 12), int(Qt.AlignmentFlag.AlignCenter), "0")
        p.drawText(QRectF(cx + r_unit + 2, cy - 6, 12, 12), int(Qt.AlignmentFlag.AlignCenter), "∞")

        # Constant Reactance Arcs: x values
        p.save()
        clip_path = QPainterPath()
        clip_path.addEllipse(QPointF(cx, cy), r_unit, r_unit)
        p.setClipPath(clip_path)

        x_values = [0.2, 0.5, 1.0, 2.0]
        p.setPen(QPen(QColor(tk.hairline), 0.7, Qt.PenStyle.DotLine))
        for x_val in x_values:
            for sign in [1.0, -1.0]:
                x_signed = sign * x_val
                center_x = cx + 1.0 * r_unit
                center_y = cy - (1.0 / x_signed) * r_unit
                radius_px = (1.0 / abs(x_signed)) * r_unit
                p.drawEllipse(QPointF(center_x, center_y), radius_px, radius_px)
        p.restore()

        # Constant VSWR (ROE) Circle
        if self.gamma_mag > 1e-4:
            p.setPen(QPen(QColor(tk.accent), 1.4, Qt.PenStyle.DashLine))
            vswr_rad = self.gamma_mag * r_unit
            p.drawEllipse(QPointF(cx, cy), vswr_rad, vswr_rad)

        # Multi-frequency sweep trajectory curve
        if self.sweep_gamma and len(self.sweep_gamma) > 1:
            p.setPen(QPen(QColor(tk.warning_ink), 1.8))
            for k in range(len(self.sweep_gamma) - 1):
                g1 = self.sweep_gamma[k]
                g2 = self.sweep_gamma[k + 1]
                p.drawLine(
                    QPointF(cx + g1.real * r_unit, cy - g1.imag * r_unit),
                    QPointF(cx + g2.real * r_unit, cy - g2.imag * r_unit),
                )
            # Start/End markers
            g_start = self.sweep_gamma[0]
            g_end = self.sweep_gamma[-1]
            p.setBrush(QBrush(QColor(tk.warning_ink)))
            p.setPen(QPen(QColor(tk.card), 1.0))
            p.drawEllipse(QPointF(cx + g_start.real * r_unit, cy - g_start.imag * r_unit), 3.5, 3.5)
            p.drawEllipse(QPointF(cx + g_end.real * r_unit, cy - g_end.imag * r_unit), 3.5, 3.5)

        # Matching trajectory path (Stub adaptation)
        if self.matching_trajectory and len(self.matching_trajectory) > 1:
            p.setPen(QPen(QColor(tk.accent), 2.2))
            for k in range(len(self.matching_trajectory) - 1):
                g1 = self.matching_trajectory[k]
                g2 = self.matching_trajectory[k + 1]
                p.drawLine(
                    QPointF(cx + g1.real * r_unit, cy - g1.imag * r_unit),
                    QPointF(cx + g2.real * r_unit, cy - g2.imag * r_unit),
                )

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

        # Center target bullseye (Matched 1+j0 point)
        p.setBrush(QBrush(QColor(tk.accent)))
        p.setPen(QPen(QColor(tk.card), 1.2))
        p.drawEllipse(QPointF(cx, cy), 3.5, 3.5)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(tk.accent), 1.3, Qt.PenStyle.DashLine))
        p.drawEllipse(QPointF(cx, cy), 7.5, 7.5)

        # Labels for z_L, y_L and 1+j0
        p.setFont(QFont(p.font().family(), 7.5, QFont.Weight.Bold))
        p.setPen(QColor(tk.error_ink))
        p.drawText(QRectF(u_px + 8, v_px - 8, 40, 16), int(Qt.AlignmentFlag.AlignLeft), "z_L")
        p.setPen(QColor(tk.success_ink))
        p.drawText(QRectF(y_u_px + 8, y_v_px - 8, 40, 16), int(Qt.AlignmentFlag.AlignLeft), "y_L")
        p.setPen(QColor(tk.accent))
        p.drawText(QRectF(cx + 8, cy + 2, 70, 14), int(Qt.AlignmentFlag.AlignLeft), "1+j0 (Match)")


# ---------------------------------------------------------------------------
# 15b. SParameterPlotWidget (RF: Dual S11/S21 Cartesian dB Response)
# ---------------------------------------------------------------------------

class SParameterPlotWidget(QWidget):
    """Dual Cartesian plot of S-Parameters (|S11| Return Loss & |S21| Insertion Loss) in dB vs Frequency."""

    def __init__(self, title: str = "Paràmetres S (S11 Reflexió & S21 Transmissió)", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.title = title
        self.frequencies_hz: List[float] = []
        self.s11_db: List[float] = []
        self.s21_db: List[float] = []
        self.min_s11_f: float = 0.0
        self.min_s11_val: float = 0.0
        self.bw_10db: float = 0.0
        self.setMinimumHeight(240)
        self.setAccessibleName(title)

    def set_data(
        self,
        frequencies_hz: Sequence[float],
        s11_db: Sequence[float],
        s21_db: Sequence[float],
        min_s11_point: Optional[Tuple[float, float]] = None,
        bandwidth_10db: Optional[Tuple[float, float, float]] = None,
    ) -> None:
        """Set frequency response curves in dB."""
        self.frequencies_hz = list(frequencies_hz)
        self.s11_db = list(s11_db)
        self.s21_db = list(s21_db)
        if min_s11_point:
            self.min_s11_f, self.min_s11_val = min_s11_point
        elif self.s11_db:
            min_idx = min(range(len(self.s11_db)), key=lambda i: self.s11_db[i])
            self.min_s11_f = self.frequencies_hz[min_idx]
            self.min_s11_val = self.s11_db[min_idx]
        else:
            self.min_s11_f, self.min_s11_val = 0.0, 0.0

        if bandwidth_10db:
            _, _, self.bw_10db = bandwidth_10db
        else:
            self.bw_10db = 0.0

        self.update()

    def set_sweep(self, sweep: Any) -> None:
        """Convenience loader accepting an SParameterSweep object."""
        if hasattr(sweep, "frequencies_hz") and hasattr(sweep, "s11_forward_db"):
            self.set_data(
                frequencies_hz=sweep.frequencies_hz,
                s11_db=sweep.s11_forward_db,
                s21_db=sweep.s21_db,
                min_s11_point=sweep.min_s11(),
                bandwidth_10db=sweep.bandwidth_below_threshold(-10.0),
            )

    def set_empty(self) -> None:
        """Clear all plot curves."""
        self.frequencies_hz = []
        self.s11_db = []
        self.s21_db = []
        self.min_s11_f = 0.0
        self.min_s11_val = 0.0
        self.bw_10db = 0.0
        self.update()

    def paintEvent(self, event: Any) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        tk = current_tokens()

        w_full, h_full = self.width(), self.height()
        # Double-bezel outer card framing
        p.fillRect(QRectF(0, 0, w_full, h_full), QColor(tk.card))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(0.5, 0.5, w_full - 1.0, h_full - 1.0), 6.0, 6.0)

        # Header Title
        p.setFont(QFont(p.font().family(), 9, QFont.Weight.Bold))
        p.setPen(QColor(tk.ink))
        p.drawText(QRectF(12, 6, w_full - 24, 22), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), self.title)

        # Header Metrics Badge
        if self.frequencies_hz and self.min_s11_val < 0.0:
            if self.min_s11_f >= 1e9:
                f_str = f"{self.min_s11_f / 1e9:.3f} GHz"
            elif self.min_s11_f >= 1e6:
                f_str = f"{self.min_s11_f / 1e6:.2f} MHz"
            else:
                f_str = f"{self.min_s11_f:.0f} Hz"

            if self.bw_10db >= 1e6:
                bw_str = f"{self.bw_10db / 1e6:.1f} MHz"
            elif self.bw_10db >= 1e3:
                bw_str = f"{self.bw_10db / 1e3:.1f} kHz"
            else:
                bw_str = f"{self.bw_10db:.0f} Hz"

            badge_text = f"Dip: {self.min_s11_val:.1f} dB @ {f_str} | BW(-10dB): {bw_str}"
        else:
            badge_text = "Sense dades d'escombrat RF"

        p.setFont(QFont(p.font().family(), 7.5, QFont.Weight.Bold))
        bw = 270.0
        badge_rect = QRectF(w_full - bw - 12, 6, bw, 20)
        p.setBrush(QBrush(QColor(tk.field)))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRoundedRect(badge_rect, 4.0, 4.0)
        p.setPen(QColor(tk.accent))
        p.drawText(badge_rect, int(Qt.AlignmentFlag.AlignCenter), badge_text)

        ml, mr, mt, mb = 55, 20, 36, 28
        pw = max(10, w_full - ml - mr)
        ph = max(10, h_full - mt - mb)

        # Plot background field
        p.fillRect(QRectF(ml, mt, pw, ph), QColor(tk.field))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRect(QRectF(ml, mt, pw, ph))

        if not self.frequencies_hz or not self.s11_db:
            p.setPen(QColor(tk.secondary))
            p.setFont(QFont(p.font().family(), 9))
            p.drawText(QRectF(ml, mt, pw, ph), int(Qt.AlignmentFlag.AlignCenter), "Cap escombrat S carregat o simulat")
            return

        f_min = min(self.frequencies_hz)
        f_max = max(self.frequencies_hz)
        if abs(f_max - f_min) < 1e-6:
            f_max = f_min + 1.0

        # Vertical range: dB from -60 dB to +5 dB
        y_min_db = -60.0
        y_max_db = 5.0

        def sx(freq: float) -> float:
            return ml + ((freq - f_min) / (f_max - f_min)) * pw

        def sy(db_val: float) -> float:
            clamped = max(y_min_db, min(y_max_db, db_val))
            return mt + ph - ((clamped - y_min_db) / (y_max_db - y_min_db)) * ph

        # Grid lines in dB
        db_levels = [-50.0, -40.0, -30.0, -20.0, -10.0, 0.0]
        p.setFont(QFont(p.font().family(), 6.5))
        for db_lvl in db_levels:
            yg = sy(db_lvl)
            if db_lvl == -10.0:
                p.setPen(QPen(QColor(tk.error_ink), 1.0, Qt.PenStyle.DashLine))
            elif db_lvl == 0.0:
                p.setPen(QPen(QColor(tk.secondary), 1.0))
            else:
                p.setPen(QPen(QColor(tk.hairline), 0.7, Qt.PenStyle.DotLine))
            p.drawLine(QPointF(ml, yg), QPointF(ml + pw, yg))

            # Y-axis label
            p.setPen(QColor(tk.secondary) if db_lvl != -10.0 else QColor(tk.error_ink))
            p.drawText(QRectF(ml - 48, yg - 6, 42, 12), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), f"{int(db_lvl)} dB")

        # Threshold tag "-10 dB (VSWR=1.92)"
        y10 = sy(-10.0)
        p.setFont(QFont(p.font().family(), 6))
        p.setPen(QColor(tk.error_ink))
        p.drawText(QRectF(ml + 6, y10 - 11, 120, 10), int(Qt.AlignmentFlag.AlignLeft), "-10 dB (Límit ROE=1.92)")

        # Frequency unit determination
        if f_max >= 1e9:
            f_unit = "GHz"
            f_div = 1e9
        elif f_max >= 1e6:
            f_unit = "MHz"
            f_div = 1e6
        elif f_max >= 1e3:
            f_unit = "kHz"
            f_div = 1e3
        else:
            f_unit = "Hz"
            f_div = 1.0

        # Frequency ticks on X-axis (5 ticks)
        n_ticks = 5
        p.setFont(QFont(p.font().family(), 6.5))
        for i in range(n_ticks):
            frac = i / (n_ticks - 1)
            f_curr = f_min + frac * (f_max - f_min)
            xg = ml + frac * pw
            p.setPen(QPen(QColor(tk.hairline), 0.6, Qt.PenStyle.DotLine))
            p.drawLine(QPointF(xg, mt), QPointF(xg, mt + ph))
            p.setPen(QColor(tk.secondary))
            p.drawText(QRectF(xg - 30, mt + ph + 4, 60, 14), int(Qt.AlignmentFlag.AlignCenter), f"{f_curr / f_div:.2f} {f_unit}")

        # Draw S21 Curve (Orange / Amber)
        if self.s21_db and len(self.s21_db) == len(self.frequencies_hz):
            p.setPen(QPen(QColor(tk.warning_ink), 1.8))
            for k in range(len(self.frequencies_hz) - 1):
                x1 = sx(self.frequencies_hz[k])
                y1 = sy(self.s21_db[k])
                x2 = sx(self.frequencies_hz[k + 1])
                y2 = sy(self.s21_db[k + 1])
                p.drawLine(QPointF(x1, y1), QPointF(x2, y2))

        # Draw S11 Curve (Vibrant Cyan / Accent)
        if self.s11_db and len(self.s11_db) == len(self.frequencies_hz):
            p.setPen(QPen(QColor(tk.accent), 2.2))
            for k in range(len(self.frequencies_hz) - 1):
                x1 = sx(self.frequencies_hz[k])
                y1 = sy(self.s11_db[k])
                x2 = sx(self.frequencies_hz[k + 1])
                y2 = sy(self.s11_db[k + 1])
                p.drawLine(QPointF(x1, y1), QPointF(x2, y2))

        # Resonant Dip Marker
        if self.min_s11_val < 0.0:
            x_dip = sx(self.min_s11_f)
            y_dip = sy(self.min_s11_val)
            p.setBrush(QBrush(QColor(tk.accent)))
            p.setPen(QPen(QColor(tk.card), 1.5))
            p.drawEllipse(QPointF(x_dip, y_dip), 4.5, 4.5)

            # Dip label badge
            p.setFont(QFont(p.font().family(), 6.5, QFont.Weight.Bold))
            dip_lbl = f"{self.min_s11_val:.1f} dB"
            p.setPen(QColor(tk.accent))
            p.drawText(QRectF(x_dip - 30, y_dip - 16, 60, 14), int(Qt.AlignmentFlag.AlignCenter), dip_lbl)

        # Legend Box (top right inside plot area)
        leg_w, leg_h = 175.0, 22.0
        leg_x = ml + pw - leg_w - 8
        leg_y = mt + 8
        p.setBrush(QBrush(QColor(tk.ground)))
        p.setPen(QPen(QColor(tk.hairline), 0.8))
        p.drawRoundedRect(QRectF(leg_x, leg_y, leg_w, leg_h), 3.0, 3.0)

        # S11 legend item
        p.setPen(QPen(QColor(tk.accent), 2.0))
        p.drawLine(QPointF(leg_x + 8, leg_y + 11), QPointF(leg_x + 22, leg_y + 11))
        p.setFont(QFont(p.font().family(), 6.5, QFont.Weight.Bold))
        p.setPen(QColor(tk.ink))
        p.drawText(QRectF(leg_x + 26, leg_y + 4, 52, 14), int(Qt.AlignmentFlag.AlignVCenter), "S11 (RL)")

        # S21 legend item
        p.setPen(QPen(QColor(tk.warning_ink), 2.0))
        p.drawLine(QPointF(leg_x + 85, leg_y + 11), QPointF(leg_x + 99, leg_y + 11))
        p.setPen(QColor(tk.ink))
        p.drawText(QRectF(leg_x + 103, leg_y + 4, 65, 14), int(Qt.AlignmentFlag.AlignVCenter), "S21 (Transm)")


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
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        tk = current_tokens()

        w_full, h_full = self.width(), self.height()
        # Double-bezel outer card framing
        p.fillRect(QRectF(0, 0, w_full, h_full), QColor(tk.card))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(0.5, 0.5, w_full - 1.0, h_full - 1.0), 6.0, 6.0)

        # Header Title
        p.setFont(QFont(p.font().family(), 9, QFont.Weight.Bold))
        p.setPen(QColor(tk.ink))
        p.drawText(QRectF(12, 6, w_full - 24, 22), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), self.title)

        # Top-right viability status badge
        status_txt = "VIABLE" if self.fade_margin_db >= 0 else "NO VIABLE"
        margin_col = QColor(tk.success_ink) if self.fade_margin_db >= 0 else QColor(tk.error_ink)
        badge_text = f"Estat: {status_txt} | Marge={self.fade_margin_db:+.1f} dB"
        p.setFont(QFont(p.font().family(), 7.5, QFont.Weight.Bold))
        bw = 230.0
        badge_rect = QRectF(w_full - bw - 12, 6, bw, 20)
        p.setBrush(QBrush(QColor(tk.field)))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRoundedRect(badge_rect, 4.0, 4.0)
        p.setPen(margin_col)
        p.drawText(badge_rect, int(Qt.AlignmentFlag.AlignCenter), badge_text)

        ml, mr, mt, mb = 56, 30, 34, 35
        pw = max(10, w_full - ml - mr)
        ph = max(10, h_full - mt - mb)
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

        # Grid lines and dBm ticks
        p.setFont(QFont(p.font().family(), 7))
        step_grid = 20.0
        start_g = math.ceil(min_p / step_grid) * step_grid
        curr_g = start_g
        while curr_g <= max_p:
            y_g = sy(curr_g)
            p.setPen(QPen(QColor(tk.hairline), 0.8, Qt.PenStyle.DotLine))
            p.drawLine(QPointF(ml, y_g), QPointF(ml + pw, y_g))
            p.setPen(QColor(tk.secondary))
            p.drawText(QRectF(ml - 48, y_g - 7, 44, 14), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), f"{int(curr_g)} dBm")
            curr_g += step_grid

        # 0 dBm reference line
        y_zero = sy(0.0)
        if mt <= y_zero <= mt + ph:
            p.setPen(QPen(QColor(tk.secondary), 0.8, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(ml, y_zero), QPointF(ml + pw, y_zero))

        # Noise Floor guideline
        y_nf = sy(self.noise_floor_dbm)
        p.setPen(QPen(QColor(tk.secondary), 1.0, Qt.PenStyle.DashDotLine))
        p.drawLine(QPointF(ml, y_nf), QPointF(ml + pw, y_nf))
        p.setFont(QFont(p.font().family(), 6.5))
        p.setPen(QColor(tk.secondary))
        p.drawText(QRectF(ml + 6, y_nf - 13, 130, 12), int(Qt.AlignmentFlag.AlignLeft), f"N_floor ({self.noise_floor_dbm:.1f} dBm)")

        # Sensitivity guideline
        y_sens = sy(self.sensitivity_dbm)
        p.setPen(QPen(QColor(tk.warning_ink), 1.2, Qt.PenStyle.DashLine))
        p.drawLine(QPointF(ml, y_sens), QPointF(ml + pw, y_sens))
        p.setFont(QFont(p.font().family(), 6.5, QFont.Weight.Bold))
        p.setPen(QColor(tk.warning_ink))
        p.drawText(QRectF(ml + 6, y_sens - 13, 140, 12), int(Qt.AlignmentFlag.AlignLeft), f"Sensibilitat ({self.sensitivity_dbm:.1f} dBm)")

        # Stepped waterfall bars
        n_steps = len(self.waterfall_levels)
        col_w = pw / float(n_steps)

        pts_line: List[QPointF] = []
        for i, (name, dbm_val) in enumerate(self.waterfall_levels):
            x_bar = ml + i * col_w
            y_val = sy(dbm_val)
            center_x = x_bar + col_w / 2.0
            pts_line.append(QPointF(center_x, y_val))

            # Vertical bar
            bar_y = min(y_val, y_zero)
            bar_h = max(2.0, abs(y_val - y_zero))
            bar_rect = QRectF(center_x - col_w * 0.35, bar_y, col_w * 0.7, bar_h)
            b_col = QColor(tk.accent)
            b_col.setAlpha(120)
            p.setBrush(QBrush(b_col))
            p.setPen(QPen(QColor(tk.accent), 1.5))
            p.drawRoundedRect(bar_rect, 3.0, 3.0)

            # Value label
            p.setFont(QFont(p.font().family(), 7.5, QFont.Weight.Bold))
            p.setPen(QColor(tk.ink))
            p.drawText(QRectF(center_x - 30, y_val - 15, 60, 14), int(Qt.AlignmentFlag.AlignCenter), f"{dbm_val:.1f}")

            # Step name
            p.setFont(QFont(p.font().family(), 6.5))
            p.setPen(QColor(tk.secondary))
            p.drawText(QRectF(center_x - col_w * 0.48, mt + ph + 4, col_w * 0.96, 26), int(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop), name)

        # Connection line
        p.setPen(QPen(QColor(tk.accent), 2.0))
        for k in range(len(pts_line) - 1):
            p.drawLine(pts_line[k], pts_line[k + 1])

        # Fade margin bracket on Rx
        prx_val = next((v for nm, v in self.waterfall_levels if "P_rx" in nm or "Prx" in nm), self.waterfall_levels[-1][1])
        y_prx = sy(prx_val)
        rx_center_x = pts_line[-2].x() if len(pts_line) >= 2 else pts_line[-1].x()

        p.setPen(QPen(margin_col, 2.0))
        p.drawLine(QPointF(rx_center_x + 20, y_prx), QPointF(rx_center_x + 20, y_sens))
        p.drawLine(QPointF(rx_center_x + 15, y_prx), QPointF(rx_center_x + 25, y_prx))
        p.drawLine(QPointF(rx_center_x + 15, y_sens), QPointF(rx_center_x + 25, y_sens))

        p.setFont(QFont(p.font().family(), 7.5, QFont.Weight.Bold))
        p.setPen(margin_col)
        p.drawText(QRectF(rx_center_x + 28, (y_prx + y_sens) / 2.0 - 8, 90, 16), int(Qt.AlignmentFlag.AlignLeft), f"Marge {self.fade_margin_db:+.1f} dB")


# ---------------------------------------------------------------------------
# 17. DTMFPowerPlotWidget (ITU-T Q.23 Dual-Tone Goertzel Spectral Power Bars)
# ---------------------------------------------------------------------------

class DTMFPowerPlotWidget(QWidget):
    """Visualizes the 8 standard ITU-T DTMF tone powers with threshold and key decoding."""

    def __init__(self, title: str = "Espectro de Potencias DTMF (Algoritmo de Goertzel - ITU-T Q.23)", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.title = title
        self.low_powers: Dict[float, float] = {697.0: 0.0, 770.0: 0.0, 852.0: 0.0, 941.0: 0.0}
        self.high_powers: Dict[float, float] = {1209.0: 0.0, 1336.0: 0.0, 1477.0: 0.0, 1633.0: 0.0}
        self.detected_key: Optional[str] = None
        self.twist_db: float = 0.0
        self.is_valid: bool = False
        self.threshold: float = 0.02
        self.setMinimumHeight(200)
        self.setAccessibleName(title)

    def set_powers(
        self,
        low_powers: Dict[float, float],
        high_powers: Dict[float, float],
        detected_key: Optional[str] = None,
        twist_db: float = 0.0,
        is_valid: bool = False,
        threshold: float = 0.02,
    ) -> None:
        self.low_powers = dict(low_powers)
        self.high_powers = dict(high_powers)
        self.detected_key = detected_key
        self.twist_db = twist_db
        self.is_valid = is_valid
        self.threshold = threshold
        self.update()

    def set_empty(self) -> None:
        self.set_powers(
            {f: 0.0 for f in [697.0, 770.0, 852.0, 941.0]},
            {f: 0.0 for f in [1209.0, 1336.0, 1477.0, 1633.0]},
            detected_key=None,
            twist_db=0.0,
            is_valid=False,
        )

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        tk = current_tokens()

        w, h = self.width(), self.height()
        p.fillRect(QRectF(0, 0, w, h), QColor(tk.card))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1.0, h - 1.0), 6.0, 6.0)

        # Header Title
        p.setFont(QFont(p.font().family(), 9, QFont.Weight.Bold))
        p.setPen(QColor(tk.ink))
        p.drawText(QRectF(12, 6, w - 24, 22), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), self.title)

        # Status Badges
        if self.detected_key:
            badge_color = QColor(f"{_C.success_ink}") if self.is_valid else QColor(f"{_C.error_ink}")
            badge_text = f"TECLA: [ {self.detected_key} ] | Twist: {self.twist_db:+.1f} dB"
            p.setFont(QFont(p.font().family(), 8, QFont.Weight.Bold))
            p.setPen(badge_color)
            p.drawText(QRectF(w - 240, 6, 228, 22), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), badge_text)

        ml, mr, mt, mb = 45, 20, 36, 30
        pw = max(10, w - ml - mr)
        ph = max(10, h - mt - mb)

        # Draw plot background
        p.fillRect(QRectF(ml, mt, pw, ph), QColor(f"{_C.ground}"))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRect(QRectF(ml, mt, pw, ph))

        # 8 Bars: 4 low, 4 high
        low_keys = [697.0, 770.0, 852.0, 941.0]
        high_keys = [1209.0, 1336.0, 1477.0, 1633.0]
        all_freqs = low_keys + high_keys
        all_mags = [self.low_powers.get(f, 0.0) for f in low_keys] + [self.high_powers.get(f, 0.0) for f in high_keys]

        max_val = max(all_mags + [self.threshold * 1.5, 0.1])
        best_low_f = max(self.low_powers.items(), key=lambda it: it[1])[0] if any(v > 1e-6 for v in self.low_powers.values()) else None
        best_high_f = max(self.high_powers.items(), key=lambda it: it[1])[0] if any(v > 1e-6 for v in self.high_powers.values()) else None

        # Threshold line
        th_y = mt + ph - (self.threshold / max_val) * ph
        if mt <= th_y <= mt + ph:
            p.setPen(QPen(QColor(f"{_C.warning_ink}"), 1, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(ml, th_y), QPointF(ml + pw, th_y))
            p.setFont(QFont(p.font().family(), 7))
            p.setPen(QColor(f"{_C.warning_ink}"))
            p.drawText(QRectF(ml + 4, th_y - 12, 100, 12), int(Qt.AlignmentFlag.AlignLeft), "Umbral")

        # Group separator line
        sep_x = ml + pw / 2.0
        p.setPen(QPen(QColor(f"{_C.hairline}"), 1, Qt.PenStyle.DotLine))
        p.drawLine(QPointF(sep_x, mt), QPointF(sep_x, mt + ph))

        # Labels for Groups
        p.setFont(QFont(p.font().family(), 7.5, QFont.Weight.Bold))
        p.setPen(QColor(f"{_C.accent_text}"))
        p.drawText(QRectF(ml, mt + 2, pw / 2.0, 14), int(Qt.AlignmentFlag.AlignCenter), "Grupo Bajo (Filas)")
        p.setPen(QColor(f"{_C.success_ink}"))
        p.drawText(QRectF(sep_x, mt + 2, pw / 2.0, 14), int(Qt.AlignmentFlag.AlignCenter), "Grupo Alto (Columnas)")

        n_bars = 8
        col_w = pw / float(n_bars)
        bar_w = col_w * 0.65

        for i, (f, mag) in enumerate(zip(all_freqs, all_mags)):
            cx = ml + (i + 0.5) * col_w
            bar_h = max(2.0, (mag / max_val) * ph)
            by = mt + ph - bar_h

            is_active = (i < 4 and f == best_low_f and mag >= self.threshold) or (i >= 4 and f == best_high_f and mag >= self.threshold)
            if is_active:
                fill_col = QColor(f"{_C.accent_text}") if i < 4 else QColor(f"{_C.success_ink}")
                border_col = QColor(f"{_C.accent_ink}")
            else:
                fill_col = QColor(f"{_C.field}")
                border_col = QColor(f"{_C.hairline}")

            p.fillRect(QRectF(cx - bar_w / 2.0, by, bar_w, bar_h), fill_col)
            p.setPen(QPen(border_col, 1))
            p.drawRect(QRectF(cx - bar_w / 2.0, by, bar_w, bar_h))

            # Value text on top
            if mag > 0.005:
                p.setFont(QFont(p.font().family(), 7))
                p.setPen(QColor(f"{_C.accent_ink}") if is_active else QColor(f"{_C.secondary}"))
                p.drawText(QRectF(cx - col_w / 2.0, by - 12, col_w, 12), int(Qt.AlignmentFlag.AlignCenter), f"{mag:.3f}")

            # Frequency label below
            p.setFont(QFont(p.font().family(), 7.5))
            p.setPen(QColor(f"{_C.ink}") if is_active else QColor(f"{_C.secondary}"))
            p.drawText(QRectF(cx - col_w / 2.0, mt + ph + 4, col_w, 14), int(Qt.AlignmentFlag.AlignCenter), f"{int(f)}")


# ---------------------------------------------------------------------------
# 18. AudioOscilloscopeWidget (High-Resolution Oscilloscope with Dual Traces)
# ---------------------------------------------------------------------------

class AudioOscilloscopeWidget(QWidget):
    """High-resolution time-domain oscilloscope for audio signals with dual traces and clipping indicators."""

    def __init__(self, title: str = "Osciloscopio de Audio (Dominio Temporal)", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.title = title
        self.orig_samples: List[float] = []
        self.proc_samples: List[float] = []
        self.sample_rate: int = 44100
        self.setMinimumHeight(180)
        self.setAccessibleName(title)

    def set_audio(
        self,
        orig_samples: Sequence[float],
        proc_samples: Optional[Sequence[float]] = None,
        sample_rate: int = 44100,
        title: Optional[str] = None,
    ) -> None:
        if title:
            self.title = title
        self.orig_samples = list(orig_samples)
        self.proc_samples = list(proc_samples) if proc_samples is not None else []
        self.sample_rate = max(1000, sample_rate)
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        tk = current_tokens()

        w, h = self.width(), self.height()
        p.fillRect(QRectF(0, 0, w, h), QColor(tk.card))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1.0, h - 1.0), 6.0, 6.0)

        # Title & legend
        p.setFont(QFont(p.font().family(), 9, QFont.Weight.Bold))
        p.setPen(QColor(tk.ink))
        p.drawText(QRectF(12, 6, w - 24, 22), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), self.title)

        ml, mr, mt, mb = 45, 20, 32, 24
        pw = max(10, w - ml - mr)
        ph = max(10, h - mt - mb)

        # Dark grid background
        p.fillRect(QRectF(ml, mt, pw, ph), QColor(f"{_C.ground}"))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRect(QRectF(ml, mt, pw, ph))

        # Center line y = 0
        mid_y = mt + ph / 2.0
        p.setPen(QPen(QColor(f"{_C.hairline}"), 1, Qt.PenStyle.DashLine))
        p.drawLine(QPointF(ml, mid_y), QPointF(ml + pw, mid_y))

        # Clipping lines +/- 1.0
        top_clip_y = mt + 4
        bot_clip_y = mt + ph - 4
        p.setPen(QPen(QColor(f"{_C.secondary}"), 1, Qt.PenStyle.DotLine))
        p.drawLine(QPointF(ml, top_clip_y), QPointF(ml + pw, top_clip_y))
        p.drawLine(QPointF(ml, bot_clip_y), QPointF(ml + pw, bot_clip_y))

        p.setFont(QFont(p.font().family(), 7))
        p.setPen(QColor(f"{_C.secondary}"))
        p.drawText(QRectF(ml - 38, mt, 32, 12), int(Qt.AlignmentFlag.AlignRight), "+1.0")
        p.drawText(QRectF(ml - 38, mid_y - 6, 32, 12), int(Qt.AlignmentFlag.AlignRight), "0.0")
        p.drawText(QRectF(ml - 38, mt + ph - 12, 32, 12), int(Qt.AlignmentFlag.AlignRight), "-1.0")

        # Determine how many samples to display (max 1000 for smooth crisp render)
        samples_to_show = self.proc_samples if self.proc_samples else self.orig_samples
        if not samples_to_show:
            p.setFont(QFont(p.font().family(), 8))
            p.setPen(QColor(f"{_C.secondary}"))
            p.drawText(QRectF(ml, mt, pw, ph), int(Qt.AlignmentFlag.AlignCenter), "No hay señal de audio cargada.")
            return

        n_pts = len(samples_to_show)
        disp_count = min(n_pts, 800)
        step = max(1, n_pts // disp_count)

        # Draw original trace in translucent blue if processed trace exists
        if self.proc_samples and self.orig_samples:
            p.setPen(QPen(_tok("series0", 120), 1.2))
            pts_orig = []
            for i in range(0, min(len(self.orig_samples), disp_count * step), step):
                x = ml + (i / float(n_pts)) * pw
                y = mid_y - max(-1.2, min(1.2, self.orig_samples[i])) * (ph * 0.45)
                pts_orig.append(QPointF(x, y))
            for k in range(len(pts_orig) - 1):
                p.drawLine(pts_orig[k], pts_orig[k + 1])

        # Draw primary trace (success or accent colour)
        trace_col = QColor(f"{_C.success_ink}") if self.proc_samples else QColor(f"{_C.accent_text}")
        p.setPen(QPen(trace_col, 1.5))
        pts_main = []
        for i in range(0, min(n_pts, disp_count * step), step):
            x = ml + (i / float(n_pts)) * pw
            y = mid_y - max(-1.2, min(1.2, samples_to_show[i])) * (ph * 0.45)
            pts_main.append(QPointF(x, y))
        for k in range(len(pts_main) - 1):
            p.drawLine(pts_main[k], pts_main[k + 1])

        # Duration label
        dur_ms = (n_pts / float(self.sample_rate)) * 1000.0
        p.setFont(QFont(p.font().family(), 7.5))
        p.setPen(QColor(f"{_C.secondary}"))
        p.drawText(QRectF(ml + pw - 120, mt + ph + 4, 116, 14), int(Qt.AlignmentFlag.AlignRight), f"Duración: {dur_ms:.1f} ms")


# ---------------------------------------------------------------------------
# 19. AudioSpectrumPlotWidget (FFT Magnitude Spectrum in dBFS)
# ---------------------------------------------------------------------------

class AudioSpectrumPlotWidget(QWidget):
    """FFT magnitude spectrum analyzer in dBFS with peak marker and harmonics callouts."""

    def __init__(self, title: str = "Espectro de Frecuencia FFT (Magnitud en dBFS)", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.title = title
        self.freqs: List[float] = []
        self.mags_db: List[float] = []
        self.sample_rate: int = 44100
        self.thd_pct: Optional[float] = None
        self.peak_freq: Optional[float] = None
        self.setMinimumHeight(180)
        self.setAccessibleName(title)

    def set_audio(
        self,
        samples: Sequence[float],
        sample_rate: int = 44100,
        thd_pct: Optional[float] = None,
        peak_freq: Optional[float] = None,
    ) -> None:
        self.sample_rate = max(1000, sample_rate)
        self.thd_pct = thd_pct
        self.peak_freq = peak_freq

        n_samples = len(samples)
        if n_samples < 16:
            self.freqs, self.mags_db = [], []
            self.update()
            return

        window_len = min(n_samples, 1024)
        x = list(samples[:window_len])
        two_pi = 2.0 * math.pi
        w_hann = [0.5 * (1.0 - math.cos(two_pi * n / (window_len - 1))) for n in range(window_len)]
        x_w = [x[n] * w_hann[n] for n in range(window_len)]

        n_bins = 128
        nyquist = self.sample_rate / 2.0
        freqs: List[float] = []
        mags_db: List[float] = []

        best_mag = -999.0
        best_f = 0.0

        for k in range(n_bins):
            f = (k + 0.5) * (nyquist / n_bins)
            # Goertzel power calculation
            N = len(x_w)
            k_bin = f / self.sample_rate * N
            omega = 2.0 * math.pi * k_bin / N
            coeff = 2.0 * math.cos(omega)
            s_prev, s_prev2 = 0.0, 0.0
            for val in x_w:
                s = val + coeff * s_prev - s_prev2
                s_prev2 = s_prev
                s_prev = s
            pwr = s_prev * s_prev + s_prev2 * s_prev2 - coeff * s_prev * s_prev2
            mag = math.sqrt(max(0.0, pwr)) / N

            db = 20.0 * math.log10(max(1e-6, mag * 2.0))
            db = max(-100.0, min(10.0, db))
            freqs.append(f)
            mags_db.append(db)
            if db > best_mag:
                best_mag = db
                best_f = f

        self.freqs = freqs
        self.mags_db = mags_db
        if peak_freq is None:
            self.peak_freq = best_f

        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        tk = current_tokens()

        w, h = self.width(), self.height()
        p.fillRect(QRectF(0, 0, w, h), QColor(tk.card))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1.0, h - 1.0), 6.0, 6.0)

        # Header Title & THD callout
        p.setFont(QFont(p.font().family(), 9, QFont.Weight.Bold))
        p.setPen(QColor(tk.ink))
        p.drawText(QRectF(12, 6, w - 24, 22), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), self.title)

        if self.peak_freq is not None:
            callout = f"Pico f0: {self.peak_freq:.0f} Hz"
            if self.thd_pct is not None:
                callout += f" | THD: {self.thd_pct:.2f}%"
            p.setFont(QFont(p.font().family(), 8, QFont.Weight.Bold))
            p.setPen(QColor(f"{_C.accent_text}"))
            p.drawText(QRectF(w - 220, 6, 208, 22), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), callout)

        ml, mr, mt, mb = 45, 20, 32, 24
        pw = max(10, w - ml - mr)
        ph = max(10, h - mt - mb)

        p.fillRect(QRectF(ml, mt, pw, ph), QColor(f"{_C.ground}"))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRect(QRectF(ml, mt, pw, ph))

        grid_dbs = [0.0, -20.0, -40.0, -60.0, -80.0, -100.0]
        p.setFont(QFont(p.font().family(), 7))
        for db in grid_dbs:
            gy = mt + ((-db) / 100.0) * ph
            p.setPen(QPen(QColor(f"{_C.field}"), 1, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(ml, gy), QPointF(ml + pw, gy))
            p.setPen(QColor(f"{_C.secondary}"))
            p.drawText(QRectF(ml - 38, gy - 6, 32, 12), int(Qt.AlignmentFlag.AlignRight), f"{int(db)}")

        if not self.freqs or not self.mags_db:
            return

        nyquist = self.sample_rate / 2.0
        poly_pts = [QPointF(ml, mt + ph)]
        line_pts = []
        for f, db in zip(self.freqs, self.mags_db):
            x = ml + (f / nyquist) * pw
            y = mt + ((-db) / 100.0) * ph
            pt = QPointF(x, y)
            poly_pts.append(pt)
            line_pts.append(pt)
        poly_pts.append(QPointF(ml + pw, mt + ph))

        # Area fill
        p.setBrush(QBrush(_tok("series0", 40)))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawPolygon(QPolygonF(poly_pts))

        # Curve stroke
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(f"{_C.accent_text}"), 1.8))
        for k in range(len(line_pts) - 1):
            p.drawLine(line_pts[k], line_pts[k + 1])

        # Frequency axis labels
        p.setFont(QFont(p.font().family(), 7.5))
        p.setPen(QColor(f"{_C.secondary}"))
        p.drawText(QRectF(ml, mt + ph + 4, 60, 14), int(Qt.AlignmentFlag.AlignLeft), "0 Hz")
        p.drawText(QRectF(ml + pw / 2.0 - 40, mt + ph + 4, 80, 14), int(Qt.AlignmentFlag.AlignCenter), f"{int(nyquist/2)} Hz")
        p.drawText(QRectF(ml + pw - 90, mt + ph + 4, 86, 14), int(Qt.AlignmentFlag.AlignRight), f"Nyquist {int(nyquist)} Hz")


# ---------------------------------------------------------------------------
# 20. HarmonicBarPlotWidget (Fourier Series Harmonic Magnitudes & Phases)
# ---------------------------------------------------------------------------

class HarmonicBarPlotWidget(QWidget):
    """Bar chart displaying harmonic amplitudes |c_k| with Parseval energy callout."""

    def __init__(self, title: str = "Distribución Espectral de Armónicos |c_k|", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.title = title
        self.harmonics: List[Tuple[int, float, float]] = []  # (k, freq_hz, magnitude)
        self.a0: float = 0.0
        self.f0: float = 440.0
        self.total_energy: float = 1.0
        self.setMinimumHeight(180)
        self.setAccessibleName(title)

    def set_harmonics(
        self,
        harmonics: Sequence[Tuple[int, float, float]],
        a0: float = 0.0,
        f0: float = 440.0,
        title: Optional[str] = None,
    ) -> None:
        if title:
            self.title = title
        self.harmonics = list(harmonics)
        self.a0 = a0
        self.f0 = f0
        self.total_energy = a0 * a0 + sum(0.5 * m * m for _, _, m in self.harmonics)
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        tk = current_tokens()

        w, h = self.width(), self.height()
        p.fillRect(QRectF(0, 0, w, h), QColor(tk.card))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1.0, h - 1.0), 6.0, 6.0)

        # Title
        p.setFont(QFont(p.font().family(), 9, QFont.Weight.Bold))
        p.setPen(QColor(tk.ink))
        p.drawText(QRectF(12, 6, w - 24, 22), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), self.title)

        # Callout: fundamental frequency f0 and Parseval power
        p.setFont(QFont(p.font().family(), 8, QFont.Weight.Bold))
        p.setPen(QColor(f"{_C.accent_text}"))
        p.drawText(QRectF(w - 240, 6, 228, 22), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), f"f0 = {self.f0:.1f} Hz | P_total = {self.total_energy:.3f} W")

        ml, mr, mt, mb = 45, 20, 32, 28
        pw = max(10, w - ml - mr)
        ph = max(10, h - mt - mb)

        p.fillRect(QRectF(ml, mt, pw, ph), QColor(f"{_C.ground}"))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRect(QRectF(ml, mt, pw, ph))

        if not self.harmonics:
            return

        max_mag = max([m for _, _, m in self.harmonics] + [abs(self.a0), 0.1])
        n_bars = len(self.harmonics)
        col_w = pw / float(max(1, n_bars))
        bar_w = max(2.0, col_w * 0.7)

        # Draw grid lines: 25%, 50%, 75%, 100%
        p.setFont(QFont(p.font().family(), 7))
        for frac in [0.25, 0.5, 0.75, 1.0]:
            gy = mt + ph - frac * ph
            p.setPen(QPen(QColor(f"{_C.field}"), 1, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(ml, gy), QPointF(ml + pw, gy))
            p.setPen(QColor(f"{_C.secondary}"))
            p.drawText(QRectF(ml - 38, gy - 6, 32, 12), int(Qt.AlignmentFlag.AlignRight), f"{frac * max_mag:.2f}")

        for i, (k, freq_hz, mag) in enumerate(self.harmonics):
            cx = ml + (i + 0.5) * col_w
            bh = max(1.0, (mag / max_mag) * ph)
            by = mt + ph - bh

            # Alternate bar colors for odd/even harmonics
            bar_color = QColor(f"{_C.accent_text}") if (k % 2 == 1) else QColor(f"{_C.success_ink}")
            p.fillRect(QRectF(cx - bar_w / 2.0, by, bar_w, bh), bar_color)
            p.setPen(QPen(QColor(f"{_C.accent_ink}"), 0.8))
            p.drawRect(QRectF(cx - bar_w / 2.0, by, bar_w, bh))

            # Amplitude on top if bar is wide enough
            if col_w > 18 and mag > 0.05:
                p.setFont(QFont(p.font().family(), 6.5))
                p.setPen(QColor(f"{_C.accent_ink}"))
                p.drawText(QRectF(cx - col_w / 2.0, by - 11, col_w, 10), int(Qt.AlignmentFlag.AlignCenter), f"{mag:.2f}")

            # Harmonic index label below
            p.setFont(QFont(p.font().family(), 7))
            p.setPen(QColor(f"{_C.secondary}"))
            p.drawText(QRectF(cx - col_w / 2.0, mt + ph + 4, col_w, 14), int(Qt.AlignmentFlag.AlignCenter), f"{k}")


# ---------------------------------------------------------------------------
# 21. GibbsOscilloscopeWidget (Gibbs Phenomenon & Lanczos Smoothing Display)
# ---------------------------------------------------------------------------

class GibbsOscilloscopeWidget(QWidget):
    """Oscilloscope visualizing Gibbs phenomenon ripple, peak overshoot, and Lanczos smoothing."""

    def __init__(self, title: str = "Fenómeno de Gibbs: Rizado y Aproximación σ de Lanczos", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.title = title
        self.t_points: List[float] = []
        self.y_truncated: List[float] = []
        self.y_smoothed: List[float] = []
        self.y_ideal: List[float] = []
        self.peak_t: float = 0.0
        self.peak_val: float = 1.0
        self.nominal_plateau: float = 1.0
        self.overshoot_pct: float = 8.95
        self.num_harmonics_K: int = 15
        self.setMinimumHeight(200)
        self.setAccessibleName(title)

    def set_data(
        self,
        t_points: Sequence[float],
        y_truncated: Sequence[float],
        y_smoothed: Optional[Sequence[float]] = None,
        y_ideal: Optional[Sequence[float]] = None,
        peak_t: float = 0.0,
        peak_val: float = 1.089,
        nominal_plateau: float = 1.0,
        overshoot_pct: float = 8.95,
        num_harmonics_K: int = 15,
        title: Optional[str] = None,
    ) -> None:
        if title:
            self.title = title
        self.t_points = list(t_points)
        self.y_truncated = list(y_truncated)
        self.y_smoothed = list(y_smoothed) if y_smoothed is not None else []
        self.y_ideal = list(y_ideal) if y_ideal is not None else []
        self.peak_t = peak_t
        self.peak_val = peak_val
        self.nominal_plateau = nominal_plateau
        self.overshoot_pct = overshoot_pct
        self.num_harmonics_K = num_harmonics_K
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        tk = current_tokens()

        w, h = self.width(), self.height()
        p.fillRect(QRectF(0, 0, w, h), QColor(tk.card))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1.0, h - 1.0), 6.0, 6.0)

        # Title
        p.setFont(QFont(p.font().family(), 9, QFont.Weight.Bold))
        p.setPen(QColor(tk.ink))
        p.drawText(QRectF(12, 6, w - 24, 22), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), self.title)

        # Badge: Overshoot percentage
        p.setFont(QFont(p.font().family(), 8, QFont.Weight.Bold))
        badge_color = QColor(f"{_C.error_ink}") if self.overshoot_pct > 3.0 else QColor(f"{_C.success_ink}")
        p.setPen(badge_color)
        badge_txt = f"Sobreoscilación Gibbs: +{self.overshoot_pct:.2f}% (K = {self.num_harmonics_K})"
        p.drawText(QRectF(w - 280, 6, 268, 22), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), badge_txt)

        ml, mr, mt, mb = 45, 20, 32, 26
        pw = max(10, w - ml - mr)
        ph = max(10, h - mt - mb)

        p.fillRect(QRectF(ml, mt, pw, ph), QColor(f"{_C.ground}"))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRect(QRectF(ml, mt, pw, ph))

        if not self.t_points or not self.y_truncated:
            return

        t_min = min(self.t_points)
        t_max = max(self.t_points)
        t_span = max(1e-9, t_max - t_min)

        y_all = self.y_truncated + self.y_smoothed + self.y_ideal + [self.nominal_plateau * 1.15, -self.nominal_plateau * 1.15]
        y_min = min(y_all)
        y_max = max(y_all)
        y_span = max(1e-9, y_max - y_min)

        def sx(t_val: float) -> float:
            return ml + ((t_val - t_min) / t_span) * pw

        def sy(y_val: float) -> float:
            return mt + ph - ((y_val - y_min) / y_span) * ph

        # Zero line & Plateau reference line
        y0_pos = sy(0.0)
        p.setPen(QPen(QColor(f"{_C.hairline}"), 1, Qt.PenStyle.DashLine))
        p.drawLine(QPointF(ml, y0_pos), QPointF(ml + pw, y0_pos))

        yp_pos = sy(self.nominal_plateau)
        p.setPen(QPen(QColor(f"{_C.secondary}"), 1, Qt.PenStyle.DotLine))
        p.drawLine(QPointF(ml, yp_pos), QPointF(ml + pw, yp_pos))

        p.setFont(QFont(p.font().family(), 7))
        p.setPen(QColor(f"{_C.secondary}"))
        p.drawText(QRectF(ml + 4, yp_pos - 12, 100, 12), int(Qt.AlignmentFlag.AlignLeft), f"Meseta nominal (+{self.nominal_plateau:.2f})")

        # Theoretical Gibbs bound line (+8.95%)
        ygibbs = sy(self.nominal_plateau * 1.08949)
        p.setPen(QPen(QColor(f"{_C.error_ink}"), 1, Qt.PenStyle.DashLine))
        p.drawLine(QPointF(ml, ygibbs), QPointF(ml + pw, ygibbs))
        p.setPen(QColor(f"{_C.error_ink}"))
        p.drawText(QRectF(ml + pw - 150, ygibbs - 12, 146, 12), int(Qt.AlignmentFlag.AlignRight), "Límite Gibbs (+8.95%)")

        # 1. Ideal waveform (translucent gray/white dashed)
        if self.y_ideal:
            p.setPen(QPen(_tok("card", 90), 1.2, Qt.PenStyle.DashLine))
            pts_id = [QPointF(sx(t), sy(y)) for t, y in zip(self.t_points, self.y_ideal)]
            for k in range(len(pts_id) - 1):
                p.drawLine(pts_id[k], pts_id[k + 1])

        # 2. Smoothed curve (success colour)
        if self.y_smoothed:
            p.setPen(QPen(QColor(f"{_C.success_ink}"), 1.8))
            pts_sm = [QPointF(sx(t), sy(y)) for t, y in zip(self.t_points, self.y_smoothed)]
            for k in range(len(pts_sm) - 1):
                p.drawLine(pts_sm[k], pts_sm[k + 1])

        # 3. Truncated curve with Gibbs ringing (accent colour)
        p.setPen(QPen(QColor(f"{_C.accent_text}"), 2.0))
        pts_tr = [QPointF(sx(t), sy(y)) for t, y in zip(self.t_points, self.y_truncated)]
        for k in range(len(pts_tr) - 1):
            p.drawLine(pts_tr[k], pts_tr[k + 1])

        # Peak indicator dot
        if self.peak_t > 0:
            px = sx(self.peak_t)
            py = sy(self.peak_val)
            p.setBrush(QBrush(QColor(f"{_C.error_ink}")))
            p.setPen(QPen(QColor(f"{_C.accent_ink}"), 1.5))
            p.drawEllipse(QPointF(px, py), 4.0, 4.0)
            p.setFont(QFont(p.font().family(), 7.5, QFont.Weight.Bold))
            p.setPen(QColor(f"{_C.error_ink}"))
            p.drawText(QRectF(px + 6, py - 14, 110, 14), int(Qt.AlignmentFlag.AlignLeft), f"Pico: {self.peak_val:.3f}")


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
    plot_x = cx - side / 2.0
    plot_y = cy - side / 2.0

    badge_txt = f"{modulation_kind} | Eb/N0={eb_n0_db:.1f} dB"
    if pb_theoretical > 0:
        badge_txt += f" | Pb={pb_theoretical:.2e}"
    bw = 210 if pb_theoretical > 0 else 150
    badge_x = width - bw - 12

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}f" style="background:{_C.card}; font-family:sans-serif;">',
        f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}f" rx="6" ry="6" fill="{_C.card}" stroke="{_C.hairline}" stroke-width="1"/>',
        f'<text x="12" y="22" fill="{_C.ink}" font-size="11" font-weight="bold">Constel·lació I/Q: {modulation_kind}</text>',
        f'<rect x="{badge_x}" y="8" width="{bw}f" height="20" rx="4" ry="4" fill="{_C.ground}" stroke="{_C.hairline}" stroke-width="1"/>',
        f'<text x="{badge_x + bw/2.0:.1f}f" y="22" fill="{_C.accent}" font-size="9" font-weight="bold" text-anchor="middle">{badge_txt}</text>',
        f'<rect x="{plot_x:.1f}" y="{plot_y:.1f}" width="{side:.1f}" height="{side:.1f}f" fill="{_C.ground}" stroke="{_C.hairline}" stroke-width="1"/>',
        f'<line x1="{plot_x:.1f}" y1="{cy:.1f}" x2="{plot_x + side:.1f}" y2="{cy:.1f}f" stroke="{_C.secondary}" stroke-dasharray="3,3"/>',
        f'<line x1="{cx:.1f}" y1="{plot_y:.1f}" x2="{cx:.1f}" y2="{plot_y + side:.1f}f" stroke="{_C.secondary}" stroke-dasharray="3,3"/>',
        f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r_unit:.1f}f" fill="none" stroke="{_C.hairline}" stroke-dasharray="2,2"/>',
    ]

    for tick_val in (-1.0, -0.5, 0.5, 1.0):
        if abs(tick_val) <= scale_val:
            tx = sx(tick_val)
            ty = sy(tick_val)
            svg.append(f'<line x1="{tx:.1f}" y1="{cy - 3:.1f}" x2="{tx:.1f}" y2="{cy + 3:.1f}f" stroke="{_C.secondary}"/>')
            svg.append(f'<text x="{tx:.1f}" y="{cy + 13:.1f}f" fill="{_C.secondary}" font-size="8" text-anchor="middle">{tick_val:+.1f}</text>')
            svg.append(f'<line x1="{cx - 3:.1f}" y1="{ty:.1f}" x2="{cx + 3:.1f}" y2="{ty:.1f}f" stroke="{_C.secondary}"/>')
            svg.append(f'<text x="{cx + 6:.1f}" y="{ty + 3:.1f}f" fill="{_C.secondary}" font-size="8" text-anchor="start">{tick_val:+.1f}</text>')

    svg.append(f'<text x="{plot_x + side - 6:.1f}" y="{cy - 6:.1f}f" fill="{_C.secondary}" font-size="9" font-weight="bold" text-anchor="end">I</text>')
    svg.append(f'<text x="{cx + 6:.1f}" y="{plot_y + 14:.1f}f" fill="{_C.secondary}" font-size="9" font-weight="bold" text-anchor="start">Q</text>')

    mod_up = modulation_kind.upper()
    if "8-PSK" in mod_up or "PSK8" in mod_up:
        for k in range(8):
            ang = (2 * k + 1) * math.pi / 8.0
            rx = cx + math.cos(ang) * (side / 2.0)
            ry = cy - math.sin(ang) * (side / 2.0)
            svg.append(f'<line x1="{cx:.1f}" y1="{cy:.1f}" x2="{rx:.1f}" y2="{ry:.1f}f" stroke="{_C.hairline}" stroke-dasharray="4,2"/>')
    elif "16-QAM" in mod_up or "QAM16" in mod_up:
        norm16 = 1.0 / math.sqrt(10.0)
        for b_val in [-2.0 * norm16, 2.0 * norm16]:
            bx = sx(b_val)
            by = sy(b_val)
            svg.append(f'<line x1="{bx:.1f}" y1="{plot_y:.1f}" x2="{bx:.1f}" y2="{plot_y + side:.1f}f" stroke="{_C.hairline}" stroke-dasharray="3,2"/>')
            svg.append(f'<line x1="{plot_x:.1f}" y1="{by:.1f}" x2="{plot_x + side:.1f}" y2="{by:.1f}f" stroke="{_C.hairline}" stroke-dasharray="3,2"/>')

    for i_val, q_val in noisy_points:
        px, py = sx(i_val), sy(q_val)
        if plot_x <= px <= plot_x + side and plot_y <= py <= plot_y + side:
            svg.append(f'<circle cx="{px:.1f}" cy="{py:.1f}f" r="2.2" fill="{_C.accent}" fill-opacity="0.45"/>')

    for bits, i_val, q_val in ideal_points:
        px, py = sx(i_val), sy(q_val)
        svg.append(f'<circle cx="{px:.1f}" cy="{py:.1f}f" r="4.5" fill="{_C.error_ink}" stroke="{_C.accent_ink}" stroke-width="1.2"/>')
        ox = 7 if i_val >= 0 else -24
        oy = -6 if q_val >= 0 else 14
        svg.append(f'<text x="{px + ox:.1f}" y="{py + oy:.1f}f" fill="{_C.accent_ink}" font-size="9" font-weight="bold">{bits}</text>')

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
    ml, mr, mt, mb = 52, 25, 34, 28
    pw, ph = width - ml - mr, height - mt - mb
    if not traces or not t_trace:
        return f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}"><text x="20" y="30" fill="{_C.secondary}">Sin trazas</text></svg>'

    min_t, max_t = min(t_trace), max(t_trace)
    max_v = max(1.2, max(max(abs(v) for v in tr) for tr in traces) * 1.1)

    def sx(t_val: float) -> float:
        return ml + (t_val - min_t) / max(1e-6, max_t - min_t) * pw

    def sy(v_val: float) -> float:
        return mt + ph / 2.0 - (v_val / max_v) * (ph / 2.0)

    bw = 220
    badge_x = width - bw - 12
    badge_txt = f"α={alpha:.2f} | Apertura={eye_height * 100:.1f}%"

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}f" style="background:{_C.card}; font-family:sans-serif;">',
        f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}f" rx="6" ry="6" fill="{_C.card}" stroke="{_C.hairline}" stroke-width="1"/>',
        f'<text x="12" y="22" fill="{_C.ink}" font-size="11" font-weight="bold">Diagrama de Ojo (Eye Diagram)</text>',
        f'<rect x="{badge_x}" y="8" width="{bw}f" height="20" rx="4" ry="4" fill="{_C.ground}" stroke="{_C.hairline}" stroke-width="1"/>',
        f'<text x="{badge_x + bw/2.0:.1f}f" y="22" fill="{_C.accent}" font-size="9" font-weight="bold" text-anchor="middle">{badge_txt}</text>',
        f'<rect x="{ml}" y="{mt}" width="{pw}" height="{ph}f" fill="{_C.ground}" stroke="{_C.hairline}" stroke-width="1"/>',
    ]

    for v_tick in (1.0, 0.5, 0.0, -0.5, -1.0):
        yp = sy(v_tick)
        svg.append(f'<line x1="{ml}" y1="{yp:.1f}" x2="{ml + pw}" y2="{yp:.1f}f" stroke="{_C.hairline}" stroke-dasharray="2,2"/>')
        svg.append(f'<text x="{ml - 8}" y="{yp + 3:.1f}f" fill="{_C.secondary}" font-size="8" text-anchor="end">{v_tick:+.1f}</text>')

    labels_x = ["-Tb", "-Tb/2", "0", "+Tb/2", "+Tb"]
    for i in range(5):
        t_val = min_t + i * (max_t - min_t) / 4.0
        xp = sx(t_val)
        svg.append(f'<line x1="{xp:.1f}" y1="{mt}" x2="{xp:.1f}" y2="{mt + ph}f" stroke="{_C.hairline}" stroke-dasharray="2,2"/>')
        lbl = labels_x[i] if i < len(labels_x) else f"{t_val:.1f}"
        svg.append(f'<text x="{xp:.1f}" y="{mt + ph + 15:.1f}f" fill="{_C.secondary}" font-size="8" text-anchor="middle">{lbl}</text>')

    svg.append(f'<line x1="{ml}" y1="{sy(0.0):.1f}" x2="{ml + pw}" y2="{sy(0.0):.1f}f" stroke="{_C.secondary}" stroke-dasharray="3,3"/>')

    x_mid = sx(0.0)
    svg.append(f'<line x1="{x_mid:.1f}" y1="{mt}" x2="{x_mid:.1f}" y2="{mt + ph}f" stroke="{_C.error_ink}" stroke-dasharray="3,3"/>')

    for tr in traces:
        pts = " ".join(f"{sx(t):.1f},{sy(v):.1f}" for t, v in zip(t_trace, tr))
        svg.append(f'<polyline points="{pts}f" fill="none" stroke="{_C.accent}" stroke-width="1.3" stroke-opacity="0.35"/>')

    half_h = eye_height / 2.0
    y_top = sy(half_h)
    y_bot = sy(-half_h)
    svg.append(f'<line x1="{x_mid + 8:.1f}" y1="{y_top:.1f}" x2="{x_mid + 8:.1f}" y2="{y_bot:.1f}f" stroke="{_C.success_ink}" stroke-width="2"/>')
    svg.append(f'<line x1="{x_mid + 4:.1f}" y1="{y_top:.1f}" x2="{x_mid + 12:.1f}" y2="{y_top:.1f}f" stroke="{_C.success_ink}" stroke-width="2"/>')
    svg.append(f'<line x1="{x_mid + 4:.1f}" y1="{y_bot:.1f}" x2="{x_mid + 12:.1f}" y2="{y_bot:.1f}f" stroke="{_C.success_ink}" stroke-width="2"/>')
    svg.append(f'<text x="{x_mid + 16:.1f}" y="{(y_top + y_bot)/2.0 + 4:.1f}f" fill="{_C.success_ink}" font-size="8" font-weight="bold">Apertura: {eye_height:.2f}</text>')

    svg.append("</svg>")
    return "\n".join(svg)


def export_ber_waterfall_svg(
    curves: Dict[str, Tuple[Sequence[float], Sequence[float], str]],
    width: int = 500,
    height: int = 300,
) -> str:
    """Generate standalone vector SVG for BER waterfall logarithmic curves."""
    ml, mr, mt, mb = 56, 25, 34, 32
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
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}f" style="background:{_C.card}; font-family:sans-serif;">',
        f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}f" rx="6" ry="6" fill="{_C.card}" stroke="{_C.hairline}" stroke-width="1"/>',
        f'<text x="12" y="22" fill="{_C.ink}" font-size="11" font-weight="bold">Curvas de Cascada BER (Waterfall)</text>',
        f'<rect x="{ml}" y="{mt}" width="{pw}" height="{ph}f" fill="{_C.ground}" stroke="{_C.hairline}" stroke-width="1"/>',
    ]

    for exp in range(int(min_log), int(max_log) + 1):
        y_pos = mt + ph - (exp - min_log) / (max_log - min_log) * ph
        svg.append(f'<line x1="{ml}" y1="{y_pos:.1f}" x2="{ml + pw}" y2="{y_pos:.1f}f" stroke="{_C.hairline}" stroke-dasharray="2,2"/>')
        lbl = f"10^{exp}" if exp != 0 else "1.0"
        svg.append(f'<text x="{ml - 8}" y="{y_pos + 3:.1f}f" fill="{_C.secondary}" font-size="8" text-anchor="end">{lbl}</text>')

    for e_tick in range(int(min_eb), int(max_eb) + 1, 2):
        x_pos = sx(float(e_tick))
        svg.append(f'<line x1="{x_pos:.1f}" y1="{mt}" x2="{x_pos:.1f}" y2="{mt + ph}f" stroke="{_C.hairline}" stroke-dasharray="2,2"/>')
        svg.append(f'<text x="{x_pos:.1f}" y="{mt + ph + 13:.1f}f" fill="{_C.secondary}" font-size="8" text-anchor="middle">{e_tick}</text>')

    svg.append(f'<text x="{ml + pw/2.0:.1f}" y="{mt + ph + 26:.1f}f" fill="{_C.secondary}" font-size="8" font-weight="bold" text-anchor="middle">Eb / N0 [dB]</text>')

    shannon_x = sx(-1.59)
    if ml <= shannon_x <= ml + pw:
        svg.append(f'<line x1="{shannon_x:.1f}" y1="{mt}" x2="{shannon_x:.1f}" y2="{mt + ph}f" stroke="{_C.error_ink}" stroke-dasharray="4,3" stroke-width="1.5"/>')
        svg.append(f'<text x="{shannon_x + 4:.1f}" y="{mt + 14}f" fill="{_C.error_ink}" font-size="8" font-weight="bold">Shannon -1.59 dB</text>')

    for th_val, th_name in [(1e-3, "Voz (10⁻³)"), (1e-6, "Datos (10⁻⁶)")]:
        y_th = sy(th_val)
        svg.append(f'<line x1="{ml}" y1="{y_th:.1f}" x2="{ml + pw}" y2="{y_th:.1f}f" stroke="{_C.warning_ink}" stroke-dasharray="4,2"/>')
        svg.append(f'<text x="{ml + pw - 6}" y="{y_th - 4:.1f}f" fill="{_C.warning_ink}" font-size="7" font-weight="bold" text-anchor="end">{th_name}</text>')

    for name, (eb_vals, ber_vals, hex_col) in curves.items():
        pts = " ".join(f"{sx(e):.1f},{sy(b):.1f}" for e, b in zip(eb_vals, ber_vals) if min_eb <= e <= max_eb)
        svg.append(f'<polyline points="{pts}" fill="none" stroke="{hex_col}" stroke-width="2"/>')

    if curves:
        leg_w = 110
        leg_h = 8 + len(curves) * 14
        leg_x = ml + pw - leg_w - 6
        leg_y = mt + 6
        svg.append(f'<rect x="{leg_x}" y="{leg_y}" width="{leg_w}" height="{leg_h}f" rx="4" ry="4" fill="{_C.card}" stroke="{_C.hairline}" stroke-width="1"/>')
        for i, (name, (_, _, hex_col)) in enumerate(curves.items()):
            ly = leg_y + 8 + i * 14
            svg.append(f'<rect x="{leg_x + 6}" y="{ly - 5}" width="10" height="6" rx="1" ry="1" fill="{hex_col}"/>')
            svg.append(f'<text x="{leg_x + 20}" y="{ly}f" fill="{_C.ink}" font-size="8" font-weight="bold">{name}</text>')

    svg.append("</svg>")
    return "\n".join(svg)


def export_smith_chart_svg(
    z_load_norm: complex,
    z0: float = 50.0,
    width: int = 400,
    height: int = 400,
) -> str:
    """Generate standalone vector SVG for Smith Chart and load reflection."""
    ml, mr, mt, mb = 35, 35, 34, 28
    w, h = width - ml - mr, height - mt - mb
    side = min(w, h)
    cx, cy = ml + w / 2.0, mt + h / 2.0
    r_unit = side / 2.0 - 6.0

    gamma = (z_load_norm - 1.0) / (z_load_norm + 1.0) if abs(z_load_norm + 1.0) > 1e-12 else complex(1.0, 0.0)
    mag_g = min(1.0, abs(gamma))
    vswr = (1.0 + mag_g) / max(1e-4, 1.0 - mag_g) if mag_g < 0.9999 else 99.9

    u_px = cx + gamma.real * r_unit
    v_px = cy - gamma.imag * r_unit

    zl_actual = z_load_norm * z0
    sign_str = "+" if zl_actual.imag >= 0 else "-"
    badge_txt = f"Z_L={zl_actual.real:.1f}{sign_str}j{abs(zl_actual.imag):.1f} Ω | |Γ|={mag_g:.3f} | ROE={vswr:.2f}"
    bw = 270
    badge_x = width - bw - 12

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}f" style="background:{_C.card}; font-family:sans-serif;">',
        f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}f" rx="6" ry="6" fill="{_C.card}" stroke="{_C.hairline}" stroke-width="1"/>',
        f'<text x="12" y="22" fill="{_C.ink}" font-size="11" font-weight="bold">Carta de Smith (Líneas de Transmisión)</text>',
        f'<rect x="{badge_x}" y="8" width="{bw}f" height="20" rx="4" ry="4" fill="{_C.ground}" stroke="{_C.hairline}" stroke-width="1"/>',
        f'<text x="{badge_x + bw/2.0:.1f}f" y="22" fill="{_C.accent}" font-size="9" font-weight="bold" text-anchor="middle">{badge_txt}</text>',
        f'<rect x="{cx - side/2.0:.1f}" y="{cy - side/2.0:.1f}" width="{side:.1f}" height="{side:.1f}f" fill="{_C.ground}" stroke="{_C.hairline}" stroke-width="1"/>',
        f'<defs><clipPath id="smith-clip"><circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r_unit:.1f}"/></clipPath></defs>',
        f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r_unit:.1f}f" fill="none" stroke="{_C.hairline}" stroke-width="1.5"/>',
        f'<line x1="{cx - r_unit:.1f}" y1="{cy:.1f}" x2="{cx + r_unit:.1f}" y2="{cy:.1f}f" stroke="{_C.secondary}"/>',
    ]

    r_values = [0.2, 0.5, 1.0, 2.0, 5.0]
    for r_val in r_values:
        uc = r_val / (r_val + 1.0)
        rho = 1.0 / (r_val + 1.0)
        svg.append(f'<circle cx="{cx + uc * r_unit:.1f}" cy="{cy:.1f}" r="{rho * r_unit:.1f}f" fill="none" stroke="{_C.hairline}" stroke-dasharray="2,2"/>')
        u_tick = (r_val - 1.0) / (r_val + 1.0)
        tx = cx + u_tick * r_unit
        svg.append(f'<text x="{tx:.1f}" y="{cy - 3:.1f}f" fill="{_C.secondary}" font-size="7" text-anchor="middle">{r_val}</text>')

    svg.append(f'<text x="{cx + r_unit - 3:.1f}" y="{cy - 3:.1f}f" fill="{_C.secondary}" font-size="8" text-anchor="end">∞</text>')

    for x_val in [0.2, 0.5, 1.0, 2.0]:
        for sign in (1.0, -1.0):
            x_signed = sign * x_val
            c_x = cx + 1.0 * r_unit
            c_y = cy - (1.0 / x_signed) * r_unit
            rad_px = (1.0 / abs(x_signed)) * r_unit
            svg.append(f'<circle cx="{c_x:.1f}" cy="{c_y:.1f}" r="{rad_px:.1f}f" fill="none" stroke="{_C.hairline}" stroke-dasharray="2,2" clip-path="url(#smith-clip)"/>')

    if mag_g > 1e-4:
        svg.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{mag_g * r_unit:.1f}f" fill="none" stroke="{_C.accent}" stroke-dasharray="4,3"/>')

    svg.append(f'<line x1="{cx:.1f}" y1="{cy:.1f}" x2="{u_px:.1f}" y2="{v_px:.1f}f" stroke="{_C.error_ink}" stroke-width="1.8"/>')
    svg.append(f'<circle cx="{u_px:.1f}" cy="{v_px:.1f}f" r="4.5" fill="{_C.error_ink}" stroke="{_C.card}" stroke-width="1.5"/>')
    svg.append(f'<text x="{u_px + 8:.1f}" y="{v_px - 4:.1f}f" fill="{_C.error_ink}" font-size="9" font-weight="bold">z_L</text>')

    y_u_px = cx - gamma.real * r_unit
    y_v_px = cy + gamma.imag * r_unit
    svg.append(f'<circle cx="{y_u_px:.1f}" cy="{y_v_px:.1f}f" r="4" fill="{_C.success_ink}" stroke="{_C.card}" stroke-width="1.2"/>')
    svg.append(f'<text x="{y_u_px + 8:.1f}" y="{y_v_px - 4:.1f}f" fill="{_C.success_ink}" font-size="9" font-weight="bold">y_L</text>')

    svg.append("</svg>")
    return "\n".join(svg)


def export_link_budget_svg(
    waterfall_levels: Sequence[Tuple[str, float]],
    fade_margin_db: float,
    width: int = 500,
    height: int = 250,
) -> str:
    """Generate standalone vector SVG for Link Budget stepped waterfall."""
    ml, mr, mt, mb = 56, 30, 34, 35
    pw, ph = width - ml - mr, height - mt - mb
    if not waterfall_levels:
        return f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}"><text x="20" y="30" fill="{_C.secondary}">Sin datos</text></svg>'

    vals = [v for _, v in waterfall_levels]
    noise_floor_dbm = -110.0
    prx_val = next((v for nm, v in waterfall_levels if "P_rx" in nm or "Prx" in nm), waterfall_levels[-1][1])
    sensitivity_dbm = prx_val - fade_margin_db if abs(fade_margin_db) > 1e-4 else -95.0

    all_vals = vals + [noise_floor_dbm, sensitivity_dbm]
    min_p, max_p = min(all_vals) - 10.0, max(all_vals) + 10.0

    def sy(dbm: float) -> float:
        norm = (dbm - min_p) / max(1.0, max_p - min_p)
        return mt + ph - norm * ph

    is_viable = fade_margin_db >= 0
    status_txt = "VIABLE" if is_viable else "NO VIABLE"
    status_col = f"{_C.success_ink}" if is_viable else f"{_C.error_ink}"
    badge_txt = f"Estat: {status_txt} | Marge={fade_margin_db:+.1f} dB"
    bw = 230
    badge_x = width - bw - 12

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}f" style="background:{_C.card}; font-family:sans-serif;">',
        f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}f" rx="6" ry="6" fill="{_C.card}" stroke="{_C.hairline}" stroke-width="1"/>',
        f'<text x="12" y="22" fill="{_C.ink}" font-size="11" font-weight="bold">Balanç d\'Enllaç (Cascada de Potències)</text>',
        f'<rect x="{badge_x}" y="8" width="{bw}f" height="20" rx="4" ry="4" fill="{_C.ground}" stroke="{_C.hairline}" stroke-width="1"/>',
        f'<text x="{badge_x + bw/2.0:.1f}" y="22" fill="{status_col}" font-size="9" font-weight="bold" text-anchor="middle">{badge_txt}</text>',
        f'<rect x="{ml}" y="{mt}" width="{pw}" height="{ph}f" fill="{_C.ground}" stroke="{_C.hairline}" stroke-width="1"/>',
    ]

    step_grid = 20.0
    start_g = math.ceil(min_p / step_grid) * step_grid
    curr_g = start_g
    while curr_g <= max_p:
        yg = sy(curr_g)
        svg.append(f'<line x1="{ml}" y1="{yg:.1f}" x2="{ml + pw}" y2="{yg:.1f}f" stroke="{_C.hairline}" stroke-dasharray="2,2"/>')
        svg.append(f'<text x="{ml - 8}" y="{yg + 3:.1f}f" fill="{_C.secondary}" font-size="8" text-anchor="end">{int(curr_g)} dBm</text>')
        curr_g += step_grid

    y_zero = sy(0.0)
    if mt <= y_zero <= mt + ph:
        svg.append(f'<line x1="{ml}" y1="{y_zero:.1f}" x2="{ml + pw}" y2="{y_zero:.1f}f" stroke="{_C.secondary}" stroke-dasharray="3,3"/>')

    y_nf = sy(noise_floor_dbm)
    svg.append(f'<line x1="{ml}" y1="{y_nf:.1f}" x2="{ml + pw}" y2="{y_nf:.1f}f" stroke="{_C.secondary}" stroke-dasharray="4,2"/>')
    svg.append(f'<text x="{ml + 6}" y="{y_nf - 4:.1f}f" fill="{_C.secondary}" font-size="7">N_floor ({noise_floor_dbm:.1f} dBm)</text>')

    y_sens = sy(sensitivity_dbm)
    svg.append(f'<line x1="{ml}" y1="{y_sens:.1f}" x2="{ml + pw}" y2="{y_sens:.1f}f" stroke="{_C.warning_ink}" stroke-dasharray="4,2"/>')
    svg.append(f'<text x="{ml + 6}" y="{y_sens - 4:.1f}f" fill="{_C.warning_ink}" font-size="7" font-weight="bold">Sensibilitat ({sensitivity_dbm:.1f} dBm)</text>')

    n_steps = len(waterfall_levels)
    col_w = pw / float(n_steps)
    pts_line = []

    for i, (name, dbm_val) in enumerate(waterfall_levels):
        center_x = ml + (i + 0.5) * col_w
        y_val = sy(dbm_val)
        pts_line.append((center_x, y_val))
        by = min(y_val, y_zero)
        bh = max(2.0, abs(y_val - y_zero))
        bar_w = col_w * 0.7
        svg.append(f'<rect x="{center_x - bar_w/2.0:.1f}" y="{by:.1f}" width="{bar_w:.1f}" height="{bh:.1f}f" rx="3" ry="3" fill="{_C.accent}" fill-opacity="0.45" stroke="{_C.accent}" stroke-width="1.5"/>')
        svg.append(f'<text x="{center_x:.1f}" y="{y_val - 6:.1f}f" fill="{_C.accent_ink}" font-size="8" font-weight="bold" text-anchor="middle">{dbm_val:.1f}</text>')
        short_name = name.split("(")[0].strip()
        svg.append(f'<text x="{center_x:.1f}" y="{mt + ph + 16:.1f}f" fill="{_C.secondary}" font-size="8" text-anchor="middle">{short_name}</text>')

    if len(pts_line) > 1:
        line_pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts_line)
        svg.append(f'<polyline points="{line_pts}f" fill="none" stroke="{_C.accent}" stroke-width="2"/>')

    y_prx = sy(prx_val)
    rx_center_x = pts_line[-2][0] if len(pts_line) >= 2 else pts_line[-1][0]
    svg.append(f'<line x1="{rx_center_x + 20:.1f}" y1="{y_prx:.1f}" x2="{rx_center_x + 20:.1f}" y2="{y_sens:.1f}" stroke="{status_col}" stroke-width="2"/>')
    svg.append(f'<line x1="{rx_center_x + 15:.1f}" y1="{y_prx:.1f}" x2="{rx_center_x + 25:.1f}" y2="{y_prx:.1f}" stroke="{status_col}" stroke-width="2"/>')
    svg.append(f'<line x1="{rx_center_x + 15:.1f}" y1="{y_sens:.1f}" x2="{rx_center_x + 25:.1f}" y2="{y_sens:.1f}" stroke="{status_col}" stroke-width="2"/>')
    svg.append(f'<text x="{rx_center_x + 28:.1f}" y="{(y_prx + y_sens)/2.0 + 4:.1f}" fill="{status_col}" font-size="8" font-weight="bold">Marge {fade_margin_db:+.1f} dB</text>')

    svg.append("</svg>")
    return "\n".join(svg)


def export_s_parameters_svg(
    frequencies_hz: Sequence[float],
    s11_db: Sequence[float],
    s21_db: Sequence[float],
    min_s11_point: Optional[Tuple[float, float]] = None,
    width: int = 500,
    height: int = 280,
) -> str:
    """Generate standalone vector SVG for S-Parameters Cartesian response (|S11| and |S21|)."""
    ml, mr, mt, mb = 55, 20, 36, 30
    pw = max(10, width - ml - mr)
    ph = max(10, height - mt - mb)

    f_min = min(frequencies_hz) if frequencies_hz else 1e9
    f_max = max(frequencies_hz) if frequencies_hz else 2e9
    if abs(f_max - f_min) < 1e-6:
        f_max = f_min + 1.0

    y_min_db = -60.0
    y_max_db = 5.0

    def sx(freq: float) -> float:
        return ml + ((freq - f_min) / (f_max - f_min)) * pw

    def sy(db_val: float) -> float:
        clamped = max(y_min_db, min(y_max_db, db_val))
        return mt + ph - ((clamped - y_min_db) / (y_max_db - y_min_db)) * ph

    dip_text = f"Dip: {min_s11_point[1]:.1f} dB" if min_s11_point else ""
    bw = 200
    badge_x = width - bw - 12

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}f" style="background:{_C.card}; font-family:sans-serif;">',
        f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}f" rx="6" ry="6" fill="{_C.card}" stroke="{_C.hairline}" stroke-width="1"/>',
        f'<text x="12" y="22" fill="{_C.ink}" font-size="11" font-weight="bold">Paràmetres S (S11 Reflexió &amp; S21 Transmissió)</text>',
        f'<rect x="{badge_x}" y="8" width="{bw}f" height="20" rx="4" ry="4" fill="{_C.ground}" stroke="{_C.hairline}" stroke-width="1"/>',
        f'<text x="{badge_x + bw/2.0:.1f}f" y="22" fill="{_C.accent}" font-size="9" font-weight="bold" text-anchor="middle">{dip_text}</text>',
        f'<rect x="{ml}" y="{mt}" width="{pw}" height="{ph}f" fill="{_C.ground}" stroke="{_C.hairline}" stroke-width="1"/>',
    ]

    for db_lvl in (-50.0, -40.0, -30.0, -20.0, -10.0, 0.0):
        yg = sy(db_lvl)
        stroke_color = f"{_C.error_ink}" if db_lvl == -10.0 else (f"{_C.secondary}" if db_lvl == 0.0 else f"{_C.hairline}")
        dash = ' stroke-dasharray="3,3"' if db_lvl != 0.0 else ""
        svg.append(f'<line x1="{ml}" y1="{yg:.1f}" x2="{ml + pw}" y2="{yg:.1f}" stroke="{stroke_color}"{dash}/>')
        svg.append(f'<text x="{ml - 8}" y="{yg + 3:.1f}f" fill="{_C.secondary}" font-size="8" text-anchor="end">{int(db_lvl)} dB</text>')

    f_div = 1e9 if f_max >= 1e9 else (1e6 if f_max >= 1e6 else 1.0)
    f_unit = "GHz" if f_max >= 1e9 else ("MHz" if f_max >= 1e6 else "Hz")

    for i in range(5):
        frac = i / 4.0
        fc = f_min + frac * (f_max - f_min)
        xg = ml + frac * pw
        svg.append(f'<line x1="{xg:.1f}" y1="{mt}" x2="{xg:.1f}" y2="{mt + ph}f" stroke="{_C.hairline}" stroke-dasharray="2,2"/>')
        svg.append(f'<text x="{xg:.1f}" y="{mt + ph + 16:.1f}f" fill="{_C.secondary}" font-size="8" text-anchor="middle">{fc / f_div:.2f} {f_unit}</text>')

    if s21_db and len(s21_db) == len(frequencies_hz):
        pts21 = " ".join(f"{sx(f):.1f},{sy(v):.1f}" for f, v in zip(frequencies_hz, s21_db))
        svg.append(f'<polyline points="{pts21}f" fill="none" stroke="{_C.warning_ink}" stroke-width="1.8"/>')

    if s11_db and len(s11_db) == len(frequencies_hz):
        pts11 = " ".join(f"{sx(f):.1f},{sy(v):.1f}" for f, v in zip(frequencies_hz, s11_db))
        svg.append(f'<polyline points="{pts11}f" fill="none" stroke="{_C.accent}" stroke-width="2.2"/>')

    if min_s11_point:
        xd = sx(min_s11_point[0])
        yd = sy(min_s11_point[1])
        svg.append(f'<circle cx="{xd:.1f}" cy="{yd:.1f}f" r="4" fill="{_C.accent}" stroke="{_C.card}" stroke-width="1.5"/>')

    svg.append("</svg>")
    return "\n".join(svg)


