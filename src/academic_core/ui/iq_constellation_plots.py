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
from academic_core.ui.signals_plot_common import svg_portable
from academic_core.ui.signals_plot_common import (  # svg_helpers_marker
    _rgba, svg_text, is_finite, finite_values, finite_runs, svg_polylines, svg_clip_def,
    clamp, nice_ticks, fmt_tick, svg_y_ticks, svg_x_ticks, svg_empty,
)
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
        n_hidden = 0
        for i_val, q_val in self.noisy_points:
            if not (is_finite(i_val) and is_finite(q_val)):
                n_hidden += 1
                continue
            px, py = sx(i_val), sy(q_val)
            if plot_rect.contains(px, py):
                p.drawEllipse(QPointF(px, py), 2.2, 2.2)
            else:
                n_hidden += 1
        if n_hidden:
            p.setFont(QFont(p.font().family(), 7))
            p.setPen(QColor(tk.warning_ink))
            p.drawText(QRectF(plot_rect.left() + 4, plot_rect.bottom() - 14, plot_rect.width() - 8, 12),
                       int(Qt.AlignmentFlag.AlignRight), f"{n_hidden} punto(s) fuera de rango o no finitos omitidos")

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

def constellation_decision_boundaries(ideal_points):
    """Minimum-distance decision boundaries for two exact geometries.

    * ``("grid", i_cuts, q_cuts)`` when the points are the full Cartesian
      product of their distinct I and Q coordinates (square/rectangular QAM,
      QPSK, BPSK): boundaries are the midpoints between consecutive values.
    * ``("psk", angles)`` when all points share one radius (> 0) and there
      are ≥ 3 of them: boundaries are the angular bisectors between
      consecutive points.
    * ``("none",)`` otherwise (no boundaries are drawn rather than wrong ones).
    """
    pts = [(float(i), float(q)) for _, i, q in ideal_points if is_finite(i) and is_finite(q)]
    if len(pts) < 2:
        return ("none",)

    def _distinct(vals):
        out = []
        for v in sorted(vals):
            if not out or abs(v - out[-1]) > 1e-9:
                out.append(v)
        return out

    i_vals = _distinct(p[0] for p in pts)
    q_vals = _distinct(p[1] for p in pts)
    if len(i_vals) * len(q_vals) == len(pts) and all(
        any(abs(i - a) < 1e-9 and abs(q - b) < 1e-9 for i, q in pts) for a in i_vals for b in q_vals
    ):
        cuts = lambda v: [0.5 * (v[k] + v[k + 1]) for k in range(len(v) - 1)]
        return ("grid", cuts(i_vals), cuts(q_vals))
    radii = [math.hypot(i, q) for i, q in pts]
    if len(pts) >= 3 and radii[0] > 1e-12 and max(radii) - min(radii) < 1e-9 * max(1.0, radii[0]):
        angs = sorted(math.atan2(q, i) % (2 * math.pi) for i, q in pts)
        bis = []
        for k, a in enumerate(angs):
            b = angs[(k + 1) % len(angs)] + (2 * math.pi if k == len(angs) - 1 else 0.0)
            bis.append(((a + b) / 2.0) % (2 * math.pi))
        return ("psk", bis)
    return ("none",)


def export_constellation_svg(
    modulation_kind: str,
    ideal_points: Sequence[Tuple[str, float, float]],
    noisy_points: Sequence[Tuple[float, float]],
    eb_n0_db: float,
    pb_theoretical: float = 0.0,
    width: int = 400,
    height: int = 400,
) -> str:
    """Generate standalone vector SVG for I/Q constellation and noisy scatter cloud.

    Contract (SIG-GAP-02): square plot with equal I/Q scale and labelled
    ticks (``tick-x``/``tick-y``) on that scale; ideal symbols are
    ``class="data-ideal"`` circles with their bit labels in ink colour
    (legible in light and dark themes); received samples are
    ``class="data-noisy"``; received samples outside the plot or non-finite
    are not drawn but counted in a ``class="note"``; decision boundaries
    (``class="decision"``) come from :func:`constellation_decision_boundaries`
    (geometry of the given points, not the modulation name).
    """
    ml, mr, mt, mb = 40, 30, 35, 30
    w, h = width - ml - mr, height - mt - mb
    side = min(w, h)
    cx, cy = ml + w / 2.0, mt + h / 2.0
    ideal = [(b, float(i), float(q)) for b, i, q in ideal_points if is_finite(i) and is_finite(q)]
    scale_val = 1.6
    if ideal:
        max_c = max(max(abs(i), abs(q)) for _, i, q in ideal)
        scale_val = max(1.2, max_c * 1.35)

    def sx(i_val: float) -> float:
        return cx + (i_val / scale_val) * (side / 2.0)

    def sy(q_val: float) -> float:
        return cy - (q_val / scale_val) * (side / 2.0)

    r_unit = (1.0 / scale_val) * (side / 2.0)
    plot_x = cx - side / 2.0
    plot_y = cy - side / 2.0

    kind = svg_text(modulation_kind)
    badge_txt = f"{kind} | Eb/N0={eb_n0_db:.1f} dB"
    if is_finite(pb_theoretical) and pb_theoretical > 0:
        badge_txt += f" | Pb={pb_theoretical:.2e}"
    bw = 210 if pb_theoretical > 0 else 150
    badge_x = width - bw - 12

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" style="background:{_C.card}; font-family:sans-serif;">',
        svg_clip_def("iq-clip", plot_x, plot_y, side, side),
        f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="6" ry="6" fill="{_C.card}" stroke="{_C.hairline}" stroke-width="1"/>',
        f'<text x="12" y="22" fill="{_C.ink}" font-size="11" font-weight="bold">Constel·lació I/Q: {kind}</text>',
        f'<rect x="{badge_x}" y="8" width="{bw}" height="20" rx="4" ry="4" fill="{_C.ground}" stroke="{_C.hairline}" stroke-width="1"/>',
        f'<text x="{badge_x + bw/2.0:.1f}" y="22" fill="{_C.accent}" font-size="9" font-weight="bold" text-anchor="middle">{badge_txt}</text>',
        f'<rect x="{plot_x:.1f}" y="{plot_y:.1f}" width="{side:.1f}" height="{side:.1f}" fill="{_C.ground}" stroke="{_C.hairline}" stroke-width="1"/>',
        f'<line x1="{plot_x:.1f}" y1="{cy:.1f}" x2="{plot_x + side:.1f}" y2="{cy:.1f}" stroke="{_C.secondary}" stroke-dasharray="3,3"/>',
        f'<line x1="{cx:.1f}" y1="{plot_y:.1f}" x2="{cx:.1f}" y2="{plot_y + side:.1f}" stroke="{_C.secondary}" stroke-dasharray="3,3"/>',
    ]
    if r_unit <= side / 2.0:
        svg.append(f'<circle class="unit-circle" cx="{cx:.1f}" cy="{cy:.1f}" r="{r_unit:.1f}" fill="none" stroke="{_C.hairline}" stroke-dasharray="2,2"/>')

    for tick_val in nice_ticks(-scale_val, scale_val, 6):
        if tick_val == 0.0:
            continue
        tx, ty = sx(tick_val), sy(tick_val)
        svg.append(f'<line x1="{tx:.1f}" y1="{cy - 3:.1f}" x2="{tx:.1f}" y2="{cy + 3:.1f}" stroke="{_C.secondary}"/>')
        svg.append(f'<text class="tick-x" x="{tx:.1f}" y="{cy + 13:.1f}" fill="{_C.secondary}" font-size="8" text-anchor="middle">{fmt_tick(tick_val)}</text>')
        svg.append(f'<line x1="{cx - 3:.1f}" y1="{ty:.1f}" x2="{cx + 3:.1f}" y2="{ty:.1f}" stroke="{_C.secondary}"/>')
        svg.append(f'<text class="tick-y" x="{cx + 6:.1f}" y="{ty + 3:.1f}" fill="{_C.secondary}" font-size="8" text-anchor="start">{fmt_tick(tick_val)}</text>')

    svg.append(f'<text x="{plot_x + side - 6:.1f}" y="{cy - 6:.1f}" fill="{_C.secondary}" font-size="9" font-weight="bold" text-anchor="end">I</text>')
    svg.append(f'<text x="{cx + 6:.1f}" y="{plot_y + 14:.1f}" fill="{_C.secondary}" font-size="9" font-weight="bold" text-anchor="start">Q</text>')

    svg.append('<g clip-path="url(#iq-clip)">')
    bnd = constellation_decision_boundaries(ideal)
    if bnd[0] == "grid":
        for b_val in bnd[1]:
            svg.append(f'<line class="decision" data-i="{b_val!r}" x1="{sx(b_val):.1f}" y1="{plot_y:.1f}" x2="{sx(b_val):.1f}" y2="{plot_y + side:.1f}" stroke="{_C.hairline}" stroke-dasharray="3,2"/>')
        for b_val in bnd[2]:
            svg.append(f'<line class="decision" data-q="{b_val!r}" x1="{plot_x:.1f}" y1="{sy(b_val):.1f}" x2="{plot_x + side:.1f}" y2="{sy(b_val):.1f}" stroke="{_C.hairline}" stroke-dasharray="3,2"/>')
    elif bnd[0] == "psk":
        for ang in bnd[1]:
            rx = cx + math.cos(ang) * side
            ry = cy - math.sin(ang) * side
            svg.append(f'<line class="decision" data-angle="{ang!r}" x1="{cx:.1f}" y1="{cy:.1f}" x2="{rx:.1f}" y2="{ry:.1f}" stroke="{_C.hairline}" stroke-dasharray="4,2"/>')

    hidden = 0
    for pt in noisy_points:
        i_val, q_val = pt[0], pt[1]
        if not (is_finite(i_val) and is_finite(q_val)):
            hidden += 1
            continue
        px, py = sx(i_val), sy(q_val)
        if plot_x <= px <= plot_x + side and plot_y <= py <= plot_y + side:
            svg.append(f'<circle class="data-noisy" cx="{px:.1f}" cy="{py:.1f}" r="2.2" fill="{_C.accent}" fill-opacity="0.45"/>')
        else:
            hidden += 1

    for bits, i_val, q_val in ideal:
        px, py = sx(i_val), sy(q_val)
        svg.append(f'<circle class="data-ideal" cx="{px:.1f}" cy="{py:.1f}" r="4.5" fill="{_C.error_ink}" stroke="{_C.ground}" stroke-width="1.2"/>')
        ox = 7 if i_val >= 0 else -24
        oy = -6 if q_val >= 0 else 14
        svg.append(f'<text class="bits" x="{px + ox:.1f}" y="{py + oy:.1f}" fill="{_C.ink}" font-size="9" font-weight="bold">{svg_text(bits)}</text>')
    svg.append('</g>')
    if hidden:
        svg.append(f'<text class="note" x="{plot_x:.1f}" y="{plot_y + side + 14:.1f}" fill="{_C.secondary}" font-size="8">{hidden} muestra(s) recibida(s) fuera de escala o no finitas</text>')

    svg.append("</svg>")
    return svg_portable("\n".join(svg))
