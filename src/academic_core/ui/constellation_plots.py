"""Widgets de constelaciones, ojo y cascada BER."""
from __future__ import annotations
import math
from typing import Any, Dict, List, Optional, Sequence, Tuple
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
from academic_core.ui.theme import current_tokens
from academic_core.ui.signals_plot_common import _tok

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
# 13. EyeDiagramPlotWidget (TRS: Baseband Eye Diagram & Synchronized Traces)
# ---------------------------------------------------------------------------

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
            jit_pp = getattr(self.persistence_data, "jitter_pp_sec", 0.0) * 1000.0
            q_val = getattr(self.persistence_data, "q_factor", 0.0)
            badge_text = f"α={self.alpha:.2f} | Apertura={self.eye_height * 100:.1f}% | Jitter={jit_pp:.1f}ps | Q={q_val:.1f}"
            bw = 340.0
        else:
            badge_text = f"Roll-off α={self.alpha:.2f} | Apertura={self.eye_height * 100:.1f}% | ISI={self.max_isi * 100:.1f}%"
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
            lbl = "-Tb" if i == 0 else ("-Tb/2" if i == 1 else ("0" if i == 2 else ("+Tb/2" if i == 3 else "+Tb")))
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


def export_eye_diagram_svg(
    t_trace: Sequence[float],
    traces: Sequence[Sequence[float]],
    alpha: float,
    eye_height: float,
    width: int = 500,
    height: int = 250,
) -> str:
    """Generate standalone vector SVG for baseband Eye Diagram."""
    ml, mr, mt, mb = 52, 25, 34, 28
    pw, ph = width - ml - mr, height - mt - mb
    if not traces or not t_trace:
        return f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}"><text x="20" y="30" fill="{_C.secondary}">Sin trazas</text></svg>'

    min_t, max_t = min(t_trace), max(t_trace)
    max_v = max(1.2, max(max(abs(v) for v in tr) for tr in traces) * 1.1)

    def sx(t_val: float) -> float:
        return ml + (t_val - min_t) / max(1e-6, max_t - min_t) * pw

    def sy(v_val: float) -> float:
        return mt + ph / 2.0 - (v_val / max_v) * (ph / 2.0)

    bw = 220
    badge_x = width - bw - 12
    badge_txt = f"α={alpha:.2f} | Apertura={eye_height * 100:.1f}%"

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}f" style="background:{_C.card}; font-family:sans-serif;">',
        f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}f" rx="6" ry="6" fill="{_C.card}" stroke="{_C.hairline}" stroke-width="1"/>',
        f'<text x="12" y="22" fill="{_C.ink}" font-size="11" font-weight="bold">Diagrama de Ojo (Eye Diagram)</text>',
        f'<rect x="{badge_x}" y="8" width="{bw}f" height="20" rx="4" ry="4" fill="{_C.ground}" stroke="{_C.hairline}" stroke-width="1"/>',
        f'<text x="{badge_x + bw/2.0:.1f}f" y="22" fill="{_C.accent}" font-size="9" font-weight="bold" text-anchor="middle">{badge_txt}</text>',
        f'<rect x="{ml}" y="{mt}" width="{pw}" height="{ph}f" fill="{_C.ground}" stroke="{_C.hairline}" stroke-width="1"/>',
    ]

    for v_tick in (1.0, 0.5, 0.0, -0.5, -1.0):
        yp = sy(v_tick)
        svg.append(f'<line x1="{ml}" y1="{yp:.1f}" x2="{ml + pw}" y2="{yp:.1f}f" stroke="{_C.hairline}" stroke-dasharray="2,2"/>')
        svg.append(f'<text x="{ml - 8}" y="{yp + 3:.1f}f" fill="{_C.secondary}" font-size="8" text-anchor="end">{v_tick:+.1f}</text>')

    labels_x = ["-Tb", "-Tb/2", "0", "+Tb/2", "+Tb"]
    for i in range(5):
        t_val = min_t + i * (max_t - min_t) / 4.0
        xp = sx(t_val)
        svg.append(f'<line x1="{xp:.1f}" y1="{mt}" x2="{xp:.1f}" y2="{mt + ph}f" stroke="{_C.hairline}" stroke-dasharray="2,2"/>')
        lbl = labels_x[i] if i < len(labels_x) else f"{t_val:.1f}"
        svg.append(f'<text x="{xp:.1f}" y="{mt + ph + 15:.1f}f" fill="{_C.secondary}" font-size="8" text-anchor="middle">{lbl}</text>')

    svg.append(f'<line x1="{ml}" y1="{sy(0.0):.1f}" x2="{ml + pw}" y2="{sy(0.0):.1f}f" stroke="{_C.secondary}" stroke-dasharray="3,3"/>')

    x_mid = sx(0.0)
    svg.append(f'<line x1="{x_mid:.1f}" y1="{mt}" x2="{x_mid:.1f}" y2="{mt + ph}f" stroke="{_C.error_ink}" stroke-dasharray="3,3"/>')

    for tr in traces:
        pts = " ".join(f"{sx(t):.1f},{sy(v):.1f}" for t, v in zip(t_trace, tr))
        svg.append(f'<polyline points="{pts}f" fill="none" stroke="{_C.accent}" stroke-width="1.3" stroke-opacity="0.35"/>')

    half_h = eye_height / 2.0
    y_top = sy(half_h)
    y_bot = sy(-half_h)
    svg.append(f'<line x1="{x_mid + 8:.1f}" y1="{y_top:.1f}" x2="{x_mid + 8:.1f}" y2="{y_bot:.1f}f" stroke="{_C.success_ink}" stroke-width="2"/>')
    svg.append(f'<line x1="{x_mid + 4:.1f}" y1="{y_top:.1f}" x2="{x_mid + 12:.1f}" y2="{y_top:.1f}f" stroke="{_C.success_ink}" stroke-width="2"/>')
    svg.append(f'<line x1="{x_mid + 4:.1f}" y1="{y_bot:.1f}" x2="{x_mid + 12:.1f}" y2="{y_bot:.1f}f" stroke="{_C.success_ink}" stroke-width="2"/>')
    svg.append(f'<text x="{x_mid + 16:.1f}" y="{(y_top + y_bot)/2.0 + 4:.1f}f" fill="{_C.success_ink}" font-size="8" font-weight="bold">Apertura: {eye_height:.2f}</text>')

    svg.append("</svg>")
    return "\n".join(svg)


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


