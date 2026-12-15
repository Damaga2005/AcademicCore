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
        for y_val, lbl in [(self.v_max, f"+{self.v_max:.1f}"), (0.0, "0"), (-self.v_max, f"-{self.v_max:.1f}")]:
            yp = sy_q(y_val)
            p.setPen(QPen(QColor(tk.hairline), 0.8, Qt.PenStyle.DotLine))
            p.drawLine(QPointF(plot_q.left(), yp), QPointF(plot_q.right(), yp))
            p.setPen(QColor(tk.secondary))
            p.drawText(QRectF(plot_q.left() - 48, yp - 7, 44, 14), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), lbl)

        # Diagonal y = x reference
        p.setPen(QPen(QColor(tk.secondary), 1, Qt.PenStyle.DashLine))
        p.drawLine(QPointF(sx(x_min), sy_q(x_min)), QPointF(sx(x_max), sy_q(x_max)))

        # Staircase steps on plot_q
        num_eval = 250
        pts_q = []
        for i in range(num_eval):
            x_val = x_min + i * (x_max - x_min) / (num_eval - 1)
            idx = round(x_val / delta) if self.mid_tread else math.floor(x_val / delta) + 0.5
            max_idx = (2.0 ** (self.num_bits - 1)) - (1 if self.mid_tread else 0)
            idx = max(-2.0 ** (self.num_bits - 1), min(max_idx, idx))
            y_q = idx * delta
            pts_q.append(QPointF(sx(x_val), sy_q(y_q)))

        p.setPen(QPen(_tok("series0"), 2))
        p.drawPolyline(QPolygonF(pts_q))

        # Y-axis ticks for plot_e (+Delta/2, 0, -Delta/2)
        for e_val, lbl in [(delta / 2.0, "+Δ/2"), (0.0, "0"), (-delta / 2.0, "-Δ/2")]:
            yp = sy_e(e_val)
            p.setPen(QPen(QColor(tk.hairline), 0.8, Qt.PenStyle.DotLine))
            p.drawLine(QPointF(plot_e.left(), yp), QPointF(plot_e.right(), yp))
            p.setPen(QColor(tk.secondary))
            p.drawText(QRectF(plot_e.left() - 48, yp - 7, 44, 14), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), lbl)

        # Sawtooth error on plot_e
        pts_e = []
        for i in range(num_eval):
            x_val = x_min + i * (x_max - x_min) / (num_eval - 1)
            idx = round(x_val / delta) if self.mid_tread else math.floor(x_val / delta) + 0.5
            max_idx = (2.0 ** (self.num_bits - 1)) - (1 if self.mid_tread else 0)
            idx = max(-2.0 ** (self.num_bits - 1), min(max_idx, idx))
            y_q = idx * delta
            err = y_q - x_val
            pts_e.append(QPointF(sx(x_val), sy_e(err)))

        p.setPen(QPen(_tok("error_ink"), 1.8))
        p.drawPolyline(QPolygonF(pts_e))

        # X-axis ticks below plot_e (-Vmax, -Vmax/2, 0, +Vmax/2, +Vmax)
        for x_val in [-self.v_max, -self.v_max / 2.0, 0.0, self.v_max / 2.0, self.v_max]:
            xp = sx(x_val)
            p.setPen(QPen(QColor(tk.hairline), 0.8, Qt.PenStyle.DotLine))
            p.drawLine(QPointF(xp, plot_q.top()), QPointF(xp, plot_q.bottom()))
            p.drawLine(QPointF(xp, plot_e.top()), QPointF(xp, plot_e.bottom()))
            p.setPen(QColor(tk.secondary))
            p.drawText(QRectF(xp - 20, plot_e.bottom() + 4, 40, 16), int(Qt.AlignmentFlag.AlignCenter), f"{x_val:.2g}")


def export_quantization_svg(
    num_bits: int,
    v_max: float = 1.0,
    title: str = "Cuantización Uniforme y Error",
    width: int = 500,
    height: int = 300,
) -> str:
    """Generate scalable vector SVG for ADC uniform quantization staircase."""
    ml, mr, mt, mb = 52, 20, 34, 28
    pw = width - ml - mr
    h_total = height - mt - mb
    gap = 12.0
    ph_sub = (h_total - gap) / 2.0
    delta = (2.0 * v_max) / (2.0 ** num_bits)
    x_min, x_max = -1.25 * v_max, 1.25 * v_max
    sqnr_db = 6.02 * num_bits + 1.76

    def sx(x: float) -> float:
        return ml + (x - x_min) / (x_max - x_min) * pw

    def sy_q(y: float) -> float:
        return mt + ph_sub - (y - x_min) / (x_max - x_min) * ph_sub

    def sy_e(e: float) -> float:
        e_lim = delta * 1.4
        return (mt + ph_sub + gap + ph_sub) - (e + e_lim) / (2.0 * e_lim) * ph_sub

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}f" style="background:{_C.card}; font-family:sans-serif;">',
        f'<rect x="0.5" y="0.5" width="{width - 1.0:.1f}" height="{height - 1.0:.1f}f" rx="6" fill="{_C.card}" stroke="{_C.hairline}"/>',
        f'<text x="12" y="22" fill="{_C.ink}" font-size="12" font-weight="bold">{title}</text>',
        f'<rect x="{width - 250}f" y="8" width="240" height="18" rx="4" fill="{_C.ground}" stroke="{_C.hairline}"/>',
        f'<text x="{width - 130}f" y="21" fill="{_C.accent}" font-size="8.5" font-weight="bold" text-anchor="middle">B={num_bits} bits | Δ={delta:.3f}V | SQNR≈{sqnr_db:.1f} dB</text>',
        f'<rect x="{ml}" y="{mt}" width="{pw}" height="{ph_sub}f" fill="{_C.ground}" stroke="{_C.hairline}" stroke-width="1"/>',
        f'<rect x="{ml}" y="{mt + ph_sub + gap}" width="{pw}" height="{ph_sub}f" fill="{_C.ground}" stroke="{_C.hairline}" stroke-width="1"/>',
        f'<text x="{ml + 6}" y="{mt + 14}f" fill="{_C.accent}" font-size="8" font-weight="bold">Q(x) [Escalón ADC]</text>',
        f'<text x="{ml + 6}" y="{mt + ph_sub + gap + 14}f" fill="{_C.error_ink}" font-size="8" font-weight="bold">e(x) = Q(x) - x [Error]</text>',
    ]

    # Y-axis ticks for Q(x)
    for y_val, lbl in [(v_max, f"+{v_max:.1f}"), (0.0, "0"), (-v_max, f"-{v_max:.1f}")]:
        yp = sy_q(y_val)
        svg.append(f'<line x1="{ml}" y1="{yp:.1f}" x2="{ml + pw}" y2="{yp:.1f}f" stroke="{_C.hairline}" stroke-dasharray="2,2" stroke-width="0.8"/>')
        svg.append(f'<text x="{ml - 6}" y="{yp + 3:.1f}f" fill="{_C.secondary}" font-size="8" text-anchor="end">{lbl}</text>')

    # Y-axis ticks for e(x)
    for e_val, lbl in [(delta / 2.0, "+Δ/2"), (0.0, "0"), (-delta / 2.0, "-Δ/2")]:
        yp = sy_e(e_val)
        svg.append(f'<line x1="{ml}" y1="{yp:.1f}" x2="{ml + pw}" y2="{yp:.1f}f" stroke="{_C.hairline}" stroke-dasharray="2,2" stroke-width="0.8"/>')
        svg.append(f'<text x="{ml - 6}" y="{yp + 3:.1f}f" fill="{_C.secondary}" font-size="8" text-anchor="end">{lbl}</text>')

    # Diagonal y = x reference
    svg.append(f'<line x1="{sx(x_min):.1f}" y1="{sy_q(x_min):.1f}" x2="{sx(x_max):.1f}" y2="{sy_q(x_max):.1f}f" stroke="{_C.secondary}" stroke-dasharray="3,3"/>')

    pts_q = []
    pts_e = []
    for i in range(120):
        x = x_min + i * (x_max - x_min) / 119.0
        idx = max(-2 ** (num_bits - 1), min(2 ** (num_bits - 1) - 1, round(x / delta)))
        y_q = idx * delta
        pts_q.append(f"{sx(x):.1f},{sy_q(y_q):.1f}")
        pts_e.append(f"{sx(x):.1f},{sy_e(y_q - x):.1f}")

    svg.append(f'<polyline points="{" ".join(pts_q)}f" fill="none" stroke="{_C.accent}" stroke-width="2"/>')
    svg.append(f'<polyline points="{" ".join(pts_e)}f" fill="none" stroke="{_C.error_ink}" stroke-width="1.8"/>')

    svg.append("</svg>")
    return "\n".join(svg)


