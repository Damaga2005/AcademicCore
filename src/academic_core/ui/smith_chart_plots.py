"""Widget de carta de Smith interactiva y su exportador SVG."""
from __future__ import annotations
import cmath
import math
from typing import Any, List, Optional, Sequence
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
from academic_core.ui.signals_plot_common import svg_portable
from academic_core.ui.signals_plot_common import (  # svg_helpers_marker
    _rgba, svg_text, is_finite, finite_values, finite_runs, svg_polylines, svg_clip_def,
    clamp, nice_ticks, fmt_tick, svg_y_ticks, svg_x_ticks, svg_empty,
)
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
        # True reflection coefficient (SIG-GAP-01 audit): no clamping of |Γ|,
        # no 99.9 sentinel. Γ is undefined for non-finite z or z = -1.
        zl = self.z_load_norm
        if not (math.isfinite(zl.real) and math.isfinite(zl.imag)) or abs(zl + 1.0) < 1e-12:
            self.gamma = None
            self.gamma_mag = float("nan")
            self.gamma_ang_deg = float("nan")
            self.vswr = float("nan")
            return
        gamma = (zl - 1.0) / (zl + 1.0)
        self.gamma = gamma
        self.gamma_mag = abs(gamma)
        self.gamma_ang_deg = math.degrees(cmath.phase(gamma))
        if self.gamma_mag < 1.0 - 1e-12:
            self.vswr = (1.0 + self.gamma_mag) / (1.0 - self.gamma_mag)
        elif self.gamma_mag <= 1.0 + 1e-12:
            self.vswr = float("inf")  # lossless termination: total reflection
        else:
            self.vswr = float("nan")  # active load: VSWR not defined

    def set_load_impedance(self, r_norm: float, x_norm: float, z0: float = 50.0) -> None:
        """Set normalized load impedance z_L = r + j*x and reference Z0."""
        self.z_load_norm = complex(r_norm, x_norm)  # no clamping: r < 0 is reported as active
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
        if self.gamma is None:
            badge_text = "Z_L no válida: Γ no definido"
        else:
            vswr_txt = (f"{self.vswr:.2f}" if math.isfinite(self.vswr)
                        else "∞" if self.vswr == float("inf") else "—")
            badge_text = f"Z_L={zl_actual.real:.1f}{sign_str}j{abs(zl_actual.imag):.1f} Ω | |Γ|={self.gamma_mag:.3f} ∠{self.gamma_ang_deg:.1f}° | ROE={vswr_txt}"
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
        if 1e-4 < self.gamma_mag <= 1.0 + 1e-12:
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

        # Load impedance point Gamma = u + j*v (only when defined and passive)
        gamma = self.gamma
        if gamma is None or self.gamma_mag > 1.0 + 1e-12:
            p.setFont(QFont(p.font().family(), 7.5, QFont.Weight.Bold))
            p.setPen(QColor(tk.warning_ink))
            msg = ("Γ no definido (z_L no finita o z_L = −1): sin punto" if gamma is None
                   else f"Carga activa: |Γ| = {self.gamma_mag:.3f} > 1 (fuera de la carta)")
            p.drawText(QRectF(ml, mt + h - 16, w, 14), int(Qt.AlignmentFlag.AlignCenter), msg)
            return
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


def export_smith_chart_svg(
    z_load_norm: complex,
    z0: float = 50.0,
    width: int = 400,
    height: int = 400,
) -> str:
    """Generate standalone vector SVG for Smith Chart and load reflection.

    Contract (SIG-GAP-02): Γ = (z − 1)/(z + 1) is plotted at its true value
    (``class="data-gamma"``) with |Γ| reported unclipped; constant-r circles
    and constant-x arcs are labelled (``class="r-label"`` / ``"x-label"``)
    and clipped to the unit circle (``class="unit-circle"``); the
    normalised admittance point is −Γ (``class="data-y"``); passive loads
    report VSWR (∞ at |Γ| = 1); active loads (|Γ| > 1) are clipped to the
    chart frame and flagged in a note; z = −1 (Γ undefined) and non-finite z
    draw no point and say why.
    """
    ml, mr, mt, mb = 35, 35, 34, 28
    w, h = width - ml - mr, height - mt - mb
    side = min(w, h)
    cx, cy = ml + w / 2.0, mt + h / 2.0
    r_unit = side / 2.0 - 6.0

    z = complex(z_load_norm)
    note = ""
    gamma = None
    if not (is_finite(z.real) and is_finite(z.imag)):
        note = "z_L no finita: sin punto"
    elif abs(z + 1.0) < 1e-12:
        note = "z_L = −1: Γ no definido"
    else:
        gamma = (z - 1.0) / (z + 1.0)
    mag_g = abs(gamma) if gamma is not None else float("nan")
    if gamma is not None and mag_g > 1.0 + 1e-12:
        note = f"Carga activa: |Γ| = {mag_g:.3f} &gt; 1 (fuera de la carta)"

    zl_actual = z * z0
    if gamma is None:
        badge_txt = "Z_L no válida"
    else:
        sign_str = "+" if zl_actual.imag >= 0 else "-"
        if mag_g < 1.0 - 1e-12:
            vswr_txt = f"{(1.0 + mag_g) / (1.0 - mag_g):.2f}"
        elif mag_g <= 1.0 + 1e-12:
            vswr_txt = "∞"
        else:
            vswr_txt = "—"
        badge_txt = f"Z_L={zl_actual.real:.1f}{sign_str}j{abs(zl_actual.imag):.1f} Ω | |Γ|={mag_g:.3f} | ROE={vswr_txt}"
    bw = 270
    badge_x = width - bw - 12
    fx, fy = cx - side / 2.0, cy - side / 2.0

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" style="background:{_C.card}; font-family:sans-serif;">',
        f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="6" ry="6" fill="{_C.card}" stroke="{_C.hairline}" stroke-width="1"/>',
        f'<text x="12" y="22" fill="{_C.ink}" font-size="11" font-weight="bold">Carta de Smith</text>',
        f'<rect x="{badge_x}" y="8" width="{bw}" height="20" rx="4" ry="4" fill="{_C.ground}" stroke="{_C.hairline}" stroke-width="1"/>',
        f'<text class="badge" x="{badge_x + bw/2.0:.1f}" y="22" fill="{_C.accent}" font-size="9" font-weight="bold" text-anchor="middle">{badge_txt}</text>',
        f'<rect x="{fx:.1f}" y="{fy:.1f}" width="{side:.1f}" height="{side:.1f}" fill="{_C.ground}" stroke="{_C.hairline}" stroke-width="1"/>',
        f'<defs><clipPath id="smith-clip"><circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r_unit:.1f}"/></clipPath></defs>',
        svg_clip_def("smith-frame", fx, fy, side, side),
        f'<circle class="unit-circle" cx="{cx:.1f}" cy="{cy:.1f}" r="{r_unit:.1f}" fill="none" stroke="{_C.hairline}" stroke-width="1.5"/>',
        f'<line x1="{cx - r_unit:.1f}" y1="{cy:.1f}" x2="{cx + r_unit:.1f}" y2="{cy:.1f}" stroke="{_C.secondary}"/>',
    ]

    for r_val in [0.2, 0.5, 1.0, 2.0, 5.0]:
        uc = r_val / (r_val + 1.0)
        rho = 1.0 / (r_val + 1.0)
        svg.append(f'<circle cx="{cx + uc * r_unit:.1f}" cy="{cy:.1f}" r="{rho * r_unit:.1f}" fill="none" stroke="{_C.hairline}" stroke-dasharray="2,2"/>')
        u_tick = (r_val - 1.0) / (r_val + 1.0)
        svg.append(f'<text class="r-label" x="{cx + u_tick * r_unit:.1f}" y="{cy - 3:.1f}" fill="{_C.secondary}" font-size="7" text-anchor="middle">{r_val:g}</text>')
    svg.append(f'<text x="{cx + r_unit - 3:.1f}" y="{cy - 3:.1f}" fill="{_C.secondary}" font-size="8" text-anchor="end">∞</text>')

    for x_val in [0.2, 0.5, 1.0, 2.0]:
        for sign in (1.0, -1.0):
            x_signed = sign * x_val
            c_x = cx + 1.0 * r_unit
            c_y = cy - (1.0 / x_signed) * r_unit
            rad_px = (1.0 / abs(x_signed)) * r_unit
            svg.append(f'<circle cx="{c_x:.1f}" cy="{c_y:.1f}" r="{rad_px:.1f}" fill="none" stroke="{_C.hairline}" stroke-dasharray="2,2" clip-path="url(#smith-clip)"/>')
            g_edge = (complex(0.0, x_signed) - 1.0) / (complex(0.0, x_signed) + 1.0)
            lx = cx + g_edge.real * (r_unit + 9.0)
            ly = cy - g_edge.imag * (r_unit + 9.0) + 3.0
            svg.append(f'<text class="x-label" x="{lx:.1f}" y="{ly:.1f}" fill="{_C.secondary}" font-size="7" text-anchor="middle">{"+" if sign > 0 else "−"}j{x_val:g}</text>')

    if gamma is not None:
        u_px = cx + gamma.real * r_unit
        v_px = cy - gamma.imag * r_unit
        svg.append('<g clip-path="url(#smith-frame)">')
        if 1e-4 < mag_g <= 1.0 + 1e-12:
            svg.append(f'<circle class="vswr-circle" cx="{cx:.1f}" cy="{cy:.1f}" r="{mag_g * r_unit:.1f}" fill="none" stroke="{_C.accent}" stroke-dasharray="4,3"/>')
        svg.append(f'<line x1="{cx:.1f}" y1="{cy:.1f}" x2="{u_px:.1f}" y2="{v_px:.1f}" stroke="{_C.error_ink}" stroke-width="1.8"/>')
        svg.append(f'<circle class="data-gamma" cx="{u_px:.1f}" cy="{v_px:.1f}" r="4.5" fill="{_C.error_ink}" stroke="{_C.card}" stroke-width="1.5"/>')
        svg.append(f'<text x="{u_px + 8:.1f}" y="{v_px - 4:.1f}" fill="{_C.error_ink}" font-size="9" font-weight="bold">z_L</text>')
        y_u_px = cx - gamma.real * r_unit
        y_v_px = cy + gamma.imag * r_unit
        svg.append(f'<circle class="data-y" cx="{y_u_px:.1f}" cy="{y_v_px:.1f}" r="4" fill="{_C.success_ink}" stroke="{_C.card}" stroke-width="1.2"/>')
        svg.append(f'<text x="{y_u_px + 8:.1f}" y="{y_v_px - 4:.1f}" fill="{_C.success_ink}" font-size="9" font-weight="bold">y_L</text>')
        svg.append('</g>')
    if note:
        svg.append(f'<text class="note" x="12" y="{height - 8}" fill="{_C.error_ink}" font-size="8">{note}</text>')

    svg.append("</svg>")
    return svg_portable("\n".join(svg))
