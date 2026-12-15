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
from academic_core.ui.theme import current_tokens
from academic_core.ui.signals_plot_common import _rgba, _tok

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


