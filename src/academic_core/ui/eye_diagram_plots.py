"""Widget de diagrama de ojo (con persistencia) y su exportador SVG."""
from __future__ import annotations
from typing import Any, List, Optional, Sequence
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QImage,
    QPainter,
    QPainterPath,
    QPen,
    QPolygonF,
)
from PySide6.QtWidgets import QWidget
from academic_core.ui.theme import live as _C
from academic_core.ui.signals_plot_common import svg_portable
from academic_core.ui.signals_plot_common import (  # svg_helpers_marker
    _rgba, svg_text, is_finite, finite_values, finite_runs, svg_polylines, svg_clip_def,
    clamp, nice_ticks, fmt_tick, svg_y_ticks, svg_x_ticks, svg_empty,
)
from academic_core.ui.theme import current_tokens
from academic_core.ui.signals_plot_common import _tok

# ---------------------------------------------------------------------------
# 13. EyeDiagramPlotWidget (TRS: Baseband Eye Diagram & Synchronized Traces)
# ---------------------------------------------------------------------------

def tb_label(v: float) -> str:
    """Tick label of t = v·Tb: «0», «+Tb/2», «−3Tb/2», «+2Tb», else «+0.37Tb»."""
    n = round(2 * v)
    if abs(2 * v - n) > 1e-9:
        return f"{v:+.3g}Tb"
    if n == 0:
        return "0"
    sign = "+" if n > 0 else "-"
    n = abs(n)
    if n % 2 == 0:
        return f"{sign}Tb" if n == 2 else f"{sign}{n // 2}Tb"
    return f"{sign}Tb/2" if n == 1 else f"{sign}{n}Tb/2"


class EyeDiagramPlotWidget(QWidget):
    """Diagrama d'Ull (Eye Diagram) amb superposició de traces temporals, mapa de calor de persistència DSO i màscara ITU-T."""

    def __init__(self, title: str = "Diagrama de Ojo (Eye Diagram)", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.title = title
        self.traces: List[List[float]] = []
        self.t_trace: List[float] = []
        self.alpha: float = 0.35
        self.eye_height: float = 0.8
        self.eye_width: float = 0.7
        self.max_isi: float = 0.1
        self.persistence_data: Optional[Any] = None
        self.display_mode: str = "vector"  # "vector", "phosphor_heat", "phosphor_green"
        self.mask_region: Optional[Any] = None
        self.show_mask: bool = True
        self.setMinimumHeight(240)
        self.setAccessibleName(title)

    #: bit period in the units of ``t_trace`` (the tab uses t_sym = 1)
    t_sym: float = 1.0

    def set_eye_data(
        self,
        t_trace: Sequence[float],
        traces: Sequence[Sequence[float]],
        alpha: float,
        eye_height: float,
        eye_width: float,
        max_isi: float,
    ) -> None:
        """Set folded traces and calculated opening metrics."""
        self.t_trace = list(t_trace)
        self.traces = [list(tr) for tr in traces]
        self.alpha = alpha
        self.eye_height = eye_height
        self.eye_width = eye_width
        self.max_isi = max_isi
        self.persistence_data = None
        self.update()

    def set_persistence_data(
        self,
        data: Any,
        alpha: float = 0.35,
        mask: Optional[Any] = None,
        display_mode: str = "phosphor_heat",
    ) -> None:
        """Set 2D persistence density matrix and DSO metrics."""
        self.persistence_data = data
        self.alpha = alpha
        self.eye_height = getattr(data, "eye_height", 0.8)
        self.eye_width = getattr(data, "eye_width", 0.7)
        self.mask_region = mask
        self.display_mode = display_mode
        self.update()

    @staticmethod
    def _get_phosphor_color(val: float, mode: str) -> QColor:
        v = max(0.0, min(1.0, val))
        if mode == "phosphor_green":
            # Classic CRT DSO: Dark green -> Bright neon -> White
            if v <= 0.05:
                return _tok("ink", int(v * 20.0 * 180))
            elif v <= 0.4:
                frac = (v - 0.05) / 0.35
                return QColor(int(10 + frac * 20), int(20 + frac * 160), int(12 + frac * 40))
            elif v <= 0.8:
                frac = (v - 0.4) / 0.4
                return QColor(int(30 + frac * 120), int(180 + frac * 65), int(52 + frac * 120))
            else:
                frac = (v - 0.8) / 0.2
                return QColor(int(150 + frac * 105), int(245 + frac * 10), int(172 + frac * 83))
        else:
            # Phosphor Inferno (Heatmap): Navy -> Violet -> Crimson -> Orange -> Gold -> White
            if v <= 0.05:
                return _tok("ink", int(v * 20.0 * 200))
            elif v <= 0.25:
                frac = (v - 0.05) / 0.2
                return QColor(int(15 + frac * 50), int(12 + frac * 10), int(28 + frac * 90))
            elif v <= 0.5:
                frac = (v - 0.25) / 0.25
                return QColor(int(65 + frac * 135), int(22 + frac * 18), int(118 - frac * 38))
            elif v <= 0.75:
                frac = (v - 0.5) / 0.25
                return QColor(int(200 + frac * 45), int(40 + frac * 130), int(80 - frac * 60))
            else:
                frac = (v - 0.75) / 0.25
                return QColor(int(245 + frac * 10), int(170 + frac * 85), int(20 + frac * 235))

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
        if self.persistence_data is not None:
            jit_pp = getattr(self.persistence_data, "jitter_pp_sec", 0.0)
            q_val = getattr(self.persistence_data, "q_factor", 0.0)
            badge_text = f"α={self.alpha:.2f} | Apertura={self.eye_height:.3g} | Jitter pp={jit_pp:.3g} (u. t) | Q={q_val:.1f}"
            bw = 340.0
        else:
            badge_text = f"Roll-off α={self.alpha:.2f} | Apertura={self.eye_height:.3g} | ISI={self.max_isi * 100:.1f}%"
            bw = 270.0

        p.setFont(QFont(p.font().family(), 7.5, QFont.Weight.Bold))
        badge_rect = QRectF(w_full - bw - 12, 6, bw, 20)
        p.setBrush(QBrush(QColor(tk.field)))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRoundedRect(badge_rect, 4.0, 4.0)
        p.setPen(QColor(tk.accent))
        p.drawText(badge_rect, int(Qt.AlignmentFlag.AlignCenter), badge_text)

        ml, mr, mt, mb = 52, 25, 34, 28
        pw = max(10, w_full - ml - mr)
        ph = max(10, h_full - mt - mb)
        plot_rect = QRectF(ml, mt, pw, ph)

        p.fillRect(plot_rect, QBrush(QColor(tk.field)))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRect(plot_rect)

        if not self.traces and self.persistence_data is None:
            p.setPen(QColor(tk.secondary))
            p.drawText(plot_rect, int(Qt.AlignmentFlag.AlignCenter), "Sin trazas de ojo")
            return

        min_t, max_t = (-1.0, 1.0) if not self.t_trace else (min(self.t_trace), max(self.t_trace))
        max_v = 1.4
        if self.traces:
            max_v = max(1.2, max(max(abs(v) for v in tr) for tr in self.traces) * 1.1)

        def sx(t_val: float) -> float:
            return ml + (t_val - min_t) / max(1e-6, max_t - min_t) * pw

        def sy(v_val: float) -> float:
            return mt + ph / 2.0 - (v_val / max_v) * (ph / 2.0)

        # 1. Phosphor Persistence Heatmap (Raster rendering via QImage)
        if self.persistence_data is not None and self.display_mode in ("phosphor_heat", "phosphor_green"):
            gw = self.persistence_data.grid_width
            gh = self.persistence_data.grid_height
            img = QImage(gw, gh, QImage.Format.Format_ARGB32)
            for r in range(gh):
                for c in range(gw):
                    val = self.persistence_data.density_matrix[r][c]
                    col = self._get_phosphor_color(val, self.display_mode)
                    img.setPixelColor(c, r, col)
            p.drawImage(plot_rect, img)

        # Left Y-axis amplitude ticks & labels
        p.setFont(QFont(p.font().family(), 7))
        for v_tick in (1.0, 0.5, 0.0, -0.5, -1.0):
            yp = sy(v_tick)
            p.setPen(QPen(QColor(tk.hairline), 0.8, Qt.PenStyle.DotLine))
            p.drawLine(QPointF(ml, yp), QPointF(ml + pw, yp))
            p.setPen(QColor(tk.secondary))
            p.drawText(QRectF(ml - 48, yp - 7, 44, 14), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), f"{v_tick:+.1f}")

        # Bottom X-axis time ticks
        for i in range(5):
            t_val = min_t + i * (max_t - min_t) / 4.0
            xp = sx(t_val)
            p.setPen(QPen(QColor(tk.hairline), 0.8, Qt.PenStyle.DotLine))
            p.drawLine(QPointF(xp, mt), QPointF(xp, mt + ph))
            p.setPen(QColor(tk.secondary))
            lbl = tb_label(t_val / self.t_sym)
            p.drawText(QRectF(xp - 20, mt + ph + 4, 40, 16), int(Qt.AlignmentFlag.AlignCenter), lbl)

        # Baseline y = 0
        p.setPen(QPen(QColor(tk.secondary), 1.0, Qt.PenStyle.DashLine))
        y0 = sy(0.0)
        p.drawLine(QPointF(ml, y0), QPointF(ml + pw, y0))

        # Optimum sampling instant line at t = 0
        x_mid = sx(0.0)
        p.setPen(QPen(QColor(tk.error_ink), 1.2, Qt.PenStyle.DashDotLine))
        p.drawLine(QPointF(x_mid, mt), QPointF(x_mid, mt + ph))

        # 2. Vector traces (if vector mode or fallback)
        if self.traces and (self.display_mode == "vector" or self.persistence_data is None):
            trace_color = QColor(tk.accent)
            trace_color.setAlpha(85)
            p.setPen(QPen(trace_color, 1.4))

            for tr in self.traces:
                path = QPainterPath()
                first = True
                for t_val, v_val in zip(self.t_trace, tr):
                    pt = QPointF(sx(t_val), sy(v_val))
                    if first:
                        path.moveTo(pt)
                        first = False
                    else:
                        path.lineTo(pt)
                p.drawPath(path)

        # 3. ITU-T Eye Mask Polygon
        if self.mask_region is not None and self.show_mask:
            poly = self.mask_region.inner_polygon_normalized
            poly_pts = [QPointF(sx(tn), sy(vn)) for tn, vn in poly]
            p.setBrush(QBrush(_tok("error_ink", 45)))
            p.setPen(QPen(_tok("error_ink", 210), 1.4, Qt.PenStyle.DashLine))
            p.drawPolygon(QPolygonF(poly_pts))

            # Upper and Lower boundaries
            p.setPen(QPen(_tok("error_ink", 180), 1.0, Qt.PenStyle.DotLine))
            p.drawLine(QPointF(plot_rect.left(), sy(self.mask_region.upper_limit_v)), QPointF(plot_rect.right(), sy(self.mask_region.upper_limit_v)))
            p.drawLine(QPointF(plot_rect.left(), sy(self.mask_region.lower_limit_v)), QPointF(plot_rect.right(), sy(self.mask_region.lower_limit_v)))

            # Pass / Fail badge
            pass_status = getattr(self.persistence_data, "mask_pass", True) if self.persistence_data else True
            viol_count = getattr(self.persistence_data, "mask_violations_count", 0) if self.persistence_data else 0
            status_text = f"PASS: 0 Violaciones" if pass_status else f"FAIL: {viol_count} Violaciones"
            status_color = QColor(tk.success_ink) if pass_status else QColor(tk.error_ink)
            p.setFont(QFont(p.font().family(), 7, QFont.Weight.Bold))
            p.setBrush(QBrush(QColor(tk.field)))
            p.setPen(QPen(status_color, 1.2))
            badge_m = QRectF(plot_rect.right() - 145, plot_rect.top() + 6, 140, 18)
            p.drawRoundedRect(badge_m, 3, 3)
            p.setPen(status_color)
            p.drawText(badge_m, int(Qt.AlignmentFlag.AlignCenter), status_text)

        # Dimension Bracket for Eye Height at t = 0
        half_h = self.eye_height / 2.0
        y_top = sy(half_h)
        y_bot = sy(-half_h)
        p.setPen(QPen(QColor(tk.success_ink), 2.0))
        p.drawLine(QPointF(x_mid + 8, y_top), QPointF(x_mid + 8, y_bot))
        p.drawLine(QPointF(x_mid + 4, y_top), QPointF(x_mid + 12, y_top))
        p.drawLine(QPointF(x_mid + 4, y_bot), QPointF(x_mid + 12, y_bot))

        # Dimension text
        p.setFont(QFont(p.font().family(), 7.5, QFont.Weight.Bold))
        p.setPen(QColor(tk.success_ink))
        p.drawText(QRectF(x_mid + 15, (y_top + y_bot) / 2.0 - 8, 90, 16), int(Qt.AlignmentFlag.AlignLeft), f"Apertura: {self.eye_height:.2f}")


def export_eye_diagram_svg(
    t_trace: Sequence[float],
    traces: Sequence[Sequence[float]],
    alpha: float,
    eye_height: float,
    width: int = 500,
    height: int = 250,
) -> str:
    """Generate standalone vector SVG for baseband Eye Diagram.

    Contract (SIG-GAP-02): time axis labelled numerically in the units of
    ``t_trace`` (``tick-x``) and amplitude on a symmetric labelled scale
    (``tick-y``) that contains every finite sample; each trace is one or
    more ``class="data-trace"`` polylines (non-finite samples break it);
    the sampling instant t = 0 is marked (``class="sample-instant"``) only
    when 0 lies in the time span; ``eye_height`` is drawn as an absolute
    amplitude bar (``class="eye-opening"``) centred on 0 — it is an
    amplitude difference, not a percentage.
    """
    ml, mr, mt, mb = 52, 25, 34, 28
    pw, ph = width - ml - mr, height - mt - mb
    t_ok = finite_values(t_trace)
    all_v = [abs(v) for tr in traces for v in tr if is_finite(v)]
    if not t_ok or not all_v:
        return svg_empty(width, height, "Sin trazas")

    min_t, max_t = min(t_ok), max(t_ok)
    max_v = max(1.2, max(all_v) * 1.1)
    if is_finite(eye_height):
        max_v = max(max_v, abs(eye_height) / 2.0 * 1.1)

    def sx(t_val: float) -> float:
        return ml + (t_val - min_t) / max(1e-12, max_t - min_t) * pw

    def sy(v_val: float) -> float:
        return mt + ph / 2.0 - (v_val / max_v) * (ph / 2.0)

    bw = 220
    badge_x = width - bw - 12
    eh = float(eye_height) if is_finite(eye_height) else 0.0
    badge_txt = f"α={alpha:.2f} | Apertura={eh:.3g}"

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" style="background:{_C.card}; font-family:sans-serif;">',
        svg_clip_def("eye-clip", ml, mt, pw, ph),
        f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="6" ry="6" fill="{_C.card}" stroke="{_C.hairline}" stroke-width="1"/>',
        f'<text x="12" y="22" fill="{_C.ink}" font-size="11" font-weight="bold">Diagrama de Ojo (Eye Diagram)</text>',
        f'<rect x="{badge_x}" y="8" width="{bw}" height="20" rx="4" ry="4" fill="{_C.ground}" stroke="{_C.hairline}" stroke-width="1"/>',
        f'<text class="badge" x="{badge_x + bw/2.0:.1f}" y="22" fill="{_C.accent}" font-size="9" font-weight="bold" text-anchor="middle">{badge_txt}</text>',
        f'<rect x="{ml}" y="{mt}" width="{pw}" height="{ph}" fill="{_C.ground}" stroke="{_C.hairline}" stroke-width="1"/>',
    ]
    svg += svg_y_ticks(nice_ticks(-max_v, max_v, 5), sy, ml, ml + pw, color=_C.secondary, grid_color=_C.hairline)
    svg += svg_x_ticks(nice_ticks(min_t, max_t, 5), sx, mt, mt + ph, color=_C.secondary, grid_color=_C.hairline)
    svg.append(f'<line x1="{ml}" y1="{sy(0.0):.1f}" x2="{ml + pw}" y2="{sy(0.0):.1f}" stroke="{_C.secondary}" stroke-dasharray="3,3"/>')

    svg.append('<g clip-path="url(#eye-clip)">')
    for tr in traces:
        svg += svg_polylines(finite_runs(t_trace, tr), sx, sy,
                             f'class="data-trace" fill="none" stroke="{_C.accent}" stroke-width="1.3" stroke-opacity="0.35"')
    svg.append('</g>')

    if min_t <= 0.0 <= max_t:
        x_mid = sx(0.0)
        svg.append(f'<line class="sample-instant" x1="{x_mid:.1f}" y1="{mt}" x2="{x_mid:.1f}" y2="{mt + ph}" stroke="{_C.error_ink}" stroke-dasharray="3,3"/>')
    else:
        x_mid = ml + pw / 2.0
    if eh > 0.0:
        y_top, y_bot = sy(eh / 2.0), sy(-eh / 2.0)
        svg.append(f'<line class="eye-opening" x1="{x_mid + 8:.1f}" y1="{y_top:.1f}" x2="{x_mid + 8:.1f}" y2="{y_bot:.1f}" stroke="{_C.success_ink}" stroke-width="2"/>')
        svg.append(f'<line x1="{x_mid + 4:.1f}" y1="{y_top:.1f}" x2="{x_mid + 12:.1f}" y2="{y_top:.1f}" stroke="{_C.success_ink}" stroke-width="2"/>')
        svg.append(f'<line x1="{x_mid + 4:.1f}" y1="{y_bot:.1f}" x2="{x_mid + 12:.1f}" y2="{y_bot:.1f}" stroke="{_C.success_ink}" stroke-width="2"/>')
        svg.append(f'<text x="{x_mid + 16:.1f}" y="{(y_top + y_bot)/2.0 + 4:.1f}" fill="{_C.success_ink}" font-size="8" font-weight="bold">Apertura: {eh:.3g}</text>')
    svg.append(f'<text x="{ml + pw:.1f}" y="{mt + ph + 24:.1f}" fill="{_C.secondary}" font-size="7.5" text-anchor="end">t (unidades de t_trace)</text>')

    svg.append("</svg>")
    return svg_portable("\n".join(svg))
