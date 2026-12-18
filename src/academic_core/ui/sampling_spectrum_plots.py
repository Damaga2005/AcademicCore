"""Widget de replicas espectrales por muestreo y su exportador SVG."""
from __future__ import annotations
import math
from typing import Optional
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QPainter,
    QPen,
    QPolygonF,
)
from PySide6.QtWidgets import QWidget
from academic_core.ui.theme import live as _C
from academic_core.ui.signals_plot_common import svg_portable
from academic_core.ui.signals_plot_common import (  # svg_helpers_marker
    _rgba, svg_text, is_finite, finite_values, finite_runs, svg_polylines, svg_clip_def,
    clamp, nice_ticks, fmt_tick, svg_y_ticks, svg_x_ticks, svg_empty,
)
from academic_core.ui.theme import current_tokens
from academic_core.ui.signals_plot_common import _rgba, _tok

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

        if not (is_finite(self.fs) and is_finite(self.f_max) and self.fs > 0 and self.f_max > 0):
            p.setPen(QColor(tk.secondary))
            p.drawText(plot, int(Qt.AlignmentFlag.AlignCenter), "Parámetros no válidos (fs y f_max deben ser > 0)")
            return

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

        p.save()
        p.setClipRect(plot)
        # Every replica k·fs whose band [k·fs - f_max, k·fs + f_max] meets the
        # visible span (the old fixed k = -2..2 missed replicas when fs << f_max).
        k_lo = math.floor((min_f - self.f_max) / self.fs)
        k_hi = math.ceil((max_f + self.f_max) / self.fs)
        for k in range(k_lo, k_hi + 1):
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

        p.restore()

        # Ticks on frequency axis
        p.setFont(QFont(p.font().family(), 7.5))
        p.setPen(QColor(tk.secondary))
        key_freqs = [0.0, self.f_max, -self.f_max, self.fs / 2.0, -self.fs / 2.0, self.fs, -self.fs]
        for f_tick in sorted(set(key_freqs)):
            if min_f <= f_tick <= max_f:
                xp = sx(f_tick)
                p.drawLine(QPointF(xp, y_zero), QPointF(xp, y_zero + 4))
                p.drawText(QRectF(xp - 25, y_zero + 4, 50, 16), int(Qt.AlignmentFlag.AlignCenter), fmt_tick(f_tick))
        p.drawText(QRectF(plot.right() - 40, y_zero + 4, 40, 16), int(Qt.AlignmentFlag.AlignRight), "f (Hz)")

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


def export_sampling_spectrum_svg(
    f_max: float,
    fs: float,
    reconstructor: str = "ideal_sinc",
    title: str = "Espectro Muestreado y Aliasing Xs(f)",
    width: int = 500,
    height: int = 250,
) -> str:
    """Generate scalable vector SVG for sampling spectrum replication and aliasing.

    Model drawn: a triangular baseband spectrum of bandwidth ``f_max`` with
    normalized peak 1 (the 1/Ts gain is not drawn) replicated at every
    ``k·fs`` that intersects the visible band (``class="data-replica"``,
    one polygon per k; replicas are drawn translucent, their sum is not
    computed). Frequency axis labels in Hz (``class="tick-x"``); the
    reconstruction filter is the ideal low-pass at ``fs/2`` or the ZOH
    |sinc(f/fs)| envelope. Requires finite ``fs > 0`` and ``f_max > 0``;
    otherwise a placeholder with the reason is returned.
    """
    ml, mr, mt, mb = 45, 20, 34, 30
    pw, ph = width - ml - mr, height - mt - mb
    if not (is_finite(fs) and is_finite(f_max)) or fs <= 0.0 or f_max <= 0.0:
        return svg_empty(width, height, "Parámetros no válidos: se requiere fs > 0 y f_max > 0")
    f_range = max(fs * 1.8, f_max * 2.5)
    min_f, max_f = -f_range, f_range

    def sx(f: float) -> float:
        return ml + (f - min_f) / (max_f - min_f) * pw

    def sy(val: float) -> float:
        return mt + ph - val * (ph * 0.8)

    y0 = mt + ph
    has_aliasing = fs < 2.0 * f_max
    nyq_rate = 2.0 * f_max
    status_txt = f"Aliasing (fs &lt; 2·f_max={nyq_rate:.1f})" if has_aliasing else f"Nyquist OK (fs &#x2265; 2·f_max={nyq_rate:.1f})"
    status_col = f"{_C.error_ink}" if has_aliasing else f"{_C.success_ink}"

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" style="background:{_C.card}; font-family:sans-serif;">',
        svg_clip_def("samp-clip", ml, mt, pw, ph),
        f'<rect x="0.5" y="0.5" width="{width - 1.0:.1f}" height="{height - 1.0:.1f}" rx="6" fill="{_C.card}" stroke="{_C.hairline}"/>',
        f'<text x="12" y="22" fill="{_C.ink}" font-size="12" font-weight="bold">{svg_text(title)}</text>',
        f'<rect x="{width - 245}" y="8" width="235" height="18" rx="4" fill="{_C.ground}" stroke="{_C.hairline}"/>',
        f'<text class="status" x="{width - 127}" y="21" fill="{status_col}" font-size="8.5" font-weight="bold" text-anchor="middle">{status_txt}</text>',
        f'<rect x="{ml}" y="{mt}" width="{pw}" height="{ph}" fill="{_C.ground}" stroke="{_C.hairline}" stroke-width="1"/>',
    ]
    svg += svg_x_ticks(nice_ticks(min_f, max_f, 6), sx, mt, mt + ph, color=_C.secondary, grid_color=_C.hairline)
    svg.append(f'<line x1="{ml}" y1="{y0:.1f}" x2="{ml + pw}" y2="{y0:.1f}" stroke="{_C.secondary}" stroke-width="1.2"/>')
    svg.append('<g clip-path="url(#samp-clip)">')

    k_lo = math.floor((min_f - f_max) / fs)
    k_hi = math.ceil((max_f + f_max) / fs)
    for k in range(k_lo, k_hi + 1):
        fc = k * fs
        if fc - f_max >= max_f or fc + f_max <= min_f:
            continue
        p1 = f"{sx(fc - f_max):.1f},{y0:.1f}"
        p2 = f"{sx(fc):.1f},{sy(1.0):.1f}"
        p3 = f"{sx(fc + f_max):.1f},{y0:.1f}"
        fill_col = _rgba("series0", 0.3) if k == 0 else _rgba("series5", 0.2)
        stroke_col = f"{_C.accent}" if k == 0 else f"{_C.series4}"
        svg.append(f'<polygon class="data-replica" data-k="{k}" points="{p1} {p2} {p3}" fill="{fill_col}" stroke="{stroke_col}" stroke-width="1.6"/>')

    if has_aliasing:
        x_a1 = sx(fs - f_max)
        x_a2 = sx(f_max)
        if x_a1 < x_a2:
            svg.append(f'<rect class="alias-overlap" x="{x_a1:.1f}" y="{sy(0.85):.1f}" width="{x_a2 - x_a1:.1f}" height="{y0 - sy(0.85):.1f}" fill="{_rgba("error_ink", 0.35)}"/>')

    if reconstructor == "ideal_sinc":
        fc_nyq = fs / 2.0
        rect_h = sy(1.05)
        p1 = f"{sx(-fc_nyq):.1f},{y0:.1f}"
        p2 = f"{sx(-fc_nyq):.1f},{rect_h:.1f}"
        p3 = f"{sx(fc_nyq):.1f},{rect_h:.1f}"
        p4 = f"{sx(fc_nyq):.1f},{y0:.1f}"
        svg.append(f'<polyline class="reconstructor" points="{p1} {p2} {p3} {p4}" fill="none" stroke="{_C.success_ink}" stroke-width="2" stroke-dasharray="4,3"/>')
        svg.append(f'<text x="{sx(fc_nyq):.1f}" y="{rect_h - 4:.1f}" fill="{_C.success_ink}" font-size="8" font-weight="bold">H_r sinc</text>')
    elif reconstructor == "zoh":
        zoh_pts = []
        for i in range(161):
            f_eval = min_f + i * (max_f - min_f) / 160.0
            arg = math.pi * f_eval / fs
            sinc_val = abs(math.sin(arg) / arg) if abs(arg) > 1e-12 else 1.0
            zoh_pts.append(f"{sx(f_eval):.1f},{sy(sinc_val * 1.05):.1f}")
        svg.append(f'<polyline class="reconstructor" points="{" ".join(zoh_pts)}" fill="none" stroke="{_C.success_ink}" stroke-width="2" stroke-dasharray="4,3"/>')
        svg.append(f'<text x="{sx(fs/2.0):.1f}" y="{sy(1.05) - 4:.1f}" fill="{_C.success_ink}" font-size="8" font-weight="bold">H_r ZOH</text>')
    svg.append('</g>')
    svg.append(f'<text x="{ml + pw:.1f}" y="{mt + ph + 24:.1f}" fill="{_C.secondary}" font-size="7.5" text-anchor="end">f [Hz] · amplitud normalizada</text>')

    svg.append("</svg>")
    return svg_portable("\n".join(svg))
