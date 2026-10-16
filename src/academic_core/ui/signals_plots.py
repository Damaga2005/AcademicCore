# SPDX-License-Identifier: MIT
"""High-Fidelity Graphical Plotting Widgets for Signals and Systems (SIGNALS_LAB).

Provides modern, crisp, antialiased QPainter graphical widgets:
- PoleZeroPlotWidget: Complex plane (Z-plane & s-plane), unit circle |z|=1, poles (x), zeros (o), and ROC.
- StemPlotWidget: Classical discrete-time stem-and-leaf plot with vertical stems, circular markers, and reconstructed envelopes.
- FrequencyResponsePlotWidget: Magnitude response in dB/linear with filter tolerance bands (alpha_p, alpha_a, Fp, Fa).
- CorrelationRadarPlotWidget: Cross-correlation r_xy[tau], noise floor, detection threshold, and target delay peak callouts.
- Standalone SVG Generator: Export vector diagrams without requiring an active Qt event loop.
"""

from __future__ import annotations

import cmath
import math
from typing import List, Optional, Sequence, Tuple

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import QWidget

from academic_core.ui.theme import current_tokens


class PoleZeroPlotWidget(QWidget):
    """High-fidelity Z-plane and s-plane pole-zero diagram widget."""

    def __init__(self, title: str = "Diagrama de Polos y Ceros (Plano Z)", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.title = title
        self.poles: List[complex] = []
        self.zeros: List[complex] = []
        self.roc_radius: float = 0.0
        self.is_z_plane: bool = True
        self.setMinimumSize(240, 240)
        self.setAccessibleName(title)

    def set_data(
        self,
        poles: Sequence[complex],
        zeros: Sequence[complex],
        roc_radius: float = 0.0,
        is_z_plane: bool = True,
    ) -> None:
        """Update poles, zeros, and causal ROC radius."""
        self.poles = list(poles)
        self.zeros = list(zeros)
        self.roc_radius = float(roc_radius)
        self.is_z_plane = is_z_plane
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        tk = current_tokens()

        w, h = self.width(), self.height()
        side = min(w, h) - 40
        cx, cy = w / 2.0, h / 2.0 + 10.0

        # Background card
        p.fillRect(QRectF(0, 0, w, h), QColor(tk.card))

        # Title
        p.setFont(QFont(p.font().family(), 9, QFont.Weight.Bold))
        p.setPen(QColor(tk.ink))
        p.drawText(QRectF(10, 6, w - 20, 20), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), self.title)

        # Coordinate scale
        max_coord = 1.6
        all_pts = [abs(z) for z in self.poles + self.zeros]
        if all_pts:
            max_coord = max(max_coord, max(all_pts) * 1.25)
        scale = (side / 2.0) / max_coord

        def to_screen(z: complex) -> QPointF:
            return QPointF(cx + z.real * scale, cy - z.imag * scale)

        # Grid circles
        p.setPen(QPen(QColor(tk.hairline), 1, Qt.PenStyle.DashLine))
        for r_grid in (0.5, 1.0, 1.5):
            if r_grid * scale <= side / 2.0:
                p.drawEllipse(QPointF(cx, cy), r_grid * scale, r_grid * scale)

        # ROC shading (for Z-plane causal systems: |z| > roc_radius)
        if self.is_z_plane and self.roc_radius > 0:
            roc_px = self.roc_radius * scale
            outer_px = max_coord * scale
            path = QPainterPath()
            path.addRect(QRectF(cx - outer_px, cy - outer_px, 2 * outer_px, 2 * outer_px))
            inner = QPainterPath()
            inner.addEllipse(QPointF(cx, cy), roc_px, roc_px)
            roc_path = path.subtracted(inner)
            p.fillPath(roc_path, QBrush(QColor(24, 128, 56, 35)))  # Translucent green

        # Unit Circle |z| = 1.0 (Prominent bold stroke for Z-plane)
        if self.is_z_plane:
            p.setPen(QPen(QColor(66, 133, 244, 200), 2, Qt.PenStyle.SolidLine))
            p.drawEllipse(QPointF(cx, cy), 1.0 * scale, 1.0 * scale)

        # Axes
        p.setPen(QPen(QColor(tk.secondary), 1))
        p.drawLine(QPointF(cx - side / 2.0, cy), QPointF(cx + side / 2.0, cy))
        p.drawLine(QPointF(cx, cy - side / 2.0), QPointF(cx, cy + side / 2.0))

        # Axis labels
        p.setFont(QFont(p.font().family(), 8))
        p.setPen(QColor(tk.secondary))
        p.drawText(QPointF(cx + side / 2.0 - 18, cy - 6), "Re" if self.is_z_plane else "σ")
        p.drawText(QPointF(cx + 6, cy - side / 2.0 + 14), "Im" if self.is_z_plane else "jω")

        # Draw Zeros 'O' in vivid blue
        zero_pen = QPen(QColor(26, 115, 232), 2.2)
        p.setPen(zero_pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        for z in self.zeros:
            pt = to_screen(z)
            p.drawEllipse(pt, 5.0, 5.0)

        # Draw Poles 'X' in vivid red/crimson
        pole_pen = QPen(QColor(217, 48, 37), 2.5)
        p.setPen(pole_pen)
        for pol in self.poles:
            pt = to_screen(pol)
            d = 5.0
            p.drawLine(QPointF(pt.x() - d, pt.y() - d), QPointF(pt.x() + d, pt.y() + d))
            p.drawLine(QPointF(pt.x() - d, pt.y() + d), QPointF(pt.x() + d, pt.y() - d))

        # Legend badge
        leg_rect = QRectF(10, h - 24, w - 20, 20)
        p.setFont(QFont(p.font().family(), 7))
        p.setPen(QColor(tk.secondary))
        status = "Estable (|p| < 1)" if all(abs(p_val) < 1.0 for p_val in self.poles) else "Inestable (|p| >= 1)"
        p.drawText(leg_rect, int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                   f"x Polos ({len(self.poles)})  o Ceros ({len(self.zeros)})  — |z|=1  • {status}")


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

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        tk = current_tokens()

        w, h = self.width(), self.height()
        p.fillRect(QRectF(0, 0, w, h), QColor(tk.card))

        # Margins
        ml, mr, mt, mb = 45, 20, 30, 25
        plot = QRectF(ml, mt, w - ml - mr, h - mt - mb)

        # Title
        p.setFont(QFont(p.font().family(), 9, QFont.Weight.Bold))
        p.setPen(QColor(tk.ink))
        p.drawText(QRectF(10, 6, w - 20, 20), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), self.title)

        if not self.series:
            p.setPen(QColor(tk.secondary))
            p.drawText(plot, int(Qt.AlignmentFlag.AlignCenter), "Sin datos")
            return

        _, ns, ys, color = self.series[0]
        if not ns:
            return

        min_n, max_n = min(ns), max(ns)
        span_n = max(1, max_n - min_n)
        min_y = min(0.0, min(ys))
        max_y = max(0.0, max(ys))
        span_y = max(1e-6, max_y - min_y) * 1.15
        base_y = (min_y + max_y) / 2.0

        def sx(n: float) -> float:
            return plot.left() + (n - min_n) / float(span_n) * plot.width()

        def sy(y: float) -> float:
            return plot.bottom() - (y - min_y) / span_y * plot.height()

        # Zero baseline
        y_zero = sy(0.0)
        p.setPen(QPen(QColor(tk.secondary), 1.2))
        p.drawLine(QPointF(plot.left(), y_zero), QPointF(plot.right(), y_zero))

        # Enveloping smooth curve if provided
        if self.envelope_curve:
            xs_env, ys_env = self.envelope_curve
            env_path = QPolygonF([QPointF(sx(x), sy(y)) for x, y in zip(xs_env, ys_env)])
            p.setPen(QPen(QColor(234, 67, 53, 160), 1.5, Qt.PenStyle.DashLine))
            p.drawPolyline(env_path)

        # Draw discrete stems and circular heads
        stem_pen = QPen(color, 1.8)
        head_brush = QBrush(color)
        p.setPen(stem_pen)

        for n, y in zip(ns, ys):
            x_pt = sx(n)
            y_pt = sy(y)
            # Vertical stem line
            p.drawLine(QPointF(x_pt, y_zero), QPointF(x_pt, y_pt))
            # Marker head
            p.setBrush(head_brush)
            p.drawEllipse(QPointF(x_pt, y_pt), 3.5, 3.5)

        # Axis ticks for n
        p.setFont(QFont(p.font().family(), 8))
        p.setPen(QColor(tk.secondary))
        step_tick = max(1, span_n // 8)
        for n_val in range(min_n, max_n + 1, step_tick):
            x_pos = sx(n_val)
            p.drawLine(QPointF(x_pos, plot.bottom()), QPointF(x_pos, plot.bottom() + 4))
            p.drawText(QRectF(x_pos - 15, plot.bottom() + 4, 30, 16), int(Qt.AlignmentFlag.AlignCenter), str(n_val))


class FrequencyResponsePlotWidget(QWidget):
    """Magnitude frequency response with filter tolerance masks and cutoff markers."""

    def __init__(self, title: str = "Respuesta en Frecuencia |H(F)|", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.title = title
        self.freqs_F: List[float] = []
        self.mag_db: List[float] = []
        self.template_bounds: Optional[Tuple[float, float, float, float]] = None  # Fp, Fa, alpha_p, alpha_a
        self.setMinimumHeight(200)
        self.setAccessibleName(title)

    def set_response(
        self,
        freqs_F: Sequence[float],
        mag_db: Sequence[float],
        template_bounds: Optional[Tuple[float, float, float, float]] = None,
    ) -> None:
        """Set frequency grid, magnitude in dB, and optional template bounds (Fp, Fa, ap, aa)."""
        self.freqs_F = list(freqs_F)
        self.mag_db = list(mag_db)
        self.template_bounds = template_bounds
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        tk = current_tokens()

        w, h = self.width(), self.height()
        p.fillRect(QRectF(0, 0, w, h), QColor(tk.card))

        ml, mr, mt, mb = 55, 20, 30, 25
        plot = QRectF(ml, mt, w - ml - mr, h - mt - mb)

        # Title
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

        # Grid box
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRect(plot)

        # Filter template bands
        if self.template_bounds:
            Fp, Fa, ap, aa = self.template_bounds
            # Passband mask: [-ap, 0] dB up to Fp
            p.fillRect(QRectF(sx(0.0), sy(0.0), sx(Fp) - sx(0.0), sy(-ap) - sy(0.0)), QColor(24, 128, 56, 30))
            # Stopband mask: below -aa dB from Fa to 0.5
            p.fillRect(QRectF(sx(Fa), sy(-aa), sx(0.5) - sx(Fa), plot.bottom() - sy(-aa)), QColor(217, 48, 37, 30))
            # Guide lines for Fp and Fa
            p.setPen(QPen(QColor(24, 128, 56, 180), 1, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(sx(Fp), plot.top()), QPointF(sx(Fp), plot.bottom()))
            p.setPen(QPen(QColor(217, 48, 37, 180), 1, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(sx(Fa), plot.top()), QPointF(sx(Fa), plot.bottom()))

        # Draw magnitude curve in deep blue
        curve_pts = [QPointF(sx(f), sy(db)) for f, db in zip(self.freqs_F, self.mag_db)]
        p.setPen(QPen(QColor(26, 115, 232), 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.drawPolyline(QPolygonF(curve_pts))

        # Y Axis Ticks
        p.setFont(QFont(p.font().family(), 8))
        p.setPen(QColor(tk.secondary))
        for db_tick in (0.0, -20.0, -40.0, -60.0):
            if min_db <= db_tick <= max_db:
                y_pos = sy(db_tick)
                p.drawLine(QPointF(plot.left() - 4, y_pos), QPointF(plot.left(), y_pos))
                p.drawText(QRectF(0, y_pos - 8, ml - 6, 16), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), f"{db_tick:.0f} dB")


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

        # Grid box
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRect(plot)

        # Correlation curve
        pts = [QPointF(sx(t), sy(c)) for t, c in zip(self.tau_samples, self.corr_values)]
        p.setPen(QPen(QColor(15, 157, 88), 1.8))
        p.drawPolyline(QPolygonF(pts))

        # Threshold line
        if self.threshold is not None:
            y_th = sy(self.threshold)
            p.setPen(QPen(QColor(244, 180, 0), 1.5, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(plot.left(), y_th), QPointF(plot.right(), y_th))

        # Peak indicator badge
        if self.peak_delay is not None and min_t <= self.peak_delay <= max_t:
            peak_idx = self.tau_samples.index(self.peak_delay) if self.peak_delay in self.tau_samples else 0
            peak_val = self.corr_values[peak_idx]
            pt_peak = QPointF(sx(self.peak_delay), sy(peak_val))

            # Vertical guide line
            p.setPen(QPen(QColor(217, 48, 37), 1.5, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(pt_peak.x(), plot.bottom()), pt_peak)

            # Pinpoint circle
            p.setBrush(QBrush(QColor(217, 48, 37)))
            p.drawEllipse(pt_peak, 4.5, 4.5)

            # Callout tag
            tag_rect = QRectF(pt_peak.x() + 6, pt_peak.y() - 18, 120, 16)
            p.fillRect(tag_rect, QColor(217, 48, 37, 220))
            p.setFont(QFont(p.font().family(), 7, QFont.Weight.Bold))
            p.setPen(Qt.GlobalColor.white)
            p.drawText(tag_rect, int(Qt.AlignmentFlag.AlignCenter), f"Objetivo: τ = {self.peak_delay}")


# ---------------------------------------------------------------------------
# Standalone Vector SVG Generators (Pure-Python, Zero-Dependency)
# ---------------------------------------------------------------------------

def export_pole_zero_svg(
    poles: Sequence[complex],
    zeros: Sequence[complex],
    roc_radius: float = 0.0,
    is_z_plane: bool = True,
    title: str = "Diagrama de Polos y Ceros (Plano Z)",
    width: int = 400,
    height: int = 400,
) -> str:
    """Generate clean, scalable vector SVG for pole-zero plot."""
    cx = width / 2.0
    cy = height / 2.0 + 8.0
    side = min(width, height) - 40

    max_coord = 1.6
    all_pts = [abs(z) for z in list(poles) + list(zeros)]
    if all_pts:
        max_coord = max(max_coord, max(all_pts) * 1.25)
    scale = (side / 2.0) / max_coord

    def to_svg(z: complex) -> Tuple[float, float]:
        return cx + z.real * scale, cy - z.imag * scale

    svg_parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" style="background:#1e1e24; font-family:sans-serif;">',
        f'<text x="12" y="22" fill="#e8eaed" font-size="12" font-weight="bold">{title}</text>',
    ]

    # Grid rings
    for r in (0.5, 1.0, 1.5):
        if r * scale <= side / 2.0:
            svg_parts.append(
                f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r * scale:.1f}" fill="none" stroke="#3c4043" stroke-dasharray="3,3" stroke-width="1"/>'
            )

    # ROC shading
    if is_z_plane and roc_radius > 0:
        r_px = roc_radius * scale
        svg_parts.append(
            f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{side / 2.0:.1f}" fill="rgba(24,128,56,0.18)"/>'
        )
        svg_parts.append(
            f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r_px:.1f}" fill="#1e1e24"/>'
        )

    # Unit circle
    if is_z_plane:
        svg_parts.append(
            f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{1.0 * scale:.1f}" fill="none" stroke="#4285f4" stroke-width="2"/>'
        )

    # Axes
    svg_parts.append(f'<line x1="{cx - side / 2.0:.1f}" y1="{cy:.1f}" x2="{cx + side / 2.0:.1f}" y2="{cy:.1f}" stroke="#5f6368" stroke-width="1"/>')
    svg_parts.append(f'<line x1="{cx:.1f}" y1="{cy - side / 2.0:.1f}" x2="{cx:.1f}" y2="{cy + side / 2.0:.1f}" stroke="#5f6368" stroke-width="1"/>')
    re_lbl = "Re" if is_z_plane else "σ"
    im_lbl = "Im" if is_z_plane else "jω"
    svg_parts.append(f'<text x="{cx + side / 2.0 - 20:.1f}" y="{cy - 6:.1f}" fill="#9aa0a6" font-size="10">{re_lbl}</text>')
    svg_parts.append(f'<text x="{cx + 6:.1f}" y="{cy - side / 2.0 + 14:.1f}" fill="#9aa0a6" font-size="10">{im_lbl}</text>')

    # Zeros 'O'
    for z in zeros:
        zx, zy = to_svg(z)
        svg_parts.append(f'<circle cx="{zx:.1f}" cy="{zy:.1f}" r="5.5" fill="none" stroke="#1a73e8" stroke-width="2.2"/>')

    # Poles 'X'
    for p in poles:
        px, py = to_svg(p)
        svg_parts.append(f'<line x1="{px - 5:.1f}" y1="{py - 5:.1f}" x2="{px + 5:.1f}" y2="{py + 5:.1f}" stroke="#d93025" stroke-width="2.5"/>')
        svg_parts.append(f'<line x1="{px - 5:.1f}" y1="{py + 5:.1f}" x2="{px + 5:.1f}" y2="{py - 5:.1f}" stroke="#d93025" stroke-width="2.5"/>')

    # Legend
    status = "Estable (|p| < 1)" if all(abs(p_val) < 1.0 for p_val in poles) else "Inestable (|p| >= 1)"
    svg_parts.append(
        f'<text x="12" y="{height - 10}" fill="#9aa0a6" font-size="10">x Polos ({len(poles)})  o Ceros ({len(zeros)})  — |z|=1  • {status}</text>'
    )
    svg_parts.append("</svg>")
    return "\n".join(svg_parts)


def export_stem_svg(
    n_indices: Sequence[int],
    values: Sequence[float],
    title: str = "Señal Discreta x[n]",
    envelope_curve: Optional[Tuple[Sequence[float], Sequence[float]]] = None,
    width: int = 500,
    height: int = 250,
) -> str:
    """Generate clean, scalable vector SVG for discrete stem plot."""
    ml, mr, mt, mb = 45, 20, 30, 30
    plot_w = width - ml - mr
    plot_h = height - mt - mb

    if not n_indices or not values:
        return f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}"><text x="20" y="30" fill="#999">Sin datos</text></svg>'

    min_n, max_n = min(n_indices), max(n_indices)
    span_n = max(1, max_n - min_n)
    min_y = min(0.0, min(values))
    max_y = max(0.0, max(values))
    span_y = max(1e-6, max_y - min_y) * 1.15

    def sx(n: float) -> float:
        return ml + (n - min_n) / float(span_n) * plot_w

    def sy(y: float) -> float:
        return mt + plot_h - (y - min_y) / span_y * plot_h

    y_zero = sy(0.0)

    svg_parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" style="background:#1e1e24; font-family:sans-serif;">',
        f'<text x="12" y="20" fill="#e8eaed" font-size="12" font-weight="bold">{title}</text>',
        f'<line x1="{ml}" y1="{y_zero:.1f}" x2="{ml + plot_w}" y2="{y_zero:.1f}" stroke="#5f6368" stroke-width="1.2"/>',
    ]

    # Envelope
    if envelope_curve:
        xs_env, ys_env = envelope_curve
        pts_str = " ".join(f"{sx(x):.1f},{sy(y):.1f}" for x, y in zip(xs_env, ys_env))
        svg_parts.append(f'<polyline points="{pts_str}" fill="none" stroke="rgba(234,67,53,0.7)" stroke-dasharray="3,3" stroke-width="1.5"/>')

    # Stems
    for n, y in zip(n_indices, values):
        xn = sx(n)
        yn = sy(y)
        svg_parts.append(f'<line x1="{xn:.1f}" y1="{y_zero:.1f}" x2="{xn:.1f}" y2="{yn:.1f}" stroke="#1a73e8" stroke-width="1.8"/>')
        svg_parts.append(f'<circle cx="{xn:.1f}" cy="{yn:.1f}" r="3.5" fill="#1a73e8"/>')

    # Axis ticks
    step_tick = max(1, span_n // 8)
    for n_val in range(min_n, max_n + 1, step_tick):
        x_pos = sx(n_val)
        svg_parts.append(f'<line x1="{x_pos:.1f}" y1="{mt + plot_h}" x2="{x_pos:.1f}" y2="{mt + plot_h + 4}" stroke="#5f6368" stroke-width="1"/>')
        svg_parts.append(f'<text x="{x_pos:.1f}" y="{mt + plot_h + 16}" fill="#9aa0a6" font-size="9" text-anchor="middle">{n_val}</text>')

    svg_parts.append("</svg>")
    return "\n".join(svg_parts)


def export_frequency_response_svg(
    freqs_F: Sequence[float],
    mag_db: Sequence[float],
    template_bounds: Optional[Tuple[float, float, float, float]] = None,
    title: str = "Respuesta en Frecuencia |H(F)|",
    width: int = 500,
    height: int = 250,
) -> str:
    """Generate clean, scalable vector SVG for frequency response and filter template."""
    ml, mr, mt, mb = 55, 20, 30, 25
    plot_w = width - ml - mr
    plot_h = height - mt - mb

    if not freqs_F or not mag_db:
        return f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}"><text x="20" y="30" fill="#999">Sin datos</text></svg>'

    min_F, max_F = min(freqs_F), max(freqs_F)
    min_db = max(-80.0, min(mag_db) - 5.0)
    max_db = max(5.0, max(mag_db) + 3.0)

    def sx(F: float) -> float:
        return ml + (F - min_F) / max(1e-6, max_F - min_F) * plot_w

    def sy(db: float) -> float:
        clamped = max(min_db, min(max_db, db))
        return mt + plot_h - (clamped - min_db) / (max_db - min_db) * plot_h

    svg_parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" style="background:#1e1e24; font-family:sans-serif;">',
        f'<text x="12" y="20" fill="#e8eaed" font-size="12" font-weight="bold">{title}</text>',
        f'<rect x="{ml}" y="{mt}" width="{plot_w}" height="{plot_h}" fill="none" stroke="#3c4043" stroke-width="1"/>',
    ]

    # Template masks
    if template_bounds:
        Fp, Fa, ap, aa = template_bounds
        # Passband mask
        pw = sx(Fp) - sx(0.0)
        ph = sy(-ap) - sy(0.0)
        svg_parts.append(f'<rect x="{sx(0.0):.1f}" y="{sy(0.0):.1f}" width="{pw:.1f}" height="{ph:.1f}" fill="rgba(24,128,56,0.15)"/>')
        # Stopband mask
        sw = sx(0.5) - sx(Fa)
        sh = (mt + plot_h) - sy(-aa)
        svg_parts.append(f'<rect x="{sx(Fa):.1f}" y="{sy(-aa):.1f}" width="{sw:.1f}" height="{sh:.1f}" fill="rgba(217,48,37,0.15)"/>')

    # Magnitude curve
    pts_str = " ".join(f"{sx(f):.1f},{sy(db):.1f}" for f, db in zip(freqs_F, mag_db))
    svg_parts.append(f'<polyline points="{pts_str}" fill="none" stroke="#1a73e8" stroke-width="2.2" stroke-linecap="round"/>')

    # Y Ticks
    for db_tick in (0.0, -20.0, -40.0, -60.0):
        if min_db <= db_tick <= max_db:
            y_pos = sy(db_tick)
            svg_parts.append(f'<line x1="{ml - 4}" y1="{y_pos:.1f}" x2="{ml}" y2="{y_pos:.1f}" stroke="#5f6368"/>')
            svg_parts.append(f'<text x="{ml - 8}" y="{y_pos + 4:.1f}" fill="#9aa0a6" font-size="9" text-anchor="end">{db_tick:.0f} dB</text>')

    svg_parts.append("</svg>")
    return "\n".join(svg_parts)


def export_radar_correlation_svg(
    tau_samples: Sequence[int],
    corr_values: Sequence[float],
    peak_delay: Optional[int] = None,
    threshold: Optional[float] = None,
    title: str = "Correlación Cruzada Radar r_xy[τ]",
    width: int = 500,
    height: int = 250,
) -> str:
    """Generate clean, scalable vector SVG for radar cross-correlation and peak detection."""
    ml, mr, mt, mb = 45, 20, 30, 25
    plot_w = width - ml - mr
    plot_h = height - mt - mb

    if not tau_samples or not corr_values:
        return f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}"><text x="20" y="30" fill="#999">Sin datos</text></svg>'

    min_t, max_t = min(tau_samples), max(tau_samples)
    min_c = min(0.0, min(corr_values))
    max_c = max(1e-6, max(corr_values) * 1.15)

    def sx(t: float) -> float:
        return ml + (t - min_t) / max(1, max_t - min_t) * plot_w

    def sy(c: float) -> float:
        return mt + plot_h - (c - min_c) / (max_c - min_c) * plot_h

    svg_parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" style="background:#1e1e24; font-family:sans-serif;">',
        f'<text x="12" y="20" fill="#e8eaed" font-size="12" font-weight="bold">{title}</text>',
        f'<rect x="{ml}" y="{mt}" width="{plot_w}" height="{plot_h}" fill="none" stroke="#3c4043" stroke-width="1"/>',
    ]

    # Curve
    pts_str = " ".join(f"{sx(t):.1f},{sy(c):.1f}" for t, c in zip(tau_samples, corr_values))
    svg_parts.append(f'<polyline points="{pts_str}" fill="none" stroke="#0f9d58" stroke-width="2"/>')

    # Threshold
    if threshold is not None:
        yth = sy(threshold)
        svg_parts.append(f'<line x1="{ml}" y1="{yth:.1f}" x2="{ml + plot_w}" y2="{yth:.1f}" stroke="#f4b400" stroke-dasharray="4,4" stroke-width="1.5"/>')

    # Peak
    if peak_delay is not None and min_t <= peak_delay <= max_t:
        peak_idx = tau_samples.index(peak_delay) if peak_delay in tau_samples else 0
        pk_val = corr_values[peak_idx]
        px = sx(peak_delay)
        py = sy(pk_val)
        svg_parts.append(f'<line x1="{px:.1f}" y1="{mt + plot_h}" x2="{px:.1f}" y2="{py:.1f}" stroke="#d93025" stroke-dasharray="3,3" stroke-width="1.5"/>')
        svg_parts.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="4.5" fill="#d93025"/>')
        svg_parts.append(f'<rect x="{px + 6:.1f}" y="{py - 18:.1f}" width="120" height="18" fill="rgba(217,48,37,0.85)" rx="3"/>')
        svg_parts.append(f'<text x="{px + 66:.1f}" y="{py - 5:.1f}" fill="#ffffff" font-size="9" font-weight="bold" text-anchor="middle">Objetivo: τ = {peak_delay}</text>')

    svg_parts.append("</svg>")
    return "\n".join(svg_parts)
