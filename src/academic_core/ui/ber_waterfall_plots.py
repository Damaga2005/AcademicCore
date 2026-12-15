"""Widget de cascada BER con punto de trabajo y su exportador SVG."""
from __future__ import annotations
import math
from typing import Any, Dict, List, Optional, Sequence, Tuple
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QPainter,
    QPainterPath,
    QPen,
    QPolygonF,
)
from PySide6.QtWidgets import QWidget
from academic_core.ui.theme import live as _C
from academic_core.ui.theme import current_tokens

# ---------------------------------------------------------------------------
# 14. BERWaterfallPlotWidget (TRS: Logarithmic BER Waterfall Curves)
# ---------------------------------------------------------------------------

class BERWaterfallPlotWidget(QWidget):
    """Corbes de Cascada de BER en escala semilogarítmica vs Eb/N0 amb el límit de Shannon."""

    def __init__(self, title: str = "Curvas de Cascada BER (Waterfall)", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.title = title
        self.curves: Dict[str, Tuple[List[float], List[float], QColor]] = {}
        self.active_eb_n0: Optional[float] = None
        self.active_modulation: Optional[str] = None
        self.min_ebn0: float = -2.0
        self.max_ebn0: float = 16.0
        self.min_log_ber: float = -8.0  # 10^-8
        self.max_log_ber: float = 0.0   # 10^0
        self.monte_carlo_points: List[Tuple[float, float, float, float, str, QColor]] = []
        self.setMinimumHeight(240)
        self.setAccessibleName(title)

    def set_curve(self, name: str, ebn0_vals: Sequence[float], ber_vals: Sequence[float], color: QColor) -> None:
        """Add or update a BER curve."""
        self.curves[name] = (list(ebn0_vals), list(ber_vals), color)
        self.update()

    def set_active_operating_point(self, modulation: str, eb_n0_db: float) -> None:
        """Highlight current operating point."""
        self.active_modulation = modulation
        self.active_eb_n0 = eb_n0_db
        self.update()

    def add_monte_carlo_point(
        self,
        eb_n0_db: float,
        ber_emp: float,
        ci_low: float,
        ci_high: float,
        label: str,
        color: QColor,
    ) -> None:
        """Add an empirical Monte Carlo measurement with Wilson score 95% confidence intervals."""
        self.monte_carlo_points.append((eb_n0_db, ber_emp, ci_low, ci_high, label, color))
        self.update()

    def clear_monte_carlo_points(self) -> None:
        """Clear all empirical Monte Carlo points."""
        self.monte_carlo_points.clear()
        self.update()

    def paintEvent(self, event: Any) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        tk = current_tokens()

        w_full, h_full = self.width(), self.height()
        # Double-bezel outer card framing
        p.fillRect(QRectF(0, 0, w_full, h_full), QColor(tk.card))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(0.5, 0.5, w_full - 1.0, h_full - 1.0), 6.0, 6.0)

        # Header Title
        p.setFont(QFont(p.font().family(), 9, QFont.Weight.Bold))
        p.setPen(QColor(tk.ink))
        p.drawText(QRectF(12, 6, w_full - 24, 22), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), self.title)

        # Active operating point pill badge at top right
        if self.active_eb_n0 is not None and self.active_modulation:
            p.setFont(QFont(p.font().family(), 7.5, QFont.Weight.Bold))
            badge_text = f"Punto: {self.active_modulation} @ {self.active_eb_n0:.1f} dB"
            bw = 180.0
            badge_rect = QRectF(w_full - bw - 12, 6, bw, 20)
            p.setBrush(QBrush(QColor(tk.field)))
            p.setPen(QPen(QColor(tk.hairline), 1))
            p.drawRoundedRect(badge_rect, 4.0, 4.0)
            p.setPen(QColor(tk.accent))
            p.drawText(badge_rect, int(Qt.AlignmentFlag.AlignCenter), badge_text)

        ml, mr, mt, mb = 56, 25, 34, 32
        pw = max(10, w_full - ml - mr)
        ph = max(10, h_full - mt - mb)
        plot_rect = QRectF(ml, mt, pw, ph)

        p.fillRect(plot_rect, QBrush(QColor(tk.field)))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRect(plot_rect)

        def sx(ebn0: float) -> float:
            return ml + (ebn0 - self.min_ebn0) / (self.max_ebn0 - self.min_ebn0) * pw

        def sy(ber: float) -> float:
            safe_ber = max(1e-12, min(1.0, ber))
            log_b = math.log10(safe_ber)
            norm = (log_b - self.min_log_ber) / (self.max_log_ber - self.min_log_ber)
            return mt + ph - norm * ph

        # Logarithmic grid lines (10^0 to 10^-8)
        p.setFont(QFont(p.font().family(), 7))
        for exp in range(int(self.min_log_ber), int(self.max_log_ber) + 1):
            y_pos = mt + ph - (exp - self.min_log_ber) / (self.max_log_ber - self.min_log_ber) * ph
            p.setPen(QPen(QColor(tk.hairline), 0.8, Qt.PenStyle.DotLine))
            p.drawLine(QPointF(ml, y_pos), QPointF(ml + pw, y_pos))
            p.setPen(QColor(tk.secondary))
            lbl = f"10^{exp}" if exp != 0 else "1.0"
            p.drawText(QRectF(ml - 48, y_pos - 7, 44, 14), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), lbl)

        # X-axis ticks
        for e_tick in range(int(self.min_ebn0), int(self.max_ebn0) + 1, 2):
            x_pos = sx(float(e_tick))
            p.setPen(QPen(QColor(tk.hairline), 0.8, Qt.PenStyle.DotLine))
            p.drawLine(QPointF(x_pos, mt), QPointF(x_pos, mt + ph))
            p.setPen(QColor(tk.secondary))
            p.drawText(QRectF(x_pos - 15, mt + ph + 4, 30, 14), int(Qt.AlignmentFlag.AlignCenter), f"{e_tick}")

        # Axis unit label below X-axis
        p.setFont(QFont(p.font().family(), 7, QFont.Weight.Bold))
        p.setPen(QColor(tk.secondary))
        p.drawText(QRectF(ml, mt + ph + 16, pw, 14), int(Qt.AlignmentFlag.AlignCenter), "Eb / N0 [dB]")

        # Shannon Capacity Limit Line at -1.59 dB
        shannon_x = sx(-1.59)
        if plot_rect.left() <= shannon_x <= plot_rect.right():
            p.setPen(QPen(QColor(tk.error_ink), 1.5, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(shannon_x, mt), QPointF(shannon_x, mt + ph))
            p.setFont(QFont(p.font().family(), 7, QFont.Weight.Bold))
            p.setPen(QColor(tk.error_ink))
            p.drawText(QRectF(shannon_x + 3, mt + 4, 95, 14), int(Qt.AlignmentFlag.AlignLeft), "Shannon -1.59 dB")

        # Service threshold guidelines: 10^-3 (Voice) and 10^-6 (Data)
        for th_val, th_name in [(1e-3, "Voz (10⁻³)"), (1e-6, "Datos (10⁻⁶)")]:
            y_th = sy(th_val)
            p.setPen(QPen(QColor(tk.warning_ink), 1.0, Qt.PenStyle.DashDotLine))
            p.drawLine(QPointF(ml, y_th), QPointF(ml + pw, y_th))
            p.setFont(QFont(p.font().family(), 6.5, QFont.Weight.Bold))
            p.setPen(QColor(tk.warning_ink))
            p.drawText(QRectF(ml + pw - 80, y_th - 14, 75, 12), int(Qt.AlignmentFlag.AlignRight), th_name)

        # Draw BER Curves
        for name, (eb_vals, ber_vals, col) in self.curves.items():
            path = QPainterPath()
            first = True
            for e, b in zip(eb_vals, ber_vals):
                if e < self.min_ebn0 or e > self.max_ebn0:
                    continue
                pt = QPointF(sx(e), sy(b))
                if first:
                    path.moveTo(pt)
                    first = False
                else:
                    path.lineTo(pt)
            is_active = (self.active_modulation is not None and self.active_modulation.upper() in name.upper())
            pen_w = 2.4 if is_active else 1.6
            p.setPen(QPen(col, pen_w))
            p.drawPath(path)

        # Highlight Active Operating Point with glowing halo
        if self.active_eb_n0 is not None and self.active_modulation:
            for name, (eb_vals, ber_vals, col) in self.curves.items():
                if self.active_modulation.upper() in name.upper():
                    closest_idx = min(range(len(eb_vals)), key=lambda k: abs(eb_vals[k] - self.active_eb_n0))
                    pt_x = sx(eb_vals[closest_idx])
                    pt_y = sy(ber_vals[closest_idx])
                    # Halo
                    halo_col = QColor(col)
                    halo_col.setAlpha(45)
                    p.setBrush(QBrush(halo_col))
                    p.setPen(QPen(col, 1.2))
                    p.drawEllipse(QPointF(pt_x, pt_y), 8.0, 8.0)
                    # Core dot
                    p.setBrush(QBrush(col))
                    p.setPen(QPen(QColor(tk.card), 1.8))
                    p.drawEllipse(QPointF(pt_x, pt_y), 4.5, 4.5)
                    break

        # Draw Empirical Monte Carlo Points with Wilson Score Confidence Intervals
        for eb_val, ber_val, ci_low, ci_high, lbl, col in self.monte_carlo_points:
            if eb_val < self.min_ebn0 or eb_val > self.max_ebn0:
                continue
            xp = sx(eb_val)
            yp = sy(ber_val)
            y_low = sy(max(1e-12, ci_low))
            y_high = sy(max(1e-12, ci_high))

            # Error bar line
            p.setPen(QPen(col, 1.6))
            p.drawLine(QPointF(xp, y_low), QPointF(xp, y_high))
            p.drawLine(QPointF(xp - 3.5, y_low), QPointF(xp + 3.5, y_low))
            p.drawLine(QPointF(xp - 3.5, y_high), QPointF(xp + 3.5, y_high))

            # Diamond marker
            diamond = QPolygonF([
                QPointF(xp, yp - 4.5),
                QPointF(xp + 4.5, yp),
                QPointF(xp, yp + 4.5),
                QPointF(xp - 4.5, yp),
            ])
            p.setBrush(QBrush(col))
            p.setPen(QPen(QColor(tk.card), 1.2))
            p.drawPolygon(diamond)

        # Legend Box (top right inside plot)
        if self.curves:
            leg_w = 115.0
            leg_h = 8 + len(self.curves) * 15
            legend_x = plot_rect.right() - leg_w - 6
            legend_y = plot_rect.top() + 6
            p.setBrush(QBrush(QColor(tk.card)))
            p.setPen(QPen(QColor(tk.hairline), 0.8))
            p.drawRoundedRect(QRectF(legend_x, legend_y, leg_w, leg_h), 4.0, 4.0)

            p.setFont(QFont(p.font().family(), 7, QFont.Weight.Bold))
            for i, (name, (_, _, col)) in enumerate(self.curves.items()):
                ly = legend_y + 6 + i * 15
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QBrush(col))
                p.drawRoundedRect(QRectF(legend_x + 6, ly + 2, 12, 8), 2.0, 2.0)
                p.setPen(QColor(tk.ink))
                p.drawText(QRectF(legend_x + 22, ly, leg_w - 26, 12), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), name)


def export_ber_waterfall_svg(
    curves: Dict[str, Tuple[Sequence[float], Sequence[float], str]],
    width: int = 500,
    height: int = 300,
) -> str:
    """Generate standalone vector SVG for BER waterfall logarithmic curves."""
    ml, mr, mt, mb = 56, 25, 34, 32
    pw, ph = width - ml - mr, height - mt - mb
    min_eb, max_eb = -2.0, 16.0
    min_log, max_log = -8.0, 0.0

    def sx(e: float) -> float:
        return ml + (e - min_eb) / (max_eb - min_eb) * pw

    def sy(b: float) -> float:
        safe_b = max(1e-12, min(1.0, b))
        log_b = math.log10(safe_b)
        norm = (log_b - min_log) / (max_log - min_log)
        return mt + ph - norm * ph

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}f" style="background:{_C.card}; font-family:sans-serif;">',
        f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}f" rx="6" ry="6" fill="{_C.card}" stroke="{_C.hairline}" stroke-width="1"/>',
        f'<text x="12" y="22" fill="{_C.ink}" font-size="11" font-weight="bold">Curvas de Cascada BER (Waterfall)</text>',
        f'<rect x="{ml}" y="{mt}" width="{pw}" height="{ph}f" fill="{_C.ground}" stroke="{_C.hairline}" stroke-width="1"/>',
    ]

    for exp in range(int(min_log), int(max_log) + 1):
        y_pos = mt + ph - (exp - min_log) / (max_log - min_log) * ph
        svg.append(f'<line x1="{ml}" y1="{y_pos:.1f}" x2="{ml + pw}" y2="{y_pos:.1f}f" stroke="{_C.hairline}" stroke-dasharray="2,2"/>')
        lbl = f"10^{exp}" if exp != 0 else "1.0"
        svg.append(f'<text x="{ml - 8}" y="{y_pos + 3:.1f}f" fill="{_C.secondary}" font-size="8" text-anchor="end">{lbl}</text>')

    for e_tick in range(int(min_eb), int(max_eb) + 1, 2):
        x_pos = sx(float(e_tick))
        svg.append(f'<line x1="{x_pos:.1f}" y1="{mt}" x2="{x_pos:.1f}" y2="{mt + ph}f" stroke="{_C.hairline}" stroke-dasharray="2,2"/>')
        svg.append(f'<text x="{x_pos:.1f}" y="{mt + ph + 13:.1f}f" fill="{_C.secondary}" font-size="8" text-anchor="middle">{e_tick}</text>')

    svg.append(f'<text x="{ml + pw/2.0:.1f}" y="{mt + ph + 26:.1f}f" fill="{_C.secondary}" font-size="8" font-weight="bold" text-anchor="middle">Eb / N0 [dB]</text>')

    shannon_x = sx(-1.59)
    if ml <= shannon_x <= ml + pw:
        svg.append(f'<line x1="{shannon_x:.1f}" y1="{mt}" x2="{shannon_x:.1f}" y2="{mt + ph}f" stroke="{_C.error_ink}" stroke-dasharray="4,3" stroke-width="1.5"/>')
        svg.append(f'<text x="{shannon_x + 4:.1f}" y="{mt + 14}f" fill="{_C.error_ink}" font-size="8" font-weight="bold">Shannon -1.59 dB</text>')

    for th_val, th_name in [(1e-3, "Voz (10⁻³)"), (1e-6, "Datos (10⁻⁶)")]:
        y_th = sy(th_val)
        svg.append(f'<line x1="{ml}" y1="{y_th:.1f}" x2="{ml + pw}" y2="{y_th:.1f}f" stroke="{_C.warning_ink}" stroke-dasharray="4,2"/>')
        svg.append(f'<text x="{ml + pw - 6}" y="{y_th - 4:.1f}f" fill="{_C.warning_ink}" font-size="7" font-weight="bold" text-anchor="end">{th_name}</text>')

    for name, (eb_vals, ber_vals, hex_col) in curves.items():
        pts = " ".join(f"{sx(e):.1f},{sy(b):.1f}" for e, b in zip(eb_vals, ber_vals) if min_eb <= e <= max_eb)
        svg.append(f'<polyline points="{pts}" fill="none" stroke="{hex_col}" stroke-width="2"/>')

    if curves:
        leg_w = 110
        leg_h = 8 + len(curves) * 14
        leg_x = ml + pw - leg_w - 6
        leg_y = mt + 6
        svg.append(f'<rect x="{leg_x}" y="{leg_y}" width="{leg_w}" height="{leg_h}f" rx="4" ry="4" fill="{_C.card}" stroke="{_C.hairline}" stroke-width="1"/>')
        for i, (name, (_, _, hex_col)) in enumerate(curves.items()):
            ly = leg_y + 8 + i * 14
            svg.append(f'<rect x="{leg_x + 6}" y="{ly - 5}" width="10" height="6" rx="1" ry="1" fill="{hex_col}"/>')
            svg.append(f'<text x="{leg_x + 20}" y="{ly}f" fill="{_C.ink}" font-size="8" font-weight="bold">{name}</text>')

    svg.append("</svg>")
    return "\n".join(svg)


