"""Widget de potencias DTMF (Goertzel) por tecla."""
from __future__ import annotations
from typing import Dict, Optional
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QPainter,
    QPen,
)
from PySide6.QtWidgets import QWidget
from academic_core.ui.theme import live as _C
from academic_core.ui.theme import current_tokens
from academic_core.ui.signals_plot_common import is_finite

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

        thr_ok = is_finite(self.threshold)
        max_val = max([m for m in all_mags if is_finite(m)] + ([self.threshold * 1.5] if thr_ok else []) + [0.1]) * 1.12  # headroom for the value labels
        best_low_f = max(self.low_powers.items(), key=lambda it: it[1])[0] if any(v > 1e-6 for v in self.low_powers.values()) else None
        best_high_f = max(self.high_powers.items(), key=lambda it: it[1])[0] if any(v > 1e-6 for v in self.high_powers.values()) else None

        # Threshold line
        th_y = mt + ph - (self.threshold / max_val) * ph if thr_ok else float("nan")
        if mt <= th_y <= mt + ph:
            p.setPen(QPen(QColor(f"{_C.warning_ink}"), 1, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(ml, th_y), QPointF(ml + pw, th_y))
            p.setFont(QFont(p.font().family(), 7))
            p.setPen(QColor(f"{_C.warning_ink}"))
            # in the left margin: inside the plot the first bar covered it
            p.drawText(QRectF(2, th_y - 6, ml - 4, 12), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), "Umbral")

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
            if not is_finite(mag):  # no bar for a non-finite power; say so
                p.setFont(QFont(p.font().family(), 7))
                p.setPen(QColor(tk.warning_ink))
                p.drawText(QRectF(cx - col_w / 2.0, mt + ph - 14, col_w, 12), int(Qt.AlignmentFlag.AlignCenter), "no finito")
                p.setPen(QColor(tk.secondary))
                p.drawText(QRectF(cx - col_w / 2.0, mt + ph + 4, col_w, 14), int(Qt.AlignmentFlag.AlignCenter), f"{int(f)}")
                continue
            # Proportional height, no minimum: a zero power draws no bar (a 2 px
            # floor made P = 0 look like P ≈ 0.01; SIG-GAP-01, 2026-12-18).
            bar_h = max(0.0, (mag / max_val) * ph)
            by = mt + ph - bar_h

            is_active = (i < 4 and f == best_low_f and mag >= self.threshold) or (i >= 4 and f == best_high_f and mag >= self.threshold)
            if is_active:
                fill_col = QColor(f"{_C.accent_text}") if i < 4 else QColor(f"{_C.success_ink}")
                border_col = QColor(f"{_C.accent_ink}")
            else:
                fill_col = QColor(f"{_C.field}")
                border_col = QColor(f"{_C.hairline}")

            if bar_h > 0.0:
                p.fillRect(QRectF(cx - bar_w / 2.0, by, bar_w, bar_h), fill_col)
                p.setPen(QPen(border_col, 1))
                p.drawRect(QRectF(cx - bar_w / 2.0, by, bar_w, bar_h))

            # Value text on top
            if mag > 0.005:
                p.setFont(QFont(p.font().family(), 7))
                p.setPen(QColor(tk.ink) if is_active else QColor(tk.secondary))  # label sits on the plot ground
                p.drawText(QRectF(cx - col_w / 2.0, by - 12, col_w, 12), int(Qt.AlignmentFlag.AlignCenter), f"{mag:.3f}")

            # Frequency label below
            p.setFont(QFont(p.font().family(), 7.5))
            p.setPen(QColor(f"{_C.ink}") if is_active else QColor(f"{_C.secondary}"))
            p.drawText(QRectF(cx - col_w / 2.0, mt + ph + 4, col_w, 14), int(Qt.AlignmentFlag.AlignCenter), f"{int(f)}")


