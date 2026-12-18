"""Widget de regimenes de convolucion y su exportador SVG."""
from __future__ import annotations
from typing import Any, Dict, List, Optional, Sequence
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
            p.drawText(QRectF(xp - 30, plot.bottom() + 4, 60, 16), int(Qt.AlignmentFlag.AlignCenter), fmt_tick(t_tick))

        # Shaded regime intervals with labels
        reg_colors = [_tok("series0", 30), _tok("success_ink", 30), _tok("warning_ink", 30), _tok("series2", 30)]
        p.save()
        p.setClipRect(plot)
        intervals = [iv for iv in (regime_interval(r) for r in self.regimes) if iv is not None]
        for i, (t_start, t_end, reg_label) in enumerate(intervals):
            x_st, x_en = sx(t_start), sx(t_end)
            r_rect = QRectF(x_st, plot.top(), x_en - x_st, plot.height())
            p.fillRect(r_rect, reg_colors[i % len(reg_colors)])

            p.setPen(QPen(QColor(tk.secondary), 1, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(x_st, plot.top()), QPointF(x_st, plot.bottom()))

            # Regime name pill at top
            reg_name = reg_label or f"Régimen {i+1}"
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
        p.restore()


REGIME_LABELS = {
    "transient_rise": "Transitorio Entrada",
    "plateau": "Meseta / Solapamiento Pleno",
    "transient_decay": "Transitorio Salida",
    "zero": "Cero",
    "transient": "Transitorio",
    "permanent": "Permanente",
    "decay": "Decaimiento",
}


def regime_interval(reg: Any):
    """``(t_lo, t_hi, name)`` of a regime, or ``None`` if it is malformed.

    Accepts the engine's ``ConvolutionRegime`` (inclusive sample indices
    ``start_idx``..``end_idx``, shaded over ``[start − ½, end + ½]`` so each
    sample belongs to exactly one regime) or a dict with either
    ``start_idx``/``end_idx`` (same rule) or continuous ``start``/``end``.
    """
    get = (lambda k: reg.get(k)) if isinstance(reg, dict) else (lambda k: getattr(reg, k, None))
    name = get("name") or ""
    name = REGIME_LABELS.get(str(name), str(name))
    s_idx, e_idx = get("start_idx"), get("end_idx")
    if is_finite(s_idx) and is_finite(e_idx):
        if e_idx < s_idx:
            return None
        return float(s_idx) - 0.5, float(e_idx) + 0.5, name
    s, e = get("start"), get("end")
    if is_finite(s) and is_finite(e) and e >= s:
        return float(s), float(e), name
    return None


def export_convolution_regimes_svg(
    t_vals: Sequence[float],
    y_vals: Sequence[float],
    regimes: Sequence[Any],
    title: str = "Regímenes de Convolución y(t)",
    width: int = 500,
    height: int = 220,
) -> str:
    """Generate scalable vector SVG for convolution with shaded response regimes.

    Contract (SIG-GAP-02): labelled axes (``tick-x``/``tick-y``) containing
    all finite samples; the output is ``class="data-y"`` (gaps at
    non-finite samples); each well-formed regime (see
    :func:`regime_interval`) is one ``class="regime"`` rectangle clipped to
    the plot; malformed regimes are not drawn and are counted in a note
    instead of silently covering the whole axis.
    """
    ml, mr, mt, mb = 52, 20, 34, 28
    pw, ph = width - ml - mr, height - mt - mb
    t_ok = finite_values(t_vals)
    runs = finite_runs(t_vals, y_vals)
    if not t_ok or not runs:
        return svg_empty(width, height)

    ys = [y for r in runs for _, y in r]
    min_t, max_t = min(t_ok), max(t_ok)
    min_y = min(0.0, min(ys))
    max_y = max(1e-6, max(ys) * 1.15 if max(ys) > 0 else 1e-6)
    max_val = max(ys)
    intervals = [regime_interval(r) for r in regimes]
    bad = sum(1 for iv in intervals if iv is None)

    def sx(t: float) -> float:
        return ml + (t - min_t) / max(1e-12, max_t - min_t) * pw

    def sy(y: float) -> float:
        return mt + ph - (y - min_y) / (max_y - min_y) * ph

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" style="background:{_C.card}; font-family:sans-serif;">',
        svg_clip_def("conv-clip", ml, mt, pw, ph),
        f'<rect x="0.5" y="0.5" width="{width - 1.0:.1f}" height="{height - 1.0:.1f}" rx="6" fill="{_C.card}" stroke="{_C.hairline}"/>',
        f'<text x="12" y="22" fill="{_C.ink}" font-size="12" font-weight="bold">{svg_text(title)}</text>',
        f'<rect x="{width - 215}" y="8" width="205" height="18" rx="4" fill="{_C.ground}" stroke="{_C.hairline}"/>',
        f'<text x="{width - 112}" y="21" fill="{_C.accent}" font-size="8.5" font-weight="bold" text-anchor="middle">Regímenes: {len(intervals) - bad} | y_máx = {max_val:.3g}</text>',
        f'<rect x="{ml}" y="{mt}" width="{pw}" height="{ph}" fill="{_C.ground}" stroke="{_C.hairline}" stroke-width="1"/>',
    ]
    svg += svg_y_ticks(nice_ticks(min_y, max_y, 4), sy, ml, ml + pw, color=_C.secondary, grid_color=_C.hairline)
    svg += svg_x_ticks(nice_ticks(min_t, max_t, 5), sx, mt, mt + ph, color=_C.secondary, grid_color=_C.hairline)

    reg_colors = [_rgba("series0", 0.18), _rgba("success_ink", 0.18), _rgba("warning_ink", 0.18), _rgba("series2", 0.18)]
    svg.append('<g clip-path="url(#conv-clip)">')
    k = 0
    for iv in intervals:
        if iv is None:
            continue
        t_lo, t_hi, name = iv
        rx, rw = sx(t_lo), sx(t_hi) - sx(t_lo)
        svg.append(f'<rect class="regime" data-lo="{t_lo!r}" data-hi="{t_hi!r}" x="{rx:.1f}" y="{mt}" width="{rw:.1f}" height="{ph}" fill="{reg_colors[k % len(reg_colors)]}"/>')
        svg.append(f'<line x1="{rx:.1f}" y1="{mt}" x2="{rx:.1f}" y2="{mt + ph}" stroke="{_C.secondary}" stroke-dasharray="3,3"/>')
        cx_lbl = clamp(rx + rw / 2.0, ml + 30, ml + pw - 30)
        svg.append(f'<text x="{cx_lbl:.1f}" y="{mt + 14 + 10 * (k % 2):.1f}" fill="{_C.ink}" font-size="7.5" font-weight="bold" text-anchor="middle">{svg_text(name or f"Régimen {k + 1}")}</text>')
        k += 1
    for run in runs:
        if len(run) < 2:
            continue
        pairs = " ".join(f"{sx(t):.1f},{sy(y):.1f}" for t, y in run)
        svg.append(f'<polygon points="{sx(run[0][0]):.1f},{sy(min_y):.1f} {pairs} {sx(run[-1][0]):.1f},{sy(min_y):.1f}" fill="{_rgba("series0", 0.18)}"/>')
    svg += svg_polylines(runs, sx, sy, f'class="data-y" fill="none" stroke="{_C.accent}" stroke-width="2.2"')
    svg.append('</g>')
    if bad:
        svg.append(f'<text class="note" x="{ml}" y="{mt - 3}" fill="{_C.error_ink}" font-size="7.5">{bad} régimen(es) mal definidos omitidos</text>')
    svg.append("</svg>")
    return svg_portable("\n".join(svg))
