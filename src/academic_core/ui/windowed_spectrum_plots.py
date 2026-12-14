"""Widget de espectro con ventana y su exportador SVG."""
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
from academic_core.ui.signals_plot_common import _rgba, _tok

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


