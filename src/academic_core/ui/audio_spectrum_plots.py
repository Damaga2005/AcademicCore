"""Widgets de espectro de audio y barras de armonicos."""
from __future__ import annotations
import math
from typing import List, Optional, Sequence, Tuple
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
from academic_core.ui.signals_plot_common import _tok, is_finite, nice_ticks, fmt_tick

# ---------------------------------------------------------------------------
# 19. AudioSpectrumPlotWidget (FFT Magnitude Spectrum in dBFS)
# ---------------------------------------------------------------------------

class AudioSpectrumPlotWidget(QWidget):
    """FFT magnitude spectrum analyzer in dBFS with peak marker and harmonics callouts."""

    def __init__(self, title: str = "Espectro de Frecuencia FFT (Magnitud en dBFS)", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.title = title
        self.freqs: List[float] = []
        self.mags_db: List[float] = []
        self.sample_rate: int = 44100
        self.thd_pct: Optional[float] = None
        self.peak_freq: Optional[float] = None
        self.setMinimumHeight(180)
        self.setAccessibleName(title)

    def set_audio(
        self,
        samples: Sequence[float],
        sample_rate: int = 44100,
        thd_pct: Optional[float] = None,
        peak_freq: Optional[float] = None,
    ) -> None:
        self.sample_rate = max(1000, sample_rate)
        self.thd_pct = thd_pct
        self.peak_freq = peak_freq

        n_samples = len(samples)
        if n_samples < 16:
            self.freqs, self.mags_db = [], []
            self.update()
            return

        # Engine DFT (spectrum.compute_spectrum) with a Hann window. Amplitude
        # in dBFS, single-sided and corrected for the window's coherent gain:
        # A_k = 2|X[k]| / sum(w) (k = 0 and k = N/2: |X[k]| / sum(w)), so a
        # full-scale on-bin sine reads 0 dBFS. (SIG-GAP-01, 2026-12-18: the
        # former in-widget Goertzel sampled 128 fractional bins at (k+0.5)
        # and ignored the window gain: a 0.8 sine at 500 Hz read -77.7 dB.)
        from academic_core.domain.signals.model import Axis, Signal, SignalKind
        from academic_core.domain.signals.spectrum import compute_spectrum
        from academic_core.domain.signals.windows import WindowKind, get_window_samples

        window_len = min(n_samples, 1024)
        x = [float(v) if is_finite(v) else 0.0 for v in samples[:window_len]]
        self.nonfinite_count = sum(1 for v in samples[:window_len] if not is_finite(v))
        sig = Signal(kind=SignalKind.DIGITAL, axis=Axis(origin=0.0, step=1.0 / self.sample_rate, count=window_len, unit="s"),
                     values=tuple(x), fm=float(self.sample_rate))
        spec = compute_spectrum(sig, window=WindowKind.HANN)
        gain = sum(get_window_samples(WindowKind.HANN, window_len)) or 1.0
        half = window_len // 2
        freqs: List[float] = []
        mags_db: List[float] = []
        best_mag, best_f = -999.0, 0.0
        for k in range(half + 1):
            edge = k == 0 or (window_len % 2 == 0 and k == half)
            amp = spec.magnitudes[k] / gain * (1.0 if edge else 2.0)
            db = 20.0 * math.log10(max(1e-6, amp))
            f = k * self.sample_rate / window_len
            freqs.append(f)
            mags_db.append(db)
            if db > best_mag:
                best_mag, best_f = db, f

        self.freqs = freqs
        self.mags_db = mags_db
        if peak_freq is None:
            self.peak_freq = best_f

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

        # Header Title & THD callout
        p.setFont(QFont(p.font().family(), 9, QFont.Weight.Bold))
        p.setPen(QColor(tk.ink))
        p.drawText(QRectF(12, 6, w - 24, 22), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), self.title)

        if self.peak_freq is not None:
            callout = f"Pico f0: {self.peak_freq:.0f} Hz"
            if self.thd_pct is not None:
                callout += f" | THD: {self.thd_pct:.2f}%"
            p.setFont(QFont(p.font().family(), 8, QFont.Weight.Bold))
            p.setPen(QColor(f"{_C.accent_text}"))
            p.drawText(QRectF(w - 220, 6, 208, 22), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), callout)

        ml, mr, mt, mb = 45, 20, 32, 24
        pw = max(10, w - ml - mr)
        ph = max(10, h - mt - mb)

        p.fillRect(QRectF(ml, mt, pw, ph), QColor(f"{_C.ground}"))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRect(QRectF(ml, mt, pw, ph))

        grid_dbs = [0.0, -20.0, -40.0, -60.0, -80.0, -100.0]
        p.setFont(QFont(p.font().family(), 7))
        for db in grid_dbs:
            gy = mt + ((-db) / 100.0) * ph
            p.setPen(QPen(QColor(f"{_C.field}"), 1, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(ml, gy), QPointF(ml + pw, gy))
            p.setPen(QColor(f"{_C.secondary}"))
            p.drawText(QRectF(ml - 38, gy - 6, 32, 12), int(Qt.AlignmentFlag.AlignRight), f"{int(db)}")

        if not self.freqs or not self.mags_db:
            p.setFont(QFont(p.font().family(), 8))
            p.setPen(QColor(tk.secondary))
            p.drawText(QRectF(ml, mt, pw, ph), int(Qt.AlignmentFlag.AlignCenter), "Sin señal (se necesitan ≥ 16 muestras)")
            return

        nyquist = self.sample_rate / 2.0
        p.save()
        p.setClipRect(QRectF(ml, mt, pw, ph))  # > 0 dBFS or < -100 dB is cut at the frame, not drawn outside
        poly_pts = [QPointF(ml, mt + ph)]
        line_pts = []
        for f, db in zip(self.freqs, self.mags_db):
            x = ml + (f / nyquist) * pw
            y = mt + ((-db) / 100.0) * ph
            pt = QPointF(x, y)
            poly_pts.append(pt)
            line_pts.append(pt)
        poly_pts.append(QPointF(ml + pw, mt + ph))

        # Area fill
        p.setBrush(QBrush(_tok("series0", 40)))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawPolygon(QPolygonF(poly_pts))

        # Curve stroke
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(f"{_C.accent_text}"), 1.8))
        for k in range(len(line_pts) - 1):
            p.drawLine(line_pts[k], line_pts[k + 1])

        p.restore()

        # Frequency axis: ticks at nice values in Hz (label = exact tick value)
        p.setFont(QFont(p.font().family(), 7))
        for fv in nice_ticks(0.0, nyquist, 6):
            if not (0.0 <= fv <= nyquist + 1e-9):
                continue
            gx = ml + (fv / nyquist) * pw
            p.setPen(QPen(QColor(tk.secondary), 1))
            p.drawLine(QPointF(gx, mt + ph), QPointF(gx, mt + ph + 4))
            lx = min(max(gx - 30, 2.0), w - 62.0)  # keep the edge labels inside the card
            p.drawText(QRectF(lx, mt + ph + 5, 60, 12), int(Qt.AlignmentFlag.AlignHCenter), f"{fmt_tick(fv)} Hz")
        if getattr(self, "nonfinite_count", 0):
            p.setPen(QColor(tk.warning_ink))
            p.drawText(QRectF(ml + 4, mt + 2, pw - 8, 12), int(Qt.AlignmentFlag.AlignLeft),
                       f"{self.nonfinite_count} muestra(s) no finitas tratadas como 0")


# ---------------------------------------------------------------------------
# 20. HarmonicBarPlotWidget (Fourier Series Harmonic Magnitudes & Phases)
# ---------------------------------------------------------------------------

class HarmonicBarPlotWidget(QWidget):
    """Bar chart displaying harmonic amplitudes |c_k| with Parseval energy callout."""

    def __init__(self, title: str = "Distribución Espectral de Armónicos |c_k|", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.title = title
        self.harmonics: List[Tuple[int, float, float]] = []  # (k, freq_hz, magnitude)
        self.a0: float = 0.0
        self.f0: float = 440.0
        self.total_energy: float = 1.0
        self.setMinimumHeight(180)
        self.setAccessibleName(title)

    def set_harmonics(
        self,
        harmonics: Sequence[Tuple[int, float, float]],
        a0: float = 0.0,
        f0: float = 440.0,
        title: Optional[str] = None,
    ) -> None:
        if title:
            self.title = title
        self.harmonics = list(harmonics)
        self.a0 = a0
        self.f0 = f0
        # Parseval power (units of the signal squared); non-finite terms excluded.
        self.total_energy = (a0 * a0 if is_finite(a0) else 0.0) + sum(
            0.5 * m * m for _, _, m in self.harmonics if is_finite(m))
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

        # Callout: fundamental frequency f0 and Parseval power
        p.setFont(QFont(p.font().family(), 8, QFont.Weight.Bold))
        p.setPen(QColor(f"{_C.accent_text}"))
        p.drawText(QRectF(w - 240, 6, 228, 22), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), f"f0 = {self.f0:.1f} Hz | P (Parseval) = {self.total_energy:.4g} u²")

        ml, mr, mt, mb = 45, 20, 32, 28
        pw = max(10, w - ml - mr)
        ph = max(10, h - mt - mb)

        p.fillRect(QRectF(ml, mt, pw, ph), QColor(f"{_C.ground}"))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRect(QRectF(ml, mt, pw, ph))

        bars = [(k, f, m) for k, f, m in self.harmonics if is_finite(m)]
        n_dropped = len(self.harmonics) - len(bars)
        if not bars:
            p.setPen(QColor(tk.secondary))
            p.drawText(QRectF(ml, mt, pw, ph), int(Qt.AlignmentFlag.AlignCenter),
                       "Sin armónicos finitos" if self.harmonics else "Sin datos")
            return
        if n_dropped:
            p.setFont(QFont(p.font().family(), 7))
            p.setPen(QColor(tk.warning_ink))
            p.drawText(QRectF(ml + 4, mt + 2, pw - 8, 12), int(Qt.AlignmentFlag.AlignRight),
                       f"{n_dropped} armónico(s) no finitos omitidos")

        top = max([abs(m) for _, _, m in bars] + [abs(self.a0) if is_finite(self.a0) else 0.0, 1e-12])
        ticks = nice_ticks(0.0, top, 4)
        max_mag = max(top, ticks[-1]) if ticks else top
        n_bars = len(bars)
        col_w = pw / float(max(1, n_bars))
        bar_w = max(2.0, col_w * 0.7)

        # Draw grid lines: 25%, 50%, 75%, 100%
        p.setFont(QFont(p.font().family(), 7))
        # Labels are the exact tick values (the old "{frac*max:.2f}" labels
        # printed 0.075 as "0.08").
        for tv in ticks:
            if tv <= 0 or tv > max_mag * (1 + 1e-9):
                continue
            gy = mt + ph - tv / max_mag * ph
            p.setPen(QPen(QColor(tk.hairline), 1, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(ml, gy), QPointF(ml + pw, gy))
            p.setPen(QColor(tk.secondary))
            p.drawText(QRectF(ml - 42, gy - 6, 36, 12), int(Qt.AlignmentFlag.AlignRight), fmt_tick(tv))

        for i, (k, freq_hz, mag) in enumerate(bars):
            mag = abs(mag)
            cx = ml + (i + 0.5) * col_w
            bh = max(1.0, (mag / max_mag) * ph)
            by = mt + ph - bh

            # Alternate bar colors for odd/even harmonics
            bar_color = QColor(f"{_C.accent_text}") if (k % 2 == 1) else QColor(f"{_C.success_ink}")
            p.fillRect(QRectF(cx - bar_w / 2.0, by, bar_w, bh), bar_color)
            p.setPen(QPen(QColor(f"{_C.accent_ink}"), 0.8))
            p.drawRect(QRectF(cx - bar_w / 2.0, by, bar_w, bh))

            # Amplitude on top if bar is wide enough
            if col_w > 18 and mag > 0.05:
                p.setFont(QFont(p.font().family(), 6.5))
                p.setPen(QColor(tk.ink))  # drawn on the plot ground, not on the bar
                p.drawText(QRectF(cx - col_w / 2.0, max(mt + 1, by - 11), col_w, 10), int(Qt.AlignmentFlag.AlignCenter), f"{mag:.3g}")

            # Harmonic index label below
            p.setFont(QFont(p.font().family(), 7))
            p.setPen(QColor(f"{_C.secondary}"))
            p.drawText(QRectF(cx - col_w / 2.0, mt + ph + 4, col_w, 14), int(Qt.AlignmentFlag.AlignCenter), f"{k}")


