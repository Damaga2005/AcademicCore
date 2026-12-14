"""Widget de balance de enlace (waterfall) y su exportador SVG."""
from __future__ import annotations
import math
from typing import Any, List, Optional, Sequence, Tuple
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QPainter,
    QPen,
)
from PySide6.QtWidgets import QWidget
from academic_core.ui.theme import live as _C
from academic_core.ui.theme import current_tokens

# ---------------------------------------------------------------------------
# 16. LinkBudgetPlotWidget (TRS: Power Level Waterfall & Fade Margin)
# ---------------------------------------------------------------------------

class LinkBudgetPlotWidget(QWidget):
    """Diagrama de Nivell de Potència del Balanç d'Enllaç (Cascada dBm i marge de desvaniment)."""

    def __init__(self, title: str = "Balanç d'Enllaç (Cascada de Potències)", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.title = title
        self.waterfall_levels: List[Tuple[str, float]] = []
        self.noise_floor_dbm: float = -110.0
        self.sensitivity_dbm: float = -95.0
        self.fade_margin_db: float = 15.0
        self.setMinimumHeight(240)
        self.setAccessibleName(title)

    def set_budget_data(
        self,
        waterfall_levels: Sequence[Tuple[str, float]],
        noise_floor_dbm: float,
        sensitivity_dbm: float,
        fade_margin_db: float,
    ) -> None:
        """Set link power levels and margin parameters."""
        self.waterfall_levels = list(waterfall_levels)
        self.noise_floor_dbm = noise_floor_dbm
        self.sensitivity_dbm = sensitivity_dbm
        self.fade_margin_db = fade_margin_db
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

        # Top-right viability status badge
        status_txt = "VIABLE" if self.fade_margin_db >= 0 else "NO VIABLE"
        margin_col = QColor(tk.success_ink) if self.fade_margin_db >= 0 else QColor(tk.error_ink)
        badge_text = f"Estat: {status_txt} | Marge={self.fade_margin_db:+.1f} dB"
        p.setFont(QFont(p.font().family(), 7.5, QFont.Weight.Bold))
        bw = 230.0
        badge_rect = QRectF(w_full - bw - 12, 6, bw, 20)
        p.setBrush(QBrush(QColor(tk.field)))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRoundedRect(badge_rect, 4.0, 4.0)
        p.setPen(margin_col)
        p.drawText(badge_rect, int(Qt.AlignmentFlag.AlignCenter), badge_text)

        ml, mr, mt, mb = 56, 30, 34, 35
        pw = max(10, w_full - ml - mr)
        ph = max(10, h_full - mt - mb)
        plot_rect = QRectF(ml, mt, pw, ph)

        p.fillRect(plot_rect, QBrush(QColor(tk.field)))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRect(plot_rect)

        if not self.waterfall_levels:
            p.setPen(QColor(tk.secondary))
            p.drawText(plot_rect, int(Qt.AlignmentFlag.AlignCenter), "Sin datos de balance de enlace")
            return

        all_vals = [v for _, v in self.waterfall_levels] + [self.noise_floor_dbm, self.sensitivity_dbm]
        min_p = min(all_vals) - 10.0
        max_p = max(all_vals) + 10.0

        def sy(dbm: float) -> float:
            norm = (dbm - min_p) / max(1.0, max_p - min_p)
            return mt + ph - norm * ph

        # Grid lines and dBm ticks
        p.setFont(QFont(p.font().family(), 7))
        step_grid = 20.0
        start_g = math.ceil(min_p / step_grid) * step_grid
        curr_g = start_g
        while curr_g <= max_p:
            y_g = sy(curr_g)
            p.setPen(QPen(QColor(tk.hairline), 0.8, Qt.PenStyle.DotLine))
            p.drawLine(QPointF(ml, y_g), QPointF(ml + pw, y_g))
            p.setPen(QColor(tk.secondary))
            p.drawText(QRectF(ml - 48, y_g - 7, 44, 14), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), f"{int(curr_g)} dBm")
            curr_g += step_grid

        # 0 dBm reference line
        y_zero = sy(0.0)
        if mt <= y_zero <= mt + ph:
            p.setPen(QPen(QColor(tk.secondary), 0.8, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(ml, y_zero), QPointF(ml + pw, y_zero))

        # Noise Floor guideline
        y_nf = sy(self.noise_floor_dbm)
        p.setPen(QPen(QColor(tk.secondary), 1.0, Qt.PenStyle.DashDotLine))
        p.drawLine(QPointF(ml, y_nf), QPointF(ml + pw, y_nf))
        p.setFont(QFont(p.font().family(), 6.5))
        p.setPen(QColor(tk.secondary))
        p.drawText(QRectF(ml + 6, y_nf - 13, 130, 12), int(Qt.AlignmentFlag.AlignLeft), f"N_floor ({self.noise_floor_dbm:.1f} dBm)")

        # Sensitivity guideline
        y_sens = sy(self.sensitivity_dbm)
        p.setPen(QPen(QColor(tk.warning_ink), 1.2, Qt.PenStyle.DashLine))
        p.drawLine(QPointF(ml, y_sens), QPointF(ml + pw, y_sens))
        p.setFont(QFont(p.font().family(), 6.5, QFont.Weight.Bold))
        p.setPen(QColor(tk.warning_ink))
        p.drawText(QRectF(ml + 6, y_sens - 13, 140, 12), int(Qt.AlignmentFlag.AlignLeft), f"Sensibilitat ({self.sensitivity_dbm:.1f} dBm)")

        # Stepped waterfall bars
        n_steps = len(self.waterfall_levels)
        col_w = pw / float(n_steps)

        pts_line: List[QPointF] = []
        for i, (name, dbm_val) in enumerate(self.waterfall_levels):
            x_bar = ml + i * col_w
            y_val = sy(dbm_val)
            center_x = x_bar + col_w / 2.0
            pts_line.append(QPointF(center_x, y_val))

            # Vertical bar
            bar_y = min(y_val, y_zero)
            bar_h = max(2.0, abs(y_val - y_zero))
            bar_rect = QRectF(center_x - col_w * 0.35, bar_y, col_w * 0.7, bar_h)
            b_col = QColor(tk.accent)
            b_col.setAlpha(120)
            p.setBrush(QBrush(b_col))
            p.setPen(QPen(QColor(tk.accent), 1.5))
            p.drawRoundedRect(bar_rect, 3.0, 3.0)

            # Value label
            p.setFont(QFont(p.font().family(), 7.5, QFont.Weight.Bold))
            p.setPen(QColor(tk.ink))
            p.drawText(QRectF(center_x - 30, y_val - 15, 60, 14), int(Qt.AlignmentFlag.AlignCenter), f"{dbm_val:.1f}")

            # Step name
            p.setFont(QFont(p.font().family(), 6.5))
            p.setPen(QColor(tk.secondary))
            p.drawText(QRectF(center_x - col_w * 0.48, mt + ph + 4, col_w * 0.96, 26), int(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop), name)

        # Connection line
        p.setPen(QPen(QColor(tk.accent), 2.0))
        for k in range(len(pts_line) - 1):
            p.drawLine(pts_line[k], pts_line[k + 1])

        # Fade margin bracket on Rx
        prx_val = next((v for nm, v in self.waterfall_levels if "P_rx" in nm or "Prx" in nm), self.waterfall_levels[-1][1])
        y_prx = sy(prx_val)
        rx_center_x = pts_line[-2].x() if len(pts_line) >= 2 else pts_line[-1].x()

        p.setPen(QPen(margin_col, 2.0))
        p.drawLine(QPointF(rx_center_x + 20, y_prx), QPointF(rx_center_x + 20, y_sens))
        p.drawLine(QPointF(rx_center_x + 15, y_prx), QPointF(rx_center_x + 25, y_prx))
        p.drawLine(QPointF(rx_center_x + 15, y_sens), QPointF(rx_center_x + 25, y_sens))

        p.setFont(QFont(p.font().family(), 7.5, QFont.Weight.Bold))
        p.setPen(margin_col)
        p.drawText(QRectF(rx_center_x + 28, (y_prx + y_sens) / 2.0 - 8, 90, 16), int(Qt.AlignmentFlag.AlignLeft), f"Marge {self.fade_margin_db:+.1f} dB")


def export_link_budget_svg(
    waterfall_levels: Sequence[Tuple[str, float]],
    fade_margin_db: float,
    width: int = 500,
    height: int = 250,
) -> str:
    """Generate standalone vector SVG for Link Budget stepped waterfall."""
    ml, mr, mt, mb = 56, 30, 34, 35
    pw, ph = width - ml - mr, height - mt - mb
    if not waterfall_levels:
        return f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}"><text x="20" y="30" fill="{_C.secondary}">Sin datos</text></svg>'

    vals = [v for _, v in waterfall_levels]
    noise_floor_dbm = -110.0
    prx_val = next((v for nm, v in waterfall_levels if "P_rx" in nm or "Prx" in nm), waterfall_levels[-1][1])
    sensitivity_dbm = prx_val - fade_margin_db if abs(fade_margin_db) > 1e-4 else -95.0

    all_vals = vals + [noise_floor_dbm, sensitivity_dbm]
    min_p, max_p = min(all_vals) - 10.0, max(all_vals) + 10.0

    def sy(dbm: float) -> float:
        norm = (dbm - min_p) / max(1.0, max_p - min_p)
        return mt + ph - norm * ph

    is_viable = fade_margin_db >= 0
    status_txt = "VIABLE" if is_viable else "NO VIABLE"
    status_col = f"{_C.success_ink}" if is_viable else f"{_C.error_ink}"
    badge_txt = f"Estat: {status_txt} | Marge={fade_margin_db:+.1f} dB"
    bw = 230
    badge_x = width - bw - 12

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}f" style="background:{_C.card}; font-family:sans-serif;">',
        f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}f" rx="6" ry="6" fill="{_C.card}" stroke="{_C.hairline}" stroke-width="1"/>',
        f'<text x="12" y="22" fill="{_C.ink}" font-size="11" font-weight="bold">Balanç d\'Enllaç (Cascada de Potències)</text>',
        f'<rect x="{badge_x}" y="8" width="{bw}f" height="20" rx="4" ry="4" fill="{_C.ground}" stroke="{_C.hairline}" stroke-width="1"/>',
        f'<text x="{badge_x + bw/2.0:.1f}" y="22" fill="{status_col}" font-size="9" font-weight="bold" text-anchor="middle">{badge_txt}</text>',
        f'<rect x="{ml}" y="{mt}" width="{pw}" height="{ph}f" fill="{_C.ground}" stroke="{_C.hairline}" stroke-width="1"/>',
    ]

    step_grid = 20.0
    start_g = math.ceil(min_p / step_grid) * step_grid
    curr_g = start_g
    while curr_g <= max_p:
        yg = sy(curr_g)
        svg.append(f'<line x1="{ml}" y1="{yg:.1f}" x2="{ml + pw}" y2="{yg:.1f}f" stroke="{_C.hairline}" stroke-dasharray="2,2"/>')
        svg.append(f'<text x="{ml - 8}" y="{yg + 3:.1f}f" fill="{_C.secondary}" font-size="8" text-anchor="end">{int(curr_g)} dBm</text>')
        curr_g += step_grid

    y_zero = sy(0.0)
    if mt <= y_zero <= mt + ph:
        svg.append(f'<line x1="{ml}" y1="{y_zero:.1f}" x2="{ml + pw}" y2="{y_zero:.1f}f" stroke="{_C.secondary}" stroke-dasharray="3,3"/>')

    y_nf = sy(noise_floor_dbm)
    svg.append(f'<line x1="{ml}" y1="{y_nf:.1f}" x2="{ml + pw}" y2="{y_nf:.1f}f" stroke="{_C.secondary}" stroke-dasharray="4,2"/>')
    svg.append(f'<text x="{ml + 6}" y="{y_nf - 4:.1f}f" fill="{_C.secondary}" font-size="7">N_floor ({noise_floor_dbm:.1f} dBm)</text>')

    y_sens = sy(sensitivity_dbm)
    svg.append(f'<line x1="{ml}" y1="{y_sens:.1f}" x2="{ml + pw}" y2="{y_sens:.1f}f" stroke="{_C.warning_ink}" stroke-dasharray="4,2"/>')
    svg.append(f'<text x="{ml + 6}" y="{y_sens - 4:.1f}f" fill="{_C.warning_ink}" font-size="7" font-weight="bold">Sensibilitat ({sensitivity_dbm:.1f} dBm)</text>')

    n_steps = len(waterfall_levels)
    col_w = pw / float(n_steps)
    pts_line = []

    for i, (name, dbm_val) in enumerate(waterfall_levels):
        center_x = ml + (i + 0.5) * col_w
        y_val = sy(dbm_val)
        pts_line.append((center_x, y_val))
        by = min(y_val, y_zero)
        bh = max(2.0, abs(y_val - y_zero))
        bar_w = col_w * 0.7
        svg.append(f'<rect x="{center_x - bar_w/2.0:.1f}" y="{by:.1f}" width="{bar_w:.1f}" height="{bh:.1f}f" rx="3" ry="3" fill="{_C.accent}" fill-opacity="0.45" stroke="{_C.accent}" stroke-width="1.5"/>')
        svg.append(f'<text x="{center_x:.1f}" y="{y_val - 6:.1f}f" fill="{_C.accent_ink}" font-size="8" font-weight="bold" text-anchor="middle">{dbm_val:.1f}</text>')
        short_name = name.split("(")[0].strip()
        svg.append(f'<text x="{center_x:.1f}" y="{mt + ph + 16:.1f}f" fill="{_C.secondary}" font-size="8" text-anchor="middle">{short_name}</text>')

    if len(pts_line) > 1:
        line_pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts_line)
        svg.append(f'<polyline points="{line_pts}f" fill="none" stroke="{_C.accent}" stroke-width="2"/>')

    y_prx = sy(prx_val)
    rx_center_x = pts_line[-2][0] if len(pts_line) >= 2 else pts_line[-1][0]
    svg.append(f'<line x1="{rx_center_x + 20:.1f}" y1="{y_prx:.1f}" x2="{rx_center_x + 20:.1f}" y2="{y_sens:.1f}" stroke="{status_col}" stroke-width="2"/>')
    svg.append(f'<line x1="{rx_center_x + 15:.1f}" y1="{y_prx:.1f}" x2="{rx_center_x + 25:.1f}" y2="{y_prx:.1f}" stroke="{status_col}" stroke-width="2"/>')
    svg.append(f'<line x1="{rx_center_x + 15:.1f}" y1="{y_sens:.1f}" x2="{rx_center_x + 25:.1f}" y2="{y_sens:.1f}" stroke="{status_col}" stroke-width="2"/>')
    svg.append(f'<text x="{rx_center_x + 28:.1f}" y="{(y_prx + y_sens)/2.0 + 4:.1f}" fill="{status_col}" font-size="8" font-weight="bold">Marge {fade_margin_db:+.1f} dB</text>')

    svg.append("</svg>")
    return "\n".join(svg)


