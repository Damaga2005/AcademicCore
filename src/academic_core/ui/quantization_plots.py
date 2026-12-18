"""Widget de curva de cuantizacion ADC y su exportador SVG."""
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
from academic_core.ui.signals_plot_common import _tok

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
        self._staircase = None  # engine staircase, computed once per setting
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
        for y_val, lbl in [(self.v_max, "+" + fmt_tick(self.v_max)), (0.0, "0"), (-self.v_max, fmt_tick(-self.v_max))]:
            yp = sy_q(y_val)
            p.setPen(QPen(QColor(tk.hairline), 0.8, Qt.PenStyle.DotLine))
            p.drawLine(QPointF(plot_q.left(), yp), QPointF(plot_q.right(), yp))
            p.setPen(QColor(tk.secondary))
            p.drawText(QRectF(plot_q.left() - 48, yp - 7, 44, 14), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), lbl)

        # Diagonal y = x reference
        p.setPen(QPen(QColor(tk.secondary), 1, Qt.PenStyle.DashLine))
        p.drawLine(QPointF(sx(x_min), sy_q(x_min)), QPointF(sx(x_max), sy_q(x_max)))

        # Staircase from the engine's quantizer (quantizer_staircase asks
        # uniform_quantize for every level): exact vertical risers, correct
        # overload levels in mid-rise mode (the former local formula clamped
        # to ±V_max, which is not a mid-rise level).
        key = (self.num_bits, self.v_max, self.mid_tread)
        cache = getattr(self, "_staircase", None)
        if cache is None or cache[0] != key:
            cache = (key, quantizer_staircase(*key)[1])
            self._staircase = cache
        steps = cache[1]
        pts_q = []
        for lo, hi, lv in steps:
            a, b = max(lo, x_min), min(hi, x_max)
            if a >= b:
                continue
            pts_q += [QPointF(sx(a), sy_q(lv)), QPointF(sx(b), sy_q(lv))]
        p.save()
        p.setClipRect(plot_q)
        p.setPen(QPen(_tok("series0"), 2))
        p.drawPolyline(QPolygonF(pts_q))
        p.restore()

        # Y-axis ticks for plot_e (+Delta/2, 0, -Delta/2)
        for e_val, lbl in [(delta / 2.0, "+Δ/2"), (0.0, "0"), (-delta / 2.0, "-Δ/2")]:
            yp = sy_e(e_val)
            p.setPen(QPen(QColor(tk.hairline), 0.8, Qt.PenStyle.DotLine))
            p.drawLine(QPointF(plot_e.left(), yp), QPointF(plot_e.right(), yp))
            p.setPen(QColor(tk.secondary))
            p.drawText(QRectF(plot_e.left() - 48, yp - 7, 44, 14), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), lbl)

        # Error e(x) = Q(x) - x per decision interval (same engine staircase)
        p.save()
        p.setClipRect(plot_e)
        p.setPen(QPen(_tok("error_ink"), 1.8))
        for lo, hi, lv in steps:
            a, b = max(lo, x_min), min(hi, x_max)
            if a >= b:
                continue
            p.drawLine(QPointF(sx(a), sy_e(lv - a)), QPointF(sx(b), sy_e(lv - b)))
        p.restore()

        # X-axis ticks below plot_e (-Vmax, -Vmax/2, 0, +Vmax/2, +Vmax)
        for x_val in [-self.v_max, -self.v_max / 2.0, 0.0, self.v_max / 2.0, self.v_max]:
            xp = sx(x_val)
            p.setPen(QPen(QColor(tk.hairline), 0.8, Qt.PenStyle.DotLine))
            p.drawLine(QPointF(xp, plot_q.top()), QPointF(xp, plot_q.bottom()))
            p.drawLine(QPointF(xp, plot_e.top()), QPointF(xp, plot_e.bottom()))
            p.setPen(QColor(tk.secondary))
            p.drawText(QRectF(xp - 30, plot_e.bottom() + 4, 60, 16), int(Qt.AlignmentFlag.AlignCenter), fmt_tick(x_val))


def quantizer_staircase(num_bits: int, v_max: float = 1.0, mid_tread: bool = True):
    """Exact staircase of the engine's uniform quantizer on [−v_max, v_max].

    Returns ``(delta, steps)`` with ``steps = [(x_lo, x_hi, level), ...]``:
    the decision interval and output level of every code, obtained by
    asking :func:`domain.signals.quantize.uniform_quantize` for the level
    at the centre of each interval (the renderer contains no quantizer
    logic). Decision thresholds are the midpoints between consecutive
    engine levels; the first/last interval extend to ∓∞ (overload), here
    returned as ∓inf.
    """
    from academic_core.domain.signals.model import Axis, Signal, SignalKind
    from academic_core.domain.signals.quantize import uniform_quantize

    n_levels = 1 << int(num_bits)
    delta = 2.0 * v_max / n_levels
    offset = 0.0 if mid_tread else 0.5
    probes = [-v_max + (k + offset) * delta for k in range(n_levels)]
    sig = Signal(kind=SignalKind.DIGITAL, axis=Axis(origin=0.0, step=1.0, count=n_levels),
                 values=tuple(probes), name="probe")
    res = uniform_quantize(sig, num_bits, v_min=-v_max, v_max=v_max, mid_tread=mid_tread)
    levels = sorted(set(res.quantized_signal.values))
    steps = []
    for j, lv in enumerate(levels):
        lo = float("-inf") if j == 0 else 0.5 * (levels[j - 1] + lv)
        hi = float("inf") if j == len(levels) - 1 else 0.5 * (lv + levels[j + 1])
        steps.append((lo, hi, lv))
    return delta, steps


def export_quantization_svg(
    num_bits: int,
    v_max: float = 1.0,
    title: str = "Cuantización Uniforme y Error",
    width: int = 500,
    height: int = 300,
    mid_tread: bool = True,
) -> str:
    """Generate scalable vector SVG for ADC uniform quantization staircase.

    Contract (SIG-GAP-02): the staircase comes from
    :func:`quantizer_staircase` (engine levels, exact steps:
    ``class="data-step"`` horizontal segments, one per code, when each step
    is ≥ 1.5 px wide; otherwise a single ``class="data-envelope"`` line and
    a note). The error panel shows e(x) = Q(x) − x on ±1.5Δ: exact
    sawtooth segments (``class="data-error"``) in the granular region, and
    the overload regions |x| beyond the last thresholds are shaded
    (``class="overload"``) and clipped instead of overflowing the canvas.
    ``num_bits`` must be an integer in [1, 24] and ``v_max`` > 0.
    """
    ml, mr, mt, mb = 52, 20, 34, 28
    pw = width - ml - mr
    h_total = height - mt - mb
    gap = 12.0
    ph_sub = (h_total - gap) / 2.0
    try:
        nb = int(num_bits)
    except (TypeError, ValueError):
        nb = 0
    if nb != num_bits or not 1 <= nb <= 24 or not is_finite(v_max) or v_max <= 0.0:
        return svg_empty(width, height, "Parámetros no válidos: 1 ≤ B ≤ 24 y V_max > 0")
    delta, steps = quantizer_staircase(nb, v_max, mid_tread)
    x_min, x_max = -1.25 * v_max, 1.25 * v_max
    sqnr_db = 6.02 * nb + 1.76
    e_lim = 1.5 * delta
    top_q = mt
    top_e = mt + ph_sub + gap

    def sx(x: float) -> float:
        return ml + (x - x_min) / (x_max - x_min) * pw

    def sy_q(y: float) -> float:
        return top_q + ph_sub - (y - x_min) / (x_max - x_min) * ph_sub

    def sy_e(e: float) -> float:
        return top_e + ph_sub - (e + e_lim) / (2.0 * e_lim) * ph_sub

    tread = "Mid-tread" if mid_tread else "Mid-rise"
    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" style="background:{_C.card}; font-family:sans-serif;">',
        svg_clip_def("q-clip", ml, top_q, pw, ph_sub),
        svg_clip_def("e-clip", ml, top_e, pw, ph_sub),
        f'<rect x="0.5" y="0.5" width="{width - 1.0:.1f}" height="{height - 1.0:.1f}" rx="6" fill="{_C.card}" stroke="{_C.hairline}"/>',
        f'<text x="12" y="22" fill="{_C.ink}" font-size="12" font-weight="bold">{svg_text(title)}</text>',
        f'<rect x="{width - 290}" y="8" width="280" height="18" rx="4" fill="{_C.ground}" stroke="{_C.hairline}"/>',
        f'<text class="badge" x="{width - 150}" y="21" fill="{_C.accent}" font-size="8.5" font-weight="bold" text-anchor="middle">B={nb} bits | Δ={fmt_tick(delta)} V | SQNR≈{sqnr_db:.1f} dB ({tread})</text>',
        f'<rect x="{ml}" y="{top_q}" width="{pw}" height="{ph_sub}" fill="{_C.ground}" stroke="{_C.hairline}" stroke-width="1"/>',
        f'<rect x="{ml}" y="{top_e}" width="{pw}" height="{ph_sub}" fill="{_C.ground}" stroke="{_C.hairline}" stroke-width="1"/>',
        f'<text x="{ml + 6}" y="{top_q + 14}" fill="{_C.accent}" font-size="8" font-weight="bold">Q(x) [V]</text>',
        f'<text x="{ml + 6}" y="{top_e + 14}" fill="{_C.error_ink}" font-size="8" font-weight="bold">e(x) = Q(x) − x</text>',
    ]
    q_ticks = sorted(set(nice_ticks(x_min, x_max, 4)) | {-float(v_max), float(v_max)})
    q_ticks = [t for k, t in enumerate(q_ticks) if k == 0 or abs(t - q_ticks[k - 1]) > 0.08 * v_max or abs(abs(t) - v_max) < 1e-12]
    svg += svg_y_ticks(q_ticks, sy_q, ml, ml + pw, axis="q", color=_C.secondary, grid_color=_C.hairline)
    svg += svg_y_ticks([-delta / 2.0, 0.0, delta / 2.0], sy_e, ml, ml + pw, axis="e",
                       color=_C.secondary, grid_color=_C.hairline, labels=["−Δ/2", "0", "+Δ/2"])
    svg += svg_x_ticks(nice_ticks(x_min, x_max, 5), sx, top_e, top_e + ph_sub, color=_C.secondary, grid_color=_C.hairline)

    lo_thr, hi_thr = steps[0][1], steps[-1][0]
    step_px = (delta / (x_max - x_min)) * pw
    svg.append('<g clip-path="url(#q-clip)">')
    svg.append(f'<line x1="{sx(x_min):.1f}" y1="{sy_q(x_min):.1f}" x2="{sx(x_max):.1f}" y2="{sy_q(x_max):.1f}" stroke="{_C.secondary}" stroke-dasharray="3,3"/>')
    if step_px >= 1.5:
        prev = None
        for lo, hi, lv in steps:
            a, b = max(lo, x_min), min(hi, x_max)
            if prev is not None:
                svg.append(f'<line x1="{sx(a):.1f}" y1="{sy_q(prev):.1f}" x2="{sx(a):.1f}" y2="{sy_q(lv):.1f}" stroke="{_C.accent}" stroke-width="1.2"/>')
            svg.append(f'<line class="data-step" data-level="{lv!r}" x1="{sx(a):.1f}" y1="{sy_q(lv):.1f}" x2="{sx(b):.1f}" y2="{sy_q(lv):.1f}" stroke="{_C.accent}" stroke-width="2"/>')
            prev = lv
    else:
        q_lo, q_hi = steps[0][2], steps[-1][2]
        svg.append(f'<polyline class="data-envelope" points="{sx(x_min):.1f},{sy_q(q_lo):.1f} {sx(lo_thr):.1f},{sy_q(q_lo):.1f} {sx(hi_thr):.1f},{sy_q(q_hi):.1f} {sx(x_max):.1f},{sy_q(q_hi):.1f}" fill="none" stroke="{_C.accent}" stroke-width="2"/>')
    svg.append('</g><g clip-path="url(#e-clip)">')
    for x_a, x_b in ((x_min, lo_thr), (hi_thr, x_max)):
        svg.append(f'<rect class="overload" x="{sx(x_a):.1f}" y="{top_e:.1f}" width="{max(0.0, sx(x_b) - sx(x_a)):.1f}" height="{ph_sub:.1f}" fill="{_rgba("error_ink", 0.12)}"/>')
    if step_px >= 1.5:
        for lo, hi, lv in steps:
            a, b = max(lo, x_min), min(hi, x_max)
            svg.append(f'<line class="data-error" x1="{sx(a):.1f}" y1="{sy_e(lv - a):.1f}" x2="{sx(b):.1f}" y2="{sy_e(lv - b):.1f}" stroke="{_C.error_ink}" stroke-width="1.6"/>')
    else:
        svg.append(f'<rect class="data-error-band" x="{sx(lo_thr):.1f}" y="{sy_e(delta / 2.0):.1f}" width="{sx(hi_thr) - sx(lo_thr):.1f}" height="{sy_e(-delta / 2.0) - sy_e(delta / 2.0):.1f}" fill="{_rgba("error_ink", 0.35)}"/>')
    svg.append('</g>')
    if step_px < 1.5:
        svg.append(f'<text class="note" x="{ml + pw:.1f}" y="{top_e - 2:.1f}" fill="{_C.secondary}" font-size="7.5" text-anchor="end">Escalones &lt; 1.5 px: envolvente y banda ±Δ/2</text>')

    svg.append("</svg>")
    return svg_portable("\n".join(svg))
