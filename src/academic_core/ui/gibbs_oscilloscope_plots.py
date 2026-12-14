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
)
from PySide6.QtWidgets import QWidget
from academic_core.ui.theme import live as _C
from academic_core.ui.theme import current_tokens
from academic_core.ui.signals_plot_common import _tok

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


