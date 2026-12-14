"""Widgets RF: Smith, parametros S, balance de enlace y DTMF."""
from __future__ import annotations
import cmath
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
)
from PySide6.QtWidgets import QWidget
from academic_core.ui.theme import live as _C
from academic_core.ui.theme import current_tokens

# ---------------------------------------------------------------------------
# 15. SmithChartPlotWidget (TRS: Transmission Lines & Smith Chart)
# ---------------------------------------------------------------------------

class SmithChartPlotWidget(QWidget):
    """Carta de Smith vectorial interactiva amb cercles r, arcs x, punt z_L i cercle de ROE."""

    def __init__(self, title: str = "Carta de Smith (Líneas de Transmisión)", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.title = title
        self.z_load_norm = complex(1.2, 0.6)
        self.z0_system: float = 50.0
        self.vswr: float = 1.0
        self.gamma_mag: float = 0.0
        self.gamma_ang_deg: float = 0.0
        self.matching_trajectory: List[complex] = []
        self.sweep_gamma: List[complex] = []
        self.sweep_frequencies: List[float] = []
        self.show_conductance_circle: bool = True
        self.setMinimumHeight(250)
        self.setAccessibleName(title)
        self._recompute_reflection()

    def _recompute_reflection(self) -> None:
        zl = self.z_load_norm
        num = zl - 1.0
        den = zl + 1.0
        gamma = num / den if abs(den) > 1e-12 else complex(1.0, 0.0)
        self.gamma_mag = min(1.0, abs(gamma))
        self.gamma_ang_deg = math.degrees(cmath.phase(gamma))
        if self.gamma_mag < 0.9999:
            self.vswr = (1.0 + self.gamma_mag) / (1.0 - self.gamma_mag)
        else:
            self.vswr = 99.9

    def set_load_impedance(self, r_norm: float, x_norm: float, z0: float = 50.0) -> None:
        """Set normalized load impedance z_L = r + j*x and reference Z0."""
        self.z_load_norm = complex(max(0.0, r_norm), x_norm)
        self.z0_system = z0
        self._recompute_reflection()
        self.update()

    def set_matching_trajectory(self, trajectory: Sequence[complex]) -> None:
        """Set complex reflection trajectory points tracing the stub matching network."""
        self.matching_trajectory = list(trajectory)
        self.update()

    def set_frequency_sweep(
        self,
        sweep_gamma: Sequence[complex],
        frequencies_hz: Optional[Sequence[float]] = None,
    ) -> None:
        """Set multi-frequency sweep reflection trajectory Gamma(f)."""
        self.sweep_gamma = list(sweep_gamma)
        self.sweep_frequencies = list(frequencies_hz or [])
        self.update()

    def clear_trajectories(self) -> None:
        """Clear matching paths and frequency sweep curves."""
        self.matching_trajectory = []
        self.sweep_gamma = []
        self.sweep_frequencies = []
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

        # Info badge at top right
        zl_actual = self.z_load_norm * self.z0_system
        sign_str = "+" if zl_actual.imag >= 0 else "-"
        badge_text = f"Z_L={zl_actual.real:.1f}{sign_str}j{abs(zl_actual.imag):.1f} Ω | |Γ|={self.gamma_mag:.3f} ∠{self.gamma_ang_deg:.1f}° | ROE={self.vswr:.2f}"
        p.setFont(QFont(p.font().family(), 7.5, QFont.Weight.Bold))
        bw = 295.0
        badge_rect = QRectF(w_full - bw - 12, 6, bw, 20)
        p.setBrush(QBrush(QColor(tk.field)))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRoundedRect(badge_rect, 4.0, 4.0)
        p.setPen(QColor(tk.accent))
        p.drawText(badge_rect, int(Qt.AlignmentFlag.AlignCenter), badge_text)

        ml, mr, mt, mb = 35, 35, 34, 28
        w = max(10, w_full - ml - mr)
        h = max(10, h_full - mt - mb)
        side = min(w, h)
        cx = ml + w / 2.0
        cy = mt + h / 2.0
        r_unit = side / 2.0 - 6.0

        p.fillRect(QRectF(cx - side / 2.0, cy - side / 2.0, side, side), QBrush(QColor(tk.field)))

        # Outer unit circle |Gamma| = 1 (r = 0)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(tk.hairline), 1.5))
        p.drawEllipse(QPointF(cx, cy), r_unit, r_unit)

        # Real axis (horizontal diameter)
        p.setPen(QPen(QColor(tk.secondary), 1.0))
        p.drawLine(QPointF(cx - r_unit, cy), QPointF(cx + r_unit, cy))

        # Constant Resistance Circles: r / (r + 1)
        r_values = [0.2, 0.5, 1.0, 2.0, 5.0]
        p.setPen(QPen(QColor(tk.hairline), 0.8, Qt.PenStyle.DotLine))
        p.setFont(QFont(p.font().family(), 6))
        for r_val in r_values:
            uc = r_val / (r_val + 1.0)
            rho = 1.0 / (r_val + 1.0)
            center_x = cx + uc * r_unit
            center_y = cy
            radius_px = rho * r_unit
            p.drawEllipse(QPointF(center_x, center_y), radius_px, radius_px)

            # Axis tick label on horizontal diameter
            u_tick = (r_val - 1.0) / (r_val + 1.0)
            tx = cx + u_tick * r_unit
            p.setPen(QColor(tk.secondary))
            p.drawText(QRectF(tx - 12, cy + 2, 24, 10), int(Qt.AlignmentFlag.AlignCenter), f"{r_val:.1g}")
            p.setPen(QPen(QColor(tk.hairline), 0.8, Qt.PenStyle.DotLine))

        # Constant Conductance g=1 Circle (Target matching circle: center (-0.5, 0), radius 0.5)
        if self.show_conductance_circle:
            g1_cx = cx - 0.5 * r_unit
            g1_cy = cy
            g1_rad = 0.5 * r_unit
            p.setPen(QPen(QColor(tk.success_ink), 1.1, Qt.PenStyle.DashLine))
            p.drawEllipse(QPointF(g1_cx, g1_cy), g1_rad, g1_rad)
            p.setFont(QFont(p.font().family(), 6.5, QFont.Weight.Bold))
            p.setPen(QColor(tk.success_ink))
            p.drawText(QRectF(g1_cx - 16, g1_cy - g1_rad - 12, 32, 10), int(Qt.AlignmentFlag.AlignCenter), "g=1")

        # Outer edge labels "0" and "∞"
        p.setPen(QColor(tk.secondary))
        p.drawText(QRectF(cx - r_unit - 14, cy - 6, 12, 12), int(Qt.AlignmentFlag.AlignCenter), "0")
        p.drawText(QRectF(cx + r_unit + 2, cy - 6, 12, 12), int(Qt.AlignmentFlag.AlignCenter), "∞")

        # Constant Reactance Arcs: x values
        p.save()
        clip_path = QPainterPath()
        clip_path.addEllipse(QPointF(cx, cy), r_unit, r_unit)
        p.setClipPath(clip_path)

        x_values = [0.2, 0.5, 1.0, 2.0]
        p.setPen(QPen(QColor(tk.hairline), 0.7, Qt.PenStyle.DotLine))
        for x_val in x_values:
            for sign in [1.0, -1.0]:
                x_signed = sign * x_val
                center_x = cx + 1.0 * r_unit
                center_y = cy - (1.0 / x_signed) * r_unit
                radius_px = (1.0 / abs(x_signed)) * r_unit
                p.drawEllipse(QPointF(center_x, center_y), radius_px, radius_px)
        p.restore()

        # Constant VSWR (ROE) Circle
        if self.gamma_mag > 1e-4:
            p.setPen(QPen(QColor(tk.accent), 1.4, Qt.PenStyle.DashLine))
            vswr_rad = self.gamma_mag * r_unit
            p.drawEllipse(QPointF(cx, cy), vswr_rad, vswr_rad)

        # Multi-frequency sweep trajectory curve
        if self.sweep_gamma and len(self.sweep_gamma) > 1:
            p.setPen(QPen(QColor(tk.warning_ink), 1.8))
            for k in range(len(self.sweep_gamma) - 1):
                g1 = self.sweep_gamma[k]
                g2 = self.sweep_gamma[k + 1]
                p.drawLine(
                    QPointF(cx + g1.real * r_unit, cy - g1.imag * r_unit),
                    QPointF(cx + g2.real * r_unit, cy - g2.imag * r_unit),
                )
            # Start/End markers
            g_start = self.sweep_gamma[0]
            g_end = self.sweep_gamma[-1]
            p.setBrush(QBrush(QColor(tk.warning_ink)))
            p.setPen(QPen(QColor(tk.card), 1.0))
            p.drawEllipse(QPointF(cx + g_start.real * r_unit, cy - g_start.imag * r_unit), 3.5, 3.5)
            p.drawEllipse(QPointF(cx + g_end.real * r_unit, cy - g_end.imag * r_unit), 3.5, 3.5)

        # Matching trajectory path (Stub adaptation)
        if self.matching_trajectory and len(self.matching_trajectory) > 1:
            p.setPen(QPen(QColor(tk.accent), 2.2))
            for k in range(len(self.matching_trajectory) - 1):
                g1 = self.matching_trajectory[k]
                g2 = self.matching_trajectory[k + 1]
                p.drawLine(
                    QPointF(cx + g1.real * r_unit, cy - g1.imag * r_unit),
                    QPointF(cx + g2.real * r_unit, cy - g2.imag * r_unit),
                )

        # Load impedance point Gamma = u + j*v
        gamma = (self.z_load_norm - 1.0) / (self.z_load_norm + 1.0)
        u_px = cx + gamma.real * r_unit
        v_px = cy - gamma.imag * r_unit

        # Vector line from center to Gamma
        p.setPen(QPen(QColor(tk.error_ink), 1.6))
        p.drawLine(QPointF(cx, cy), QPointF(u_px, v_px))

        # Marker dot for z_L
        p.setBrush(QBrush(QColor(tk.error_ink)))
        p.setPen(QPen(QColor(tk.card), 1.5))
        p.drawEllipse(QPointF(u_px, v_px), 5.0, 5.0)

        # Admittance dual point y_L (diametrically opposite on VSWR circle)
        y_u_px = cx - gamma.real * r_unit
        y_v_px = cy + gamma.imag * r_unit
        p.setBrush(QBrush(QColor(tk.success_ink)))
        p.drawEllipse(QPointF(y_u_px, y_v_px), 4.0, 4.0)

        # Center target bullseye (Matched 1+j0 point)
        p.setBrush(QBrush(QColor(tk.accent)))
        p.setPen(QPen(QColor(tk.card), 1.2))
        p.drawEllipse(QPointF(cx, cy), 3.5, 3.5)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(tk.accent), 1.3, Qt.PenStyle.DashLine))
        p.drawEllipse(QPointF(cx, cy), 7.5, 7.5)

        # Labels for z_L, y_L and 1+j0
        p.setFont(QFont(p.font().family(), 7.5, QFont.Weight.Bold))
        p.setPen(QColor(tk.error_ink))
        p.drawText(QRectF(u_px + 8, v_px - 8, 40, 16), int(Qt.AlignmentFlag.AlignLeft), "z_L")
        p.setPen(QColor(tk.success_ink))
        p.drawText(QRectF(y_u_px + 8, y_v_px - 8, 40, 16), int(Qt.AlignmentFlag.AlignLeft), "y_L")
        p.setPen(QColor(tk.accent))
        p.drawText(QRectF(cx + 8, cy + 2, 70, 14), int(Qt.AlignmentFlag.AlignLeft), "1+j0 (Match)")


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


# ---------------------------------------------------------------------------
# 17. DTMFPowerPlotWidget (ITU-T Q.23 Dual-Tone Goertzel Spectral Power Bars)
# ---------------------------------------------------------------------------

class DTMFPowerPlotWidget(QWidget):
    """Visualizes the 8 standard ITU-T DTMF tone powers with threshold and key decoding."""

    def __init__(self, title: str = "Espectro de Potencias DTMF (Algoritmo de Goertzel - ITU-T Q.23)", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.title = title
        self.low_powers: Dict[float, float] = {697.0: 0.0, 770.0: 0.0, 852.0: 0.0, 941.0: 0.0}
        self.high_powers: Dict[float, float] = {1209.0: 0.0, 1336.0: 0.0, 1477.0: 0.0, 1633.0: 0.0}
        self.detected_key: Optional[str] = None
        self.twist_db: float = 0.0
        self.is_valid: bool = False
        self.threshold: float = 0.02
        self.setMinimumHeight(200)
        self.setAccessibleName(title)

    def set_powers(
        self,
        low_powers: Dict[float, float],
        high_powers: Dict[float, float],
        detected_key: Optional[str] = None,
        twist_db: float = 0.0,
        is_valid: bool = False,
        threshold: float = 0.02,
    ) -> None:
        self.low_powers = dict(low_powers)
        self.high_powers = dict(high_powers)
        self.detected_key = detected_key
        self.twist_db = twist_db
        self.is_valid = is_valid
        self.threshold = threshold
        self.update()

    def set_empty(self) -> None:
        self.set_powers(
            {f: 0.0 for f in [697.0, 770.0, 852.0, 941.0]},
            {f: 0.0 for f in [1209.0, 1336.0, 1477.0, 1633.0]},
            detected_key=None,
            twist_db=0.0,
            is_valid=False,
        )

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        tk = current_tokens()

        w, h = self.width(), self.height()
        p.fillRect(QRectF(0, 0, w, h), QColor(tk.card))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1.0, h - 1.0), 6.0, 6.0)

        # Header Title
        p.setFont(QFont(p.font().family(), 9, QFont.Weight.Bold))
        p.setPen(QColor(tk.ink))
        p.drawText(QRectF(12, 6, w - 24, 22), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), self.title)

        # Status Badges
        if self.detected_key:
            badge_color = QColor(f"{_C.success_ink}") if self.is_valid else QColor(f"{_C.error_ink}")
            badge_text = f"TECLA: [ {self.detected_key} ] | Twist: {self.twist_db:+.1f} dB"
            p.setFont(QFont(p.font().family(), 8, QFont.Weight.Bold))
            p.setPen(badge_color)
            p.drawText(QRectF(w - 240, 6, 228, 22), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), badge_text)

        ml, mr, mt, mb = 45, 20, 36, 30
        pw = max(10, w - ml - mr)
        ph = max(10, h - mt - mb)

        # Draw plot background
        p.fillRect(QRectF(ml, mt, pw, ph), QColor(f"{_C.ground}"))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRect(QRectF(ml, mt, pw, ph))

        # 8 Bars: 4 low, 4 high
        low_keys = [697.0, 770.0, 852.0, 941.0]
        high_keys = [1209.0, 1336.0, 1477.0, 1633.0]
        all_freqs = low_keys + high_keys
        all_mags = [self.low_powers.get(f, 0.0) for f in low_keys] + [self.high_powers.get(f, 0.0) for f in high_keys]

        max_val = max(all_mags + [self.threshold * 1.5, 0.1])
        best_low_f = max(self.low_powers.items(), key=lambda it: it[1])[0] if any(v > 1e-6 for v in self.low_powers.values()) else None
        best_high_f = max(self.high_powers.items(), key=lambda it: it[1])[0] if any(v > 1e-6 for v in self.high_powers.values()) else None

        # Threshold line
        th_y = mt + ph - (self.threshold / max_val) * ph
        if mt <= th_y <= mt + ph:
            p.setPen(QPen(QColor(f"{_C.warning_ink}"), 1, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(ml, th_y), QPointF(ml + pw, th_y))
            p.setFont(QFont(p.font().family(), 7))
            p.setPen(QColor(f"{_C.warning_ink}"))
            p.drawText(QRectF(ml + 4, th_y - 12, 100, 12), int(Qt.AlignmentFlag.AlignLeft), "Umbral")

        # Group separator line
        sep_x = ml + pw / 2.0
        p.setPen(QPen(QColor(f"{_C.hairline}"), 1, Qt.PenStyle.DotLine))
        p.drawLine(QPointF(sep_x, mt), QPointF(sep_x, mt + ph))

        # Labels for Groups
        p.setFont(QFont(p.font().family(), 7.5, QFont.Weight.Bold))
        p.setPen(QColor(f"{_C.accent_text}"))
        p.drawText(QRectF(ml, mt + 2, pw / 2.0, 14), int(Qt.AlignmentFlag.AlignCenter), "Grupo Bajo (Filas)")
        p.setPen(QColor(f"{_C.success_ink}"))
        p.drawText(QRectF(sep_x, mt + 2, pw / 2.0, 14), int(Qt.AlignmentFlag.AlignCenter), "Grupo Alto (Columnas)")

        n_bars = 8
        col_w = pw / float(n_bars)
        bar_w = col_w * 0.65

        for i, (f, mag) in enumerate(zip(all_freqs, all_mags)):
            cx = ml + (i + 0.5) * col_w
            bar_h = max(2.0, (mag / max_val) * ph)
            by = mt + ph - bar_h

            is_active = (i < 4 and f == best_low_f and mag >= self.threshold) or (i >= 4 and f == best_high_f and mag >= self.threshold)
            if is_active:
                fill_col = QColor(f"{_C.accent_text}") if i < 4 else QColor(f"{_C.success_ink}")
                border_col = QColor(f"{_C.accent_ink}")
            else:
                fill_col = QColor(f"{_C.field}")
                border_col = QColor(f"{_C.hairline}")

            p.fillRect(QRectF(cx - bar_w / 2.0, by, bar_w, bar_h), fill_col)
            p.setPen(QPen(border_col, 1))
            p.drawRect(QRectF(cx - bar_w / 2.0, by, bar_w, bar_h))

            # Value text on top
            if mag > 0.005:
                p.setFont(QFont(p.font().family(), 7))
                p.setPen(QColor(f"{_C.accent_ink}") if is_active else QColor(f"{_C.secondary}"))
                p.drawText(QRectF(cx - col_w / 2.0, by - 12, col_w, 12), int(Qt.AlignmentFlag.AlignCenter), f"{mag:.3f}")

            # Frequency label below
            p.setFont(QFont(p.font().family(), 7.5))
            p.setPen(QColor(f"{_C.ink}") if is_active else QColor(f"{_C.secondary}"))
            p.drawText(QRectF(cx - col_w / 2.0, mt + ph + 4, col_w, 14), int(Qt.AlignmentFlag.AlignCenter), f"{int(f)}")


def export_smith_chart_svg(
    z_load_norm: complex,
    z0: float = 50.0,
    width: int = 400,
    height: int = 400,
) -> str:
    """Generate standalone vector SVG for Smith Chart and load reflection."""
    ml, mr, mt, mb = 35, 35, 34, 28
    w, h = width - ml - mr, height - mt - mb
    side = min(w, h)
    cx, cy = ml + w / 2.0, mt + h / 2.0
    r_unit = side / 2.0 - 6.0

    gamma = (z_load_norm - 1.0) / (z_load_norm + 1.0) if abs(z_load_norm + 1.0) > 1e-12 else complex(1.0, 0.0)
    mag_g = min(1.0, abs(gamma))
    vswr = (1.0 + mag_g) / max(1e-4, 1.0 - mag_g) if mag_g < 0.9999 else 99.9

    u_px = cx + gamma.real * r_unit
    v_px = cy - gamma.imag * r_unit

    zl_actual = z_load_norm * z0
    sign_str = "+" if zl_actual.imag >= 0 else "-"
    badge_txt = f"Z_L={zl_actual.real:.1f}{sign_str}j{abs(zl_actual.imag):.1f} Ω | |Γ|={mag_g:.3f} | ROE={vswr:.2f}"
    bw = 270
    badge_x = width - bw - 12

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}f" style="background:{_C.card}; font-family:sans-serif;">',
        f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}f" rx="6" ry="6" fill="{_C.card}" stroke="{_C.hairline}" stroke-width="1"/>',
        f'<text x="12" y="22" fill="{_C.ink}" font-size="11" font-weight="bold">Carta de Smith (Líneas de Transmisión)</text>',
        f'<rect x="{badge_x}" y="8" width="{bw}f" height="20" rx="4" ry="4" fill="{_C.ground}" stroke="{_C.hairline}" stroke-width="1"/>',
        f'<text x="{badge_x + bw/2.0:.1f}f" y="22" fill="{_C.accent}" font-size="9" font-weight="bold" text-anchor="middle">{badge_txt}</text>',
        f'<rect x="{cx - side/2.0:.1f}" y="{cy - side/2.0:.1f}" width="{side:.1f}" height="{side:.1f}f" fill="{_C.ground}" stroke="{_C.hairline}" stroke-width="1"/>',
        f'<defs><clipPath id="smith-clip"><circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r_unit:.1f}"/></clipPath></defs>',
        f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r_unit:.1f}f" fill="none" stroke="{_C.hairline}" stroke-width="1.5"/>',
        f'<line x1="{cx - r_unit:.1f}" y1="{cy:.1f}" x2="{cx + r_unit:.1f}" y2="{cy:.1f}f" stroke="{_C.secondary}"/>',
    ]

    r_values = [0.2, 0.5, 1.0, 2.0, 5.0]
    for r_val in r_values:
        uc = r_val / (r_val + 1.0)
        rho = 1.0 / (r_val + 1.0)
        svg.append(f'<circle cx="{cx + uc * r_unit:.1f}" cy="{cy:.1f}" r="{rho * r_unit:.1f}f" fill="none" stroke="{_C.hairline}" stroke-dasharray="2,2"/>')
        u_tick = (r_val - 1.0) / (r_val + 1.0)
        tx = cx + u_tick * r_unit
        svg.append(f'<text x="{tx:.1f}" y="{cy - 3:.1f}f" fill="{_C.secondary}" font-size="7" text-anchor="middle">{r_val}</text>')

    svg.append(f'<text x="{cx + r_unit - 3:.1f}" y="{cy - 3:.1f}f" fill="{_C.secondary}" font-size="8" text-anchor="end">∞</text>')

    for x_val in [0.2, 0.5, 1.0, 2.0]:
        for sign in (1.0, -1.0):
            x_signed = sign * x_val
            c_x = cx + 1.0 * r_unit
            c_y = cy - (1.0 / x_signed) * r_unit
            rad_px = (1.0 / abs(x_signed)) * r_unit
            svg.append(f'<circle cx="{c_x:.1f}" cy="{c_y:.1f}" r="{rad_px:.1f}f" fill="none" stroke="{_C.hairline}" stroke-dasharray="2,2" clip-path="url(#smith-clip)"/>')

    if mag_g > 1e-4:
        svg.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{mag_g * r_unit:.1f}f" fill="none" stroke="{_C.accent}" stroke-dasharray="4,3"/>')

    svg.append(f'<line x1="{cx:.1f}" y1="{cy:.1f}" x2="{u_px:.1f}" y2="{v_px:.1f}f" stroke="{_C.error_ink}" stroke-width="1.8"/>')
    svg.append(f'<circle cx="{u_px:.1f}" cy="{v_px:.1f}f" r="4.5" fill="{_C.error_ink}" stroke="{_C.card}" stroke-width="1.5"/>')
    svg.append(f'<text x="{u_px + 8:.1f}" y="{v_px - 4:.1f}f" fill="{_C.error_ink}" font-size="9" font-weight="bold">z_L</text>')

    y_u_px = cx - gamma.real * r_unit
    y_v_px = cy + gamma.imag * r_unit
    svg.append(f'<circle cx="{y_u_px:.1f}" cy="{y_v_px:.1f}f" r="4" fill="{_C.success_ink}" stroke="{_C.card}" stroke-width="1.2"/>')
    svg.append(f'<text x="{y_u_px + 8:.1f}" y="{y_v_px - 4:.1f}f" fill="{_C.success_ink}" font-size="9" font-weight="bold">y_L</text>')

    svg.append("</svg>")
    return "\n".join(svg)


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


