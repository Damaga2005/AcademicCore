"""Widget osciloscopio del fenomeno de Gibbs."""
from __future__ import annotations
from typing import List, Optional, Sequence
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
from academic_core.ui.signals_plot_common import _tok, is_finite, finite_runs, nice_ticks, fmt_tick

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
        step_jump: Optional[float] = None,
        theoretical_overshoot_pct: float = 8.949,
        bound_level: Optional[float] = None,
    ) -> None:
        """``step_jump`` is the discontinuity the overshoot is measured
        against (the engine's ``GibbsAnalysisReport.step_jump``).
        ``bound_level`` is the engine's ``theoretical_bound_level``; the
        theoretical bound line is drawn only when it is given (the widget
        no longer computes it: SIG-GAP-03, 2026-12-20)."""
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
        self.step_jump = step_jump
        self.theoretical_overshoot_pct = theoretical_overshoot_pct
        self.bound_level = bound_level if bound_level is not None and is_finite(bound_level) else None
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

        # Badge first (right-aligned), then the title elided to the room left.
        p.setFont(QFont(p.font().family(), 8, QFont.Weight.Bold))
        badge_txt = f"Sobreoscilación: +{self.overshoot_pct:.2f}% del salto (K = {self.num_harmonics_K})"
        fm = p.fontMetrics()
        badge_w = min(w * 0.55, fm.horizontalAdvance(badge_txt) + 8)
        badge_color = QColor(tk.error_ink) if self.overshoot_pct > 3.0 else QColor(tk.success_ink)
        p.setPen(badge_color)
        p.drawText(QRectF(w - 12 - badge_w, 6, badge_w, 22), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter),
                   fm.elidedText(badge_txt, Qt.TextElideMode.ElideRight, int(badge_w)))
        p.setFont(QFont(p.font().family(), 9, QFont.Weight.Bold))
        p.setPen(QColor(tk.ink))
        title_w = max(10.0, w - 24 - badge_w - 10)
        p.drawText(QRectF(12, 6, title_w, 22), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                   p.fontMetrics().elidedText(self.title, Qt.TextElideMode.ElideRight, int(title_w)))

        ml, mr, mt, mb = 48, 20, 32, 30
        pw = max(10, w - ml - mr)
        ph = max(10, h - mt - mb)
        plot = QRectF(ml, mt, pw, ph)

        p.fillRect(plot, QColor(tk.ground))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRect(plot)

        series = [self.y_truncated, self.y_smoothed, self.y_ideal]
        runs_all = [finite_runs(self.t_points, ys) for ys in series]
        t_fin = [t for runs in runs_all for r in runs for t, _ in r]
        y_fin = [y for runs in runs_all for r in runs for _, y in r]
        if not t_fin:
            p.setPen(QColor(tk.secondary))
            p.drawText(plot, int(Qt.AlignmentFlag.AlignCenter), "Sin datos")
            return

        t_min, t_max = min(t_fin), max(t_fin)
        t_span = max(1e-12, t_max - t_min)
        plateau_ok = is_finite(self.nominal_plateau)
        bound = self.bound_level
        refs = [v for v in (self.nominal_plateau if plateau_ok else None, bound) if v is not None]
        y_min = min(y_fin + refs + [0.0])
        y_max = max(y_fin + refs + [0.0])
        pad = 0.08 * max(1e-9, y_max - y_min)
        y_min, y_max = y_min - pad, y_max + pad
        y_span = y_max - y_min

        def sx(t_val: float) -> float:
            return ml + ((t_val - t_min) / t_span) * pw

        def sy(y_val: float) -> float:
            return mt + ph - ((y_val - y_min) / y_span) * ph

        # Labelled axes (amplitude, time in the units of t_points).
        p.setFont(QFont(p.font().family(), 7))
        for yt in nice_ticks(y_min, y_max, 5):
            yp = sy(yt)
            p.setPen(QPen(QColor(tk.hairline), 0.8, Qt.PenStyle.DotLine))
            p.drawLine(QPointF(ml, yp), QPointF(ml + pw, yp))
            p.setPen(QColor(tk.secondary))
            p.drawText(QRectF(0, yp - 7, ml - 5, 14), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), fmt_tick(yt))
        for tt in nice_ticks(t_min, t_max, 6):
            xp = sx(tt)
            p.setPen(QColor(tk.secondary))
            p.drawLine(QPointF(xp, mt + ph), QPointF(xp, mt + ph + 3))
            p.drawText(QRectF(xp - 30, mt + ph + 3, 60, 14), int(Qt.AlignmentFlag.AlignCenter), fmt_tick(tt))

        p.save()
        p.setClipRect(plot)
        # Zero line & plateau reference line
        p.setPen(QPen(QColor(tk.hairline), 1, Qt.PenStyle.DashLine))
        p.drawLine(QPointF(ml, sy(0.0)), QPointF(ml + pw, sy(0.0)))
        if plateau_ok:
            yp_pos = sy(self.nominal_plateau)
            p.setPen(QPen(QColor(tk.secondary), 1, Qt.PenStyle.DotLine))
            p.drawLine(QPointF(ml, yp_pos), QPointF(ml + pw, yp_pos))
            p.setPen(QColor(tk.secondary))
            p.drawText(QRectF(ml + 4, yp_pos + 1, 160, 12), int(Qt.AlignmentFlag.AlignLeft), f"Meseta nominal ({self.nominal_plateau:+.2f})")
        if bound is not None:
            ygibbs = sy(bound)
            p.setPen(QPen(QColor(tk.error_ink), 1, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(ml, ygibbs), QPointF(ml + pw, ygibbs))
            p.drawText(QRectF(ml + pw - 250, ygibbs - 13, 246, 12), int(Qt.AlignmentFlag.AlignRight),
                       f"Límite teórico {bound:.3f} (+{self.theoretical_overshoot_pct:.2f}% del salto)")

        def _poly(runs, pen):
            p.setPen(pen)
            for r in runs:
                if len(r) >= 2:
                    p.drawPolyline(QPolygonF([QPointF(sx(t), sy(y)) for t, y in r]))

        # 1. Ideal waveform (secondary, dashed — visible in both themes)
        _poly(runs_all[2], QPen(QColor(tk.secondary), 1.2, Qt.PenStyle.DashLine))
        # 2. Smoothed curve
        _poly(runs_all[1], QPen(QColor(tk.success_ink), 1.8))
        # 3. Truncated curve with Gibbs ringing
        _poly(runs_all[0], QPen(QColor(tk.accent_text), 2.0))

        # Peak indicator dot (only at a finite, in-range point)
        if is_finite(self.peak_t) and is_finite(self.peak_val) and self.peak_t > 0 and t_min <= self.peak_t <= t_max:
            px = sx(self.peak_t)
            py = sy(self.peak_val)
            p.setBrush(QBrush(QColor(tk.error_ink)))
            p.setPen(QPen(QColor(tk.card), 1.5))
            p.drawEllipse(QPointF(px, py), 4.0, 4.0)
            p.setFont(QFont(p.font().family(), 7.5, QFont.Weight.Bold))
            p.setPen(QColor(tk.error_ink))
            lx = min(px + 6, ml + pw - 112)
            p.drawText(QRectF(lx, max(mt + 1, py - 14), 110, 14), int(Qt.AlignmentFlag.AlignLeft), f"Pico: {self.peak_val:.3f}")
        p.restore()
