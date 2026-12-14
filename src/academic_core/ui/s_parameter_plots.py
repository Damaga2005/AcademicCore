"""Widget de barridos de parametros S y su exportador SVG."""
from __future__ import annotations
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
# 15b. SParameterPlotWidget (RF: Dual S11/S21 Cartesian dB Response)
# ---------------------------------------------------------------------------

class SParameterPlotWidget(QWidget):
    """Dual Cartesian plot of S-Parameters (|S11| Return Loss & |S21| Insertion Loss) in dB vs Frequency."""

    def __init__(self, title: str = "Paràmetres S (S11 Reflexió & S21 Transmissió)", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.title = title
        self.frequencies_hz: List[float] = []
        self.s11_db: List[float] = []
        self.s21_db: List[float] = []
        self.min_s11_f: float = 0.0
        self.min_s11_val: float = 0.0
        self.bw_10db: float = 0.0
        self.setMinimumHeight(240)
        self.setAccessibleName(title)

    def set_data(
        self,
        frequencies_hz: Sequence[float],
        s11_db: Sequence[float],
        s21_db: Sequence[float],
        min_s11_point: Optional[Tuple[float, float]] = None,
        bandwidth_10db: Optional[Tuple[float, float, float]] = None,
    ) -> None:
        """Set frequency response curves in dB."""
        self.frequencies_hz = list(frequencies_hz)
        self.s11_db = list(s11_db)
        self.s21_db = list(s21_db)
        if min_s11_point:
            self.min_s11_f, self.min_s11_val = min_s11_point
        elif self.s11_db:
            min_idx = min(range(len(self.s11_db)), key=lambda i: self.s11_db[i])
            self.min_s11_f = self.frequencies_hz[min_idx]
            self.min_s11_val = self.s11_db[min_idx]
        else:
            self.min_s11_f, self.min_s11_val = 0.0, 0.0

        if bandwidth_10db:
            _, _, self.bw_10db = bandwidth_10db
        else:
            self.bw_10db = 0.0

        self.update()

    def set_sweep(self, sweep: Any) -> None:
        """Convenience loader accepting an SParameterSweep object."""
        if hasattr(sweep, "frequencies_hz") and hasattr(sweep, "s11_forward_db"):
            self.set_data(
                frequencies_hz=sweep.frequencies_hz,
                s11_db=sweep.s11_forward_db,
                s21_db=sweep.s21_db,
                min_s11_point=sweep.min_s11(),
                bandwidth_10db=sweep.bandwidth_below_threshold(-10.0),
            )

    def set_empty(self) -> None:
        """Clear all plot curves."""
        self.frequencies_hz = []
        self.s11_db = []
        self.s21_db = []
        self.min_s11_f = 0.0
        self.min_s11_val = 0.0
        self.bw_10db = 0.0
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

        # Header Metrics Badge
        if self.frequencies_hz and self.min_s11_val < 0.0:
            if self.min_s11_f >= 1e9:
                f_str = f"{self.min_s11_f / 1e9:.3f} GHz"
            elif self.min_s11_f >= 1e6:
                f_str = f"{self.min_s11_f / 1e6:.2f} MHz"
            else:
                f_str = f"{self.min_s11_f:.0f} Hz"

            if self.bw_10db >= 1e6:
                bw_str = f"{self.bw_10db / 1e6:.1f} MHz"
            elif self.bw_10db >= 1e3:
                bw_str = f"{self.bw_10db / 1e3:.1f} kHz"
            else:
                bw_str = f"{self.bw_10db:.0f} Hz"

            badge_text = f"Dip: {self.min_s11_val:.1f} dB @ {f_str} | BW(-10dB): {bw_str}"
        else:
            badge_text = "Sense dades d'escombrat RF"

        p.setFont(QFont(p.font().family(), 7.5, QFont.Weight.Bold))
        bw = 270.0
        badge_rect = QRectF(w_full - bw - 12, 6, bw, 20)
        p.setBrush(QBrush(QColor(tk.field)))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRoundedRect(badge_rect, 4.0, 4.0)
        p.setPen(QColor(tk.accent))
        p.drawText(badge_rect, int(Qt.AlignmentFlag.AlignCenter), badge_text)

        ml, mr, mt, mb = 55, 20, 36, 28
        pw = max(10, w_full - ml - mr)
        ph = max(10, h_full - mt - mb)

        # Plot background field
        p.fillRect(QRectF(ml, mt, pw, ph), QColor(tk.field))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRect(QRectF(ml, mt, pw, ph))

        if not self.frequencies_hz or not self.s11_db:
            p.setPen(QColor(tk.secondary))
            p.setFont(QFont(p.font().family(), 9))
            p.drawText(QRectF(ml, mt, pw, ph), int(Qt.AlignmentFlag.AlignCenter), "Cap escombrat S carregat o simulat")
            return

        f_min = min(self.frequencies_hz)
        f_max = max(self.frequencies_hz)
        if abs(f_max - f_min) < 1e-6:
            f_max = f_min + 1.0

        # Vertical range: dB from -60 dB to +5 dB
        y_min_db = -60.0
        y_max_db = 5.0

        def sx(freq: float) -> float:
            return ml + ((freq - f_min) / (f_max - f_min)) * pw

        def sy(db_val: float) -> float:
            clamped = max(y_min_db, min(y_max_db, db_val))
            return mt + ph - ((clamped - y_min_db) / (y_max_db - y_min_db)) * ph

        # Grid lines in dB
        db_levels = [-50.0, -40.0, -30.0, -20.0, -10.0, 0.0]
        p.setFont(QFont(p.font().family(), 6.5))
        for db_lvl in db_levels:
            yg = sy(db_lvl)
            if db_lvl == -10.0:
                p.setPen(QPen(QColor(tk.error_ink), 1.0, Qt.PenStyle.DashLine))
            elif db_lvl == 0.0:
                p.setPen(QPen(QColor(tk.secondary), 1.0))
            else:
                p.setPen(QPen(QColor(tk.hairline), 0.7, Qt.PenStyle.DotLine))
            p.drawLine(QPointF(ml, yg), QPointF(ml + pw, yg))

            # Y-axis label
            p.setPen(QColor(tk.secondary) if db_lvl != -10.0 else QColor(tk.error_ink))
            p.drawText(QRectF(ml - 48, yg - 6, 42, 12), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), f"{int(db_lvl)} dB")

        # Threshold tag "-10 dB (VSWR=1.92)"
        y10 = sy(-10.0)
        p.setFont(QFont(p.font().family(), 6))
        p.setPen(QColor(tk.error_ink))
        p.drawText(QRectF(ml + 6, y10 - 11, 120, 10), int(Qt.AlignmentFlag.AlignLeft), "-10 dB (Límit ROE=1.92)")

        # Frequency unit determination
        if f_max >= 1e9:
            f_unit = "GHz"
            f_div = 1e9
        elif f_max >= 1e6:
            f_unit = "MHz"
            f_div = 1e6
        elif f_max >= 1e3:
            f_unit = "kHz"
            f_div = 1e3
        else:
            f_unit = "Hz"
            f_div = 1.0

        # Frequency ticks on X-axis (5 ticks)
        n_ticks = 5
        p.setFont(QFont(p.font().family(), 6.5))
        for i in range(n_ticks):
            frac = i / (n_ticks - 1)
            f_curr = f_min + frac * (f_max - f_min)
            xg = ml + frac * pw
            p.setPen(QPen(QColor(tk.hairline), 0.6, Qt.PenStyle.DotLine))
            p.drawLine(QPointF(xg, mt), QPointF(xg, mt + ph))
            p.setPen(QColor(tk.secondary))
            p.drawText(QRectF(xg - 30, mt + ph + 4, 60, 14), int(Qt.AlignmentFlag.AlignCenter), f"{f_curr / f_div:.2f} {f_unit}")

        # Draw S21 Curve (Orange / Amber)
        if self.s21_db and len(self.s21_db) == len(self.frequencies_hz):
            p.setPen(QPen(QColor(tk.warning_ink), 1.8))
            for k in range(len(self.frequencies_hz) - 1):
                x1 = sx(self.frequencies_hz[k])
                y1 = sy(self.s21_db[k])
                x2 = sx(self.frequencies_hz[k + 1])
                y2 = sy(self.s21_db[k + 1])
                p.drawLine(QPointF(x1, y1), QPointF(x2, y2))

        # Draw S11 Curve (Vibrant Cyan / Accent)
        if self.s11_db and len(self.s11_db) == len(self.frequencies_hz):
            p.setPen(QPen(QColor(tk.accent), 2.2))
            for k in range(len(self.frequencies_hz) - 1):
                x1 = sx(self.frequencies_hz[k])
                y1 = sy(self.s11_db[k])
                x2 = sx(self.frequencies_hz[k + 1])
                y2 = sy(self.s11_db[k + 1])
                p.drawLine(QPointF(x1, y1), QPointF(x2, y2))

        # Resonant Dip Marker
        if self.min_s11_val < 0.0:
            x_dip = sx(self.min_s11_f)
            y_dip = sy(self.min_s11_val)
            p.setBrush(QBrush(QColor(tk.accent)))
            p.setPen(QPen(QColor(tk.card), 1.5))
            p.drawEllipse(QPointF(x_dip, y_dip), 4.5, 4.5)

            # Dip label badge
            p.setFont(QFont(p.font().family(), 6.5, QFont.Weight.Bold))
            dip_lbl = f"{self.min_s11_val:.1f} dB"
            p.setPen(QColor(tk.accent))
            p.drawText(QRectF(x_dip - 30, y_dip - 16, 60, 14), int(Qt.AlignmentFlag.AlignCenter), dip_lbl)

        # Legend Box (top right inside plot area)
        leg_w, leg_h = 175.0, 22.0
        leg_x = ml + pw - leg_w - 8
        leg_y = mt + 8
        p.setBrush(QBrush(QColor(tk.ground)))
        p.setPen(QPen(QColor(tk.hairline), 0.8))
        p.drawRoundedRect(QRectF(leg_x, leg_y, leg_w, leg_h), 3.0, 3.0)

        # S11 legend item
        p.setPen(QPen(QColor(tk.accent), 2.0))
        p.drawLine(QPointF(leg_x + 8, leg_y + 11), QPointF(leg_x + 22, leg_y + 11))
        p.setFont(QFont(p.font().family(), 6.5, QFont.Weight.Bold))
        p.setPen(QColor(tk.ink))
        p.drawText(QRectF(leg_x + 26, leg_y + 4, 52, 14), int(Qt.AlignmentFlag.AlignVCenter), "S11 (RL)")

        # S21 legend item
        p.setPen(QPen(QColor(tk.warning_ink), 2.0))
        p.drawLine(QPointF(leg_x + 85, leg_y + 11), QPointF(leg_x + 99, leg_y + 11))
        p.setPen(QColor(tk.ink))
        p.drawText(QRectF(leg_x + 103, leg_y + 4, 65, 14), int(Qt.AlignmentFlag.AlignVCenter), "S21 (Transm)")


def export_s_parameters_svg(
    frequencies_hz: Sequence[float],
    s11_db: Sequence[float],
    s21_db: Sequence[float],
    min_s11_point: Optional[Tuple[float, float]] = None,
    width: int = 500,
    height: int = 280,
) -> str:
    """Generate standalone vector SVG for S-Parameters Cartesian response (|S11| and |S21|)."""
    ml, mr, mt, mb = 55, 20, 36, 30
    pw = max(10, width - ml - mr)
    ph = max(10, height - mt - mb)

    f_min = min(frequencies_hz) if frequencies_hz else 1e9
    f_max = max(frequencies_hz) if frequencies_hz else 2e9
    if abs(f_max - f_min) < 1e-6:
        f_max = f_min + 1.0

    y_min_db = -60.0
    y_max_db = 5.0

    def sx(freq: float) -> float:
        return ml + ((freq - f_min) / (f_max - f_min)) * pw

    def sy(db_val: float) -> float:
        clamped = max(y_min_db, min(y_max_db, db_val))
        return mt + ph - ((clamped - y_min_db) / (y_max_db - y_min_db)) * ph

    dip_text = f"Dip: {min_s11_point[1]:.1f} dB" if min_s11_point else ""
    bw = 200
    badge_x = width - bw - 12

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}f" style="background:{_C.card}; font-family:sans-serif;">',
        f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}f" rx="6" ry="6" fill="{_C.card}" stroke="{_C.hairline}" stroke-width="1"/>',
        f'<text x="12" y="22" fill="{_C.ink}" font-size="11" font-weight="bold">Paràmetres S (S11 Reflexió &amp; S21 Transmissió)</text>',
        f'<rect x="{badge_x}" y="8" width="{bw}f" height="20" rx="4" ry="4" fill="{_C.ground}" stroke="{_C.hairline}" stroke-width="1"/>',
        f'<text x="{badge_x + bw/2.0:.1f}f" y="22" fill="{_C.accent}" font-size="9" font-weight="bold" text-anchor="middle">{dip_text}</text>',
        f'<rect x="{ml}" y="{mt}" width="{pw}" height="{ph}f" fill="{_C.ground}" stroke="{_C.hairline}" stroke-width="1"/>',
    ]

    for db_lvl in (-50.0, -40.0, -30.0, -20.0, -10.0, 0.0):
        yg = sy(db_lvl)
        stroke_color = f"{_C.error_ink}" if db_lvl == -10.0 else (f"{_C.secondary}" if db_lvl == 0.0 else f"{_C.hairline}")
        dash = ' stroke-dasharray="3,3"' if db_lvl != 0.0 else ""
        svg.append(f'<line x1="{ml}" y1="{yg:.1f}" x2="{ml + pw}" y2="{yg:.1f}" stroke="{stroke_color}"{dash}/>')
        svg.append(f'<text x="{ml - 8}" y="{yg + 3:.1f}f" fill="{_C.secondary}" font-size="8" text-anchor="end">{int(db_lvl)} dB</text>')

    f_div = 1e9 if f_max >= 1e9 else (1e6 if f_max >= 1e6 else 1.0)
    f_unit = "GHz" if f_max >= 1e9 else ("MHz" if f_max >= 1e6 else "Hz")

    for i in range(5):
        frac = i / 4.0
        fc = f_min + frac * (f_max - f_min)
        xg = ml + frac * pw
        svg.append(f'<line x1="{xg:.1f}" y1="{mt}" x2="{xg:.1f}" y2="{mt + ph}f" stroke="{_C.hairline}" stroke-dasharray="2,2"/>')
        svg.append(f'<text x="{xg:.1f}" y="{mt + ph + 16:.1f}f" fill="{_C.secondary}" font-size="8" text-anchor="middle">{fc / f_div:.2f} {f_unit}</text>')

    if s21_db and len(s21_db) == len(frequencies_hz):
        pts21 = " ".join(f"{sx(f):.1f},{sy(v):.1f}" for f, v in zip(frequencies_hz, s21_db))
        svg.append(f'<polyline points="{pts21}f" fill="none" stroke="{_C.warning_ink}" stroke-width="1.8"/>')

    if s11_db and len(s11_db) == len(frequencies_hz):
        pts11 = " ".join(f"{sx(f):.1f},{sy(v):.1f}" for f, v in zip(frequencies_hz, s11_db))
        svg.append(f'<polyline points="{pts11}f" fill="none" stroke="{_C.accent}" stroke-width="2.2"/>')

    if min_s11_point:
        xd = sx(min_s11_point[0])
        yd = sy(min_s11_point[1])
        svg.append(f'<circle cx="{xd:.1f}" cy="{yd:.1f}f" r="4" fill="{_C.accent}" stroke="{_C.card}" stroke-width="1.5"/>')

    svg.append("</svg>")
    return "\n".join(svg)


