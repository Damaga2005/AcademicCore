"""Widget osciloscopio de audio."""
from __future__ import annotations
from typing import List, Optional, Sequence, Tuple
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
from academic_core.ui.signals_plot_common import _tok, fmt_tick, is_finite, nice_ticks


def oscilloscope_trace(samples: Sequence[float], n_ref: int, width_px: float) -> List[Tuple[float, float]]:
    """Pure layout of an oscilloscope trace: (x offset in px, value as drawn).

    Sample ``i`` sits at ``i / n_ref · width_px``. With no more samples than
    pixel columns every sample is a vertex; otherwise each column gets the
    **min/max envelope** of its samples (spec §19.2), so a one-sample spike is
    never dropped (the former 1-in-``step`` decimation could miss it).
    """
    n = len(samples)
    if n == 0 or n_ref <= 0:
        return []
    cols = max(1, int(width_px))
    if n <= cols:
        return [(i / float(n_ref) * width_px, _clamp(samples[i])) for i in range(n)]
    out: List[Tuple[float, float]] = []
    for c in range(cols):
        lo_i = c * n // cols
        hi_i = max(lo_i + 1, (c + 1) * n // cols)
        vals = [_clamp(v) for v in samples[lo_i:min(hi_i, n)]]
        if not vals:
            continue
        x = (lo_i + hi_i) / 2.0 / float(n_ref) * width_px
        vmin, vmax = min(vals), max(vals)
        out.extend([(x, vmax), (x, vmin)] if c % 2 == 0 else [(x, vmin), (x, vmax)])
    return out


def _clamp(v: float) -> float:
    """Sample value as drawn: clipped to the visible ±1.2; non-finite drawn at 0 (and announced)."""
    return max(-1.2, min(1.2, float(v))) if is_finite(v) else 0.0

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
        if not sample_rate or not sample_rate > 0:  # SIG-GAP-05: no silent clamp to 1000 Hz
            raise ValueError("sample_rate must be > 0")
        self.sample_rate = sample_rate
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

        # One amplitude scale for trace, labels and clip lines (SIG-GAP-01,
        # 2026-12-18: the trace used 0.45·ph per unit while «±1.0» and the
        # clip lines sat at the frame edges, so 0.8 read as 0.74).
        amp_k = (ph / 2.0 - 4.0) / 1.2  # px per unit; the visible range is ±1.2 full scale
        p.setFont(QFont(p.font().family(), 7))
        for v in (1.0, 0.5, 0.0, -0.5, -1.0):
            gy = mid_y - v * amp_k
            p.setPen(QPen(QColor(f"{_C.secondary}"), 1, Qt.PenStyle.DotLine if abs(v) == 1.0 else Qt.PenStyle.SolidLine))
            if abs(v) == 1.0:  # full-scale (clipping) lines
                p.drawLine(QPointF(ml, gy), QPointF(ml + pw, gy))
            p.setPen(QPen(QColor(f"{_C.secondary}"), 1))
            p.drawLine(QPointF(ml - 4, gy), QPointF(ml, gy))
            p.drawText(QRectF(ml - 40, gy - 6, 34, 12), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), f"{v:+.1f}" if v else "0.0")

        # Determine how many samples to display (max 1000 for smooth crisp render)
        samples_to_show = self.proc_samples if self.proc_samples else self.orig_samples
        if not samples_to_show:
            p.setFont(QFont(p.font().family(), 8))
            p.setPen(QColor(f"{_C.secondary}"))
            p.drawText(QRectF(ml, mt, pw, ph), int(Qt.AlignmentFlag.AlignCenter), "No hay señal de audio cargada.")
            return

        n_pts = len(samples_to_show)

        # Draw original trace in translucent blue if processed trace exists
        if self.proc_samples and self.orig_samples:
            p.setPen(QPen(_tok("series0", 120), 1.2))
            pts_orig = [QPointF(ml + xo, mid_y - v * amp_k) for xo, v in oscilloscope_trace(self.orig_samples, n_pts, pw)]
            for k in range(len(pts_orig) - 1):
                p.drawLine(pts_orig[k], pts_orig[k + 1])

        # Draw primary trace (success or accent colour)
        trace_col = QColor(f"{_C.success_ink}") if self.proc_samples else QColor(f"{_C.accent_text}")
        p.setPen(QPen(trace_col, 1.5))
        pts_main = [QPointF(ml + xo, mid_y - v * amp_k) for xo, v in oscilloscope_trace(samples_to_show, n_pts, pw)]
        for k in range(len(pts_main) - 1):
            p.drawLine(pts_main[k], pts_main[k + 1])

        # Time axis: ticks in ms at nice values (sample i is at i/fs)
        dur_ms = (n_pts / float(self.sample_rate)) * 1000.0
        p.setFont(QFont(p.font().family(), 7))
        for tv in nice_ticks(0.0, dur_ms, 6):
            if 0.0 <= tv <= dur_ms * (1 - 1e-9):
                gx = ml + tv / dur_ms * pw
                p.setPen(QPen(QColor(f"{_C.secondary}"), 1))
                p.drawLine(QPointF(gx, mt + ph), QPointF(gx, mt + ph + 4))
                p.drawText(QRectF(gx - 28, mt + ph + 5, 56, 12), int(Qt.AlignmentFlag.AlignHCenter), f"{fmt_tick(tv)} ms")
        over = sum(1 for v in samples_to_show if not is_finite(v) or abs(v) > 1.2)
        if over:
            p.setPen(QColor(f"{_C.warning_ink}"))
            p.drawText(QRectF(ml + 4, mt + 2, pw - 8, 12), int(Qt.AlignmentFlag.AlignLeft),
                       f"{over} muestra(s) fuera de ±1.2 o no finitas: recortadas")

        p.setFont(QFont(p.font().family(), 7.5))
        p.setPen(QColor(f"{_C.secondary}"))
        p.drawText(QRectF(ml + pw - 124, mt + 2, 120, 12), int(Qt.AlignmentFlag.AlignRight), f"Duración: {dur_ms:.1f} ms")


