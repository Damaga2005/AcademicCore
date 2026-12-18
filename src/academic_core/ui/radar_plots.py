"""Widget de correlacion radar y su exportador SVG."""
from __future__ import annotations
from typing import List, Optional, Sequence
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

        finite_pairs = [
            (t, c) for t, c in zip(self.tau_samples, self.corr_values)
            if is_finite(t) and is_finite(c)
        ]
        if not finite_pairs:
            p.setPen(QColor(tk.secondary))
            p.drawText(plot, int(Qt.AlignmentFlag.AlignCenter), "Sin datos finitos de correlación")
            return
        thr_ok = self.threshold is not None and is_finite(self.threshold)
        ts = [t for t, _ in finite_pairs]
        cs = [c for _, c in finite_pairs]
        min_t, max_t = min(ts), max(ts)
        span_vals = cs + ([float(self.threshold)] if thr_ok else [])
        min_c = min(0.0, min(span_vals))
        max_c = max(1e-6, max(span_vals) * 1.15)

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

        peak_val = None
        if self.peak_delay is not None and self.peak_delay in ts:
            peak_val = cs[ts.index(self.peak_delay)]

        if peak_val is None:
            p.setPen(QColor(tk.secondary))
            p.drawText(badge_rect, int(Qt.AlignmentFlag.AlignCenter), "Sin pico definido")
        elif thr_ok:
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
        for t_val in range(int(min_t), int(max_t) + 1, int(step_t)):
            xp = sx(t_val)
            p.setPen(QPen(QColor(tk.hairline), 0.8, Qt.PenStyle.DotLine))
            p.drawLine(QPointF(xp, plot.top()), QPointF(xp, plot.bottom()))
            p.setPen(QColor(tk.secondary))
            p.drawText(QRectF(xp - 20, plot.bottom() + 4, 40, 16), int(Qt.AlignmentFlag.AlignCenter), f"{t_val}")

        # Fill under correlation curve
        p.save()
        p.setClipRect(plot)
        pts = [QPointF(sx(t), sy(c)) for t, c in finite_pairs]
        fill_poly = [QPointF(plot.left(), sy(min_c))] + pts + [QPointF(plot.right(), sy(min_c))]
        p.setBrush(QBrush(_tok("success_ink", 25)))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawPolygon(QPolygonF(fill_poly))

        # Correlation curve
        p.setPen(QPen(_tok("success_ink"), 2.0))
        p.drawPolyline(QPolygonF(pts))

        # Detection Threshold Line with label
        if thr_ok:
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
        if peak_val is not None:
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
        p.restore()


def export_radar_correlation_svg(
    tau_samples: Sequence[int],
    corr_values: Sequence[float],
    peak_delay: Optional[int] = None,
    threshold: Optional[float] = None,
    title: str = "Correlación Cruzada Radar r_xy[τ]",
    width: int = 500,
    height: int = 250,
) -> str:
    """Generate scalable vector SVG for radar cross-correlation and peak detection.

    Contract (SIG-GAP-02): labelled lag (``tick-x``) and correlation
    (``tick-y``) axes whose range includes the data and the threshold; the
    correlation is ``class="data-corr"`` (gaps at non-finite samples); the
    peak marker (``class="peak"``) is drawn only when ``peak_delay`` is one
    of the given lags, at its actual correlation value; the detection badge
    compares that value with the threshold and says "sin pico" otherwise.
    """
    ml, mr, mt, mb = 52, 20, 34, 28
    pw, ph = width - ml - mr, height - mt - mb
    t_ok = finite_values(tau_samples)
    runs = finite_runs(tau_samples, corr_values)
    if not t_ok or not runs:
        return svg_empty(width, height)

    min_t, max_t = min(t_ok), max(t_ok)
    c_vals = [c for r in runs for _, c in r]
    thr = float(threshold) if is_finite(threshold) else None
    rng = c_vals + ([thr] if thr is not None else [])
    min_c = min(0.0, min(rng))
    max_c = max(1e-6, max(rng) * 1.15 if max(rng) > 0 else 1e-6)

    def sx(t: float) -> float:
        return ml + (t - min_t) / max(1e-12, max_t - min_t) * pw

    def sy(c: float) -> float:
        return mt + ph - (c - min_c) / (max_c - min_c) * ph

    peak_val = None
    if peak_delay is not None:
        for t, c in zip(tau_samples, corr_values):
            if is_finite(t) and is_finite(c) and t == peak_delay:
                peak_val = float(c)
                break

    if peak_val is None:
        det_txt, det_col = "Sin pico definido", f"{_C.secondary}"
    elif thr is not None:
        det_txt = f"Detección: τ = {peak_delay}" if peak_val >= thr else "Alerta: Señal Bajo Umbral"
        det_col = f"{_C.success_ink}" if peak_val >= thr else f"{_C.warning_ink}"
    else:
        det_txt, det_col = f"Pico: τ = {peak_delay}", f"{_C.accent}"

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" style="background:{_C.card}; font-family:sans-serif;">',
        svg_clip_def("radar-clip", ml, mt, pw, ph),
        f'<rect x="0.5" y="0.5" width="{width - 1.0:.1f}" height="{height - 1.0:.1f}" rx="6" fill="{_C.card}" stroke="{_C.hairline}"/>',
        f'<text x="12" y="22" fill="{_C.ink}" font-size="12" font-weight="bold">{svg_text(title)}</text>',
        f'<rect x="{width - 225}" y="8" width="215" height="18" rx="4" fill="{_C.ground}" stroke="{_C.hairline}"/>',
        f'<text class="status" x="{width - 117}" y="21" fill="{det_col}" font-size="8.5" font-weight="bold" text-anchor="middle">{svg_text(det_txt)}</text>',
        f'<rect x="{ml}" y="{mt}" width="{pw}" height="{ph}" fill="{_C.ground}" stroke="{_C.hairline}" stroke-width="1"/>',
    ]
    svg += svg_y_ticks(nice_ticks(min_c, max_c, 4), sy, ml, ml + pw, color=_C.secondary, grid_color=_C.hairline)
    x_ticks = [t for t in nice_ticks(min_t, max_t, 6) if float(t).is_integer()] or [min_t, max_t]
    svg += svg_x_ticks(x_ticks, sx, mt, mt + ph, color=_C.secondary, grid_color=_C.hairline,
                       labels=[str(int(t)) for t in x_ticks])

    svg.append('<g clip-path="url(#radar-clip)">')
    for run in runs:
        if len(run) < 2:
            continue
        pairs = " ".join(f"{sx(t):.1f},{sy(c):.1f}" for t, c in run)
        svg.append(f'<polygon points="{sx(run[0][0]):.1f},{sy(min_c):.1f} {pairs} {sx(run[-1][0]):.1f},{sy(min_c):.1f}" fill="{_rgba("success_ink", 0.2)}"/>')
    svg += svg_polylines(runs, sx, sy, f'class="data-corr" fill="none" stroke="{_C.success_ink}" stroke-width="2"')
    if thr is not None:
        y_th = sy(thr)
        svg.append(f'<line class="threshold" x1="{ml}" y1="{y_th:.1f}" x2="{ml + pw}" y2="{y_th:.1f}" stroke="{_C.warning_ink}" stroke-dasharray="4,4" stroke-width="1.5"/>')
        y_lbl = clamp(y_th - 16, mt + 1, mt + ph - 15)
        svg.append(f'<rect x="{ml + pw - 105}" y="{y_lbl:.1f}" width="100" height="14" fill="{_C.card}" stroke="{_C.warning_ink}" rx="2"/>')
        svg.append(f'<text x="{ml + pw - 55}" y="{y_lbl + 11:.1f}" fill="{_C.warning_ink}" font-size="7.5" font-weight="bold" text-anchor="middle">Umbral = {thr:.3g}</text>')
    if peak_val is not None:
        px, py = sx(peak_delay), sy(peak_val)
        svg.append(f'<line x1="{px:.1f}" y1="{mt + ph}" x2="{px:.1f}" y2="{py:.1f}" stroke="{_C.error_ink}" stroke-dasharray="3,3" stroke-width="1.5"/>')
        svg.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="7" fill="{_rgba("error_ink", 0.3)}" stroke="{_C.error_ink}" stroke-width="1"/>')
        svg.append(f'<circle class="peak" cx="{px:.1f}" cy="{py:.1f}" r="4" fill="{_C.error_ink}"/>')
        tag_x = min(ml + pw - 135, max(ml, px + 8))
        tag_y = clamp(py - 18, mt + 1, mt + ph - 17)
        svg.append(f'<rect x="{tag_x:.1f}" y="{tag_y:.1f}" width="130" height="16" fill="{_rgba("error_ink", 0.9)}" rx="3"/>')
        svg.append(f'<text x="{tag_x + 65:.1f}" y="{tag_y + 12:.1f}" fill="{_C.accent_ink}" font-size="8" font-weight="bold" text-anchor="middle">Objetivo: τ = {peak_delay} (r={peak_val:.3g})</text>')
    svg.append('</g>')

    svg.append("</svg>")
    return svg_portable("\n".join(svg))
