"""Widget de espectrograma tiempo-frecuencia y su exportador SVG."""
from __future__ import annotations
from typing import List, Optional, Sequence
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QImage,
    QPainter,
    QPen,
)
from PySide6.QtWidgets import QWidget
from academic_core.ui.theme import live as _C
from academic_core.ui.theme import current_tokens
from academic_core.ui.signals_plot_common import _colormap_inferno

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


