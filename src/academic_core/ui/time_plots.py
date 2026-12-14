"""Widgets temporales: stem, convolucion, Gibbs y osciloscopio de audio."""
from __future__ import annotations
from typing import Any, Dict, List, Optional, Sequence, Tuple
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QPainter,
    QPen,
    QPolygonF,
)
from PySide6.QtWidgets import QWidget
from academic_core.ui.theme import live as _C
from academic_core.ui.theme import current_tokens
from academic_core.ui.signals_plot_common import _rgba, _tok

# ---------------------------------------------------------------------------
# 2. StemPlotWidget (Multi-Series Discrete Time DSP Plot)
# ---------------------------------------------------------------------------

class StemPlotWidget(QWidget):
    """Discrete-time stem-and-leaf plot for signals x[n] and impulse responses h[n]."""

    def __init__(self, title: str = "Señal Discreta", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.title = title
        self.series: List[Tuple[str, List[int], List[float], QColor]] = []
        self.envelope_curve: Optional[Tuple[List[float], List[float]]] = None
        self.setMinimumHeight(180)
        self.setAccessibleName(title)

    def set_discrete_series(
        self,
        name: str,
        n_indices: Sequence[int],
        values: Sequence[float],
        color: Optional[QColor] = None,
        envelope_curve: Optional[Tuple[List[float], List[float]]] = None,
    ) -> None:
        """Set primary discrete sequence with optional continuous envelope."""
        c = color or _tok("series0")
        self.series = [(name, list(n_indices), list(values), c)]
        self.envelope_curve = envelope_curve
        self.update()

    def add_series(
        self,
        name: str,
        n_indices: Sequence[int],
        values: Sequence[float],
        color: Optional[QColor] = None,
    ) -> None:
        """Add an additional discrete series for comparative visualization."""
        c = color or _tok("success_ink")
        self.series.append((name, list(n_indices), list(values), c))
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        tk = current_tokens()

        w, h = self.width(), self.height()

        # Outer card container
        p.fillRect(QRectF(0, 0, w, h), QColor(tk.card))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1.0, h - 1.0), 6, 6)

        ml, mr, mt, mb = 48, 20, 30, 26
        plot = QRectF(ml, mt, w - ml - mr, h - mt - mb)

        # Inner Plot Canvas (Double-Bezel Architecture)
        p.fillRect(plot, QColor(tk.field))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRoundedRect(plot, 4, 4)

        # Header Title
        p.setFont(QFont(p.font().family(), 9, QFont.Weight.Bold))
        p.setPen(QColor(tk.ink))
        p.drawText(QRectF(12, 8, w - 24, 18), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), self.title)

        if not self.series:
            p.setPen(QColor(tk.secondary))
            p.drawText(plot, int(Qt.AlignmentFlag.AlignCenter), "Sin datos")
            return

        all_ns = [n for _, ns, _, _ in self.series for n in ns]
        all_ys = [y for _, _, ys, _ in self.series for y in ys]
        if not all_ns:
            return

        min_n, max_n = min(all_ns), max(all_ns)
        span_n = max(1, max_n - min_n)
        min_y = min(0.0, min(all_ys))
        max_y = max(0.0, max(all_ys))
        span_y = max(1e-6, max_y - min_y) * 1.15

        def sx(n: float) -> float:
            return plot.left() + (n - min_n) / float(span_n) * plot.width()

        def sy(y: float) -> float:
            return plot.bottom() - (y - min_y) / span_y * plot.height()

        y_zero = sy(0.0)
        p.setPen(QPen(QColor(tk.secondary), 1.2))
        p.drawLine(QPointF(plot.left(), y_zero), QPointF(plot.right(), y_zero))

        # Y-axis amplitude ticks on the left
        p.setFont(QFont(p.font().family(), 7.5))
        p.setPen(QColor(tk.secondary))
        y_ticks = [min_y, 0.0, max_y] if min_y < 0 < max_y else [min_y, max_y]
        for y_t in sorted(set(round(val, 2) for val in y_ticks)):
            y_pos = sy(y_t)
            p.drawLine(QPointF(plot.left() - 4, y_pos), QPointF(plot.left(), y_pos))
            p.drawText(QRectF(0, y_pos - 7, ml - 6, 14), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), f"{y_t:.1g}")

        # Continuous envelope curve
        if self.envelope_curve:
            xs_env, ys_env = self.envelope_curve
            env_path = QPolygonF([QPointF(sx(x), sy(y)) for x, y in zip(xs_env, ys_env)])
            p.setPen(QPen(_tok("error_ink", 160), 1.5, Qt.PenStyle.DashLine))
            p.drawPolyline(env_path)

        # Stems
        for _, ns, ys, color in self.series:
            stem_pen = QPen(color, 1.8)
            head_brush = QBrush(color)
            p.setPen(stem_pen)
            for n, y in zip(ns, ys):
                x_pt = sx(n)
                y_pt = sy(y)
                p.drawLine(QPointF(x_pt, y_zero), QPointF(x_pt, y_pt))
                p.setBrush(head_brush)
                p.setPen(QPen(QColor(tk.card), 1.0))
                p.drawEllipse(QPointF(x_pt, y_pt), 3.8, 3.8)
                p.setPen(stem_pen)

        # X-axis ticks (sample index n)
        p.setFont(QFont(p.font().family(), 7.5))
        p.setPen(QColor(tk.secondary))
        step_tick = max(1, span_n // 8)
        for n_val in range(min_n, max_n + 1, step_tick):
            x_pos = sx(n_val)
            p.drawLine(QPointF(x_pos, plot.bottom()), QPointF(x_pos, plot.bottom() + 4))
            p.drawText(QRectF(x_pos - 15, plot.bottom() + 4, 30, 16), int(Qt.AlignmentFlag.AlignCenter), str(n_val))


# ---------------------------------------------------------------------------
# 9. ConvolutionRegimesPlotWidget (Shaded Transient & Permanent Regimes)
# ---------------------------------------------------------------------------

class ConvolutionRegimesPlotWidget(QWidget):
    """Continuous/discrete convolution curve with shaded transient & permanent regimes."""

    def __init__(self, title: str = "Regímenes de Convolución y(t)", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.title = title
        self.t_vals: List[float] = []
        self.y_vals: List[float] = []
        self.regimes: List[Dict[str, Any]] = []
        self.setMinimumHeight(180)
        self.setAccessibleName(title)

    def set_convolution_data(
        self,
        t_vals: Sequence[float],
        y_vals: Sequence[float],
        regimes: Sequence[Dict[str, Any]],
    ) -> None:
        """Set continuous/discrete convolution result with interval regime definitions."""
        self.t_vals = list(t_vals)
        self.y_vals = list(y_vals)
        self.regimes = list(regimes)
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        tk = current_tokens()

        w, h = self.width(), self.height()
        # Double-bezel outer card framing
        p.fillRect(QRectF(0, 0, w, h), QColor(tk.card))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1.0, h - 1.0), 6.0, 6.0)

        p.setFont(QFont(p.font().family(), 9, QFont.Weight.Bold))
        p.setPen(QColor(tk.ink))
        p.drawText(QRectF(12, 6, w - 24, 22), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), self.title)

        ml, mr, mt, mb = 52, 20, 32, 28
        plot = QRectF(ml, mt, w - ml - mr, h - mt - mb)
        p.fillRect(plot, QColor(tk.field))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRect(plot)

        if not self.t_vals or not self.y_vals:
            p.setPen(QColor(tk.secondary))
            p.drawText(plot, int(Qt.AlignmentFlag.AlignCenter), "Sin datos")
            return

        min_t, max_t = min(self.t_vals), max(self.t_vals)
        min_y = min(0.0, min(self.y_vals))
        max_y = max(1e-6, max(self.y_vals) * 1.15)

        # Top-right summary pill badge
        max_val = max(self.y_vals)
        max_idx = self.y_vals.index(max_val)
        t_peak = self.t_vals[max_idx]
        badge_text = f"Regímenes: {len(self.regimes)} | y_máx = {max_val:.2f} (t={t_peak:.2f})"
        p.setFont(QFont(p.font().family(), 7.5, QFont.Weight.Bold))
        badge_w = 230.0
        badge_rect = QRectF(w - badge_w - 12, 6, badge_w, 20)
        p.setBrush(QBrush(QColor(tk.field)))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRoundedRect(badge_rect, 4.0, 4.0)
        p.setPen(QColor(tk.accent))
        p.drawText(badge_rect, int(Qt.AlignmentFlag.AlignCenter), badge_text)

        def sx(t: float) -> float:
            return plot.left() + (t - min_t) / max(1e-6, max_t - min_t) * plot.width()

        def sy(y: float) -> float:
            return plot.bottom() - (y - min_y) / (max_y - min_y) * plot.height()

        # Y-axis ticks and labels
        p.setFont(QFont(p.font().family(), 7))
        for i in range(4):
            y_tick = min_y + i * (max_y - min_y) / 3.0
            yp = sy(y_tick)
            p.setPen(QPen(QColor(tk.hairline), 0.8, Qt.PenStyle.DotLine))
            p.drawLine(QPointF(plot.left(), yp), QPointF(plot.right(), yp))
            p.setPen(QColor(tk.secondary))
            p.drawText(QRectF(plot.left() - 48, yp - 7, 44, 14), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), f"{y_tick:.2f}")

        # X-axis ticks and labels
        for i in range(5):
            t_tick = min_t + i * (max_t - min_t) / 4.0
            xp = sx(t_tick)
            p.setPen(QPen(QColor(tk.hairline), 0.8, Qt.PenStyle.DotLine))
            p.drawLine(QPointF(xp, plot.top()), QPointF(xp, plot.bottom()))
            p.setPen(QColor(tk.secondary))
            p.drawText(QRectF(xp - 20, plot.bottom() + 4, 40, 16), int(Qt.AlignmentFlag.AlignCenter), f"{t_tick:.2g}")

        # Shaded regime intervals with labels
        reg_colors = [_tok("series0", 30), _tok("success_ink", 30), _tok("warning_ink", 30), _tok("series2", 30)]
        for i, reg in enumerate(self.regimes):
            t_start = reg.get("start", min_t)
            t_end = reg.get("end", max_t)
            x_st, x_en = sx(t_start), sx(t_end)
            r_rect = QRectF(x_st, plot.top(), x_en - x_st, plot.height())
            p.fillRect(r_rect, reg_colors[i % len(reg_colors)])

            p.setPen(QPen(QColor(tk.secondary), 1, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(x_st, plot.top()), QPointF(x_st, plot.bottom()))

            # Regime name pill at top
            reg_name = reg.get("name", f"Régimen {i+1}")
            p.setFont(QFont(p.font().family(), 7, QFont.Weight.Bold))
            rw = min(90.0, max(45.0, (x_en - x_st) * 0.85))
            rx = x_st + ((x_en - x_st) - rw) / 2.0
            r_pill = QRectF(rx, plot.top() + 4, rw, 15)
            p.setBrush(QBrush(QColor(tk.card)))
            p.setPen(QPen(QColor(tk.hairline), 0.8))
            p.drawRoundedRect(r_pill, 3.0, 3.0)
            p.setPen(QColor(tk.ink))
            p.drawText(r_pill, int(Qt.AlignmentFlag.AlignCenter), reg_name)

        # Fill under convolution curve
        curve_pts = [QPointF(sx(t), sy(y)) for t, y in zip(self.t_vals, self.y_vals)]
        fill_poly = [QPointF(plot.left(), sy(min_y))] + curve_pts + [QPointF(plot.right(), sy(min_y))]
        p.setBrush(QBrush(_tok("series0", 25)))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawPolygon(QPolygonF(fill_poly))

        # Convolution output curve
        p.setPen(QPen(_tok("series0"), 2.2))
        p.drawPolyline(QPolygonF(curve_pts))

        # Peak indicator
        pt_peak = QPointF(sx(t_peak), sy(max_val))
        p.setBrush(QBrush(QColor(tk.accent)))
        p.setPen(QPen(QColor(tk.card), 1.5))
        p.drawEllipse(pt_peak, 4.0, 4.0)


# ---------------------------------------------------------------------------
# 21. GibbsOscilloscopeWidget (Gibbs Phenomenon & Lanczos Smoothing Display)
# ---------------------------------------------------------------------------

class GibbsOscilloscopeWidget(QWidget):
    """Oscilloscope visualizing Gibbs phenomenon ripple, peak overshoot, and Lanczos smoothing."""

    def __init__(self, title: str = "Fenómeno de Gibbs: Rizado y Aproximación σ de Lanczos", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.title = title
        self.t_points: List[float] = []
        self.y_truncated: List[float] = []
        self.y_smoothed: List[float] = []
        self.y_ideal: List[float] = []
        self.peak_t: float = 0.0
        self.peak_val: float = 1.0
        self.nominal_plateau: float = 1.0
        self.overshoot_pct: float = 8.95
        self.num_harmonics_K: int = 15
        self.setMinimumHeight(200)
        self.setAccessibleName(title)

    def set_data(
        self,
        t_points: Sequence[float],
        y_truncated: Sequence[float],
        y_smoothed: Optional[Sequence[float]] = None,
        y_ideal: Optional[Sequence[float]] = None,
        peak_t: float = 0.0,
        peak_val: float = 1.089,
        nominal_plateau: float = 1.0,
        overshoot_pct: float = 8.95,
        num_harmonics_K: int = 15,
        title: Optional[str] = None,
    ) -> None:
        if title:
            self.title = title
        self.t_points = list(t_points)
        self.y_truncated = list(y_truncated)
        self.y_smoothed = list(y_smoothed) if y_smoothed is not None else []
        self.y_ideal = list(y_ideal) if y_ideal is not None else []
        self.peak_t = peak_t
        self.peak_val = peak_val
        self.nominal_plateau = nominal_plateau
        self.overshoot_pct = overshoot_pct
        self.num_harmonics_K = num_harmonics_K
        self.update()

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

        # Title
        p.setFont(QFont(p.font().family(), 9, QFont.Weight.Bold))
        p.setPen(QColor(tk.ink))
        p.drawText(QRectF(12, 6, w - 24, 22), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), self.title)

        # Badge: Overshoot percentage
        p.setFont(QFont(p.font().family(), 8, QFont.Weight.Bold))
        badge_color = QColor(f"{_C.error_ink}") if self.overshoot_pct > 3.0 else QColor(f"{_C.success_ink}")
        p.setPen(badge_color)
        badge_txt = f"Sobreoscilación Gibbs: +{self.overshoot_pct:.2f}% (K = {self.num_harmonics_K})"
        p.drawText(QRectF(w - 280, 6, 268, 22), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), badge_txt)

        ml, mr, mt, mb = 45, 20, 32, 26
        pw = max(10, w - ml - mr)
        ph = max(10, h - mt - mb)

        p.fillRect(QRectF(ml, mt, pw, ph), QColor(f"{_C.ground}"))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRect(QRectF(ml, mt, pw, ph))

        if not self.t_points or not self.y_truncated:
            return

        t_min = min(self.t_points)
        t_max = max(self.t_points)
        t_span = max(1e-9, t_max - t_min)

        y_all = self.y_truncated + self.y_smoothed + self.y_ideal + [self.nominal_plateau * 1.15, -self.nominal_plateau * 1.15]
        y_min = min(y_all)
        y_max = max(y_all)
        y_span = max(1e-9, y_max - y_min)

        def sx(t_val: float) -> float:
            return ml + ((t_val - t_min) / t_span) * pw

        def sy(y_val: float) -> float:
            return mt + ph - ((y_val - y_min) / y_span) * ph

        # Zero line & Plateau reference line
        y0_pos = sy(0.0)
        p.setPen(QPen(QColor(f"{_C.hairline}"), 1, Qt.PenStyle.DashLine))
        p.drawLine(QPointF(ml, y0_pos), QPointF(ml + pw, y0_pos))

        yp_pos = sy(self.nominal_plateau)
        p.setPen(QPen(QColor(f"{_C.secondary}"), 1, Qt.PenStyle.DotLine))
        p.drawLine(QPointF(ml, yp_pos), QPointF(ml + pw, yp_pos))

        p.setFont(QFont(p.font().family(), 7))
        p.setPen(QColor(f"{_C.secondary}"))
        p.drawText(QRectF(ml + 4, yp_pos - 12, 100, 12), int(Qt.AlignmentFlag.AlignLeft), f"Meseta nominal (+{self.nominal_plateau:.2f})")

        # Theoretical Gibbs bound line (+8.95%)
        ygibbs = sy(self.nominal_plateau * 1.08949)
        p.setPen(QPen(QColor(f"{_C.error_ink}"), 1, Qt.PenStyle.DashLine))
        p.drawLine(QPointF(ml, ygibbs), QPointF(ml + pw, ygibbs))
        p.setPen(QColor(f"{_C.error_ink}"))
        p.drawText(QRectF(ml + pw - 150, ygibbs - 12, 146, 12), int(Qt.AlignmentFlag.AlignRight), "Límite Gibbs (+8.95%)")

        # 1. Ideal waveform (translucent gray/white dashed)
        if self.y_ideal:
            p.setPen(QPen(_tok("card", 90), 1.2, Qt.PenStyle.DashLine))
            pts_id = [QPointF(sx(t), sy(y)) for t, y in zip(self.t_points, self.y_ideal)]
            for k in range(len(pts_id) - 1):
                p.drawLine(pts_id[k], pts_id[k + 1])

        # 2. Smoothed curve (success colour)
        if self.y_smoothed:
            p.setPen(QPen(QColor(f"{_C.success_ink}"), 1.8))
            pts_sm = [QPointF(sx(t), sy(y)) for t, y in zip(self.t_points, self.y_smoothed)]
            for k in range(len(pts_sm) - 1):
                p.drawLine(pts_sm[k], pts_sm[k + 1])

        # 3. Truncated curve with Gibbs ringing (accent colour)
        p.setPen(QPen(QColor(f"{_C.accent_text}"), 2.0))
        pts_tr = [QPointF(sx(t), sy(y)) for t, y in zip(self.t_points, self.y_truncated)]
        for k in range(len(pts_tr) - 1):
            p.drawLine(pts_tr[k], pts_tr[k + 1])

        # Peak indicator dot
        if self.peak_t > 0:
            px = sx(self.peak_t)
            py = sy(self.peak_val)
            p.setBrush(QBrush(QColor(f"{_C.error_ink}")))
            p.setPen(QPen(QColor(f"{_C.accent_ink}"), 1.5))
            p.drawEllipse(QPointF(px, py), 4.0, 4.0)
            p.setFont(QFont(p.font().family(), 7.5, QFont.Weight.Bold))
            p.setPen(QColor(f"{_C.error_ink}"))
            p.drawText(QRectF(px + 6, py - 14, 110, 14), int(Qt.AlignmentFlag.AlignLeft), f"Pico: {self.peak_val:.3f}")


# ---------------------------------------------------------------------------
# 18. AudioOscilloscopeWidget (High-Resolution Oscilloscope with Dual Traces)
# ---------------------------------------------------------------------------

class AudioOscilloscopeWidget(QWidget):
    """High-resolution time-domain oscilloscope for audio signals with dual traces and clipping indicators."""

    def __init__(self, title: str = "Osciloscopio de Audio (Dominio Temporal)", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.title = title
        self.orig_samples: List[float] = []
        self.proc_samples: List[float] = []
        self.sample_rate: int = 44100
        self.setMinimumHeight(180)
        self.setAccessibleName(title)

    def set_audio(
        self,
        orig_samples: Sequence[float],
        proc_samples: Optional[Sequence[float]] = None,
        sample_rate: int = 44100,
        title: Optional[str] = None,
    ) -> None:
        if title:
            self.title = title
        self.orig_samples = list(orig_samples)
        self.proc_samples = list(proc_samples) if proc_samples is not None else []
        self.sample_rate = max(1000, sample_rate)
        self.update()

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

        # Title & legend
        p.setFont(QFont(p.font().family(), 9, QFont.Weight.Bold))
        p.setPen(QColor(tk.ink))
        p.drawText(QRectF(12, 6, w - 24, 22), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), self.title)

        ml, mr, mt, mb = 45, 20, 32, 24
        pw = max(10, w - ml - mr)
        ph = max(10, h - mt - mb)

        # Dark grid background
        p.fillRect(QRectF(ml, mt, pw, ph), QColor(f"{_C.ground}"))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRect(QRectF(ml, mt, pw, ph))

        # Center line y = 0
        mid_y = mt + ph / 2.0
        p.setPen(QPen(QColor(f"{_C.hairline}"), 1, Qt.PenStyle.DashLine))
        p.drawLine(QPointF(ml, mid_y), QPointF(ml + pw, mid_y))

        # Clipping lines +/- 1.0
        top_clip_y = mt + 4
        bot_clip_y = mt + ph - 4
        p.setPen(QPen(QColor(f"{_C.secondary}"), 1, Qt.PenStyle.DotLine))
        p.drawLine(QPointF(ml, top_clip_y), QPointF(ml + pw, top_clip_y))
        p.drawLine(QPointF(ml, bot_clip_y), QPointF(ml + pw, bot_clip_y))

        p.setFont(QFont(p.font().family(), 7))
        p.setPen(QColor(f"{_C.secondary}"))
        p.drawText(QRectF(ml - 38, mt, 32, 12), int(Qt.AlignmentFlag.AlignRight), "+1.0")
        p.drawText(QRectF(ml - 38, mid_y - 6, 32, 12), int(Qt.AlignmentFlag.AlignRight), "0.0")
        p.drawText(QRectF(ml - 38, mt + ph - 12, 32, 12), int(Qt.AlignmentFlag.AlignRight), "-1.0")

        # Determine how many samples to display (max 1000 for smooth crisp render)
        samples_to_show = self.proc_samples if self.proc_samples else self.orig_samples
        if not samples_to_show:
            p.setFont(QFont(p.font().family(), 8))
            p.setPen(QColor(f"{_C.secondary}"))
            p.drawText(QRectF(ml, mt, pw, ph), int(Qt.AlignmentFlag.AlignCenter), "No hay señal de audio cargada.")
            return

        n_pts = len(samples_to_show)
        disp_count = min(n_pts, 800)
        step = max(1, n_pts // disp_count)

        # Draw original trace in translucent blue if processed trace exists
        if self.proc_samples and self.orig_samples:
            p.setPen(QPen(_tok("series0", 120), 1.2))
            pts_orig = []
            for i in range(0, min(len(self.orig_samples), disp_count * step), step):
                x = ml + (i / float(n_pts)) * pw
                y = mid_y - max(-1.2, min(1.2, self.orig_samples[i])) * (ph * 0.45)
                pts_orig.append(QPointF(x, y))
            for k in range(len(pts_orig) - 1):
                p.drawLine(pts_orig[k], pts_orig[k + 1])

        # Draw primary trace (success or accent colour)
        trace_col = QColor(f"{_C.success_ink}") if self.proc_samples else QColor(f"{_C.accent_text}")
        p.setPen(QPen(trace_col, 1.5))
        pts_main = []
        for i in range(0, min(n_pts, disp_count * step), step):
            x = ml + (i / float(n_pts)) * pw
            y = mid_y - max(-1.2, min(1.2, samples_to_show[i])) * (ph * 0.45)
            pts_main.append(QPointF(x, y))
        for k in range(len(pts_main) - 1):
            p.drawLine(pts_main[k], pts_main[k + 1])

        # Duration label
        dur_ms = (n_pts / float(self.sample_rate)) * 1000.0
        p.setFont(QFont(p.font().family(), 7.5))
        p.setPen(QColor(f"{_C.secondary}"))
        p.drawText(QRectF(ml + pw - 120, mt + ph + 4, 116, 14), int(Qt.AlignmentFlag.AlignRight), f"Duración: {dur_ms:.1f} ms")


def export_stem_svg(
    n_indices: Sequence[int],
    values: Sequence[float],
    title: str = "Señal Discreta x[n]",
    envelope_curve: Optional[Tuple[Sequence[float], Sequence[float]]] = None,
    width: int = 500,
    height: int = 250,
) -> str:
    """Generate scalable vector SVG for discrete stem plot."""
    ml, mr, mt, mb = 45, 20, 32, 28
    pw, ph = width - ml - mr, height - mt - mb
    if not n_indices or not values:
        return f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}"><text x="20" y="30" fill="{_C.secondary}">Sin datos</text></svg>'

    min_n, max_n = min(n_indices), max(n_indices)
    span_n = max(1, max_n - min_n)
    min_y = min(0.0, min(values))
    max_y = max(0.0, max(values))
    span_y = max(1e-6, max_y - min_y) * 1.15

    def sx(n: float) -> float:
        return ml + (n - min_n) / float(span_n) * pw

    def sy(y: float) -> float:
        return mt + ph - (y - min_y) / span_y * ph

    y0 = sy(0.0)
    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}f" style="background:{_C.card}; font-family:sans-serif;">',
        f'<rect x="0.5" y="0.5" width="{width - 1.0:.1f}" height="{height - 1.0:.1f}f" rx="6" fill="{_C.card}" stroke="{_C.hairline}"/>',
        f'<text x="12" y="22" fill="{_C.ink}" font-size="12" font-weight="bold">{title}</text>',
        f'<rect x="{ml}" y="{mt}" width="{pw}" height="{ph}f" fill="{_C.ground}" stroke="{_C.hairline}" stroke-width="1"/>',
    ]

    # Horizontal zero baseline & grid lines
    svg.append(f'<line x1="{ml}" y1="{y0:.1f}" x2="{ml + pw}" y2="{y0:.1f}f" stroke="{_C.secondary}" stroke-width="1.2"/>')

    # Y-axis ticks
    for y_tick in (max_y, max_y / 2.0, 0.0, min_y / 2.0, min_y):
        if abs(y_tick) > 1e-6 or y_tick == 0.0:
            yp = sy(y_tick)
            svg.append(f'<line x1="{ml}" y1="{yp:.1f}" x2="{ml + pw}" y2="{yp:.1f}f" stroke="{_C.hairline}" stroke-dasharray="2,2" stroke-width="0.7"/>')
            svg.append(f'<text x="{ml - 6}" y="{yp + 3:.1f}f" fill="{_C.secondary}" font-size="8" text-anchor="end">{y_tick:.2g}</text>')

    if envelope_curve:
        xs, ys = envelope_curve
        pts = " ".join(f"{sx(x):.1f},{sy(y):.1f}" for x, y in zip(xs, ys))
        svg.append(f'<polyline points="{pts}" fill="none" stroke="{_rgba("error_ink", 0.7)}" stroke-dasharray="3,3" stroke-width="1.5"/>')

    # Stems and points
    for n, y in zip(n_indices, values):
        xn, yn = sx(n), sy(y)
        svg.append(f'<line x1="{xn:.1f}" y1="{y0:.1f}" x2="{xn:.1f}" y2="{yn:.1f}f" stroke="{_C.accent}" stroke-width="1.8"/>')
        svg.append(f'<circle cx="{xn:.1f}" cy="{yn:.1f}f" r="4" fill="{_C.accent}" stroke="{_C.ground}" stroke-width="1"/>')
        svg.append(f'<text x="{xn:.1f}" y="{mt + ph + 15:.1f}f" fill="{_C.secondary}" font-size="8" text-anchor="middle">{n}</text>')

    svg.append("</svg>")
    return "\n".join(svg)


def export_convolution_regimes_svg(
    t_vals: Sequence[float],
    y_vals: Sequence[float],
    regimes: Sequence[Dict[str, Any]],
    title: str = "Regímenes de Convolución y(t)",
    width: int = 500,
    height: int = 220,
) -> str:
    """Generate scalable vector SVG for convolution with shaded response regimes."""
    ml, mr, mt, mb = 52, 20, 34, 28
    pw, ph = width - ml - mr, height - mt - mb
    if not t_vals or not y_vals:
        return f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}"><text x="20" y="30" fill="{_C.secondary}">Sin datos</text></svg>'

    min_t, max_t = min(t_vals), max(t_vals)
    min_y, max_y = min(0.0, min(y_vals)), max(1e-6, max(y_vals) * 1.15)
    max_val = max(y_vals)

    def sx(t: float) -> float:
        return ml + (t - min_t) / max(1e-6, max_t - min_t) * pw

    def sy(y: float) -> float:
        return mt + ph - (y - min_y) / (max_y - min_y) * ph

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}f" style="background:{_C.card}; font-family:sans-serif;">',
        f'<rect x="0.5" y="0.5" width="{width - 1.0:.1f}" height="{height - 1.0:.1f}f" rx="6" fill="{_C.card}" stroke="{_C.hairline}"/>',
        f'<text x="12" y="22" fill="{_C.ink}" font-size="12" font-weight="bold">{title}</text>',
        f'<rect x="{width - 215}f" y="8" width="205" height="18" rx="4" fill="{_C.ground}" stroke="{_C.hairline}"/>',
        f'<text x="{width - 112}f" y="21" fill="{_C.accent}" font-size="8.5" font-weight="bold" text-anchor="middle">Regímenes: {len(regimes)} | y_máx = {max_val:.2f}</text>',
        f'<rect x="{ml}" y="{mt}" width="{pw}" height="{ph}f" fill="{_C.ground}" stroke="{_C.hairline}" stroke-width="1"/>',
    ]

    # Y-axis ticks
    for i in range(4):
        y_val = min_y + i * (max_y - min_y) / 3.0
        yp = sy(y_val)
        svg.append(f'<line x1="{ml}" y1="{yp:.1f}" x2="{ml + pw}" y2="{yp:.1f}f" stroke="{_C.hairline}" stroke-dasharray="2,2" stroke-width="0.8"/>')
        svg.append(f'<text x="{ml - 6}" y="{yp + 3:.1f}f" fill="{_C.secondary}" font-size="8" text-anchor="end">{y_val:.2f}</text>')

    # X-axis ticks
    for i in range(5):
        t_val = min_t + i * (max_t - min_t) / 4.0
        xp = sx(t_val)
        svg.append(f'<line x1="{xp:.1f}" y1="{mt}" x2="{xp:.1f}" y2="{mt + ph}f" stroke="{_C.hairline}" stroke-dasharray="2,2" stroke-width="0.8"/>')
        svg.append(f'<text x="{xp:.1f}" y="{mt + ph + 15:.1f}f" fill="{_C.secondary}" font-size="8" text-anchor="middle">{t_val:.2g}</text>')

    reg_colors = [_rgba("series0", 0.18), _rgba("success_ink", 0.18), _rgba("warning_ink", 0.18), _rgba("series2", 0.18)]
    for i, reg in enumerate(regimes):
        t_start, t_end = reg.get("start", min_t), reg.get("end", max_t)
        rx, rw = sx(t_start), sx(t_end) - sx(t_start)
        reg_name = reg.get("name", f"Régimen {i+1}")
        svg.append(f'<rect x="{rx:.1f}" y="{mt}" width="{rw:.1f}" height="{ph}" fill="{reg_colors[i % len(reg_colors)]}"/>')
        svg.append(f'<line x1="{rx:.1f}" y1="{mt}" x2="{rx:.1f}" y2="{mt + ph}f" stroke="{_C.secondary}" stroke-dasharray="3,3"/>')
        svg.append(f'<text x="{rx + rw / 2.0:.1f}" y="{mt + 14:.1f}f" fill="{_C.ink}" font-size="7.5" font-weight="bold" text-anchor="middle">{reg_name}</text>')

    pts_pairs = [f"{sx(t):.1f},{sy(y):.1f}" for t, y in zip(t_vals, y_vals)]
    fill_pts = f"{ml:.1f},{sy(min_y):.1f} " + " ".join(pts_pairs) + f" {ml + pw:.1f},{sy(min_y):.1f}"
    svg.append(f'<polygon points="{fill_pts}" fill="{_rgba("series0", 0.18)}"/>')
    svg.append(f'<polyline points="{" ".join(pts_pairs)}f" fill="none" stroke="{_C.accent}" stroke-width="2.2"/>')
    svg.append("</svg>")
    return "\n".join(svg)


