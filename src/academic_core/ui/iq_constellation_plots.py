"""Widget de constelacion I/Q y su exportador SVG."""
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
# 12. ConstellationPlotWidget (TRS: I/Q Complex Plane & AWGN Scatter Cloud)
# ---------------------------------------------------------------------------

class ConstellationPlotWidget(QWidget):
    """Diagrama de Constel·lació I/Q al pla complex amb punts ideals, fronteres i soroll AWGN."""

    def __init__(self, title: str = "Diagrama de Constelación I/Q", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.title = title
        self.modulation_kind = "QPSK"
        self.ideal_points: List[Tuple[str, float, float]] = []  # (bits, i, q)
        self.noisy_points: List[Tuple[float, float]] = []       # (i, q)
        self.eb_n0_db: float = 10.0
        self.pb_theoretical: float = 0.0
        self.show_boundaries: bool = True
        self.evm_report: Optional[Any] = None
        self.mapping_scheme: str = "gray"
        self.setMinimumHeight(240)
        self.setAccessibleName(title)

    def set_constellation_data(
        self,
        modulation_kind: str,
        ideal_points: Sequence[Tuple[str, float, float]],
        noisy_points: Sequence[Tuple[float, float]],
        eb_n0_db: float,
        pb_theoretical: float = 0.0,
        evm_report: Optional[Any] = None,
        mapping_scheme: str = "gray",
    ) -> None:
        """Set constellation configuration and simulated noisy points."""
        self.modulation_kind = modulation_kind
        self.ideal_points = list(ideal_points)
        self.noisy_points = list(noisy_points)
        self.eb_n0_db = eb_n0_db
        self.pb_theoretical = pb_theoretical
        self.evm_report = evm_report
        self.mapping_scheme = mapping_scheme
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

        # Info badge (top right)
        if self.evm_report is not None:
            badge_text = f"{self.modulation_kind} ({self.mapping_scheme.upper()}) | EVM={self.evm_report.evm_rms_pct:.1f}% | MER={self.evm_report.mer_db:.1f} dB"
            bw = 310.0
        else:
            badge_text = f"{self.modulation_kind} | Eb/N0={self.eb_n0_db:.1f} dB"
            if self.pb_theoretical > 0:
                badge_text += f" | Pb={self.pb_theoretical:.2e}"
            bw = 220.0 if self.pb_theoretical > 0 else 150.0

        p.setFont(QFont(p.font().family(), 7.5, QFont.Weight.Bold))
        badge_rect = QRectF(w_full - bw - 12, 6, bw, 20)
        p.setBrush(QBrush(QColor(tk.field)))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRoundedRect(badge_rect, 4.0, 4.0)
        p.setPen(QColor(tk.accent))
        p.drawText(badge_rect, int(Qt.AlignmentFlag.AlignCenter), badge_text)

        # Plot viewport
        ml, mr, mt, mb = 40, 30, 34, 28
        w = max(10, w_full - ml - mr)
        h = max(10, h_full - mt - mb)
        side = min(w, h)
        cx = ml + w / 2.0
        cy = mt + h / 2.0
        plot_rect = QRectF(cx - side / 2.0, cy - side / 2.0, side, side)

        # Background frame
        p.fillRect(plot_rect, QBrush(QColor(tk.field)))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRect(plot_rect)

        # Coordinate scale
        scale_val = 1.6
        if self.ideal_points:
            max_coord = max(max(abs(i), abs(q)) for _, i, q in self.ideal_points)
            scale_val = max(1.2, max_coord * 1.35)

        def sx(i_val: float) -> float:
            return cx + (i_val / scale_val) * (side / 2.0)

        def sy(q_val: float) -> float:
            return cy - (q_val / scale_val) * (side / 2.0)

        # Axes
        p.setPen(QPen(QColor(tk.secondary), 1.0, Qt.PenStyle.DashLine))
        p.drawLine(QPointF(plot_rect.left(), cy), QPointF(plot_rect.right(), cy))
        p.drawLine(QPointF(cx, plot_rect.top()), QPointF(cx, plot_rect.bottom()))

        # Axis ticks & labels
        p.setFont(QFont(p.font().family(), 6.5))
        for tick_val in (-1.0, -0.5, 0.5, 1.0):
            if abs(tick_val) <= scale_val:
                # I axis tick
                tx = sx(tick_val)
                p.setPen(QPen(QColor(tk.secondary), 0.8))
                p.drawLine(QPointF(tx, cy - 3), QPointF(tx, cy + 3))
                p.drawText(QRectF(tx - 15, cy + 4, 30, 12), int(Qt.AlignmentFlag.AlignCenter), f"{tick_val:+.1f}")
                # Q axis tick
                ty = sy(tick_val)
                p.drawLine(QPointF(cx - 3, ty), QPointF(cx + 3, ty))
                p.drawText(QRectF(cx + 5, ty - 6, 25, 12), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), f"{tick_val:+.1f}")

        # Axis titles
        p.setFont(QFont(p.font().family(), 7, QFont.Weight.Bold))
        p.setPen(QColor(tk.secondary))
        p.drawText(QRectF(plot_rect.right() - 25, cy - 16, 20, 14), int(Qt.AlignmentFlag.AlignRight), "I")
        p.drawText(QRectF(cx + 6, plot_rect.top() + 4, 20, 14), int(Qt.AlignmentFlag.AlignLeft), "Q")

        # Unit circle reference
        p.setPen(QPen(QColor(tk.hairline), 1.0, Qt.PenStyle.DotLine))
        p.setBrush(Qt.BrushStyle.NoBrush)
        r_unit = (1.0 / scale_val) * (side / 2.0)
        p.drawEllipse(QPointF(cx, cy), r_unit, r_unit)

        # Decision boundaries
        if self.show_boundaries:
            p.setPen(QPen(QColor(tk.hairline), 0.9, Qt.PenStyle.DashDotLine))
            mod_up = self.modulation_kind.upper()
            if "BPSK" in mod_up:
                p.drawLine(QPointF(cx, plot_rect.top()), QPointF(cx, plot_rect.bottom()))
            elif "QPSK" in mod_up:
                p.drawLine(QPointF(plot_rect.left(), cy), QPointF(plot_rect.right(), cy))
                p.drawLine(QPointF(cx, plot_rect.top()), QPointF(cx, plot_rect.bottom()))
            elif "8-PSK" in mod_up or "PSK8" in mod_up:
                for k in range(8):
                    angle = (2 * k + 1) * math.pi / 8.0
                    rx = cx + math.cos(angle) * (side / 2.0)
                    ry = cy - math.sin(angle) * (side / 2.0)
                    p.drawLine(QPointF(cx, cy), QPointF(rx, ry))
            elif "16-QAM" in mod_up or "QAM16" in mod_up:
                norm16 = 1.0 / math.sqrt(10.0)
                for b_val in [-2.0 * norm16, 0.0, 2.0 * norm16]:
                    p.drawLine(QPointF(sx(b_val), plot_rect.top()), QPointF(sx(b_val), plot_rect.bottom()))
                    p.drawLine(QPointF(plot_rect.left(), sy(b_val)), QPointF(plot_rect.right(), sy(b_val)))
            elif "64-QAM" in mod_up or "QAM64" in mod_up:
                norm64 = 1.0 / math.sqrt(42.0)
                for b_k in range(-6, 7, 2):
                    b_val = float(b_k) * norm64
                    p.drawLine(QPointF(sx(b_val), plot_rect.top()), QPointF(sx(b_val), plot_rect.bottom()))
                    p.drawLine(QPointF(plot_rect.left(), sy(b_val)), QPointF(plot_rect.right(), sy(b_val)))
            elif "256-QAM" in mod_up or "QAM256" in mod_up:
                norm256 = 1.0 / math.sqrt(170.0)
                for b_k in range(-14, 15, 2):
                    b_val = float(b_k) * norm256
                    p.drawLine(QPointF(sx(b_val), plot_rect.top()), QPointF(sx(b_val), plot_rect.bottom()))
                    p.drawLine(QPointF(plot_rect.left(), sy(b_val)), QPointF(plot_rect.right(), sy(b_val)))
            elif "16-APSK" in mod_up or "APSK16" in mod_up:
                gamma = 2.6
                r1 = math.sqrt(16.0 / (4.0 + 12.0 * (gamma ** 2)))
                r_mid = (r1 + gamma * r1) / 2.0
                p_r_mid = (r_mid / scale_val) * (side / 2.0)
                p.drawEllipse(QPointF(cx, cy), p_r_mid, p_r_mid)

        # Noisy symbol scatter cloud
        cloud_color = QColor(tk.accent)
        cloud_color.setAlpha(110)
        p.setBrush(QBrush(cloud_color))
        p.setPen(Qt.PenStyle.NoPen)
        for i_val, q_val in self.noisy_points:
            px, py = sx(i_val), sy(q_val)
            if plot_rect.contains(px, py):
                p.drawEllipse(QPointF(px, py), 2.2, 2.2)

        # Ideal constellation markers and bit labels
        p.setFont(QFont(p.font().family(), 7.5, QFont.Weight.Bold))
        draw_labels = len(self.ideal_points) <= 32
        for bits, i_val, q_val in self.ideal_points:
            px, py = sx(i_val), sy(q_val)
            # Dot
            p.setBrush(QBrush(QColor(tk.error_ink)))
            p.setPen(QPen(QColor(tk.card), 1.2))
            p.drawEllipse(QPointF(px, py), 4.0 if draw_labels else 2.5, 4.0 if draw_labels else 2.5)
            # Bit text (when not overwhelming)
            if draw_labels:
                p.setPen(QColor(tk.ink))
                offset_x = 6 if i_val >= 0 else -28
                offset_y = -6 if q_val >= 0 else 12
                p.drawText(QRectF(px + offset_x, py + offset_y, 40, 16), int(Qt.AlignmentFlag.AlignLeft), bits)


# ---------------------------------------------------------------------------
# Standalone Vector SVG Generators for TRS Plots (Pure Python)
# ---------------------------------------------------------------------------

def export_constellation_svg(
    modulation_kind: str,
    ideal_points: Sequence[Tuple[str, float, float]],
    noisy_points: Sequence[Tuple[float, float]],
    eb_n0_db: float,
    pb_theoretical: float = 0.0,
    width: int = 400,
    height: int = 400,
) -> str:
    """Generate standalone vector SVG for I/Q constellation and noisy scatter cloud."""
    ml, mr, mt, mb = 40, 30, 35, 30
    w, h = width - ml - mr, height - mt - mb
    side = min(w, h)
    cx, cy = ml + w / 2.0, mt + h / 2.0
    scale_val = 1.6
    if ideal_points:
        max_c = max(max(abs(i), abs(q)) for _, i, q in ideal_points)
        scale_val = max(1.2, max_c * 1.35)

    def sx(i_val: float) -> float:
        return cx + (i_val / scale_val) * (side / 2.0)

    def sy(q_val: float) -> float:
        return cy - (q_val / scale_val) * (side / 2.0)

    r_unit = (1.0 / scale_val) * (side / 2.0)
    plot_x = cx - side / 2.0
    plot_y = cy - side / 2.0

    badge_txt = f"{modulation_kind} | Eb/N0={eb_n0_db:.1f} dB"
    if pb_theoretical > 0:
        badge_txt += f" | Pb={pb_theoretical:.2e}"
    bw = 210 if pb_theoretical > 0 else 150
    badge_x = width - bw - 12

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}f" style="background:{_C.card}; font-family:sans-serif;">',
        f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}f" rx="6" ry="6" fill="{_C.card}" stroke="{_C.hairline}" stroke-width="1"/>',
        f'<text x="12" y="22" fill="{_C.ink}" font-size="11" font-weight="bold">Constel·lació I/Q: {modulation_kind}</text>',
        f'<rect x="{badge_x}" y="8" width="{bw}f" height="20" rx="4" ry="4" fill="{_C.ground}" stroke="{_C.hairline}" stroke-width="1"/>',
        f'<text x="{badge_x + bw/2.0:.1f}f" y="22" fill="{_C.accent}" font-size="9" font-weight="bold" text-anchor="middle">{badge_txt}</text>',
        f'<rect x="{plot_x:.1f}" y="{plot_y:.1f}" width="{side:.1f}" height="{side:.1f}f" fill="{_C.ground}" stroke="{_C.hairline}" stroke-width="1"/>',
        f'<line x1="{plot_x:.1f}" y1="{cy:.1f}" x2="{plot_x + side:.1f}" y2="{cy:.1f}f" stroke="{_C.secondary}" stroke-dasharray="3,3"/>',
        f'<line x1="{cx:.1f}" y1="{plot_y:.1f}" x2="{cx:.1f}" y2="{plot_y + side:.1f}f" stroke="{_C.secondary}" stroke-dasharray="3,3"/>',
        f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r_unit:.1f}f" fill="none" stroke="{_C.hairline}" stroke-dasharray="2,2"/>',
    ]

    for tick_val in (-1.0, -0.5, 0.5, 1.0):
        if abs(tick_val) <= scale_val:
            tx = sx(tick_val)
            ty = sy(tick_val)
            svg.append(f'<line x1="{tx:.1f}" y1="{cy - 3:.1f}" x2="{tx:.1f}" y2="{cy + 3:.1f}f" stroke="{_C.secondary}"/>')
            svg.append(f'<text x="{tx:.1f}" y="{cy + 13:.1f}f" fill="{_C.secondary}" font-size="8" text-anchor="middle">{tick_val:+.1f}</text>')
            svg.append(f'<line x1="{cx - 3:.1f}" y1="{ty:.1f}" x2="{cx + 3:.1f}" y2="{ty:.1f}f" stroke="{_C.secondary}"/>')
            svg.append(f'<text x="{cx + 6:.1f}" y="{ty + 3:.1f}f" fill="{_C.secondary}" font-size="8" text-anchor="start">{tick_val:+.1f}</text>')

    svg.append(f'<text x="{plot_x + side - 6:.1f}" y="{cy - 6:.1f}f" fill="{_C.secondary}" font-size="9" font-weight="bold" text-anchor="end">I</text>')
    svg.append(f'<text x="{cx + 6:.1f}" y="{plot_y + 14:.1f}f" fill="{_C.secondary}" font-size="9" font-weight="bold" text-anchor="start">Q</text>')

    mod_up = modulation_kind.upper()
    if "8-PSK" in mod_up or "PSK8" in mod_up:
        for k in range(8):
            ang = (2 * k + 1) * math.pi / 8.0
            rx = cx + math.cos(ang) * (side / 2.0)
            ry = cy - math.sin(ang) * (side / 2.0)
            svg.append(f'<line x1="{cx:.1f}" y1="{cy:.1f}" x2="{rx:.1f}" y2="{ry:.1f}f" stroke="{_C.hairline}" stroke-dasharray="4,2"/>')
    elif "16-QAM" in mod_up or "QAM16" in mod_up:
        norm16 = 1.0 / math.sqrt(10.0)
        for b_val in [-2.0 * norm16, 2.0 * norm16]:
            bx = sx(b_val)
            by = sy(b_val)
            svg.append(f'<line x1="{bx:.1f}" y1="{plot_y:.1f}" x2="{bx:.1f}" y2="{plot_y + side:.1f}f" stroke="{_C.hairline}" stroke-dasharray="3,2"/>')
            svg.append(f'<line x1="{plot_x:.1f}" y1="{by:.1f}" x2="{plot_x + side:.1f}" y2="{by:.1f}f" stroke="{_C.hairline}" stroke-dasharray="3,2"/>')

    for i_val, q_val in noisy_points:
        px, py = sx(i_val), sy(q_val)
        if plot_x <= px <= plot_x + side and plot_y <= py <= plot_y + side:
            svg.append(f'<circle cx="{px:.1f}" cy="{py:.1f}f" r="2.2" fill="{_C.accent}" fill-opacity="0.45"/>')

    for bits, i_val, q_val in ideal_points:
        px, py = sx(i_val), sy(q_val)
        svg.append(f'<circle cx="{px:.1f}" cy="{py:.1f}f" r="4.5" fill="{_C.error_ink}" stroke="{_C.accent_ink}" stroke-width="1.2"/>')
        ox = 7 if i_val >= 0 else -24
        oy = -6 if q_val >= 0 else 14
        svg.append(f'<text x="{px + ox:.1f}" y="{py + oy:.1f}f" fill="{_C.accent_ink}" font-size="9" font-weight="bold">{bits}</text>')

    svg.append("</svg>")
    return "\n".join(svg)


