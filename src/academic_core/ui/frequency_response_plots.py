"""Widget de respuesta en frecuencia y su exportador SVG."""
from __future__ import annotations
from typing import List, Optional, Sequence, Tuple
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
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


def _db_axis_range(values, floor: float = -120.0, top_min: float = 5.0):
    """(min_db, max_db, n_below): auto range with a floor; n_below counts clipped samples."""
    fin = finite_values(values)
    if not fin:
        return floor, top_min, 0
    max_db = max(top_min, max(fin) + 3.0)
    min_db = max(floor, min(fin) - 5.0)
    if max_db - min_db < 10.0:
        min_db = max_db - 10.0
    return min_db, max_db, sum(1 for v in fin if v < min_db)


def export_frequency_response_svg(
    freqs_F: Sequence[float],
    mag_db: Sequence[float],
    template_bounds: Optional[Tuple[float, float, float, float]] = None,
    title: str = "Respuesta en Frecuencia |H(F)|",
    width: int = 500,
    height: int = 250,
) -> str:
    """Generate scalable vector SVG for frequency response.

    Contract (SIG-GAP-02): dB axis auto-ranges with a −120 dB floor; samples
    below it are clipped by the plot area (not moved) and counted in a
    visible ``class="note"``; non-finite samples (e.g. −inf dB) break the
    trace (``class="data-mag"``); ``template_bounds = (Fp, Fa, Ap, Aa)``
    draws the passband ``[F_min, Fp]`` × ``[−Ap, 0]`` dB and stopband
    ``[Fa, F_max]`` × ``(−∞, −Aa]`` regions over the actual frequency span
    plus their tolerance lines (``class="tolerance"``).
    """
    ml, mr, mt, mb = 52, 20, 32, 28
    pw, ph = width - ml - mr, height - mt - mb
    f_ok = finite_values(freqs_F)
    runs = finite_runs(freqs_F, mag_db)
    if not f_ok or not runs:
        return svg_empty(width, height)

    min_F, max_F = min(f_ok), max(f_ok)
    rng = [y for r in runs for _, y in r]
    if template_bounds and all(is_finite(v) for v in template_bounds):
        rng += [-abs(float(template_bounds[2])), -abs(float(template_bounds[3]))]
    min_db, max_db, n_below = _db_axis_range(rng)

    def sx(F: float) -> float:
        return ml + (F - min_F) / max(1e-6, max_F - min_F) * pw

    def sy(db: float) -> float:
        return mt + ph - (db - min_db) / (max_db - min_db) * ph

    def sy_c(db: float) -> float:
        return sy(clamp(db, min_db, max_db))

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" style="background:{_C.card}; font-family:sans-serif;">',
        svg_clip_def("fr-clip", ml, mt, pw, ph),
        f'<rect x="0.5" y="0.5" width="{width - 1.0:.1f}" height="{height - 1.0:.1f}" rx="6" fill="{_C.card}" stroke="{_C.hairline}"/>',
        f'<text x="12" y="22" fill="{_C.ink}" font-size="12" font-weight="bold">{svg_text(title)}</text>',
        f'<rect x="{ml}" y="{mt}" width="{pw}" height="{ph}" fill="{_C.ground}" stroke="{_C.hairline}" stroke-width="1"/>',
    ]
    svg += svg_y_ticks(nice_ticks(min_db, max_db, 5), sy, ml, ml + pw, color=_C.secondary, grid_color=_C.hairline)
    svg += svg_x_ticks(nice_ticks(min_F, max_F, 5), sx, mt, mt + ph, color=_C.secondary, grid_color=_C.hairline)

    svg.append('<g clip-path="url(#fr-clip)">')
    if template_bounds and all(is_finite(v) for v in template_bounds):
        Fp, Fa, ap, aa = (float(v) for v in template_bounds)
        x_p0, x_p1 = sx(min_F), sx(clamp(Fp, min_F, max_F))
        x_a0, x_a1 = sx(clamp(Fa, min_F, max_F)), sx(max_F)
        svg.append(f'<rect class="template-pass" x="{x_p0:.1f}" y="{sy_c(0.0):.1f}" width="{max(0.0, x_p1 - x_p0):.1f}" height="{max(0.0, sy_c(-abs(ap)) - sy_c(0.0)):.1f}" fill="{_rgba("success_ink", 0.18)}"/>')
        svg.append(f'<rect class="template-stop" x="{x_a0:.1f}" y="{sy_c(-abs(aa)):.1f}" width="{max(0.0, x_a1 - x_a0):.1f}" height="{max(0.0, (mt + ph) - sy_c(-abs(aa))):.1f}" fill="{_rgba("error_ink", 0.18)}"/>')
        svg.append(f'<line class="tolerance" x1="{x_p0:.1f}" y1="{sy(-abs(ap)):.1f}" x2="{x_p1:.1f}" y2="{sy(-abs(ap)):.1f}" stroke="{_C.success_ink}" stroke-width="1" stroke-dasharray="4,2"/>')
        svg.append(f'<line class="tolerance" x1="{x_a0:.1f}" y1="{sy(-abs(aa)):.1f}" x2="{x_a1:.1f}" y2="{sy(-abs(aa)):.1f}" stroke="{_C.error_ink}" stroke-width="1" stroke-dasharray="4,2"/>')
        svg.append(f'<text x="{x_p1:.1f}" y="{sy_c(0.0) - 4:.1f}" fill="{_C.success_ink}" font-size="8" font-weight="bold" text-anchor="middle">Fp={Fp:.3g}</text>')
        svg.append(f'<text x="{x_a0:.1f}" y="{sy_c(-abs(aa)) - 4:.1f}" fill="{_C.error_ink}" font-size="8" font-weight="bold" text-anchor="middle">Fa={Fa:.3g}</text>')
    svg += svg_polylines(runs, sx, sy, f'class="data-mag" fill="none" stroke="{_C.accent}" stroke-width="2.2" stroke-linecap="round"')
    svg.append('</g>')
    if n_below:
        svg.append(f'<text class="note" x="{ml + pw:.1f}" y="22" fill="{_C.secondary}" font-size="8" text-anchor="end">{n_below} muestra(s) &lt; {min_db:.0f} dB fuera de escala</text>')
    svg.append("</svg>")
    return svg_portable("\n".join(svg))
