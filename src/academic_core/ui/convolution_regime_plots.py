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


