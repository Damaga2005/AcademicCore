"""Widgets espectrales: respuesta, Bode, ventanas, FDM, radar, espectrograma y audio."""
from __future__ import annotations
import math
from typing import List, Optional, Sequence, Tuple
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QImage,
    QPainter,
    QPen,
    QPolygonF,
)
from PySide6.QtWidgets import QWidget
from academic_core.ui.theme import live as _C
from academic_core.ui.theme import current_tokens
from academic_core.ui.signals_plot_common import _colormap_inferno, _rgba, _tok

# ---------------------------------------------------------------------------
# 3. FrequencyResponsePlotWidget (Filter Magnitude and Tolerance Templates)
# ---------------------------------------------------------------------------

class FrequencyResponsePlotWidget(QWidget):
    """Magnitude frequency response with filter tolerance masks and cutoff markers."""

    def __init__(self, title: str = "Respuesta en Frecuencia |H(F)|", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.title = title
        self.freqs_F: List[float] = []
        self.mag_db: List[float] = []
        self.template_bounds: Optional[Tuple[float, float, float, float]] = None  # Fp, Fa, ap, aa
        self.filter_kind: str = "LOWPASS"  # LOWPASS, HIGHPASS, BANDPASS, BANDSTOP
        self.setMinimumHeight(200)
        self.setAccessibleName(title)

    def set_response(
        self,
        freqs_F: Sequence[float],
        mag_db: Sequence[float],
        template_bounds: Optional[Tuple[float, float, float, float]] = None,
        filter_kind: str = "LOWPASS",
    ) -> None:
        """Set frequency grid, magnitude in dB, and optional template bounds (Fp, Fa, ap, aa)."""
        self.freqs_F = list(freqs_F)
        self.mag_db = list(mag_db)
        self.template_bounds = template_bounds
        self.filter_kind = filter_kind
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

        ml, mr, mt, mb = 55, 20, 30, 26
        plot = QRectF(ml, mt, w - ml - mr, h - mt - mb)

        # Inner Plot Canvas (Double-Bezel Architecture)
        p.fillRect(plot, QColor(tk.field))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRoundedRect(plot, 4, 4)

        # Header Title
        p.setFont(QFont(p.font().family(), 9, QFont.Weight.Bold))
        p.setPen(QColor(tk.ink))
        p.drawText(QRectF(12, 8, w - 24, 18), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), self.title)

        if not self.freqs_F or not self.mag_db:
            p.setPen(QColor(tk.secondary))
            p.drawText(plot, int(Qt.AlignmentFlag.AlignCenter), "Sin datos")
            return

        min_F, max_F = min(self.freqs_F), max(self.freqs_F)
        min_db = max(-80.0, min(self.mag_db) - 5.0)
        max_db = max(5.0, max(self.mag_db) + 3.0)

        def sx(F: float) -> float:
            return plot.left() + (F - min_F) / max(1e-6, max_F - min_F) * plot.width()

        def sy(db: float) -> float:
            clamped = max(min_db, min(max_db, db))
            return plot.bottom() - (clamped - min_db) / (max_db - min_db) * plot.height()

        # Tolerance masks
        if self.template_bounds:
            Fp, Fa, ap, aa = self.template_bounds
            if self.filter_kind == "LOWPASS":
                p.fillRect(QRectF(sx(0.0), sy(0.0), sx(Fp) - sx(0.0), sy(-ap) - sy(0.0)), _tok("success_ink", 30))
                p.fillRect(QRectF(sx(Fa), sy(-aa), sx(0.5) - sx(Fa), plot.bottom() - sy(-aa)), _tok("error_ink", 30))
            elif self.filter_kind == "HIGHPASS":
                p.fillRect(QRectF(sx(0.0), sy(-aa), sx(Fa) - sx(0.0), plot.bottom() - sy(-aa)), _tok("error_ink", 30))
                p.fillRect(QRectF(sx(Fp), sy(0.0), sx(0.5) - sx(Fp), sy(-ap) - sy(0.0)), _tok("success_ink", 30))
            p.setPen(QPen(_tok("success_ink", 180), 1, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(sx(Fp), plot.top()), QPointF(sx(Fp), plot.bottom()))
            p.setPen(QPen(_tok("error_ink", 180), 1, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(sx(Fa), plot.top()), QPointF(sx(Fa), plot.bottom()))
            p.setFont(QFont(p.font().family(), 7, QFont.Weight.Bold))
            p.setPen(_tok("success_ink"))
            p.drawText(QPointF(sx(Fp) - 8, plot.top() + 12), "Fp")
            p.setPen(_tok("error_ink"))
            p.drawText(QPointF(sx(Fa) - 8, plot.top() + 12), "Fa")

        # Magnitude curve
        curve_pts = [QPointF(sx(f), sy(db)) for f, db in zip(self.freqs_F, self.mag_db)]
        p.setPen(QPen(_tok("series0"), 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.drawPolyline(QPolygonF(curve_pts))

        # Y-axis ticks in dB
        p.setFont(QFont(p.font().family(), 7.5))
        p.setPen(QColor(tk.secondary))
        for db_tick in (0.0, -20.0, -40.0, -60.0):
            if min_db <= db_tick <= max_db:
                y_pos = sy(db_tick)
                p.drawLine(QPointF(plot.left() - 4, y_pos), QPointF(plot.left(), y_pos))
                p.drawText(QRectF(0, y_pos - 7, ml - 6, 14), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), f"{db_tick:.0f} dB")

        # X-axis ticks in normalized frequency F
        for F_tick in (0.0, 0.1, 0.2, 0.3, 0.4, 0.5):
            if min_F <= F_tick <= max_F:
                x_pos = sx(F_tick)
                p.drawLine(QPointF(x_pos, plot.bottom()), QPointF(x_pos, plot.bottom() + 4))
                p.drawText(QRectF(x_pos - 15, plot.bottom() + 4, 30, 16), int(Qt.AlignmentFlag.AlignCenter), f"{F_tick:.1f}")


# ---------------------------------------------------------------------------
# 4. SamplingSpectrumPlotWidget (Periodic Replicas, Aliasing & Reconstructor)
# ---------------------------------------------------------------------------

class SamplingSpectrumPlotWidget(QWidget):
    """Sampling and aliasing spectrum Xs(f) with periodic replicas and reconstruction filter."""

    def __init__(self, title: str = "Espectro Muestreado y Aliasing Xs(f)", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.title = title
        self.f_max: float = 150.0  # Bandwidth B in Hz
        self.fs: float = 400.0     # Sampling rate in Hz
        self.reconstructor: str = "ideal_sinc"  # 'ideal_sinc', 'zoh', 'none'
        self.setMinimumHeight(220)
        self.setAccessibleName(title)

    def set_parameters(self, f_max: float, fs: float, reconstructor: str = "ideal_sinc") -> None:
        """Update analog bandwidth B, sampling rate fs, and reconstructor kind."""
        self.f_max = max(1.0, float(f_max))
        self.fs = max(1.0, float(fs))
        self.reconstructor = reconstructor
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

        ml, mr, mt, mb = 45, 20, 35, 30
        plot = QRectF(ml, mt, w - ml - mr, h - mt - mb)

        # Inner Plot Canvas (Double-Bezel Architecture)
        p.fillRect(plot, QColor(tk.field))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRoundedRect(plot, 4, 4)

        # Header Title
        p.setFont(QFont(p.font().family(), 9, QFont.Weight.Bold))
        p.setPen(QColor(tk.ink))
        p.drawText(QRectF(12, 8, w - 24, 18), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), self.title)

        f_range = max(self.fs * 1.8, self.f_max * 2.5)
        min_f, max_f = -f_range, f_range

        def sx(f: float) -> float:
            return plot.left() + (f - min_f) / (max_f - min_f) * plot.width()

        def sy(val: float) -> float:
            return plot.bottom() - val * (plot.height() * 0.8)

        # Baseline f
        y_zero = plot.bottom()
        p.setPen(QPen(QColor(tk.secondary), 1.2))
        p.drawLine(QPointF(plot.left(), y_zero), QPointF(plot.right(), y_zero))

        # Nyquist rate and aliasing verdict
        has_aliasing = self.fs < 2.0 * self.f_max

        # Draw triangular lobes for replicas k in -2, -1, 0, 1, 2
        for k in (-2, -1, 0, 1, 2):
            fc = k * self.fs
            if fc - self.f_max > max_f or fc + self.f_max < min_f:
                continue

            pt_left = QPointF(sx(fc - self.f_max), y_zero)
            pt_top = QPointF(sx(fc), sy(1.0))
            pt_right = QPointF(sx(fc + self.f_max), y_zero)
            tri = QPolygonF([pt_left, pt_top, pt_right])

            if k == 0:
                p.setBrush(QBrush(_tok("series0", 65)))  # Blue baseband
                p.setPen(QPen(_tok("series0"), 2))
            else:
                p.setBrush(QBrush(_tok("series5", 45)))  # Teal replicas
                p.setPen(QPen(_tok("series5"), 1.6, Qt.PenStyle.DashLine))
            p.drawPolygon(tri)

        # Highlight Aliasing Overlap
        if has_aliasing:
            f_start = self.fs - self.f_max
            f_end = self.f_max
            if f_start < f_end:
                x_a1 = sx(f_start)
                x_a2 = sx(f_end)
                p.fillRect(QRectF(x_a1, sy(0.85), x_a2 - x_a1, y_zero - sy(0.85)), _tok("error_ink", 70))
                x_b1 = sx(-self.f_max)
                x_b2 = sx(-self.fs + self.f_max)
                p.fillRect(QRectF(x_b1, sy(0.85), x_b2 - x_b1, y_zero - sy(0.85)), _tok("error_ink", 70))

        # Reconstruction Filter Response
        if self.reconstructor == "ideal_sinc":
            fc_nyq = self.fs / 2.0
            rect_h = sy(1.05)
            p.setPen(QPen(_tok("success_ink"), 2, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(sx(-fc_nyq), y_zero), QPointF(sx(-fc_nyq), rect_h))
            p.drawLine(QPointF(sx(-fc_nyq), rect_h), QPointF(sx(fc_nyq), rect_h))
            p.drawLine(QPointF(sx(fc_nyq), rect_h), QPointF(sx(fc_nyq), y_zero))
            p.setFont(QFont(p.font().family(), 7, QFont.Weight.Bold))
            p.setPen(_tok("success_ink"))
            p.drawText(QPointF(sx(fc_nyq) + 4, rect_h + 12), "H_r sinc")
        elif self.reconstructor == "zoh":
            p.setPen(QPen(_tok("success_ink"), 2, Qt.PenStyle.DashLine))
            zoh_pts = []
            for i in range(120):
                f_eval = min_f + i * (max_f - min_f) / 119.0
                arg = math.pi * f_eval / self.fs
                sinc_val = abs(math.sin(arg) / arg) if abs(arg) > 1e-6 else 1.0
                zoh_pts.append(QPointF(sx(f_eval), sy(sinc_val * 1.05)))
            p.drawPolyline(QPolygonF(zoh_pts))
            p.setFont(QFont(p.font().family(), 7, QFont.Weight.Bold))
            p.setPen(_tok("success_ink"))
            p.drawText(QPointF(sx(self.fs / 2.0) + 4, sy(0.7)), "H_r ZOH")

        # Ticks on frequency axis
        p.setFont(QFont(p.font().family(), 7.5))
        p.setPen(QColor(tk.secondary))
        key_freqs = [0.0, self.f_max, -self.f_max, self.fs / 2.0, -self.fs / 2.0, self.fs, -self.fs]
        for f_tick in sorted(set(key_freqs)):
            if min_f <= f_tick <= max_f:
                xp = sx(f_tick)
                p.drawLine(QPointF(xp, y_zero), QPointF(xp, y_zero + 4))
                p.drawText(QRectF(xp - 25, y_zero + 4, 50, 16), int(Qt.AlignmentFlag.AlignCenter), f"{f_tick:.0f}")

        # Legend / Aliasing Warning (Pill Badge)
        badge_rect = QRectF(ml + 10, mt + 8, 270, 20)
        p.setPen(QPen(QColor(tk.hairline), 1))
        badge_bg = _tok("error_ink", 28) if has_aliasing else _tok("success_ink", 28)
        p.setBrush(QBrush(badge_bg))
        p.drawRoundedRect(badge_rect, 4, 4)

        p.setFont(QFont(p.font().family(), 7.5, QFont.Weight.Bold))
        text_col = QColor(tk.error_ink) if has_aliasing else QColor(tk.success_ink)
        p.setPen(text_col)
        badge_msg = "ALERTA: Solapamiento Espectral (Aliasing)" if has_aliasing else "Criterio de Nyquist Cumplido (Sin Aliasing)"
        p.drawText(badge_rect, int(Qt.AlignmentFlag.AlignCenter), badge_msg)


# ---------------------------------------------------------------------------
# 5. BodePlotWidget (Stacked Magnitude and Phase / Group Delay)
# ---------------------------------------------------------------------------

class BodePlotWidget(QWidget):
    """Bode diagram display with stacked magnitude (dB) and phase/delay curves."""

    def __init__(self, title: str = "Diagrama de Bode", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.title = title
        self.freqs: List[float] = []
        self.mag_db: List[float] = []
        self.phase_deg: List[float] = []
        self.group_delay_samples: Optional[List[float]] = None
        self.show_phase: bool = True
        self.show_group_delay: bool = False
        self.setMinimumHeight(240)
        self.setAccessibleName(title)

    def set_bode(
        self,
        freqs: Sequence[float],
        mag_db: Sequence[float],
        phase_deg: Sequence[float],
        show_phase: bool = True,
        group_delay_samples: Optional[Sequence[float]] = None,
    ) -> None:
        """Set frequency axis, magnitude in dB, phase in degrees, and group delay."""
        self.freqs = list(freqs)
        self.mag_db = list(mag_db)
        self.phase_deg = list(phase_deg)
        self.group_delay_samples = list(group_delay_samples) if group_delay_samples is not None else None
        self.show_phase = show_phase
        self.update()

    def set_group_delay_mode(self, show_delay: bool) -> None:
        """Toggle between Phase in degrees and Group Delay in samples."""
        self.show_group_delay = show_delay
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

        ml, mr, mt, mb = 55, 20, 28, 28
        h_half = (h - mt - mb) / 2.0
        plot_mag = QRectF(ml, mt, w - ml - mr, h_half - 6)
        plot_pha = QRectF(ml, mt + h_half + 6, w - ml - mr, h_half - 6)

        # Inner Plot Canvases (Double-Bezel Architecture)
        p.fillRect(plot_mag, QColor(tk.field))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRoundedRect(plot_mag, 4, 4)

        p.fillRect(plot_pha, QColor(tk.field))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRoundedRect(plot_pha, 4, 4)

        # Header Title
        p.setFont(QFont(p.font().family(), 9, QFont.Weight.Bold))
        p.setPen(QColor(tk.ink))
        p.drawText(QRectF(12, 8, w - 24, 18), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), self.title)

        if not self.freqs or not self.mag_db:
            p.setPen(QColor(tk.secondary))
            p.drawText(QRectF(ml, mt, w - ml - mr, h - mt - mb), int(Qt.AlignmentFlag.AlignCenter), "Sin datos")
            return

        min_f, max_f = min(self.freqs), max(self.freqs)
        span_f = max(1e-6, max_f - min_f)
        is_log_f = min_f > 0.0 and (max_f / min_f) >= 8.0

        if is_log_f:
            log_min_f = math.log10(min_f)
            log_max_f = math.log10(max_f)
            span_log_f = max(1e-6, log_max_f - log_min_f)

            def sx(f: float) -> float:
                safe_f = max(min_f, f)
                return plot_mag.left() + (math.log10(safe_f) - log_min_f) / span_log_f * plot_mag.width()
        else:
            def sx(f: float) -> float:
                return plot_mag.left() + (f - min_f) / span_f * plot_mag.width()

        # 1. Magnitude Subplot
        min_db, max_db = min(self.mag_db) - 3.0, max(self.mag_db) + 3.0
        span_db = max(1.0, max_db - min_db)

        def sy_mag(db: float) -> float:
            return plot_mag.bottom() - (db - min_db) / span_db * plot_mag.height()

        # -3 dB cutoff guide
        y_3db = sy_mag(-3.0)
        if plot_mag.top() <= y_3db <= plot_mag.bottom():
            p.setPen(QPen(_tok("error_ink", 160), 1, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(plot_mag.left(), y_3db), QPointF(plot_mag.right(), y_3db))
            p.setFont(QFont(p.font().family(), 7))
            p.setPen(_tok("error_ink", 200))
            p.drawText(QPointF(plot_mag.left() + 6, y_3db - 3), "-3 dB")

        # Mag curve
        mag_pts = [QPointF(sx(f), sy_mag(db)) for f, db in zip(self.freqs, self.mag_db)]
        p.setPen(QPen(_tok("series0"), 2))
        p.drawPolyline(QPolygonF(mag_pts))

        # Mag Y-axis ticks
        p.setFont(QFont(p.font().family(), 7))
        p.setPen(QColor(tk.secondary))
        for db_t in (0.0, -20.0, -40.0, -60.0):
            if min_db <= db_t <= max_db:
                yp = sy_mag(db_t)
                p.drawLine(QPointF(plot_mag.left() - 4, yp), QPointF(plot_mag.left(), yp))
                p.drawText(QRectF(0, yp - 7, ml - 6, 14), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), f"{db_t:.0f}")

        # Subplot 1 Badge
        p.setFont(QFont(p.font().family(), 7, QFont.Weight.Bold))
        p.setPen(QColor(tk.secondary))
        p.drawText(QRectF(plot_mag.right() - 80, plot_mag.top() + 4, 76, 14), int(Qt.AlignmentFlag.AlignRight), "|H(f)| [dB]")

        # 2. Phase or Group Delay Subplot
        if self.show_group_delay and self.group_delay_samples:
            min_gd = min(0.0, min(self.group_delay_samples) - 0.5)
            max_gd = max(4.0, max(self.group_delay_samples) + 0.5)
            span_gd = max(1.0, max_gd - min_gd)

            def sy_gd(g: float) -> float:
                return plot_pha.bottom() - (g - min_gd) / span_gd * plot_pha.height()

            # Zero delay line
            y_zero_gd = sy_gd(0.0)
            if plot_pha.top() <= y_zero_gd <= plot_pha.bottom():
                p.setPen(QPen(QColor(tk.hairline), 1, Qt.PenStyle.DashLine))
                p.drawLine(QPointF(plot_pha.left(), y_zero_gd), QPointF(plot_pha.right(), y_zero_gd))

            gd_pts = [QPointF(sx(f), sy_gd(g)) for f, g in zip(self.freqs, self.group_delay_samples)]
            p.setPen(QPen(_tok("success_ink"), 1.8))
            p.drawPolyline(QPolygonF(gd_pts))

            # Y-axis ticks in samples
            p.setFont(QFont(p.font().family(), 7))
            p.setPen(QColor(tk.secondary))
            step_gd = max(1.0, round(span_gd / 4.0))
            curr_gd = math.ceil(min_gd / step_gd) * step_gd
            while curr_gd <= max_gd:
                yp = sy_gd(curr_gd)
                p.drawLine(QPointF(plot_pha.left() - 4, yp), QPointF(plot_pha.left(), yp))
                p.drawText(QRectF(0, yp - 7, ml - 6, 14), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), f"{curr_gd:.1f}")
                curr_gd += step_gd

            # Subplot 2 Badge
            p.setFont(QFont(p.font().family(), 7, QFont.Weight.Bold))
            p.setPen(QColor(tk.secondary))
            p.drawText(QRectF(plot_pha.right() - 110, plot_pha.top() + 4, 106, 14), int(Qt.AlignmentFlag.AlignRight), "τ_g(f) [muestras]")
        else:
            min_deg, max_deg = -180.0, 180.0
            if self.phase_deg:
                min_deg = min(-180.0, min(self.phase_deg) - 10.0)
                max_deg = max(180.0, max(self.phase_deg) + 10.0)
            span_deg = max(1.0, max_deg - min_deg)

            def sy_pha(deg: float) -> float:
                return plot_pha.bottom() - (deg - min_deg) / span_deg * plot_pha.height()

            # Zero phase line
            y_zero_pha = sy_pha(0.0)
            p.setPen(QPen(QColor(tk.hairline), 1, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(plot_pha.left(), y_zero_pha), QPointF(plot_pha.right(), y_zero_pha))

            # Phase curve
            pha_pts = [QPointF(sx(f), sy_pha(d)) for f, d in zip(self.freqs, self.phase_deg)]
            p.setPen(QPen(_tok("success_ink"), 1.8))
            p.drawPolyline(QPolygonF(pha_pts))

            # Phase Y-axis ticks
            p.setFont(QFont(p.font().family(), 7))
            p.setPen(QColor(tk.secondary))
            for deg_t in (-180.0, -90.0, 0.0, 90.0, 180.0):
                if min_deg <= deg_t <= max_deg:
                    yp = sy_pha(deg_t)
                    p.drawLine(QPointF(plot_pha.left() - 4, yp), QPointF(plot_pha.left(), yp))
                    p.drawText(QRectF(0, yp - 7, ml - 6, 14), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), f"{deg_t:.0f}°")

            # Subplot 2 Badge
            p.setFont(QFont(p.font().family(), 7, QFont.Weight.Bold))
            p.setPen(QColor(tk.secondary))
            p.drawText(QRectF(plot_pha.right() - 80, plot_pha.top() + 4, 76, 14), int(Qt.AlignmentFlag.AlignRight), "∠H(f) [°]")


        # Frequency X-axis ticks & vertical grid lines through both subplots
        p.setFont(QFont(p.font().family(), 7.5))
        if is_log_f:
            start_dec = math.floor(log_min_f)
            end_dec = math.ceil(log_max_f)
            for dec in range(int(start_dec), int(end_dec) + 1):
                f_val = 10.0 ** dec
                if min_f <= f_val <= max_f:
                    xp = sx(f_val)
                    p.setPen(QPen(QColor(tk.hairline), 0.8, Qt.PenStyle.DotLine))
                    p.drawLine(QPointF(xp, plot_mag.top()), QPointF(xp, plot_mag.bottom()))
                    p.drawLine(QPointF(xp, plot_pha.top()), QPointF(xp, plot_pha.bottom()))
                    p.setPen(QColor(tk.secondary))
                    lbl = f"10^{dec}" if dec != 0 else "1"
                    p.drawText(QRectF(xp - 20, plot_pha.bottom() + 4, 40, 16), int(Qt.AlignmentFlag.AlignCenter), lbl)
        else:
            step_f = span_f / 5.0
            for i in range(6):
                f_val = min_f + i * step_f
                xp = sx(f_val)
                p.setPen(QPen(QColor(tk.hairline), 0.8, Qt.PenStyle.DotLine))
                p.drawLine(QPointF(xp, plot_mag.top()), QPointF(xp, plot_mag.bottom()))
                p.drawLine(QPointF(xp, plot_pha.top()), QPointF(xp, plot_pha.bottom()))
                p.setPen(QColor(tk.secondary))
                p.drawText(QRectF(xp - 20, plot_pha.bottom() + 4, 40, 16), int(Qt.AlignmentFlag.AlignCenter), f"{f_val:.2g}")


# ---------------------------------------------------------------------------
# 6. WindowedSpectrumPlotWidget (Window Reading & Sidelobe Attenuation)
# ---------------------------------------------------------------------------

class WindowedSpectrumPlotWidget(QWidget):
    """Windowed DFT/DTFT spectrum reading with main lobe width and sidelobe levels."""

    def __init__(self, title: str = "Lectura Espectral de Ventana |X(F)|", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.title = title
        self.freqs_F: List[float] = []
        self.mag_db: List[float] = []
        self.window_name: str = "Hamming"
        self.sidelobe_db: float = -42.7
        self.null_F: float = 0.05
        self.setMinimumHeight(200)
        self.setAccessibleName(title)

    def set_window_spectrum(
        self,
        freqs_F: Sequence[float],
        mag_db: Sequence[float],
        window_name: str = "Hamming",
        sidelobe_db: float = -42.7,
        null_F: float = 0.05,
    ) -> None:
        """Set window spectrum in dB normalized to 0 dB at main lobe peak."""
        self.freqs_F = list(freqs_F)
        self.mag_db = list(mag_db)
        self.window_name = window_name
        self.sidelobe_db = sidelobe_db
        self.null_F = null_F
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

        # Top-right window pill badge
        badge_text = f"Ventana: {self.window_name} | Atenuación: {abs(self.sidelobe_db):.1f} dB"
        p.setFont(QFont(p.font().family(), 7.5, QFont.Weight.Bold))
        badge_w = 210.0
        badge_rect = QRectF(w - badge_w - 12, 6, badge_w, 20)
        p.setBrush(QBrush(QColor(tk.field)))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRoundedRect(badge_rect, 4.0, 4.0)
        p.setPen(QColor(tk.accent))
        p.drawText(badge_rect, int(Qt.AlignmentFlag.AlignCenter), badge_text)

        ml, mr, mt, mb = 52, 20, 32, 28
        plot = QRectF(ml, mt, w - ml - mr, h - mt - mb)
        p.fillRect(plot, QColor(tk.field))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRect(plot)

        if not self.freqs_F or not self.mag_db:
            p.setPen(QColor(tk.secondary))
            p.drawText(plot, int(Qt.AlignmentFlag.AlignCenter), "Sin datos")
            return

        min_F, max_F = min(self.freqs_F), max(self.freqs_F)
        min_db, max_db = -80.0, 5.0

        def sx(F: float) -> float:
            return plot.left() + (F - min_F) / max(1e-6, max_F - min_F) * plot.width()

        def sy(db: float) -> float:
            clamped = max(min_db, min(max_db, db))
            return plot.bottom() - (clamped - min_db) / (max_db - min_db) * plot.height()

        # Y-axis dB grid lines and tick labels
        p.setFont(QFont(p.font().family(), 7.5))
        for db_tick in (0.0, -20.0, -40.0, -60.0, -80.0):
            yp = sy(db_tick)
            p.setPen(QPen(QColor(tk.hairline), 0.8, Qt.PenStyle.DotLine))
            p.drawLine(QPointF(plot.left(), yp), QPointF(plot.right(), yp))
            p.setPen(QColor(tk.secondary))
            p.drawText(QRectF(plot.left() - 48, yp - 7, 44, 14), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), f"{int(db_tick)}")

        # X-axis normalized frequency ticks and labels
        span_F = max(1e-6, max_F - min_F)
        num_ticks = 6
        step_F = span_F / (num_ticks - 1)
        for i in range(num_ticks):
            f_val = min_F + i * step_F
            xp = sx(f_val)
            p.setPen(QPen(QColor(tk.hairline), 0.8, Qt.PenStyle.DotLine))
            p.drawLine(QPointF(xp, plot.top()), QPointF(xp, plot.bottom()))
            p.setPen(QColor(tk.secondary))
            p.drawText(QRectF(xp - 20, plot.bottom() + 4, 40, 16), int(Qt.AlignmentFlag.AlignCenter), f"{f_val:.2f}")

        # Sidelobe attenuation level horizontal guide
        y_side = sy(self.sidelobe_db)
        p.setPen(QPen(_tok("error_ink", 200), 1.5, Qt.PenStyle.DashLine))
        p.drawLine(QPointF(plot.left(), y_side), QPointF(plot.right(), y_side))

        # First null vertical guide
        x_null = sx(self.null_F)
        if plot.left() <= x_null <= plot.right():
            p.setPen(QPen(_tok("warning_ink", 220), 1.5, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(x_null, plot.top()), QPointF(x_null, plot.bottom()))
            # Null callout tag at top of null line
            p.setFont(QFont(p.font().family(), 7, QFont.Weight.Bold))
            p.setPen(_tok("warning_ink"))
            p.drawText(QRectF(x_null + 4, plot.top() + 4, 75, 14), int(Qt.AlignmentFlag.AlignLeft), f"F_n={self.null_F:.3f}")

        # Fill under curve
        curve_pts = [QPointF(sx(f), sy(db)) for f, db in zip(self.freqs_F, self.mag_db)]
        fill_poly = [QPointF(plot.left(), plot.bottom())] + curve_pts + [QPointF(plot.right(), plot.bottom())]
        p.setBrush(QBrush(_tok("series0", 28)))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawPolygon(QPolygonF(fill_poly))

        # Spectrum contour line
        p.setPen(QPen(_tok("series0"), 2))
        p.drawPolyline(QPolygonF(curve_pts))

        # Sidelobe level callout tag
        tag_w = 175.0
        tag_rect = QRectF(plot.right() - tag_w - 6, y_side - 18, tag_w, 16)
        p.setBrush(QBrush(_tok("error_ink", 220)))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawRoundedRect(tag_rect, 3.0, 3.0)
        p.setFont(QFont(p.font().family(), 7, QFont.Weight.Bold))
        p.setPen(_tok("card"))
        p.drawText(tag_rect, int(Qt.AlignmentFlag.AlignCenter), f"1er Lóbulo: {self.sidelobe_db:.1f} dB ({self.window_name})")


# ---------------------------------------------------------------------------
# 7. QuantizationPlotWidget (Staircase Characteristic & Sawtooth Error)
# ---------------------------------------------------------------------------

class QuantizationPlotWidget(QWidget):
    """Uniform ADC/DAC quantization staircase Q(x) and sawtooth error curve e(x)."""

    def __init__(self, title: str = "Cuantización Uniforme y Error", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.title = title
        self.num_bits: int = 3
        self.v_max: float = 1.0
        self.mid_tread: bool = True
        self.setMinimumHeight(240)
        self.setAccessibleName(title)

    def set_quantizer(self, num_bits: int, v_max: float = 1.0, mid_tread: bool = True) -> None:
        """Update quantization resolution in bits, dynamic range Vmax, and mid-tread flag."""
        self.num_bits = max(1, int(num_bits))
        self.v_max = max(0.1, float(v_max))
        self.mid_tread = mid_tread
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

        delta = (2.0 * self.v_max) / (2.0 ** self.num_bits)
        sqnr_db = 6.02 * self.num_bits + 1.76
        tread_str = "Mid-tread" if self.mid_tread else "Mid-rise"
        badge_text = f"B={self.num_bits} bits | Δ={delta:.3f} V | SQNR≈{sqnr_db:.1f} dB ({tread_str})"
        p.setFont(QFont(p.font().family(), 7.5, QFont.Weight.Bold))
        badge_w = 260.0
        badge_rect = QRectF(w - badge_w - 12, 6, badge_w, 20)
        p.setBrush(QBrush(QColor(tk.field)))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRoundedRect(badge_rect, 4.0, 4.0)
        p.setPen(QColor(tk.accent))
        p.drawText(badge_rect, int(Qt.AlignmentFlag.AlignCenter), badge_text)

        ml, mr, mt, mb = 52, 20, 32, 28
        h_total = h - mt - mb
        gap = 12.0
        h_sub = (h_total - gap) / 2.0
        plot_q = QRectF(ml, mt, w - ml - mr, h_sub)
        plot_e = QRectF(ml, mt + h_sub + gap, w - ml - mr, h_sub)

        p.fillRect(plot_q, QColor(tk.field))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRect(plot_q)

        p.fillRect(plot_e, QColor(tk.field))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRect(plot_e)

        x_min, x_max = -1.25 * self.v_max, 1.25 * self.v_max

        def sx(x: float) -> float:
            return plot_q.left() + (x - x_min) / (x_max - x_min) * plot_q.width()

        def sy_q(y: float) -> float:
            return plot_q.bottom() - (y - x_min) / (x_max - x_min) * plot_q.height()

        def sy_e(e_val: float) -> float:
            e_lim = delta * 1.4
            return plot_e.bottom() - (e_val + e_lim) / (2.0 * e_lim) * plot_e.height()

        # Subplot Header Badges
        p.setFont(QFont(p.font().family(), 7.5, QFont.Weight.Bold))
        p.setBrush(QBrush(QColor(tk.card)))
        p.setPen(QPen(QColor(tk.hairline), 0.8))
        q_tag = QRectF(plot_q.left() + 6, plot_q.top() + 4, 120, 16)
        p.drawRoundedRect(q_tag, 3.0, 3.0)
        p.setPen(QColor(tk.accent))
        p.drawText(q_tag, int(Qt.AlignmentFlag.AlignCenter), "Q(x) [Escalón ADC]")

        p.setPen(QPen(QColor(tk.hairline), 0.8))
        e_tag = QRectF(plot_e.left() + 6, plot_e.top() + 4, 150, 16)
        p.drawRoundedRect(e_tag, 3.0, 3.0)
        p.setPen(QColor(tk.error_ink))
        p.drawText(e_tag, int(Qt.AlignmentFlag.AlignCenter), "e(x) = Q(x) - x [Error]")

        # Y-axis ticks for plot_q (+Vmax, 0, -Vmax)
        p.setFont(QFont(p.font().family(), 7))
        for y_val, lbl in [(self.v_max, f"+{self.v_max:.1f}"), (0.0, "0"), (-self.v_max, f"-{self.v_max:.1f}")]:
            yp = sy_q(y_val)
            p.setPen(QPen(QColor(tk.hairline), 0.8, Qt.PenStyle.DotLine))
            p.drawLine(QPointF(plot_q.left(), yp), QPointF(plot_q.right(), yp))
            p.setPen(QColor(tk.secondary))
            p.drawText(QRectF(plot_q.left() - 48, yp - 7, 44, 14), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), lbl)

        # Diagonal y = x reference
        p.setPen(QPen(QColor(tk.secondary), 1, Qt.PenStyle.DashLine))
        p.drawLine(QPointF(sx(x_min), sy_q(x_min)), QPointF(sx(x_max), sy_q(x_max)))

        # Staircase steps on plot_q
        num_eval = 250
        pts_q = []
        for i in range(num_eval):
            x_val = x_min + i * (x_max - x_min) / (num_eval - 1)
            idx = round(x_val / delta) if self.mid_tread else math.floor(x_val / delta) + 0.5
            max_idx = (2.0 ** (self.num_bits - 1)) - (1 if self.mid_tread else 0)
            idx = max(-2.0 ** (self.num_bits - 1), min(max_idx, idx))
            y_q = idx * delta
            pts_q.append(QPointF(sx(x_val), sy_q(y_q)))

        p.setPen(QPen(_tok("series0"), 2))
        p.drawPolyline(QPolygonF(pts_q))

        # Y-axis ticks for plot_e (+Delta/2, 0, -Delta/2)
        for e_val, lbl in [(delta / 2.0, "+Δ/2"), (0.0, "0"), (-delta / 2.0, "-Δ/2")]:
            yp = sy_e(e_val)
            p.setPen(QPen(QColor(tk.hairline), 0.8, Qt.PenStyle.DotLine))
            p.drawLine(QPointF(plot_e.left(), yp), QPointF(plot_e.right(), yp))
            p.setPen(QColor(tk.secondary))
            p.drawText(QRectF(plot_e.left() - 48, yp - 7, 44, 14), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), lbl)

        # Sawtooth error on plot_e
        pts_e = []
        for i in range(num_eval):
            x_val = x_min + i * (x_max - x_min) / (num_eval - 1)
            idx = round(x_val / delta) if self.mid_tread else math.floor(x_val / delta) + 0.5
            max_idx = (2.0 ** (self.num_bits - 1)) - (1 if self.mid_tread else 0)
            idx = max(-2.0 ** (self.num_bits - 1), min(max_idx, idx))
            y_q = idx * delta
            err = y_q - x_val
            pts_e.append(QPointF(sx(x_val), sy_e(err)))

        p.setPen(QPen(_tok("error_ink"), 1.8))
        p.drawPolyline(QPolygonF(pts_e))

        # X-axis ticks below plot_e (-Vmax, -Vmax/2, 0, +Vmax/2, +Vmax)
        for x_val in [-self.v_max, -self.v_max / 2.0, 0.0, self.v_max / 2.0, self.v_max]:
            xp = sx(x_val)
            p.setPen(QPen(QColor(tk.hairline), 0.8, Qt.PenStyle.DotLine))
            p.drawLine(QPointF(xp, plot_q.top()), QPointF(xp, plot_q.bottom()))
            p.drawLine(QPointF(xp, plot_e.top()), QPointF(xp, plot_e.bottom()))
            p.setPen(QColor(tk.secondary))
            p.drawText(QRectF(xp - 20, plot_e.bottom() + 4, 40, 16), int(Qt.AlignmentFlag.AlignCenter), f"{x_val:.2g}")


# ---------------------------------------------------------------------------
# 8. FDMSpectrumPlotWidget (Frequency Division Multiplexing & Channel Collisions)
# ---------------------------------------------------------------------------

class FDMSpectrumPlotWidget(QWidget):
    """FDM multiplexed spectrum with channel carriers, bandwidths, and overlap detection."""

    def __init__(self, title: str = "Multiplexación Espectral FDM", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.title = title
        self.channels: List[Tuple[str, float, float, QColor]] = []  # name, fc, B, color
        self.setMinimumHeight(180)
        self.setAccessibleName(title)

    def set_channels(self, channels: Sequence[Tuple[str, float, float, Optional[QColor]]]) -> None:
        """Set list of channels: (name, fc, B, color)."""
        colors = [_tok("series0"), _tok("success_ink"), _tok("warning_ink"), _tok("series2")]
        self.channels = [
            (name, float(fc), float(B), color or colors[i % len(colors)])
            for i, (name, fc, B, color) in enumerate(channels)
        ]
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

        # Detect channel collisions/overlaps
        sorted_ch = sorted(self.channels, key=lambda c: c[1])
        overlap_regions = []
        for i in range(len(sorted_ch) - 1):
            ch1 = sorted_ch[i]
            ch2 = sorted_ch[i + 1]
            right1 = ch1[1] + ch1[2] / 2.0
            left2 = ch2[1] - ch2[2] / 2.0
            if right1 > left2:
                overlap_regions.append((left2, right1, ch1[0], ch2[0]))

        # Status badge at top-right
        p.setFont(QFont(p.font().family(), 7.5, QFont.Weight.Bold))
        badge_w = 230.0
        badge_rect = QRectF(w - badge_w - 12, 6, badge_w, 20)
        p.setBrush(QBrush(QColor(tk.field)))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRoundedRect(badge_rect, 4.0, 4.0)
        if overlap_regions:
            p.setPen(QColor(tk.error_ink))
            p.drawText(badge_rect, int(Qt.AlignmentFlag.AlignCenter), f"Alerta: Solape ({len(overlap_regions)} colisiones)")
        else:
            p.setPen(QColor(tk.success_ink))
            p.drawText(badge_rect, int(Qt.AlignmentFlag.AlignCenter), f"FDM: {len(self.channels)} Canales Ortogonales")

        ml, mr, mt, mb = 45, 20, 32, 28
        plot = QRectF(ml, mt, w - ml - mr, h - mt - mb)
        p.fillRect(plot, QColor(tk.field))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRect(plot)

        if not self.channels:
            p.setPen(QColor(tk.secondary))
            p.drawText(plot, int(Qt.AlignmentFlag.AlignCenter), "Sin canales FDM")
            return

        min_f = min(fc - B for _, fc, B, _ in self.channels) * 0.85
        max_f = max(fc + B for _, fc, B, _ in self.channels) * 1.15

        def sx(f: float) -> float:
            return plot.left() + (f - min_f) / max(1.0, max_f - min_f) * plot.width()

        y_zero = plot.bottom()

        # Overlap zones shaded in red
        for left_f, right_f, _, _ in overlap_regions:
            x1, x2 = sx(left_f), sx(right_f)
            ov_rect = QRectF(x1, plot.top(), x2 - x1, plot.height())
            p.fillRect(ov_rect, _tok("error_ink", 40))
            p.setPen(QPen(_tok("error_ink", 140), 1, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(x1, plot.top()), QPointF(x1, plot.bottom()))
            p.drawLine(QPointF(x2, plot.top()), QPointF(x2, plot.bottom()))

        # Channel triangles and labels
        for name, fc, B, col in self.channels:
            p1 = QPointF(sx(fc - B / 2.0), y_zero)
            p2 = QPointF(sx(fc), plot.top() + 18)
            p3 = QPointF(sx(fc + B / 2.0), y_zero)
            tri = QPolygonF([p1, p2, p3])

            p.setBrush(QBrush(QColor(col.red(), col.green(), col.blue(), 55)))
            p.setPen(QPen(col, 2))
            p.drawPolygon(tri)

            # Center carrier guideline
            p.setPen(QPen(col, 1, Qt.PenStyle.DotLine))
            p.drawLine(QPointF(sx(fc), plot.top() + 18), QPointF(sx(fc), y_zero))

            # Channel tag pill
            p.setFont(QFont(p.font().family(), 7.5, QFont.Weight.Bold))
            lbl_w = 64.0
            lbl_rect = QRectF(sx(fc) - lbl_w / 2.0, plot.top() + 2, lbl_w, 15)
            p.setBrush(QBrush(QColor(tk.card)))
            p.setPen(QPen(col, 1))
            p.drawRoundedRect(lbl_rect, 3.0, 3.0)
            p.setPen(col)
            p.drawText(lbl_rect, int(Qt.AlignmentFlag.AlignCenter), name)

            # Frequency tick label below baseline
            p.setFont(QFont(p.font().family(), 7))
            p.setPen(QColor(tk.secondary))
            p.drawText(QRectF(sx(fc) - 25, y_zero + 4, 50, 14), int(Qt.AlignmentFlag.AlignCenter), f"fc={fc:.1f}")

        # Baseline
        p.setPen(QPen(QColor(tk.secondary), 1.2))
        p.drawLine(QPointF(plot.left(), y_zero), QPointF(plot.right(), y_zero))


# ---------------------------------------------------------------------------
# 10. CorrelationRadarPlotWidget (Delay Peak & Matched Filter Callout)
# ---------------------------------------------------------------------------

class CorrelationRadarPlotWidget(QWidget):
    """Radar cross-correlation display showing delay peak, threshold, and target detection."""

    def __init__(self, title: str = "Correlación Cruzada Radar r_xy[τ]", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.title = title
        self.tau_samples: List[int] = []
        self.corr_values: List[float] = []
        self.peak_delay: Optional[int] = None
        self.threshold: Optional[float] = None
        self.setMinimumHeight(180)
        self.setAccessibleName(title)

    def set_correlation(
        self,
        tau_samples: Sequence[int],
        corr_values: Sequence[float],
        peak_delay: Optional[int] = None,
        threshold: Optional[float] = None,
    ) -> None:
        """Set cross-correlation data and detection results."""
        self.tau_samples = list(tau_samples)
        self.corr_values = list(corr_values)
        self.peak_delay = peak_delay
        self.threshold = threshold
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

        if not self.tau_samples or not self.corr_values:
            p.setPen(QColor(tk.secondary))
            p.drawText(plot, int(Qt.AlignmentFlag.AlignCenter), "Sin datos de correlación")
            return

        min_t, max_t = min(self.tau_samples), max(self.tau_samples)
        min_c = min(0.0, min(self.corr_values))
        max_c = max(1e-6, max(self.corr_values) * 1.15)

        def sx(t: float) -> float:
            return plot.left() + (t - min_t) / max(1, max_t - min_t) * plot.width()

        def sy(c: float) -> float:
            return plot.bottom() - (c - min_c) / (max_c - min_c) * plot.height()

        # Target detection calculation & top-right status badge
        p.setFont(QFont(p.font().family(), 7.5, QFont.Weight.Bold))
        badge_w = 230.0
        badge_rect = QRectF(w - badge_w - 12, 6, badge_w, 20)
        p.setBrush(QBrush(QColor(tk.field)))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRoundedRect(badge_rect, 4.0, 4.0)

        peak_val = 0.0
        if self.peak_delay is not None and self.peak_delay in self.tau_samples:
            idx = self.tau_samples.index(self.peak_delay)
            peak_val = self.corr_values[idx]

        if self.threshold is not None:
            if peak_val >= self.threshold:
                p.setPen(QColor(tk.success_ink))
                p.drawText(badge_rect, int(Qt.AlignmentFlag.AlignCenter), f"Detección: τ = {self.peak_delay} (SNR Alto)")
            else:
                p.setPen(QColor(tk.warning_ink))
                p.drawText(badge_rect, int(Qt.AlignmentFlag.AlignCenter), "Alerta: Señal Bajo Umbral")
        else:
            p.setPen(QColor(tk.accent))
            p.drawText(badge_rect, int(Qt.AlignmentFlag.AlignCenter), f"Pico: τ = {self.peak_delay} | r = {peak_val:.2f}")

        # Y-axis ticks and labels
        p.setFont(QFont(p.font().family(), 7))
        for i in range(4):
            c_tick = min_c + i * (max_c - min_c) / 3.0
            yp = sy(c_tick)
            p.setPen(QPen(QColor(tk.hairline), 0.8, Qt.PenStyle.DotLine))
            p.drawLine(QPointF(plot.left(), yp), QPointF(plot.right(), yp))
            p.setPen(QColor(tk.secondary))
            p.drawText(QRectF(plot.left() - 48, yp - 7, 44, 14), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), f"{c_tick:.2f}")

        # X-axis delay ticks and labels
        step_t = max(1, (max_t - min_t) // 5)
        for t_val in range(min_t, max_t + 1, step_t):
            xp = sx(t_val)
            p.setPen(QPen(QColor(tk.hairline), 0.8, Qt.PenStyle.DotLine))
            p.drawLine(QPointF(xp, plot.top()), QPointF(xp, plot.bottom()))
            p.setPen(QColor(tk.secondary))
            p.drawText(QRectF(xp - 20, plot.bottom() + 4, 40, 16), int(Qt.AlignmentFlag.AlignCenter), f"{t_val}")

        # Fill under correlation curve
        pts = [QPointF(sx(t), sy(c)) for t, c in zip(self.tau_samples, self.corr_values)]
        fill_poly = [QPointF(plot.left(), sy(min_c))] + pts + [QPointF(plot.right(), sy(min_c))]
        p.setBrush(QBrush(_tok("success_ink", 25)))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawPolygon(QPolygonF(fill_poly))

        # Correlation curve
        p.setPen(QPen(_tok("success_ink"), 2.0))
        p.drawPolyline(QPolygonF(pts))

        # Detection Threshold Line with label
        if self.threshold is not None:
            y_th = sy(self.threshold)
            p.setPen(QPen(_tok("warning_ink"), 1.5, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(plot.left(), y_th), QPointF(plot.right(), y_th))

            th_tag = QRectF(plot.right() - 110, y_th - 16, 105, 14)
            p.setBrush(QBrush(QColor(tk.card)))
            p.setPen(QPen(_tok("warning_ink"), 0.8))
            p.drawRoundedRect(th_tag, 2.0, 2.0)
            p.setFont(QFont(p.font().family(), 6.5, QFont.Weight.Bold))
            p.setPen(_tok("warning_ink"))
            p.drawText(th_tag, int(Qt.AlignmentFlag.AlignCenter), f"Umbral = {self.threshold:.2f}")

        # Target Peak Pin with Halo Ring
        if self.peak_delay is not None and min_t <= self.peak_delay <= max_t:
            pt_peak = QPointF(sx(self.peak_delay), sy(peak_val))

            p.setPen(QPen(_tok("error_ink"), 1.5, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(pt_peak.x(), plot.bottom()), pt_peak)

            # Halo Ring
            p.setBrush(QBrush(_tok("error_ink", 45)))
            p.setPen(QPen(_tok("error_ink"), 1.2))
            p.drawEllipse(pt_peak, 7.5, 7.5)

            p.setBrush(QBrush(_tok("error_ink")))
            p.drawEllipse(pt_peak, 4.0, 4.0)

            tag_w = 140.0
            tag_x = min(plot.right() - tag_w, max(plot.left(), pt_peak.x() + 8))
            tag_rect = QRectF(tag_x, pt_peak.y() - 18, tag_w, 16)
            p.setBrush(QBrush(_tok("error_ink", 230)))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawRoundedRect(tag_rect, 3.0, 3.0)
            p.setFont(QFont(p.font().family(), 7, QFont.Weight.Bold))
            p.setPen(_tok("card"))
            p.drawText(tag_rect, int(Qt.AlignmentFlag.AlignCenter), f"Objetivo: τ = {self.peak_delay} (r={peak_val:.2f})")


# ---------------------------------------------------------------------------
# 11. SpectrogramPlotWidget (2D Time-Frequency STFT Heatmap)
# ---------------------------------------------------------------------------

class SpectrogramPlotWidget(QWidget):
    """2D Short-Time Fourier Transform (STFT) spectrogram heatmap display."""

    def __init__(self, title: str = "Espectrograma Tiempo-Frecuencia (STFT)", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.title = title
        self.times: List[float] = []
        self.freqs: List[float] = []
        self.matrix_db: List[List[float]] = []  # shape: [n_freqs, n_times]
        self.setMinimumHeight(200)
        self.setAccessibleName(title)

    def set_spectrogram(
        self,
        times: Sequence[float],
        freqs: Sequence[float],
        matrix_db: Sequence[Sequence[float]],
    ) -> None:
        """Set STFT 2D matrix in dB with time and frequency grids."""
        self.times = list(times)
        self.freqs = list(freqs)
        mat = [list(row) for row in matrix_db]
        # Auto-detect orientation: if passed as [n_times][n_freqs], transpose to [n_freqs][n_times]
        if mat and len(times) > 0 and len(freqs) > 0:
            if len(mat) == len(times) and len(mat[0]) == len(freqs):
                mat = [[mat[m][k] for m in range(len(times))] for k in range(len(freqs))]
        self.matrix_db = mat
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

        ml, mr, mt, mb = 56, 56, 32, 28
        plot = QRectF(ml, mt, w - ml - mr, h - mt - mb)

        if not self.matrix_db or not self.times or not self.freqs:
            p.fillRect(plot, QColor(tk.field))
            p.setPen(QPen(QColor(tk.hairline), 1))
            p.drawRect(plot)
            p.setPen(QColor(tk.secondary))
            p.drawText(plot, int(Qt.AlignmentFlag.AlignCenter), "Sin datos de espectrograma")
            return

        n_f = len(self.matrix_db)
        n_t = len(self.matrix_db[0])
        if n_f == 0 or n_t == 0:
            return

        # Top-right STFT info badge
        p.setFont(QFont(p.font().family(), 7.5, QFont.Weight.Bold))
        badge_w = 230.0
        badge_rect = QRectF(w - badge_w - 12, 6, badge_w, 20)
        p.setBrush(QBrush(QColor(tk.field)))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRoundedRect(badge_rect, 4.0, 4.0)
        p.setPen(QColor(tk.accent))
        p.drawText(badge_rect, int(Qt.AlignmentFlag.AlignCenter), f"Malla STFT: {n_t}×{n_f} (Inferno)")

        # Render thermal image
        img = QImage(n_t, n_f, QImage.Format.Format_RGB32)
        min_db, max_db = -80.0, 0.0

        for row_idx in range(n_f):
            for col_idx in range(n_t):
                val_db = self.matrix_db[row_idx][col_idx]
                norm_val = max(0.0, min(1.0, (val_db - min_db) / (max_db - min_db)))
                # Frequency row 0 is bottom (DC)
                img.setPixelColor(col_idx, n_f - 1 - row_idx, _colormap_inferno(norm_val))

        p.drawImage(plot, img)

        p.setPen(QPen(QColor(tk.hairline), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(plot)

        min_f, max_f = min(self.freqs), max(self.freqs)
        min_t, max_t = min(self.times), max(self.times)

        # Left Y-axis frequency ticks and labels
        p.setFont(QFont(p.font().family(), 7))
        for i in range(5):
            f_val = min_f + i * (max_f - min_f) / 4.0
            yp = plot.bottom() - i * plot.height() / 4.0
            p.setPen(QPen(QColor(tk.hairline), 0.8, Qt.PenStyle.DotLine))
            p.drawLine(QPointF(plot.left(), yp), QPointF(plot.right(), yp))
            p.setPen(QColor(tk.secondary))
            lbl = f"{f_val/1000.0:.1f}k" if max_f >= 1000.0 else f"{int(f_val)}"
            p.drawText(QRectF(plot.left() - 50, yp - 7, 46, 14), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), lbl)

        # Bottom X-axis time ticks and labels
        for i in range(5):
            t_val = min_t + i * (max_t - min_t) / 4.0
            xp = plot.left() + i * plot.width() / 4.0
            p.setPen(QPen(QColor(tk.hairline), 0.8, Qt.PenStyle.DotLine))
            p.drawLine(QPointF(xp, plot.top()), QPointF(xp, plot.bottom()))
            p.setPen(QColor(tk.secondary))
            p.drawText(QRectF(xp - 22, plot.bottom() + 4, 44, 16), int(Qt.AlignmentFlag.AlignCenter), f"{t_val:.2g}s")

        # Colorbar on right
        cbar_rect = QRectF(plot.right() + 8, plot.top(), 12, plot.height())
        for y_pix in range(int(plot.height())):
            frac = 1.0 - (y_pix / float(plot.height()))
            p.setPen(QPen(_colormap_inferno(frac), 1))
            p.drawLine(QPointF(cbar_rect.left(), plot.top() + y_pix), QPointF(cbar_rect.right(), plot.top() + y_pix))

        p.setPen(QPen(QColor(tk.hairline), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(cbar_rect)

        # Colorbar dB scale ticks & labels
        p.setFont(QFont(p.font().family(), 6.5))
        for db_val in (0.0, -20.0, -40.0, -60.0, -80.0):
            frac = (db_val - min_db) / (max_db - min_db)
            yp = plot.bottom() - frac * plot.height()
            p.setPen(QPen(QColor(tk.hairline), 0.8))
            p.drawLine(QPointF(cbar_rect.right(), yp), QPointF(cbar_rect.right() + 3, yp))
            p.setPen(QColor(tk.secondary))
            p.drawText(QRectF(cbar_rect.right() + 5, yp - 6, 28, 12), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), f"{int(db_val)}")

        # Unit tag above colorbar
        p.setFont(QFont(p.font().family(), 6.5, QFont.Weight.Bold))
        p.setPen(QColor(tk.secondary))
        p.drawText(QRectF(cbar_rect.left() - 4, plot.top() - 14, 24, 12), int(Qt.AlignmentFlag.AlignCenter), "dB")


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

        window_len = min(n_samples, 1024)
        x = list(samples[:window_len])
        two_pi = 2.0 * math.pi
        w_hann = [0.5 * (1.0 - math.cos(two_pi * n / (window_len - 1))) for n in range(window_len)]
        x_w = [x[n] * w_hann[n] for n in range(window_len)]

        n_bins = 128
        nyquist = self.sample_rate / 2.0
        freqs: List[float] = []
        mags_db: List[float] = []

        best_mag = -999.0
        best_f = 0.0

        for k in range(n_bins):
            f = (k + 0.5) * (nyquist / n_bins)
            # Goertzel power calculation
            N = len(x_w)
            k_bin = f / self.sample_rate * N
            omega = 2.0 * math.pi * k_bin / N
            coeff = 2.0 * math.cos(omega)
            s_prev, s_prev2 = 0.0, 0.0
            for val in x_w:
                s = val + coeff * s_prev - s_prev2
                s_prev2 = s_prev
                s_prev = s
            pwr = s_prev * s_prev + s_prev2 * s_prev2 - coeff * s_prev * s_prev2
            mag = math.sqrt(max(0.0, pwr)) / N

            db = 20.0 * math.log10(max(1e-6, mag * 2.0))
            db = max(-100.0, min(10.0, db))
            freqs.append(f)
            mags_db.append(db)
            if db > best_mag:
                best_mag = db
                best_f = f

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
            return

        nyquist = self.sample_rate / 2.0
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

        # Frequency axis labels
        p.setFont(QFont(p.font().family(), 7.5))
        p.setPen(QColor(f"{_C.secondary}"))
        p.drawText(QRectF(ml, mt + ph + 4, 60, 14), int(Qt.AlignmentFlag.AlignLeft), "0 Hz")
        p.drawText(QRectF(ml + pw / 2.0 - 40, mt + ph + 4, 80, 14), int(Qt.AlignmentFlag.AlignCenter), f"{int(nyquist/2)} Hz")
        p.drawText(QRectF(ml + pw - 90, mt + ph + 4, 86, 14), int(Qt.AlignmentFlag.AlignRight), f"Nyquist {int(nyquist)} Hz")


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
        self.total_energy = a0 * a0 + sum(0.5 * m * m for _, _, m in self.harmonics)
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
        p.drawText(QRectF(w - 240, 6, 228, 22), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), f"f0 = {self.f0:.1f} Hz | P_total = {self.total_energy:.3f} W")

        ml, mr, mt, mb = 45, 20, 32, 28
        pw = max(10, w - ml - mr)
        ph = max(10, h - mt - mb)

        p.fillRect(QRectF(ml, mt, pw, ph), QColor(f"{_C.ground}"))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRect(QRectF(ml, mt, pw, ph))

        if not self.harmonics:
            return

        max_mag = max([m for _, _, m in self.harmonics] + [abs(self.a0), 0.1])
        n_bars = len(self.harmonics)
        col_w = pw / float(max(1, n_bars))
        bar_w = max(2.0, col_w * 0.7)

        # Draw grid lines: 25%, 50%, 75%, 100%
        p.setFont(QFont(p.font().family(), 7))
        for frac in [0.25, 0.5, 0.75, 1.0]:
            gy = mt + ph - frac * ph
            p.setPen(QPen(QColor(f"{_C.field}"), 1, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(ml, gy), QPointF(ml + pw, gy))
            p.setPen(QColor(f"{_C.secondary}"))
            p.drawText(QRectF(ml - 38, gy - 6, 32, 12), int(Qt.AlignmentFlag.AlignRight), f"{frac * max_mag:.2f}")

        for i, (k, freq_hz, mag) in enumerate(self.harmonics):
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
                p.setPen(QColor(f"{_C.accent_ink}"))
                p.drawText(QRectF(cx - col_w / 2.0, by - 11, col_w, 10), int(Qt.AlignmentFlag.AlignCenter), f"{mag:.2f}")

            # Harmonic index label below
            p.setFont(QFont(p.font().family(), 7))
            p.setPen(QColor(f"{_C.secondary}"))
            p.drawText(QRectF(cx - col_w / 2.0, mt + ph + 4, col_w, 14), int(Qt.AlignmentFlag.AlignCenter), f"{k}")


def export_frequency_response_svg(
    freqs_F: Sequence[float],
    mag_db: Sequence[float],
    template_bounds: Optional[Tuple[float, float, float, float]] = None,
    title: str = "Respuesta en Frecuencia |H(F)|",
    width: int = 500,
    height: int = 250,
) -> str:
    """Generate scalable vector SVG for frequency response."""
    ml, mr, mt, mb = 52, 20, 32, 28
    pw, ph = width - ml - mr, height - mt - mb
    if not freqs_F or not mag_db:
        return f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}"><text x="20" y="30" fill="{_C.secondary}">Sin datos</text></svg>'

    min_F, max_F = min(freqs_F), max(freqs_F)
    min_db, max_db = max(-80.0, min(mag_db) - 5.0), max(5.0, max(mag_db) + 3.0)

    def sx(F: float) -> float:
        return ml + (F - min_F) / max(1e-6, max_F - min_F) * pw

    def sy(db: float) -> float:
        clamped = max(min_db, min(max_db, db))
        return mt + ph - (clamped - min_db) / (max_db - min_db) * ph

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}f" style="background:{_C.card}; font-family:sans-serif;">',
        f'<rect x="0.5" y="0.5" width="{width - 1.0:.1f}" height="{height - 1.0:.1f}f" rx="6" fill="{_C.card}" stroke="{_C.hairline}"/>',
        f'<text x="12" y="22" fill="{_C.ink}" font-size="12" font-weight="bold">{title}</text>',
        f'<rect x="{ml}" y="{mt}" width="{pw}" height="{ph}f" fill="{_C.ground}" stroke="{_C.hairline}" stroke-width="1"/>',
    ]

    # Y-axis dB gridlines
    for db_val in (0.0, -20.0, -40.0, -60.0, -80.0):
        if min_db <= db_val <= max_db:
            yp = sy(db_val)
            svg.append(f'<line x1="{ml}" y1="{yp:.1f}" x2="{ml + pw}" y2="{yp:.1f}f" stroke="{_C.hairline}" stroke-dasharray="2,2" stroke-width="0.8"/>')
            svg.append(f'<text x="{ml - 6}" y="{yp + 3:.1f}f" fill="{_C.secondary}" font-size="8" text-anchor="end">{int(db_val)}</text>')

    # X-axis normalized frequency ticks
    for i in range(6):
        f_val = min_F + i * (max_F - min_F) / 5.0
        xp = sx(f_val)
        svg.append(f'<line x1="{xp:.1f}" y1="{mt}" x2="{xp:.1f}" y2="{mt + ph}f" stroke="{_C.hairline}" stroke-dasharray="2,2" stroke-width="0.8"/>')
        svg.append(f'<text x="{xp:.1f}" y="{mt + ph + 15:.1f}f" fill="{_C.secondary}" font-size="8" text-anchor="middle">{f_val:.2f}</text>')

    if template_bounds:
        Fp, Fa, ap, aa = template_bounds
        svg.append(f'<rect x="{sx(0.0):.1f}" y="{sy(0.0):.1f}" width="{sx(Fp) - sx(0.0):.1f}" height="{sy(-ap) - sy(0.0):.1f}" fill="{_rgba("success_ink", 0.18)}"/>')
        svg.append(f'<rect x="{sx(Fa):.1f}" y="{sy(-aa):.1f}" width="{sx(0.5) - sx(Fa):.1f}" height="{(mt + ph) - sy(-aa):.1f}" fill="{_rgba("error_ink", 0.18)}"/>')
        svg.append(f'<text x="{sx(Fp):.1f}" y="{sy(0.0) - 4:.1f}f" fill="{_C.success_ink}" font-size="8" font-weight="bold" text-anchor="middle">Fp={Fp:.2f}</text>')
        svg.append(f'<text x="{sx(Fa):.1f}" y="{sy(-aa) - 4:.1f}f" fill="{_C.error_ink}" font-size="8" font-weight="bold" text-anchor="middle">Fa={Fa:.2f}</text>')

    pts = " ".join(f"{sx(f):.1f},{sy(db):.1f}" for f, db in zip(freqs_F, mag_db))
    svg.append(f'<polyline points="{pts}f" fill="none" stroke="{_C.accent}" stroke-width="2.2" stroke-linecap="round"/>')
    svg.append("</svg>")
    return "\n".join(svg)


def export_sampling_spectrum_svg(
    f_max: float,
    fs: float,
    reconstructor: str = "ideal_sinc",
    title: str = "Espectro Muestreado y Aliasing Xs(f)",
    width: int = 500,
    height: int = 250,
) -> str:
    """Generate scalable vector SVG for sampling spectrum replication and aliasing."""
    ml, mr, mt, mb = 45, 20, 34, 30
    pw, ph = width - ml - mr, height - mt - mb
    f_range = max(fs * 1.8, f_max * 2.5)
    min_f, max_f = -f_range, f_range

    def sx(f: float) -> float:
        return ml + (f - min_f) / (max_f - min_f) * pw

    def sy(val: float) -> float:
        return mt + ph - val * (ph * 0.8)

    y0 = mt + ph
    has_aliasing = fs < 2.0 * f_max
    nyq_rate = 2.0 * f_max
    status_txt = f"Aliasing (fs &lt; 2·f_max={nyq_rate:.1f})" if has_aliasing else f"Nyquist OK (fs &ge; 2·f_max={nyq_rate:.1f})"
    status_col = f"{_C.error_ink}" if has_aliasing else f"{_C.success_ink}"

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}f" style="background:{_C.card}; font-family:sans-serif;">',
        f'<rect x="0.5" y="0.5" width="{width - 1.0:.1f}" height="{height - 1.0:.1f}f" rx="6" fill="{_C.card}" stroke="{_C.hairline}"/>',
        f'<text x="12" y="22" fill="{_C.ink}" font-size="12" font-weight="bold">{title}</text>',
        f'<rect x="{width - 245}f" y="8" width="235" height="18" rx="4" fill="{_C.ground}" stroke="{_C.hairline}"/>',
        f'<text x="{width - 127}" y="21" fill="{status_col}" font-size="8.5" font-weight="bold" text-anchor="middle">{status_txt}</text>',
        f'<rect x="{ml}" y="{mt}" width="{pw}" height="{ph}f" fill="{_C.ground}" stroke="{_C.hairline}" stroke-width="1"/>',
        f'<line x1="{ml}" y1="{y0:.1f}" x2="{ml + pw}" y2="{y0:.1f}f" stroke="{_C.secondary}" stroke-width="1.2"/>',
    ]

    for k in (-2, -1, 0, 1, 2):
        fc = k * fs
        if fc - f_max > max_f or fc + f_max < min_f:
            continue
        p1 = f"{sx(fc - f_max):.1f},{y0:.1f}"
        p2 = f"{sx(fc):.1f},{sy(1.0):.1f}"
        p3 = f"{sx(fc + f_max):.1f},{y0:.1f}"
        fill_col = _rgba("series0", 0.3) if k == 0 else _rgba("series5", 0.2)
        stroke_col = f"{_C.accent}" if k == 0 else f"{_C.series4}"
        svg.append(f'<polygon points="{p1} {p2} {p3}" fill="{fill_col}" stroke="{stroke_col}" stroke-width="1.6"/>')

    if has_aliasing:
        x_a1 = sx(fs - f_max)
        x_a2 = sx(f_max)
        if x_a1 < x_a2:
            svg.append(f'<rect x="{x_a1:.1f}" y="{sy(0.85):.1f}" width="{x_a2 - x_a1:.1f}" height="{y0 - sy(0.85):.1f}" fill="{_rgba("error_ink", 0.35)}"/>')

    # Reconstruction Filter Response
    if reconstructor == "ideal_sinc":
        fc_nyq = fs / 2.0
        rect_h = sy(1.05)
        p1 = f"{sx(-fc_nyq):.1f},{y0:.1f}"
        p2 = f"{sx(-fc_nyq):.1f},{rect_h:.1f}"
        p3 = f"{sx(fc_nyq):.1f},{rect_h:.1f}"
        p4 = f"{sx(fc_nyq):.1f},{y0:.1f}"
        svg.append(f'<polyline points="{p1} {p2} {p3} {p4}f" fill="none" stroke="{_C.success_ink}" stroke-width="2" stroke-dasharray="4,3"/>')
        svg.append(f'<text x="{sx(fc_nyq):.1f}" y="{rect_h - 4:.1f}f" fill="{_C.success_ink}" font-size="8" font-weight="bold">H_r sinc</text>')
    elif reconstructor == "zoh":
        zoh_pts = []
        for i in range(80):
            f_eval = min_f + i * (max_f - min_f) / 79.0
            arg = math.pi * f_eval / fs
            sinc_val = abs(math.sin(arg) / arg) if abs(arg) > 1e-6 else 1.0
            zoh_pts.append(f"{sx(f_eval):.1f},{sy(sinc_val * 1.05):.1f}")
        svg.append(f'<polyline points="{" ".join(zoh_pts)}f" fill="none" stroke="{_C.success_ink}" stroke-width="2" stroke-dasharray="4,3"/>')
        svg.append(f'<text x="{sx(fs/2.0):.1f}" y="{sy(1.05) - 4:.1f}f" fill="{_C.success_ink}" font-size="8" font-weight="bold">H_r ZOH</text>')

    svg.append("</svg>")
    return "\n".join(svg)


def export_bode_svg(
    freqs: Sequence[float],
    mag_db: Sequence[float],
    phase_deg: Sequence[float],
    title: str = "Diagrama de Bode",
    width: int = 500,
    height: int = 300,
) -> str:
    """Generate scalable vector SVG for stacked Bode plot (Mag & Phase)."""
    ml, mr, mt, mb = 55, 20, 32, 28
    pw = width - ml - mr
    ph_sub = (height - mt - mb) / 2.0 - 6
    if not freqs or not mag_db:
        return f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}"><text x="20" y="30" fill="{_C.secondary}">Sin datos</text></svg>'

    min_f, max_f = min(freqs), max(freqs)
    span_f = max(1e-6, max_f - min_f)
    is_log_f = min_f > 0.0 and (max_f / min_f) >= 8.0

    if is_log_f:
        log_min_f = math.log10(min_f)
        log_max_f = math.log10(max_f)
        span_log_f = max(1e-6, log_max_f - log_min_f)

        def sx(f: float) -> float:
            safe_f = max(min_f, f)
            return ml + (math.log10(safe_f) - log_min_f) / span_log_f * pw
    else:
        def sx(f: float) -> float:
            return ml + (f - min_f) / span_f * pw

    min_db, max_db = min(mag_db) - 3.0, max(mag_db) + 3.0
    span_db = max(1.0, max_db - min_db)

    def sy_mag(db: float) -> float:
        return mt + ph_sub - (db - min_db) / span_db * ph_sub

    min_deg = -180.0
    span_deg = 360.0

    def sy_pha(deg: float) -> float:
        return (mt + ph_sub + 12 + ph_sub) - (deg - min_deg) / span_deg * ph_sub

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}f" style="background:{_C.card}; font-family:sans-serif;">',
        f'<rect x="0.5" y="0.5" width="{width - 1.0:.1f}" height="{height - 1.0:.1f}f" rx="6" fill="{_C.card}" stroke="{_C.hairline}"/>',
        f'<text x="12" y="22" fill="{_C.ink}" font-size="12" font-weight="bold">{title}</text>',
        f'<rect x="{ml}" y="{mt}" width="{pw}" height="{ph_sub}f" fill="{_C.ground}" stroke="{_C.hairline}" stroke-width="1"/>',
        f'<rect x="{ml}" y="{mt + ph_sub + 12}" width="{pw}" height="{ph_sub}f" fill="{_C.ground}" stroke="{_C.hairline}" stroke-width="1"/>',
        f'<text x="{ml + 6}" y="{mt + 14}f" fill="{_C.accent}" font-size="8" font-weight="bold">|H(f)| [dB]</text>',
        f'<text x="{ml + 6}" y="{mt + ph_sub + 26}f" fill="{_C.success_ink}" font-size="8" font-weight="bold">∠H(f) [°]</text>',
    ]

    # Frequency decade lines
    if is_log_f:
        start_dec = math.floor(log_min_f)
        end_dec = math.ceil(log_max_f)
        for dec in range(int(start_dec), int(end_dec) + 1):
            f_val = 10.0 ** dec
            if min_f <= f_val <= max_f:
                xp = sx(f_val)
                svg.append(f'<line x1="{xp:.1f}" y1="{mt}" x2="{xp:.1f}" y2="{mt + ph_sub}f" stroke="{_C.hairline}" stroke-dasharray="2,2" stroke-width="0.8"/>')
                svg.append(f'<line x1="{xp:.1f}" y1="{mt + ph_sub + 12}" x2="{xp:.1f}" y2="{mt + 2 * ph_sub + 12}f" stroke="{_C.hairline}" stroke-dasharray="2,2" stroke-width="0.8"/>')
                lbl = f"10^{dec}" if dec != 0 else "1"
                svg.append(f'<text x="{xp:.1f}" y="{mt + 2 * ph_sub + 24:.1f}f" fill="{_C.secondary}" font-size="8" text-anchor="middle">{lbl}</text>')

    mag_pts = " ".join(f"{sx(f):.1f},{sy_mag(db):.1f}" for f, db in zip(freqs, mag_db))
    svg.append(f'<polyline points="{mag_pts}f" fill="none" stroke="{_C.accent}" stroke-width="2"/>')

    pha_pts = " ".join(f"{sx(f):.1f},{sy_pha(deg):.1f}" for f, deg in zip(freqs, phase_deg))
    svg.append(f'<polyline points="{pha_pts}f" fill="none" stroke="{_C.success_ink}" stroke-width="1.8"/>')

    svg.append("</svg>")
    return "\n".join(svg)


def export_radar_correlation_svg(
    tau_samples: Sequence[int],
    corr_values: Sequence[float],
    peak_delay: Optional[int] = None,
    threshold: Optional[float] = None,
    title: str = "Correlación Cruzada Radar r_xy[τ]",
    width: int = 500,
    height: int = 250,
) -> str:
    """Generate scalable vector SVG for radar cross-correlation and peak detection."""
    ml, mr, mt, mb = 52, 20, 34, 28
    pw, ph = width - ml - mr, height - mt - mb
    if not tau_samples or not corr_values:
        return f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}"><text x="20" y="30" fill="{_C.secondary}">Sin datos</text></svg>'

    min_t, max_t = min(tau_samples), max(tau_samples)
    min_c, max_c = min(0.0, min(corr_values)), max(1e-6, max(corr_values) * 1.15)

    def sx(t: float) -> float:
        return ml + (t - min_t) / max(1, max_t - min_t) * pw

    def sy(c: float) -> float:
        return mt + ph - (c - min_c) / (max_c - min_c) * ph

    peak_val = 0.0
    if peak_delay is not None and peak_delay in tau_samples:
        peak_val = corr_values[tau_samples.index(peak_delay)]

    if threshold is not None:
        det_txt = f"Detección: τ = {peak_delay} (SNR Alto)" if peak_val >= threshold else "Alerta: Señal Bajo Umbral"
        det_col = f"{_C.success_ink}" if peak_val >= threshold else f"{_C.warning_ink}"
    else:
        det_txt = f"Pico: τ = {peak_delay}"
        det_col = f"{_C.accent}"

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}f" style="background:{_C.card}; font-family:sans-serif;">',
        f'<rect x="0.5" y="0.5" width="{width - 1.0:.1f}" height="{height - 1.0:.1f}f" rx="6" fill="{_C.card}" stroke="{_C.hairline}"/>',
        f'<text x="12" y="22" fill="{_C.ink}" font-size="12" font-weight="bold">{title}</text>',
        f'<rect x="{width - 225}f" y="8" width="215" height="18" rx="4" fill="{_C.ground}" stroke="{_C.hairline}"/>',
        f'<text x="{width - 117}" y="21" fill="{det_col}" font-size="8.5" font-weight="bold" text-anchor="middle">{det_txt}</text>',
        f'<rect x="{ml}" y="{mt}" width="{pw}" height="{ph}f" fill="{_C.ground}" stroke="{_C.hairline}" stroke-width="1"/>',
    ]

    # Y-axis ticks
    for i in range(4):
        c_val = min_c + i * (max_c - min_c) / 3.0
        yp = sy(c_val)
        svg.append(f'<line x1="{ml}" y1="{yp:.1f}" x2="{ml + pw}" y2="{yp:.1f}f" stroke="{_C.hairline}" stroke-dasharray="2,2" stroke-width="0.8"/>')
        svg.append(f'<text x="{ml - 6}" y="{yp + 3:.1f}f" fill="{_C.secondary}" font-size="8" text-anchor="end">{c_val:.2f}</text>')

    # X-axis delay ticks
    step_t = max(1, (max_t - min_t) // 5)
    for t_val in range(min_t, max_t + 1, step_t):
        xp = sx(t_val)
        svg.append(f'<line x1="{xp:.1f}" y1="{mt}" x2="{xp:.1f}" y2="{mt + ph}f" stroke="{_C.hairline}" stroke-dasharray="2,2" stroke-width="0.8"/>')
        svg.append(f'<text x="{xp:.1f}" y="{mt + ph + 15:.1f}f" fill="{_C.secondary}" font-size="8" text-anchor="middle">{t_val}</text>')

    # Fill under curve
    pts_pairs = [f"{sx(t):.1f},{sy(c):.1f}" for t, c in zip(tau_samples, corr_values)]
    fill_pts = f"{ml:.1f},{sy(min_c):.1f} " + " ".join(pts_pairs) + f" {ml + pw:.1f},{sy(min_c):.1f}"
    svg.append(f'<polygon points="{fill_pts}" fill="{_rgba("success_ink", 0.2)}"/>')
    svg.append(f'<polyline points="{" ".join(pts_pairs)}f" fill="none" stroke="{_C.success_ink}" stroke-width="2"/>')

    if threshold is not None:
        y_th = sy(threshold)
        svg.append(f'<line x1="{ml}" y1="{y_th:.1f}" x2="{ml + pw}" y2="{y_th:.1f}f" stroke="{_C.warning_ink}" stroke-dasharray="4,4" stroke-width="1.5"/>')
        svg.append(f'<rect x="{ml + pw - 105}" y="{y_th - 16:.1f}f" width="100" height="14" fill="{_C.card}" stroke="{_C.warning_ink}" rx="2"/>')
        svg.append(f'<text x="{ml + pw - 55}" y="{y_th - 5:.1f}f" fill="{_C.warning_ink}" font-size="7.5" font-weight="bold" text-anchor="middle">Umbral = {threshold:.2f}</text>')

    if peak_delay is not None and min_t <= peak_delay <= max_t:
        px, py = sx(peak_delay), sy(peak_val)
        svg.append(f'<line x1="{px:.1f}" y1="{mt + ph}" x2="{px:.1f}" y2="{py:.1f}f" stroke="{_C.error_ink}" stroke-dasharray="3,3" stroke-width="1.5"/>')
        svg.append(f'<circle cx="{px:.1f}" cy="{py:.1f}f" r="7" fill="{_rgba("error_ink", 0.3)}" stroke="{_C.error_ink}" stroke-width="1"/>')
        svg.append(f'<circle cx="{px:.1f}" cy="{py:.1f}f" r="4" fill="{_C.error_ink}"/>')
        tag_x = min(ml + pw - 135, max(ml, px + 8))
        svg.append(f'<rect x="{tag_x:.1f}" y="{py - 18:.1f}" width="130" height="16" fill="{_rgba("error_ink", 0.9)}" rx="3"/>')
        svg.append(f'<text x="{tag_x + 65:.1f}" y="{py - 6:.1f}f" fill="{_C.accent_ink}" font-size="8" font-weight="bold" text-anchor="middle">Objetivo: τ = {peak_delay} (r={peak_val:.2f})</text>')

    svg.append("</svg>")
    return "\n".join(svg)


def export_windowed_spectrum_svg(
    freqs_F: Sequence[float],
    mag_db: Sequence[float],
    window_name: str = "Hamming",
    sidelobe_db: float = -42.7,
    title: str = "Lectura Espectral de Ventana |X(F)|",
    width: int = 500,
    height: int = 250,
) -> str:
    """Generate scalable vector SVG for windowed spectrum reading."""
    ml, mr, mt, mb = 52, 20, 34, 28
    pw, ph = width - ml - mr, height - mt - mb
    if not freqs_F or not mag_db:
        return f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}"><text x="20" y="30" fill="{_C.secondary}">Sin datos</text></svg>'

    min_F, max_F = min(freqs_F), max(freqs_F)
    min_db, max_db = -80.0, 5.0

    def sx(F: float) -> float:
        return ml + (F - min_F) / max(1e-6, max_F - min_F) * pw

    def sy(db: float) -> float:
        clamped = max(min_db, min(max_db, db))
        return mt + ph - (clamped - min_db) / (max_db - min_db) * ph

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}f" style="background:{_C.card}; font-family:sans-serif;">',
        f'<rect x="0.5" y="0.5" width="{width - 1.0:.1f}" height="{height - 1.0:.1f}f" rx="6" fill="{_C.card}" stroke="{_C.hairline}"/>',
        f'<text x="12" y="22" fill="{_C.ink}" font-size="12" font-weight="bold">{title}</text>',
        f'<rect x="{width - 215}f" y="8" width="205" height="18" rx="4" fill="{_C.ground}" stroke="{_C.hairline}"/>',
        f'<text x="{width - 112}f" y="21" fill="{_C.accent}" font-size="8.5" font-weight="bold" text-anchor="middle">Ventana: {window_name} ({abs(sidelobe_db):.1f} dB)</text>',
        f'<rect x="{ml}" y="{mt}" width="{pw}" height="{ph}f" fill="{_C.ground}" stroke="{_C.hairline}" stroke-width="1"/>',
    ]

    # Y-axis dB ticks
    for db_tick in (0.0, -20.0, -40.0, -60.0, -80.0):
        yp = sy(db_tick)
        svg.append(f'<line x1="{ml}" y1="{yp:.1f}" x2="{ml + pw}" y2="{yp:.1f}f" stroke="{_C.hairline}" stroke-dasharray="2,2" stroke-width="0.8"/>')
        svg.append(f'<text x="{ml - 6}" y="{yp + 3:.1f}f" fill="{_C.secondary}" font-size="8" text-anchor="end">{int(db_tick)}</text>')

    # X-axis normalized frequency ticks
    for i in range(6):
        f_val = min_F + i * (max_F - min_F) / 5.0
        xp = sx(f_val)
        svg.append(f'<line x1="{xp:.1f}" y1="{mt}" x2="{xp:.1f}" y2="{mt + ph}f" stroke="{_C.hairline}" stroke-dasharray="2,2" stroke-width="0.8"/>')
        svg.append(f'<text x="{xp:.1f}" y="{mt + ph + 15:.1f}f" fill="{_C.secondary}" font-size="8" text-anchor="middle">{f_val:.2f}</text>')

    y_side = sy(sidelobe_db)
    svg.append(f'<line x1="{ml}" y1="{y_side:.1f}" x2="{ml + pw}" y2="{y_side:.1f}f" stroke="{_C.error_ink}" stroke-dasharray="4,4" stroke-width="1.5"/>')
    svg.append(f'<rect x="{ml + pw - 175}" y="{y_side - 16:.1f}" width="170" height="15" fill="{_rgba("error_ink", 0.85)}" rx="3"/>')
    svg.append(f'<text x="{ml + pw - 90}" y="{y_side - 5:.1f}f" fill="{_C.accent_ink}" font-size="7.5" font-weight="bold" text-anchor="middle">1er Lóbulo: {sidelobe_db:.1f} dB ({window_name})</text>')

    pts_pairs = [f"{sx(f):.1f},{sy(db):.1f}" for f, db in zip(freqs_F, mag_db)]
    fill_pts = f"{ml:.1f},{sy(min_db):.1f} " + " ".join(pts_pairs) + f" {ml + pw:.1f},{sy(min_db):.1f}"
    svg.append(f'<polygon points="{fill_pts}" fill="{_rgba("series0", 0.18)}"/>')
    svg.append(f'<polyline points="{" ".join(pts_pairs)}f" fill="none" stroke="{_C.accent}" stroke-width="2"/>')
    svg.append("</svg>")
    return "\n".join(svg)


def export_quantization_svg(
    num_bits: int,
    v_max: float = 1.0,
    title: str = "Cuantización Uniforme y Error",
    width: int = 500,
    height: int = 300,
) -> str:
    """Generate scalable vector SVG for ADC uniform quantization staircase."""
    ml, mr, mt, mb = 52, 20, 34, 28
    pw = width - ml - mr
    h_total = height - mt - mb
    gap = 12.0
    ph_sub = (h_total - gap) / 2.0
    delta = (2.0 * v_max) / (2.0 ** num_bits)
    x_min, x_max = -1.25 * v_max, 1.25 * v_max
    sqnr_db = 6.02 * num_bits + 1.76

    def sx(x: float) -> float:
        return ml + (x - x_min) / (x_max - x_min) * pw

    def sy_q(y: float) -> float:
        return mt + ph_sub - (y - x_min) / (x_max - x_min) * ph_sub

    def sy_e(e: float) -> float:
        e_lim = delta * 1.4
        return (mt + ph_sub + gap + ph_sub) - (e + e_lim) / (2.0 * e_lim) * ph_sub

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}f" style="background:{_C.card}; font-family:sans-serif;">',
        f'<rect x="0.5" y="0.5" width="{width - 1.0:.1f}" height="{height - 1.0:.1f}f" rx="6" fill="{_C.card}" stroke="{_C.hairline}"/>',
        f'<text x="12" y="22" fill="{_C.ink}" font-size="12" font-weight="bold">{title}</text>',
        f'<rect x="{width - 250}f" y="8" width="240" height="18" rx="4" fill="{_C.ground}" stroke="{_C.hairline}"/>',
        f'<text x="{width - 130}f" y="21" fill="{_C.accent}" font-size="8.5" font-weight="bold" text-anchor="middle">B={num_bits} bits | Δ={delta:.3f}V | SQNR≈{sqnr_db:.1f} dB</text>',
        f'<rect x="{ml}" y="{mt}" width="{pw}" height="{ph_sub}f" fill="{_C.ground}" stroke="{_C.hairline}" stroke-width="1"/>',
        f'<rect x="{ml}" y="{mt + ph_sub + gap}" width="{pw}" height="{ph_sub}f" fill="{_C.ground}" stroke="{_C.hairline}" stroke-width="1"/>',
        f'<text x="{ml + 6}" y="{mt + 14}f" fill="{_C.accent}" font-size="8" font-weight="bold">Q(x) [Escalón ADC]</text>',
        f'<text x="{ml + 6}" y="{mt + ph_sub + gap + 14}f" fill="{_C.error_ink}" font-size="8" font-weight="bold">e(x) = Q(x) - x [Error]</text>',
    ]

    # Y-axis ticks for Q(x)
    for y_val, lbl in [(v_max, f"+{v_max:.1f}"), (0.0, "0"), (-v_max, f"-{v_max:.1f}")]:
        yp = sy_q(y_val)
        svg.append(f'<line x1="{ml}" y1="{yp:.1f}" x2="{ml + pw}" y2="{yp:.1f}f" stroke="{_C.hairline}" stroke-dasharray="2,2" stroke-width="0.8"/>')
        svg.append(f'<text x="{ml - 6}" y="{yp + 3:.1f}f" fill="{_C.secondary}" font-size="8" text-anchor="end">{lbl}</text>')

    # Y-axis ticks for e(x)
    for e_val, lbl in [(delta / 2.0, "+Δ/2"), (0.0, "0"), (-delta / 2.0, "-Δ/2")]:
        yp = sy_e(e_val)
        svg.append(f'<line x1="{ml}" y1="{yp:.1f}" x2="{ml + pw}" y2="{yp:.1f}f" stroke="{_C.hairline}" stroke-dasharray="2,2" stroke-width="0.8"/>')
        svg.append(f'<text x="{ml - 6}" y="{yp + 3:.1f}f" fill="{_C.secondary}" font-size="8" text-anchor="end">{lbl}</text>')

    # Diagonal y = x reference
    svg.append(f'<line x1="{sx(x_min):.1f}" y1="{sy_q(x_min):.1f}" x2="{sx(x_max):.1f}" y2="{sy_q(x_max):.1f}f" stroke="{_C.secondary}" stroke-dasharray="3,3"/>')

    pts_q = []
    pts_e = []
    for i in range(120):
        x = x_min + i * (x_max - x_min) / 119.0
        idx = max(-2 ** (num_bits - 1), min(2 ** (num_bits - 1) - 1, round(x / delta)))
        y_q = idx * delta
        pts_q.append(f"{sx(x):.1f},{sy_q(y_q):.1f}")
        pts_e.append(f"{sx(x):.1f},{sy_e(y_q - x):.1f}")

    svg.append(f'<polyline points="{" ".join(pts_q)}f" fill="none" stroke="{_C.accent}" stroke-width="2"/>')
    svg.append(f'<polyline points="{" ".join(pts_e)}f" fill="none" stroke="{_C.error_ink}" stroke-width="1.8"/>')

    svg.append("</svg>")
    return "\n".join(svg)


def export_fdm_spectrum_svg(
    channels: Sequence[Tuple[str, float, float]],
    title: str = "Multiplexación Espectral FDM",
    width: int = 500,
    height: int = 200,
) -> str:
    """Generate scalable vector SVG for FDM carrier channels."""
    ml, mr, mt, mb = 45, 20, 34, 28
    pw, ph = width - ml - mr, height - mt - mb
    if not channels:
        return f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}"><text x="20" y="30" fill="{_C.secondary}">Sin datos</text></svg>'

    min_f = min(fc - B for _, fc, B in channels) * 0.85
    max_f = max(fc + B for _, fc, B in channels) * 1.15

    def sx(f: float) -> float:
        return ml + (f - min_f) / max(1.0, max_f - min_f) * pw

    y0 = mt + ph
    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}f" style="background:{_C.card}; font-family:sans-serif;">',
        f'<rect x="0.5" y="0.5" width="{width - 1.0:.1f}" height="{height - 1.0:.1f}f" rx="6" fill="{_C.card}" stroke="{_C.hairline}"/>',
        f'<text x="12" y="22" fill="{_C.ink}" font-size="12" font-weight="bold">{title}</text>',
        f'<rect x="{width - 215}f" y="8" width="205" height="18" rx="4" fill="{_C.ground}" stroke="{_C.hairline}"/>',
        f'<text x="{width - 112}f" y="21" fill="{_C.success_ink}" font-size="8.5" font-weight="bold" text-anchor="middle">FDM: {len(channels)} Canales Activos</text>',
        f'<rect x="{ml}" y="{mt}" width="{pw}" height="{ph}f" fill="{_C.ground}" stroke="{_C.hairline}" stroke-width="1"/>',
        f'<line x1="{ml}" y1="{y0:.1f}" x2="{ml + pw}" y2="{y0:.1f}f" stroke="{_C.secondary}" stroke-width="1.2"/>',
    ]

    colors = [f"{_C.accent}", f"{_C.success_ink}", f"{_C.warning_ink}", f"{_C.series2}"]
    for i, (name, fc, B) in enumerate(channels):
        c = colors[i % len(colors)]
        p1 = f"{sx(fc - B / 2.0):.1f},{y0:.1f}"
        p2 = f"{sx(fc):.1f},{mt + 20:.1f}"
        p3 = f"{sx(fc + B / 2.0):.1f},{y0:.1f}"
        svg.append(f'<polygon points="{p1} {p2} {p3}" fill="{c}" fill-opacity="0.3" stroke="{c}" stroke-width="2"/>')
        svg.append(f'<line x1="{sx(fc):.1f}" y1="{mt + 20:.1f}" x2="{sx(fc):.1f}" y2="{y0:.1f}" stroke="{c}" stroke-dasharray="2,2"/>')
        svg.append(f'<text x="{sx(fc):.1f}" y="{mt + 15:.1f}" fill="{c}" font-size="9" font-weight="bold" text-anchor="middle">{name}</text>')
        svg.append(f'<text x="{sx(fc):.1f}" y="{y0 + 15:.1f}f" fill="{_C.secondary}" font-size="7.5" text-anchor="middle">fc={fc:.1f}</text>')

    svg.append("</svg>")
    return "\n".join(svg)


def export_spectrogram_svg(
    times: Sequence[float],
    freqs: Sequence[float],
    matrix_db: Sequence[Sequence[float]],
    title: str = "Espectrograma STFT",
    width: int = 500,
    height: int = 250,
) -> str:
    """Generate scalable vector SVG for 2D STFT spectrogram heatmap."""
    ml, mr, mt, mb = 56, 56, 34, 28
    pw, ph = width - ml - mr, height - mt - mb
    if not matrix_db or not times or not freqs:
        return f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}"><text x="20" y="30" fill="{_C.secondary}">Sin datos</text></svg>'

    mat = [list(row) for row in matrix_db]
    if len(mat) == len(times) and len(mat[0]) == len(freqs):
        mat = [[mat[m][k] for m in range(len(times))] for k in range(len(freqs))]

    nf, nt = len(mat), len(mat[0])
    cell_w, cell_h = pw / float(nt), ph / float(nf)

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}f" style="background:{_C.card}; font-family:sans-serif;">',
        f'<rect x="0.5" y="0.5" width="{width - 1.0:.1f}" height="{height - 1.0:.1f}f" rx="6" fill="{_C.card}" stroke="{_C.hairline}"/>',
        f'<text x="12" y="22" fill="{_C.ink}" font-size="12" font-weight="bold">{title}</text>',
        f'<rect x="{width - 215}f" y="8" width="205" height="18" rx="4" fill="{_C.ground}" stroke="{_C.hairline}"/>',
        f'<text x="{width - 112}f" y="21" fill="{_C.accent}" font-size="8.5" font-weight="bold" text-anchor="middle">Malla STFT: {nt}×{nf} (Inferno)</text>',
    ]

    min_db, max_db = -80.0, 0.0
    for r in range(nf):
        y_pos = mt + ph - (r + 1) * cell_h
        for c in range(nt):
            val = mat[r][c]
            norm = max(0.0, min(1.0, (val - min_db) / (max_db - min_db)))
            col = _colormap_inferno(norm)
            hex_col = f"#{col.red():02x}{col.green():02x}{col.blue():02x}"
            x_pos = ml + c * cell_w
            svg.append(f'<rect x="{x_pos:.1f}" y="{y_pos:.1f}" width="{cell_w + 0.5:.1f}" height="{cell_h + 0.5:.1f}" fill="{hex_col}"/>')

    svg.append(f'<rect x="{ml}" y="{mt}" width="{pw}" height="{ph}f" fill="none" stroke="{_C.hairline}" stroke-width="1"/>')

    # Colorbar on right
    cbar_x = ml + pw + 8
    cbar_w = 12
    for y_pix in range(int(ph)):
        frac = 1.0 - (y_pix / float(ph))
        col = _colormap_inferno(frac)
        hex_col = f"#{col.red():02x}{col.green():02x}{col.blue():02x}"
        svg.append(f'<line x1="{cbar_x}" y1="{mt + y_pix}" x2="{cbar_x + cbar_w}" y2="{mt + y_pix}" stroke="{hex_col}" stroke-width="1"/>')
    svg.append(f'<rect x="{cbar_x}" y="{mt}" width="{cbar_w}" height="{ph}f" fill="none" stroke="{_C.hairline}" stroke-width="1"/>')
    svg.append(f'<text x="{cbar_x + cbar_w / 2.0:.1f}" y="{mt - 4}f" fill="{_C.secondary}" font-size="7" font-weight="bold" text-anchor="middle">dB</text>')

    # Colorbar dB scale labels
    for db_val in (0.0, -20.0, -40.0, -60.0, -80.0):
        frac = (db_val - min_db) / (max_db - min_db)
        yp = mt + ph - frac * ph
        svg.append(f'<text x="{cbar_x + cbar_w + 4}" y="{yp + 3:.1f}f" fill="{_C.secondary}" font-size="7">{int(db_val)}</text>')

    # Left Y-axis frequency labels
    min_f, max_f = min(freqs), max(freqs)
    for i in range(5):
        f_val = min_f + i * (max_f - min_f) / 4.0
        yp = mt + ph - i * ph / 4.0
        lbl = f"{f_val/1000.0:.1f}k" if max_f >= 1000.0 else f"{int(f_val)}"
        svg.append(f'<text x="{ml - 6}" y="{yp + 3:.1f}f" fill="{_C.secondary}" font-size="8" text-anchor="end">{lbl}</text>')

    # Bottom X-axis time labels
    min_t, max_t = min(times), max(times)
    for i in range(5):
        t_val = min_t + i * (max_t - min_t) / 4.0
        xp = ml + i * pw / 4.0
        svg.append(f'<text x="{xp:.1f}" y="{mt + ph + 15:.1f}f" fill="{_C.secondary}" font-size="8" text-anchor="middle">{t_val:.2g}s</text>')

    svg.append("</svg>")
    return "\n".join(svg)


