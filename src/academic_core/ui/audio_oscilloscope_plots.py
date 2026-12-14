"""Widget osciloscopio de audio."""
from __future__ import annotations
from typing import List, Optional, Sequence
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
from academic_core.ui.signals_plot_common import _tok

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


