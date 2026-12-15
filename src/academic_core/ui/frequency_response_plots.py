"""Widget de respuesta en frecuencia y su exportador SVG."""
from __future__ import annotations
from typing import List, Optional, Sequence, Tuple
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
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


