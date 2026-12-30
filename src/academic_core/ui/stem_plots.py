"""Widget de series discretas (stem) y su exportador SVG."""
from __future__ import annotations
from typing import List, Optional, Sequence, Tuple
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
from academic_core.ui.theme import current_tokens
from academic_core.ui.signals_plot_common import (
    _rgba, _tok, svg_text, is_finite, finite_runs, svg_polylines, svg_clip_def,
    nice_ticks, fmt_tick, svg_y_ticks, svg_x_ticks, svg_empty,
)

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
        self.status = ""
        self.setMinimumHeight(180)
        self.setAccessibleName(title)

    def set_status(self, status: str) -> None:
        """Generation parameters (fs, lengths, seed…) shown in the header,
        tooltip and accessible description, for reproducibility (§19, SIG-GAP-01)."""
        self.status = str(status)
        self.setToolTip(self.status)
        self.setAccessibleDescription(f"Gráfica de secuencias discretas. Parámetros: {self.status}." if self.status else "")
        self.update()

    def set_discrete_series(
        self,
        name: str,
        n_indices: Sequence[int],
        values: Sequence[float],
        color: Optional[QColor] = None,
        envelope_curve: Optional[Tuple[List[float], List[float]]] = None,
    ) -> None:
        """Set primary discrete sequence with optional continuous envelope."""
        # color=None: palette slot resolved at paint time (follows the theme).
        self.series = [(name, list(n_indices), list(values), color)]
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
        # Each added series gets the next palette slot (they all defaulted to
        # success_ink before, so overlaid series were indistinguishable).
        self.series.append((name, list(n_indices), list(values), color))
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

        ml, mr, mt, mb = 48, 20, (42 if self.status else 30), 26
        plot = QRectF(ml, mt, w - ml - mr, h - mt - mb)

        # Inner Plot Canvas (Double-Bezel Architecture)
        p.fillRect(plot, QColor(tk.field))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRoundedRect(plot, 4, 4)

        # Header Title
        p.setFont(QFont(p.font().family(), 9, QFont.Weight.Bold))
        p.setPen(QColor(tk.ink))
        p.drawText(QRectF(12, 8, w - 24, 18), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                   p.fontMetrics().elidedText(self.title, Qt.TextElideMode.ElideRight, int(w - 24)))
        if self.status:  # own line, full width (the seed must stay visible)
            avail = int(w - 24)
            st_font = QFont(p.font().family(), -1, QFont.Weight.Normal)
            for px in (9, 8, 7, 6):
                st_font.setPixelSize(px)
                p.setFont(st_font)
                if p.fontMetrics().horizontalAdvance(self.status) <= avail:
                    break
            p.setPen(QColor(tk.accent_text))
            p.drawText(QRectF(12, 25, w - 24, 14), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                       p.fontMetrics().elidedText(self.status, Qt.TextElideMode.ElideRight, avail))

        if not self.series:
            p.setPen(QColor(tk.secondary))
            p.drawText(plot, int(Qt.AlignmentFlag.AlignCenter), "Sin datos")
            return

        # Only finite (n, y) samples are drawn; the rest are announced.
        clean = [
            (name, [(n, y) for n, y in zip(ns, ys) if is_finite(n) and is_finite(y)],
             color if color is not None else _tok(f"series{idx % 6}"))
            for idx, (name, ns, ys, color) in enumerate(self.series)
        ]
        n_dropped = sum(min(len(ns), len(ys)) for _, ns, ys, _ in self.series) - sum(len(pts) for _, pts, _ in clean)
        all_ns = [int(n) for _, pts, _ in clean for n, _ in pts]
        all_ys = [y for _, pts, _ in clean for _, y in pts]
        if not all_ns:
            p.setPen(QColor(tk.secondary))
            p.drawText(plot, int(Qt.AlignmentFlag.AlignCenter), "Sin muestras finitas")
            return
        if n_dropped:
            p.setFont(QFont(p.font().family(), 7))
            p.setPen(QColor(tk.warning_ink))
            p.drawText(QRectF(plot.left() + 4, plot.top() + 2, plot.width() - 8, 12),
                       int(Qt.AlignmentFlag.AlignRight), f"{n_dropped} muestra(s) no finitas omitidas")

        min_n, max_n = min(all_ns), max(all_ns)
        span_n = max(1, max_n - min_n)
        min_y = min(0.0, min(all_ys))
        max_y = max(0.0, max(all_ys))
        pad_y = 0.075 * max(1e-6, max_y - min_y)   # symmetric: no marker on the frame
        min_y -= pad_y
        span_y = max(1e-6, max_y - min_y) + pad_y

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
        # Labels are exact values of the tick positions (the old ``:.1g``
        # labels rounded 3.5 to "4", mislabelling the tick).
        for y_t in nice_ticks(min_y, min_y + span_y, 5):
            y_pos = sy(y_t)
            if y_pos < plot.top() - 0.5 or y_pos > plot.bottom() + 0.5:
                continue
            p.drawLine(QPointF(plot.left() - 4, y_pos), QPointF(plot.left(), y_pos))
            p.drawText(QRectF(0, y_pos - 7, ml - 6, 14), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), fmt_tick(y_t))

        # Continuous envelope curve
        if self.envelope_curve:
            xs_env, ys_env = self.envelope_curve
            p.save()
            p.setClipRect(plot)
            p.setPen(QPen(_tok("error_ink", 160), 1.5, Qt.PenStyle.DashLine))
            for run in finite_runs(xs_env, ys_env):
                p.drawPolyline(QPolygonF([QPointF(sx(x), sy(y)) for x, y in run]))
            p.restore()

        # Stems
        for _, pts, color in clean:
            stem_pen = QPen(color, 1.8)
            head_brush = QBrush(color)
            p.setPen(stem_pen)
            for n, y in pts:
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

        # Legend whenever more than one series is overlaid.
        if len(clean) > 1:
            p.setFont(QFont(p.font().family(), 7))
            fm = p.fontMetrics()
            entries = [(str(name), color) for name, _, color in clean]
            lw = max(fm.horizontalAdvance(n) for n, _ in entries) + 30
            lh = 14 * len(entries) + 6
            lx, ly = plot.right() - lw - 6, plot.top() + 6
            p.setBrush(QBrush(QColor(tk.card)))
            p.setPen(QPen(QColor(tk.hairline), 0.8))
            p.drawRoundedRect(QRectF(lx, ly, lw, lh), 3.0, 3.0)
            for j, (nm, color) in enumerate(entries):
                yy = ly + 10 + 14 * j
                p.setPen(QPen(color, 1.8))
                p.drawLine(QPointF(lx + 6, yy), QPointF(lx + 18, yy))
                p.setBrush(QBrush(color))
                p.drawEllipse(QPointF(lx + 18, yy), 2.5, 2.5)
                p.setPen(QColor(tk.ink))
                p.drawText(QRectF(lx + 24, yy - 7, lw - 26, 14), int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft), nm)


def export_stem_svg(
    n_indices: Sequence[int],
    values: Sequence[float],
    title: str = "Señal Discreta x[n]",
    envelope_curve: Optional[Tuple[Sequence[float], Sequence[float]]] = None,
    width: int = 500,
    height: int = 250,
) -> str:
    """Generate scalable vector SVG for discrete stem plot.

    Contract (SIG-GAP-02): text is XML-escaped; samples with a non-finite
    index or value are omitted (counted in a visible note); the y axis has
    numeric labels (``class="tick-y"``) on the same linear map as the stems
    (``class="data-stem"`` circles, one per finite sample); x labels
    (``class="tick-x"``) are decimated to at most ~10 to stay legible; the
    envelope and the stems are clipped to the plot area.
    """
    ml, mr, mt, mb = 45, 20, 32, 28
    pw, ph = width - ml - mr, height - mt - mb
    pts = [(int(n), float(y)) for n, y in zip(n_indices, values) if is_finite(n) and is_finite(y)]
    if not pts:
        return svg_empty(width, height)
    dropped = min(len(n_indices), len(values)) - len(pts)

    ns = [n for n, _ in pts]
    ys = [y for _, y in pts]
    min_n, max_n = min(ns), max(ns)
    span_n = max(1, max_n - min_n)
    min_y = min(0.0, min(ys))
    max_y = max(0.0, max(ys))
    span_y = max(1e-6, max_y - min_y) * 1.15

    def sx(n: float) -> float:
        return ml + (n - min_n) / float(span_n) * pw

    def sy(y: float) -> float:
        return mt + ph - (y - min_y) / span_y * ph

    y0 = sy(0.0)
    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" style="background:{_C.card}; font-family:sans-serif;">',
        svg_clip_def("stem-clip", ml, mt, pw, ph),
        f'<rect x="0.5" y="0.5" width="{width - 1.0:.1f}" height="{height - 1.0:.1f}" rx="6" fill="{_C.card}" stroke="{_C.hairline}"/>',
        f'<text x="12" y="22" fill="{_C.ink}" font-size="12" font-weight="bold">{svg_text(title)}</text>',
        f'<rect x="{ml}" y="{mt}" width="{pw}" height="{ph}" fill="{_C.ground}" stroke="{_C.hairline}" stroke-width="1"/>',
    ]
    svg += svg_y_ticks(nice_ticks(min_y, max_y), sy, ml, ml + pw, color=_C.secondary, grid_color=_C.hairline)
    svg.append(f'<line x1="{ml}" y1="{y0:.1f}" x2="{ml + pw}" y2="{y0:.1f}" stroke="{_C.secondary}" stroke-width="1.2"/>')

    x_ticks = [t for t in nice_ticks(min_n, max_n, 8) if float(t).is_integer()] or [min_n, max_n]
    svg += svg_x_ticks(x_ticks, sx, mt, mt + ph, color=_C.secondary, grid_color=_C.hairline,
                       labels=[str(int(t)) for t in x_ticks], grid=False)

    svg.append('<g clip-path="url(#stem-clip)">')
    if envelope_curve:
        xs, yv = envelope_curve
        svg += svg_polylines(finite_runs(xs, yv), sx, sy,
                             f'fill="none" stroke="{_rgba("error_ink", 0.7)}" stroke-dasharray="3,3" stroke-width="1.5"')
    for n, y in pts:
        xn, yn = sx(n), sy(y)
        svg.append(f'<line x1="{xn:.1f}" y1="{y0:.1f}" x2="{xn:.1f}" y2="{yn:.1f}" stroke="{_C.accent}" stroke-width="1.8"/>')
        svg.append(f'<circle class="data-stem" cx="{xn:.1f}" cy="{yn:.1f}" r="4" fill="{_C.accent}" stroke="{_C.ground}" stroke-width="1"/>')
    svg.append('</g>')
    if dropped:
        svg.append(f'<text class="note" x="{ml + pw:.1f}" y="22" fill="{_C.error_ink}" font-size="8" text-anchor="end">{dropped} muestra(s) no finitas omitidas</text>')

    svg.append("</svg>")
    return svg_portable("\n".join(svg))
