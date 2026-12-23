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
from academic_core.ui.signals_plot_common import svg_portable
from academic_core.ui.signals_plot_common import (  # svg_helpers_marker
    _rgba, svg_text, is_finite, finite_values, finite_runs, svg_polylines, svg_clip_def,
    clamp, nice_ticks, fmt_tick, svg_y_ticks, svg_x_ticks, svg_empty,
)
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
        # Non-finite inputs are dropped, never coerced (SIG-GAP-01 audit).
        levels = [(str(nm), float(v)) for nm, v in self.waterfall_levels if is_finite(v)]
        n_dropped = len(self.waterfall_levels) - len(levels)
        margin_ok = is_finite(self.fade_margin_db)
        nf = float(self.noise_floor_dbm) if is_finite(self.noise_floor_dbm) else None
        sens = float(self.sensitivity_dbm) if is_finite(self.sensitivity_dbm) else None
        if not margin_ok:
            status_txt, margin_col = "SIN MARGEN", QColor(tk.secondary)
            badge_text = "Estat: margen no finito"
        else:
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

        if not levels:
            p.setPen(QColor(tk.secondary))
            p.drawText(plot_rect, int(Qt.AlignmentFlag.AlignCenter), "Sin datos finitos de balance de enlace")
            return

        all_vals = [v for _, v in levels] + [x for x in (nf, sens) if x is not None]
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
        y_nf = sy(nf) if nf is not None else None
        if y_nf is not None:
          p.setPen(QPen(QColor(tk.secondary), 1.0, Qt.PenStyle.DashDotLine))
          p.drawLine(QPointF(ml, y_nf), QPointF(ml + pw, y_nf))
          p.setFont(QFont(p.font().family(), 6.5))
          p.setPen(QColor(tk.secondary))
          p.drawText(QRectF(ml + 6, y_nf - 13, 130, 12), int(Qt.AlignmentFlag.AlignLeft), f"N_floor ({nf:.1f} dBm)")

        # Sensitivity guideline
        y_sens = sy(sens) if sens is not None else None
        if y_sens is not None:
            p.setPen(QPen(QColor(tk.warning_ink), 1.2, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(ml, y_sens), QPointF(ml + pw, y_sens))
            p.setFont(QFont(p.font().family(), 6.5, QFont.Weight.Bold))
            p.setPen(QColor(tk.warning_ink))
            p.drawText(QRectF(ml + 6, y_sens - 13, 140, 12), int(Qt.AlignmentFlag.AlignLeft), f"Sensibilitat ({sens:.1f} dBm)")
        if n_dropped:
            p.setFont(QFont(p.font().family(), 6.5))
            p.setPen(QColor(tk.warning_ink))
            p.drawText(QRectF(ml + 6, mt + 2, pw - 12, 12), int(Qt.AlignmentFlag.AlignRight),
                       f"{n_dropped} nivel(es) no finitos omitidos")

        # Stepped waterfall bars
        n_steps = len(levels)
        col_w = pw / float(n_steps)

        pts_line: List[QPointF] = []
        # Bars grow from the 0 dBm reference when visible, else from the
        # nearest plot edge; everything is clipped to the plot area.
        y_base = clamp(y_zero, mt, mt + ph)
        for i, (name, dbm_val) in enumerate(levels):
            x_bar = ml + i * col_w
            y_val = sy(dbm_val)
            center_x = x_bar + col_w / 2.0
            pts_line.append(QPointF(center_x, y_val))

            # Vertical bar
            bar_y = min(y_val, y_base)
            bar_h = max(2.0, abs(y_val - y_base))
            bar_rect = QRectF(center_x - col_w * 0.35, bar_y, col_w * 0.7, bar_h)
            b_col = QColor(tk.accent)
            b_col.setAlpha(120)
            p.setBrush(QBrush(b_col))
            p.setPen(QPen(QColor(tk.accent), 1.5))
            p.save()
            p.setClipRect(plot_rect)
            p.drawRoundedRect(bar_rect, 3.0, 3.0)
            p.restore()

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
        if y_sens is None or not margin_ok:
            return
        prx_val = next((v for nm, v in levels if "P_rx" in nm or "Prx" in nm), levels[-1][1])
        y_prx = sy(prx_val)
        rx_center_x = pts_line[-2].x() if len(pts_line) >= 2 else pts_line[-1].x()

        p.setPen(QPen(margin_col, 2.0))
        p.drawLine(QPointF(rx_center_x + 20, y_prx), QPointF(rx_center_x + 20, y_sens))
        p.drawLine(QPointF(rx_center_x + 15, y_prx), QPointF(rx_center_x + 25, y_prx))
        p.drawLine(QPointF(rx_center_x + 15, y_sens), QPointF(rx_center_x + 25, y_sens))

        p.setFont(QFont(p.font().family(), 7.5, QFont.Weight.Bold))
        p.setPen(margin_col)
        m_rect = QRectF(rx_center_x + 28, (y_prx + y_sens) / 2.0 - 8, 92, 16)
        p.setBrush(QBrush(QColor(tk.card)))  # opaque tag: readable over bars/labels
        p.setPen(QPen(margin_col, 0.8))
        p.drawRoundedRect(m_rect, 3.0, 3.0)
        p.setPen(margin_col)
        p.drawText(m_rect, int(Qt.AlignmentFlag.AlignCenter), f"Marge {self.fade_margin_db:+.1f} dB")


def export_link_budget_svg(
    waterfall_levels: Sequence[Tuple[str, float]],
    fade_margin_db: float,
    width: int = 500,
    height: int = 250,
    noise_floor_dbm: Optional[float] = None,
    sensitivity_dbm: Optional[float] = None,
) -> str:
    """Generate standalone vector SVG for Link Budget stepped waterfall.

    ``waterfall_levels`` are cumulative absolute levels in dBm (as
    ``LinkBudgetReport.level_waterfall``). Contract (SIG-GAP-02): one
    ``class="data-level"`` bar per finite level, drawn from the 0 dBm
    reference to the level on a labelled dBm axis (``tick-y``); value labels
    in ink colour; the noise floor and sensitivity lines are drawn only when
    provided (no invented values); if ``sensitivity_dbm`` is omitted and a
    ``P_rx``/``Prx`` level exists it is derived from the identity
    margin = P_rx − S; non-finite levels are skipped with a visible note;
    bars are clipped to the plot area.
    """
    ml, mr, mt, mb = 56, 30, 34, 35
    pw, ph = width - ml - mr, height - mt - mb
    levels = [(str(nm), float(v)) for nm, v in waterfall_levels if is_finite(v)]
    dropped = len(waterfall_levels) - len(levels)
    if not levels:
        return svg_empty(width, height)

    margin_ok = is_finite(fade_margin_db)
    margin = float(fade_margin_db) if margin_ok else float("nan")
    prx_val = next((v for nm, v in levels if "P_rx" in nm or "Prx" in nm), None)
    sens = float(sensitivity_dbm) if is_finite(sensitivity_dbm) else (
        prx_val - margin if prx_val is not None and margin_ok else None)
    nf = float(noise_floor_dbm) if is_finite(noise_floor_dbm) else None

    all_vals = [v for _, v in levels] + [v for v in (nf, sens) if v is not None]
    min_p, max_p = min(all_vals) - 10.0, max(all_vals) + 10.0

    def sy(dbm: float) -> float:
        norm = (dbm - min_p) / max(1.0, max_p - min_p)
        return mt + ph - norm * ph

    is_viable = margin_ok and margin >= 0
    status_txt = "VIABLE" if is_viable else ("NO VIABLE" if margin_ok else "MARGE NO DEFINIT")
    status_col = f"{_C.success_ink}" if is_viable else f"{_C.error_ink}"
    badge_txt = f"Estat: {status_txt} | Marge={margin:+.1f} dB" if margin_ok else f"Estat: {status_txt}"
    bw = 230
    badge_x = width - bw - 12

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" style="background:{_C.card}; font-family:sans-serif;">',
        svg_clip_def("lb-clip", ml, mt, pw, ph),
        f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="6" ry="6" fill="{_C.card}" stroke="{_C.hairline}" stroke-width="1"/>',
        f'<text x="12" y="22" fill="{_C.ink}" font-size="11" font-weight="bold">Balanç d&#x27;Enllaç (Cascada de Potències)</text>',
        f'<rect x="{badge_x}" y="8" width="{bw}" height="20" rx="4" ry="4" fill="{_C.ground}" stroke="{_C.hairline}" stroke-width="1"/>',
        f'<text class="status" x="{badge_x + bw/2.0:.1f}" y="22" fill="{status_col}" font-size="9" font-weight="bold" text-anchor="middle">{badge_txt}</text>',
        f'<rect x="{ml}" y="{mt}" width="{pw}" height="{ph}" fill="{_C.ground}" stroke="{_C.hairline}" stroke-width="1"/>',
    ]
    y_ticks = nice_ticks(min_p, max_p, 5)
    svg += svg_y_ticks(y_ticks, sy, ml, ml + pw, color=_C.secondary, grid_color=_C.hairline)
    svg.append(f'<text x="{ml - 8}" y="{mt - 4}" fill="{_C.secondary}" font-size="7.5" text-anchor="end">dBm</text>')

    y_zero = sy(0.0)
    svg.append('<g clip-path="url(#lb-clip)">')
    if mt <= y_zero <= mt + ph:
        svg.append(f'<line x1="{ml}" y1="{y_zero:.1f}" x2="{ml + pw}" y2="{y_zero:.1f}" stroke="{_C.secondary}" stroke-dasharray="3,3"/>')
    if nf is not None:
        y_nf = sy(nf)
        svg.append(f'<line class="noise-floor" x1="{ml}" y1="{y_nf:.1f}" x2="{ml + pw}" y2="{y_nf:.1f}" stroke="{_C.secondary}" stroke-dasharray="4,2"/>')
        svg.append(f'<text x="{ml + 6}" y="{y_nf - 4:.1f}" fill="{_C.secondary}" font-size="7">N_floor ({nf:.1f} dBm)</text>')
    if sens is not None:
        y_sens = sy(sens)
        svg.append(f'<line class="sensitivity" x1="{ml}" y1="{y_sens:.1f}" x2="{ml + pw}" y2="{y_sens:.1f}" stroke="{_C.warning_ink}" stroke-dasharray="4,2"/>')
        svg.append(f'<text x="{ml + 6}" y="{y_sens - 4:.1f}" fill="{_C.warning_ink}" font-size="7" font-weight="bold">Sensibilitat ({sens:.1f} dBm)</text>')

    n_steps = len(levels)
    col_w = pw / float(n_steps)
    pts_line = []
    labels = []
    for i, (name, dbm_val) in enumerate(levels):
        center_x = ml + (i + 0.5) * col_w
        y_val = sy(dbm_val)
        pts_line.append((center_x, y_val))
        by = min(y_val, y_zero)
        bh = max(2.0, abs(y_val - y_zero))
        bar_w = col_w * 0.7
        svg.append(f'<rect class="data-level" data-dbm="{dbm_val!r}" x="{center_x - bar_w/2.0:.1f}" y="{by:.1f}" width="{bar_w:.1f}" height="{bh:.1f}" rx="3" ry="3" fill="{_C.accent}" fill-opacity="0.45" stroke="{_C.accent}" stroke-width="1.5"/>')
        svg.append(f'<text class="value" x="{center_x:.1f}" y="{clamp(y_val - 6, mt + 9, mt + ph - 2):.1f}" fill="{_C.ink}" font-size="8" font-weight="bold" text-anchor="middle">{dbm_val:.1f}</text>')
        short_name = name.split("(")[0].strip()
        labels.append(f'<text x="{center_x:.1f}" y="{mt + ph + 16:.1f}" fill="{_C.secondary}" font-size="8" text-anchor="middle">{svg_text(short_name)}</text>')
    svg += svg_polylines([[(x, y) for x, y in pts_line]], lambda x: x, lambda y: y,
                         f'class="data-path" fill="none" stroke="{_C.accent}" stroke-width="2"')
    if prx_val is not None and sens is not None and margin_ok:
        rx_idx = next(i for i, (nm, _) in enumerate(levels) if "P_rx" in nm or "Prx" in nm)
        rx_center_x = min(pts_line[rx_idx][0] + col_w * 0.4, ml + pw - 60)
        y_prx, y_sens = sy(prx_val), sy(sens)
        svg.append(f'<line class="margin" x1="{rx_center_x:.1f}" y1="{y_prx:.1f}" x2="{rx_center_x:.1f}" y2="{y_sens:.1f}" stroke="{status_col}" stroke-width="2"/>')
        svg.append(f'<line x1="{rx_center_x - 5:.1f}" y1="{y_prx:.1f}" x2="{rx_center_x + 5:.1f}" y2="{y_prx:.1f}" stroke="{status_col}" stroke-width="2"/>')
        svg.append(f'<line x1="{rx_center_x - 5:.1f}" y1="{y_sens:.1f}" x2="{rx_center_x + 5:.1f}" y2="{y_sens:.1f}" stroke="{status_col}" stroke-width="2"/>')
        svg.append(f'<text x="{rx_center_x + 8:.1f}" y="{(y_prx + y_sens)/2.0 + 4:.1f}" fill="{status_col}" font-size="8" font-weight="bold">Marge {margin:+.1f} dB</text>')
    svg.append('</g>')
    svg += labels
    if dropped:
        svg.append(f'<text class="note" x="{ml}" y="{mt - 4}" fill="{_C.error_ink}" font-size="7.5">{dropped} nivell(s) no finits omesos</text>')

    svg.append("</svg>")
    return svg_portable("\n".join(svg))
