"""Widget de Bode (magnitud/fase y retardo de grupo) y su exportador SVG."""
from __future__ import annotations
import math
from typing import List, Optional, Sequence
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
from academic_core.ui.signals_plot_common import _tok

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
        gd_fin = finite_values(self.group_delay_samples or [])
        if self.show_group_delay and gd_fin:
            # NaN = undefined delay (zero/pole on the unit circle): gap in the curve
            min_gd = min(0.0, min(gd_fin) - 0.5)
            max_gd = max(4.0, max(gd_fin) + 0.5)
            span_gd = max(1.0, max_gd - min_gd)

            def sy_gd(g: float) -> float:
                return plot_pha.bottom() - (g - min_gd) / span_gd * plot_pha.height()

            # Zero delay line
            y_zero_gd = sy_gd(0.0)
            if plot_pha.top() <= y_zero_gd <= plot_pha.bottom():
                p.setPen(QPen(QColor(tk.hairline), 1, Qt.PenStyle.DashLine))
                p.drawLine(QPointF(plot_pha.left(), y_zero_gd), QPointF(plot_pha.right(), y_zero_gd))

            p.setPen(QPen(_tok("success_ink"), 1.8))
            for run in finite_runs(self.freqs, self.group_delay_samples):
                if len(run) >= 2:
                    p.drawPolyline(QPolygonF([QPointF(sx(f), sy_gd(g)) for f, g in run]))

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
                    lbl = f"10^{dec}"  # same format as the exporter (decade 0 = "10^0")
                    p.drawText(QRectF(xp - 20, plot_pha.bottom() + 4, 40, 16), int(Qt.AlignmentFlag.AlignCenter), lbl)
        else:
            for f_val in nice_ticks(min_f, min_f + span_f, 6):
                if not (min_f - 1e-9 * span_f <= f_val <= min_f + span_f * (1 + 1e-9)):
                    continue
                xp = sx(f_val)
                p.setPen(QPen(QColor(tk.hairline), 0.8, Qt.PenStyle.DotLine))
                p.drawLine(QPointF(xp, plot_mag.top()), QPointF(xp, plot_mag.bottom()))
                p.drawLine(QPointF(xp, plot_pha.top()), QPointF(xp, plot_pha.bottom()))
                p.setPen(QColor(tk.secondary))
                p.drawText(QRectF(xp - 30, plot_pha.bottom() + 4, 60, 16), int(Qt.AlignmentFlag.AlignCenter), fmt_tick(f_val))


def export_bode_svg(
    freqs: Sequence[float],
    mag_db: Sequence[float],
    phase_deg: Sequence[float],
    title: str = "Diagrama de Bode",
    width: int = 500,
    height: int = 300,
) -> str:
    """Generate scalable vector SVG for stacked Bode plot (Mag & Phase).

    Contract (SIG-GAP-02): frequency axis is logarithmic when all
    frequencies are > 0 and span ≥ 8× (decade labels ``10^k``), linear
    otherwise; both axes carry numeric labels (``tick-x``, ``tick-mag``,
    ``tick-pha``) on the same maps as the traces (``data-mag`` /
    ``data-pha`` polylines); the phase range adapts to the data in 90°
    multiples (unwrapped phase stays visible); non-finite samples break the
    trace; both traces are clipped to their panels.
    """
    ml, mr, mt, mb = 55, 20, 32, 28
    pw = width - ml - mr
    ph_sub = (height - mt - mb) / 2.0 - 6
    f_ok = [f for f in freqs if is_finite(f)]
    mag_runs = finite_runs(freqs, mag_db)
    if not f_ok or not mag_runs:
        return svg_empty(width, height)

    min_f, max_f = min(f_ok), max(f_ok)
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

    mags = [y for run in mag_runs for _, y in run]
    min_db, max_db = min(mags) - 3.0, max(mags) + 3.0
    span_db = max(1.0, max_db - min_db)
    mag_top = mt
    pha_top = mt + ph_sub + 12

    def sy_mag(db: float) -> float:
        return mag_top + ph_sub - (db - min_db) / span_db * ph_sub

    pha_runs = finite_runs(freqs, phase_deg)
    phases = [y for run in pha_runs for _, y in run]
    if phases:
        min_deg = math.floor(min(phases) / 90.0) * 90.0
        max_deg = math.ceil(max(phases) / 90.0) * 90.0
        if max_deg - min_deg < 90.0:
            max_deg = min_deg + 90.0
    else:
        min_deg, max_deg = -180.0, 180.0
    span_deg = max_deg - min_deg

    def sy_pha(deg: float) -> float:
        return pha_top + ph_sub - (deg - min_deg) / span_deg * ph_sub

    step_deg = 45.0 if span_deg <= 180.0 else 90.0 if span_deg <= 540.0 else 180.0
    pha_ticks = [min_deg + k * step_deg for k in range(int(round(span_deg / step_deg)) + 1)]

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" style="background:{_C.card}; font-family:sans-serif;">',
        svg_clip_def("bode-mag-clip", ml, mag_top, pw, ph_sub),
        svg_clip_def("bode-pha-clip", ml, pha_top, pw, ph_sub),
        f'<rect x="0.5" y="0.5" width="{width - 1.0:.1f}" height="{height - 1.0:.1f}" rx="6" fill="{_C.card}" stroke="{_C.hairline}"/>',
        f'<text x="12" y="22" fill="{_C.ink}" font-size="12" font-weight="bold">{svg_text(title)}</text>',
        f'<rect x="{ml}" y="{mag_top}" width="{pw}" height="{ph_sub}" fill="{_C.ground}" stroke="{_C.hairline}" stroke-width="1"/>',
        f'<rect x="{ml}" y="{pha_top}" width="{pw}" height="{ph_sub}" fill="{_C.ground}" stroke="{_C.hairline}" stroke-width="1"/>',
        f'<text x="{ml + 6}" y="{mt + 14}" fill="{_C.accent}" font-size="8" font-weight="bold">|H(f)| [dB]</text>',
        f'<text x="{ml + 6}" y="{pha_top + 14}" fill="{_C.success_ink}" font-size="8" font-weight="bold">∠H(f) [°]</text>',
    ]
    svg += svg_y_ticks(nice_ticks(min_db, max_db, 4), sy_mag, ml, ml + pw, axis="mag",
                       color=_C.secondary, grid_color=_C.hairline)
    svg += svg_y_ticks(pha_ticks, sy_pha, ml, ml + pw, axis="pha",
                       color=_C.secondary, grid_color=_C.hairline)

    if is_log_f:
        decs = [d for d in range(math.floor(log_min_f), math.ceil(log_max_f) + 1)
                if min_f <= 10.0 ** d <= max_f * (1 + 1e-12)]
        x_vals = [10.0 ** d for d in decs]
        x_lbls = [f"10^{d}" for d in decs]
    else:
        x_vals = nice_ticks(min_f, max_f, 6)
        x_lbls = None
    for xv in x_vals:
        xp = sx(xv)
        svg.append(f'<line x1="{xp:.1f}" y1="{mag_top}" x2="{xp:.1f}" y2="{mag_top + ph_sub:.1f}" stroke="{_C.hairline}" stroke-dasharray="2,2" stroke-width="0.8"/>')
    svg += svg_x_ticks(x_vals, sx, pha_top, pha_top + ph_sub, color=_C.secondary,
                       grid_color=_C.hairline, labels=x_lbls)

    svg.append('<g clip-path="url(#bode-mag-clip)">')
    svg += svg_polylines(mag_runs, sx, sy_mag, f'class="data-mag" fill="none" stroke="{_C.accent}" stroke-width="2"')
    svg.append('</g><g clip-path="url(#bode-pha-clip)">')
    svg += svg_polylines(pha_runs, sx, sy_pha, f'class="data-pha" fill="none" stroke="{_C.success_ink}" stroke-width="1.8"')
    svg.append('</g>')

    svg.append("</svg>")
    return svg_portable("\n".join(svg))
