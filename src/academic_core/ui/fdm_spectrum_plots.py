"""Widget de espectro FDM y su exportador SVG."""
from __future__ import annotations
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
from academic_core.ui.signals_plot_common import _tok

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


