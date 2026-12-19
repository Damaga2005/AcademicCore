"""Widget de espectrograma tiempo-frecuencia y su exportador SVG."""
from __future__ import annotations
from typing import List, Optional, Sequence
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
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
from academic_core.ui.signals_plot_common import svg_portable
from academic_core.ui.signals_plot_common import (  # svg_helpers_marker
    _rgba, svg_text, is_finite, finite_values, finite_runs, svg_polylines, svg_clip_def,
    clamp, nice_ticks, fmt_tick, svg_y_ticks, svg_x_ticks, svg_empty,
)
from academic_core.ui.theme import current_tokens
from academic_core.ui.signals_plot_common import _colormap_inferno  # noqa: F401 (compat)
from academic_core.ui.signals_plot_common import SPECTROGRAM_COLORMAPS, spectrogram_colormap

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
        self.colormap = "inferno"
        # §19.3: visible frequency range (None = all bins), linkable with
        # other frequency axes through plot_interaction.AxisLink.
        self.view_f: Optional[tuple] = None
        self.setMinimumHeight(200)
        self.setAccessibleName(title)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    #: emitted with the new frequency view (or None on reset) after a user zoom/pan
    f_view_changed = Signal(object)

    def full_f_range(self):
        return _cell_edges(list(self.freqs)) if self.freqs else (0.0, 1.0)

    def current_f_range(self):
        return self.view_f or self.full_f_range()

    def set_freq_view(self, r, notify: bool = False) -> None:
        """Show frequencies in ``r`` = (lo, hi) Hz (None = all bins)."""
        self.view_f = None if r is None else (float(r[0]), float(r[1]))
        self.update()
        if notify:
            self.f_view_changed.emit(self.view_f)

    def keyPressEvent(self, ev) -> None:  # noqa: N802
        from academic_core.ui.plot_interaction import PAN_FRACTION, ZOOM_FACTOR, pan_range, zoom_range

        k = ev.key()
        if not self.freqs:
            return super().keyPressEvent(ev)
        if k in (Qt.Key.Key_Plus, Qt.Key.Key_Equal):
            self.set_freq_view(zoom_range(self.current_f_range(), ZOOM_FACTOR), notify=True)
        elif k == Qt.Key.Key_Minus:
            self.set_freq_view(zoom_range(self.current_f_range(), 1.0 / ZOOM_FACTOR), notify=True)
        elif k == Qt.Key.Key_0:
            self.set_freq_view(None, notify=True)
        elif k in (Qt.Key.Key_Up, Qt.Key.Key_Down):
            frac = PAN_FRACTION if k == Qt.Key.Key_Up else -PAN_FRACTION
            self.set_freq_view(pan_range(self.current_f_range(), frac), notify=True)
        else:
            super().keyPressEvent(ev)

    def set_colormap(self, name: str) -> None:
        """Select the heat-map colours: ``inferno`` (default), ``viridis`` or ``grises``."""
        spectrogram_colormap(name)  # validates
        self.colormap = name
        self.update()

    def set_spectrogram(
        self,
        times: Sequence[float],
        freqs: Sequence[float],
        matrix_db: Sequence[Sequence[float]],
        layout: str = "auto",
    ) -> None:
        """Set STFT 2D matrix in dB with time and frequency grids."""
        self.times = list(times)
        self.freqs = list(freqs)
        # Orientation via the shared rule (square matrices are canonical
        # [n_freqs][n_times]); inconsistent shapes show "Sin datos".
        self.matrix_db = orient_spectrogram(self.times, self.freqs, matrix_db, layout) or []
        reset = self.view_f is not None
        self.view_f = None
        if reset:
            self.f_view_changed.emit(None)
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
        cmap_label, cmap = spectrogram_colormap(self.colormap)
        p.drawText(badge_rect, int(Qt.AlignmentFlag.AlignCenter), f"Malla STFT: {n_t}×{n_f} ({cmap_label})")

        # Render thermal image
        img = QImage(n_t, n_f, QImage.Format.Format_RGB32)
        # Calibrated scale (same rule as export_spectrogram_svg): top = max
        # finite value, 80 dB dynamic range; non-finite cells are neutral grey.
        finite = [v for row in self.matrix_db for v in row if is_finite(v)]
        max_db = max(finite) if finite else 0.0
        min_db = max_db - 80.0
        self._color_scale_db = (min_db, max_db)
        nan_col = QColor(tk.secondary)
        f_rank = sorted(range(n_f), key=lambda r: self.freqs[r])
        for rank, row_idx in enumerate(f_rank):
            for col_idx in range(n_t):
                val_db = self.matrix_db[row_idx][col_idx]
                if is_finite(val_db):
                    norm_val = clamp((val_db - min_db) / 80.0, 0.0, 1.0)
                    colr = cmap(norm_val)
                else:
                    colr = nan_col
                # Lowest frequency at the bottom row
                img.setPixelColor(col_idx, n_f - 1 - rank, colr)

        # Frequency view: the full image spans the cell edges [f_lo, f_hi];
        # it is placed so the view range fills the plot, clipped to it.
        f_full_lo, f_full_hi = _cell_edges(list(self.freqs))
        fv_lo, fv_hi = self.current_f_range()
        k_f = plot.height() / max(1e-300, fv_hi - fv_lo)
        img_rect = QRectF(plot.left(), plot.bottom() - (f_full_hi - fv_lo) * k_f,
                          plot.width(), (f_full_hi - f_full_lo) * k_f)
        p.save()
        p.setClipRect(plot)
        p.drawImage(img_rect, img)
        p.restore()

        p.setPen(QPen(QColor(tk.hairline), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(plot)

        # Cell-edge axis maps: each bin centre lies under its label.
        f_lo, f_hi = fv_lo, fv_hi
        t_lo, t_hi = _cell_edges(list(self.times))

        p.setFont(QFont(p.font().family(), 7))
        tick_lo, tick_hi = ((min(self.freqs), max(self.freqs)) if self.view_f is None else (fv_lo, fv_hi))
        for f_val in nice_ticks(tick_lo, tick_hi, 4):
            if not (fv_lo - 1e-9 * (fv_hi - fv_lo) <= f_val <= fv_hi + 1e-9 * (fv_hi - fv_lo)):
                continue
            yp = plot.bottom() - (f_val - f_lo) / max(1e-300, f_hi - f_lo) * plot.height()
            p.setPen(QPen(QColor(tk.hairline), 0.8, Qt.PenStyle.DotLine))
            p.drawLine(QPointF(plot.left(), yp), QPointF(plot.right(), yp))
            p.setPen(QColor(tk.secondary))
            p.drawText(QRectF(plot.left() - 50, yp - 7, 46, 14), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), fmt_tick(f_val))

        for t_val in nice_ticks(min(self.times), max(self.times), 4):
            xp = plot.left() + (t_val - t_lo) / max(1e-300, t_hi - t_lo) * plot.width()
            p.setPen(QPen(QColor(tk.hairline), 0.8, Qt.PenStyle.DotLine))
            p.drawLine(QPointF(xp, plot.top()), QPointF(xp, plot.bottom()))
            p.setPen(QColor(tk.secondary))
            p.drawText(QRectF(xp - 22, plot.bottom() + 4, 44, 16), int(Qt.AlignmentFlag.AlignCenter), fmt_tick(t_val) + "s")

        # Colorbar on right
        # One opaque pixel row per level (an image, like the heat map): the
        # former 1-px antialiased lines straddled two pixel rows and let ~25 %
        # of the card background through, so the bar did not show the map's
        # colours (regression: test_signals_spectrogram_colormaps).
        cbar_rect = QRectF(plot.right() + 8, plot.top(), 12, plot.height())
        n_rows = max(1, int(plot.height()))
        cbar_img = QImage(1, n_rows, QImage.Format.Format_RGB32)
        for y_pix in range(n_rows):
            cbar_img.setPixelColor(0, y_pix, cmap(1.0 - y_pix / float(n_rows)))
        p.drawImage(cbar_rect, cbar_img)

        p.setPen(QPen(QColor(tk.hairline), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(cbar_rect)

        # Colorbar dB scale ticks & labels
        p.setFont(QFont(p.font().family(), 6.5))
        for db_val in nice_ticks(min_db, max_db, 4):
            frac = (db_val - min_db) / (max_db - min_db)
            yp = plot.bottom() - frac * plot.height()
            p.setPen(QPen(QColor(tk.hairline), 0.8))
            p.drawLine(QPointF(cbar_rect.right(), yp), QPointF(cbar_rect.right() + 3, yp))
            p.setPen(QColor(tk.secondary))
            p.drawText(QRectF(cbar_rect.right() + 5, yp - 6, 28, 12), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), fmt_tick(db_val))

        # Unit tag above colorbar
        p.setFont(QFont(p.font().family(), 6.5, QFont.Weight.Bold))
        p.setPen(QColor(tk.secondary))
        p.drawText(QRectF(cbar_rect.left() - 4, plot.top() - 14, 24, 12), int(Qt.AlignmentFlag.AlignCenter), "dB")


def orient_spectrogram(times, freqs, matrix_db, layout: str = "auto"):
    """Return the matrix as ``[n_freqs][n_times]`` or ``None`` if inconsistent.

    ``layout``: ``"freq_time"`` (rows = frequencies), ``"time_freq"`` (rows
    = frames) or ``"auto"``. In ``auto`` mode a matrix is transposed only
    when its shape is unambiguously ``[n_times][n_freqs]``; a square matrix
    (n_times == n_freqs) is taken as the canonical ``[n_freqs][n_times]``.
    Ragged rows or shapes matching neither layout return ``None``.
    """
    nt, nf = len(times), len(freqs)
    mat = [list(row) for row in matrix_db]
    if not mat or nt == 0 or nf == 0 or len({len(r) for r in mat}) != 1:
        return None
    rows, cols = len(mat), len(mat[0])
    if layout == "auto":
        if rows == nf and cols == nt:
            layout = "freq_time"
        elif rows == nt and cols == nf:
            layout = "time_freq"
        else:
            return None
    if layout == "time_freq":
        if rows != nt or cols != nf:
            return None
        return [[mat[m][k] for m in range(nt)] for k in range(nf)]
    if layout == "freq_time" and rows == nf and cols == nt:
        return mat
    return None


def _cell_edges(centres):
    """Axis extent so that each bin centre sits at the middle of its cell."""
    lo, hi = min(centres), max(centres)
    n = len(centres)
    half = (hi - lo) / (2.0 * (n - 1)) if n > 1 else 0.5
    return lo - half, hi + half


def export_spectrogram_svg(
    times: Sequence[float],
    freqs: Sequence[float],
    matrix_db: Sequence[Sequence[float]],
    title: str = "Espectrograma STFT",
    width: int = 500,
    height: int = 250,
    layout: str = "auto",
    dynamic_range_db: float = 80.0,
    colormap: str = "inferno",
) -> str:
    """Generate scalable vector SVG for 2D STFT spectrogram heatmap.

    ``colormap`` selects ``inferno`` (default), ``viridis`` or ``grises``
    (all with monotonic luminance); unknown names raise ValueError.

    Contract (SIG-GAP-02): orientation from :func:`orient_spectrogram`
    (explicit ``layout`` recommended); axes span the cell edges so every
    time/frequency bin centre is under its label scale (``tick-x`` s,
    ``tick-y`` Hz); the colour scale is calibrated to the data: top = max
    finite value, bottom = top − ``dynamic_range_db`` (colour-bar labels
    ``tick-cbar``); non-finite cells are drawn hatched-grey
    (``class="cell-nan"``) and counted in a note instead of taking the
    hottest colour; cells are ``class="cell"`` with ``data-db``.
    """
    cmap_label, cmap = spectrogram_colormap(colormap)
    ml, mr, mt, mb = 56, 56, 34, 28
    pw, ph = width - ml - mr, height - mt - mb
    mat = orient_spectrogram(times, freqs, matrix_db, layout) if times and freqs and matrix_db else None
    if mat is None or not all(is_finite(v) for v in list(times) + list(freqs)):
        return svg_empty(width, height, "Sin datos o dimensiones inconsistentes")

    nf, nt = len(mat), len(mat[0])
    t_order = sorted(range(nt), key=lambda c: times[c])
    f_order = sorted(range(nf), key=lambda r: freqs[r])
    finite = [v for row in mat for v in row if is_finite(v)]
    max_db = max(finite) if finite else 0.0
    rng = float(dynamic_range_db) if is_finite(dynamic_range_db) and dynamic_range_db > 0 else 80.0
    min_db = max_db - rng
    n_nan = nf * nt - len(finite)
    t_lo, t_hi = _cell_edges(list(times))
    f_lo, f_hi = _cell_edges(list(freqs))

    def sx(t: float) -> float:
        return ml + (t - t_lo) / max(1e-300, t_hi - t_lo) * pw

    def sy(f: float) -> float:
        return mt + ph - (f - f_lo) / max(1e-300, f_hi - f_lo) * ph

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" style="background:{_C.card}; font-family:sans-serif;">',
        f'<defs><pattern id="spec-nan" width="4" height="4" patternUnits="userSpaceOnUse"><rect width="4" height="4" fill="{_C.ground}"/><path d="M0,4 L4,0" stroke="{_C.secondary}" stroke-width="0.6"/></pattern></defs>',
        svg_clip_def("spec-clip", ml, mt, pw, ph),
        f'<rect x="0.5" y="0.5" width="{width - 1.0:.1f}" height="{height - 1.0:.1f}" rx="6" fill="{_C.card}" stroke="{_C.hairline}"/>',
        f'<text x="12" y="22" fill="{_C.ink}" font-size="12" font-weight="bold">{svg_text(title)}</text>',
        f'<rect x="{width - 215}" y="8" width="205" height="18" rx="4" fill="{_C.ground}" stroke="{_C.hairline}"/>',
        f'<text x="{width - 112}" y="21" fill="{_C.accent}" font-size="8.5" font-weight="bold" text-anchor="middle">Malla STFT: {nt}×{nf} ({cmap_label})</text>',
        '<g clip-path="url(#spec-clip)">',
    ]
    # Cell edges: midpoints between sorted neighbouring centres.
    def _edges(order, centres, lo, hi):
        vals = [centres[k] for k in order]
        e = [lo] + [0.5 * (vals[j] + vals[j + 1]) for j in range(len(vals) - 1)] + [hi]
        return {k: (e[j], e[j + 1]) for j, k in enumerate(order)}

    t_edges = _edges(t_order, times, t_lo, t_hi)
    f_edges = _edges(f_order, freqs, f_lo, f_hi)
    for r in range(nf):
        fa, fb = f_edges[r]
        for c in range(nt):
            ta, tb = t_edges[c]
            val = mat[r][c]
            x0, x1 = sx(ta), sx(tb)
            y0, y1 = sy(fb), sy(fa)
            if is_finite(val):
                norm = clamp((val - min_db) / rng, 0.0, 1.0)
                col = cmap(norm)
                fill = f"#{col.red():02x}{col.green():02x}{col.blue():02x}"
                cls = f'class="cell" data-db="{float(val)!r}"'
            else:
                fill, cls = "url(#spec-nan)", 'class="cell-nan"'
            svg.append(f'<rect {cls} x="{x0:.2f}" y="{y0:.2f}" width="{x1 - x0 + 0.4:.2f}" height="{y1 - y0 + 0.4:.2f}" fill="{fill}"/>')
    svg.append('</g>')
    svg.append(f'<rect x="{ml}" y="{mt}" width="{pw}" height="{ph}" fill="none" stroke="{_C.hairline}" stroke-width="1"/>')

    cbar_x = ml + pw + 8
    cbar_w = 12
    # Opaque abutting 1-unit rows (class="cbar"): stroked 1-px lines centred
    # on integer y straddled two pixel rows and let the background through.
    for y_pix in range(int(ph)):
        frac = 1.0 - (y_pix / float(ph))
        col = cmap(frac)
        hex_col = f"#{col.red():02x}{col.green():02x}{col.blue():02x}"
        svg.append(f'<rect class="cbar" x="{cbar_x}" y="{mt + y_pix}" width="{cbar_w}" height="1.05" fill="{hex_col}"/>')
    svg.append(f'<rect x="{cbar_x}" y="{mt}" width="{cbar_w}" height="{ph}" fill="none" stroke="{_C.hairline}" stroke-width="1"/>')
    svg.append(f'<text x="{cbar_x + cbar_w / 2.0:.1f}" y="{mt - 4}" fill="{_C.secondary}" font-size="7" font-weight="bold" text-anchor="middle">dB</text>')
    for db_val in nice_ticks(min_db, max_db, 4):
        yp = mt + ph - (db_val - min_db) / rng * ph
        svg.append(f'<text class="tick-cbar" x="{cbar_x + cbar_w + 4}" y="{yp + 3:.1f}" fill="{_C.secondary}" font-size="7">{fmt_tick(db_val)}</text>')

    for f_val in nice_ticks(min(freqs), max(freqs), 4):
        svg.append(f'<text class="tick-y" x="{ml - 6}" y="{sy(f_val) + 3:.1f}" fill="{_C.secondary}" font-size="8" text-anchor="end">{fmt_tick(f_val)}</text>')
    for t_val in nice_ticks(min(times), max(times), 4):
        svg.append(f'<text class="tick-x" x="{sx(t_val):.1f}" y="{mt + ph + 13:.1f}" fill="{_C.secondary}" font-size="8" text-anchor="middle">{fmt_tick(t_val)}</text>')
    svg.append(f'<text x="{ml - 6}" y="{mt - 4}" fill="{_C.secondary}" font-size="7.5" text-anchor="end">Hz</text>')
    svg.append(f'<text x="{ml + pw:.1f}" y="{mt + ph + 24:.1f}" fill="{_C.secondary}" font-size="7.5" text-anchor="end">t [s]</text>')
    if n_nan:
        svg.append(f'<text class="note" x="{ml}" y="{mt - 4}" fill="{_C.error_ink}" font-size="7.5">{n_nan} celda(s) no finitas (rayado)</text>')

    svg.append("</svg>")
    return svg_portable("\n".join(svg))
