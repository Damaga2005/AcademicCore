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
from academic_core.ui.signals_plot_common import svg_portable
from academic_core.ui.signals_plot_common import (  # svg_helpers_marker
    _rgba, svg_text, is_finite, finite_values, finite_runs, svg_polylines, svg_clip_def,
    clamp, nice_ticks, fmt_tick, svg_y_ticks, svg_x_ticks, svg_empty,
)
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

        # Bands/overlaps from the engine convention ([f_c - B, f_c + B]).
        bands, overlaps = fdm_band_layout(self.channels)
        col_by_name = {}
        for name, _fc, _bw, col in self.channels:
            col_by_name.setdefault(str(name), col)
        overlap_regions = [(lo, hi, "", "") for lo, hi in overlaps]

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
            p.drawText(badge_rect, int(Qt.AlignmentFlag.AlignCenter), f"FDM: {len(bands)} canales sin solape")

        ml, mr, mt, mb = 45, 20, 32, 28
        plot = QRectF(ml, mt, w - ml - mr, h - mt - mb)
        p.fillRect(plot, QColor(tk.field))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRect(plot)

        if not self.channels:
            p.setPen(QColor(tk.secondary))
            p.drawText(plot, int(Qt.AlignmentFlag.AlignCenter), "Sin canales FDM")
            return

        if not bands:
            p.setPen(QColor(tk.secondary))
            p.drawText(plot, int(Qt.AlignmentFlag.AlignCenter), "Sin canales FDM válidos")
            return
        lo_all = min(bd[1] for bd in bands)
        hi_all = max(bd[2] for bd in bands)
        pad = 0.08 * max(1e-9, hi_all - lo_all)
        min_f, max_f = lo_all - pad, hi_all + pad

        def sx(f: float) -> float:
            return plot.left() + (f - min_f) / (max_f - min_f) * plot.width()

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
        for name, lo_b, hi_b, fc in bands:
            col = col_by_name.get(name, _tok("series0"))
            p1 = QPointF(sx(lo_b), y_zero)
            p2 = QPointF(sx(fc) if lo_b < fc < hi_b else sx(lo_b), plot.top() + 18)
            p3 = QPointF(sx(hi_b), y_zero)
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


def fdm_band_layout(channels):
    """Occupied bands and pairwise overlaps for the FDM renderers.

    ``channels`` are ``(name, f_c, B, ...)`` with B the one-sided message
    bandwidth; bands come from the engine's
    :func:`domain.signals.modulation.fdm_occupied_band` so the plot always
    agrees with :func:`check_fdm_spectral_overlap`. Returns
    ``(bands, overlaps)`` with ``bands = [(name, lo, hi, f_c)]`` and
    ``overlaps = [(lo, hi)]`` for every intersecting pair (all pairs, not
    only adjacent ones). Non-finite or non-positive B entries are skipped.
    """
    from academic_core.domain.signals.modulation import fdm_occupied_band

    bands = []
    for ch in channels:
        name, fc, bw = ch[0], ch[1], ch[2]
        if not (is_finite(fc) and is_finite(bw)) or bw <= 0:
            continue
        lo, hi = fdm_occupied_band(float(fc), float(bw))
        bands.append((str(name), lo, hi, float(fc)))
    overlaps = []
    for a in range(len(bands)):
        for b in range(a + 1, len(bands)):
            lo = max(bands[a][1], bands[b][1])
            hi = min(bands[a][2], bands[b][2])
            if hi > lo:
                overlaps.append((lo, hi))
    return bands, overlaps


def export_fdm_spectrum_svg(
    channels: Sequence[Tuple[str, float, float]],
    title: str = "Multiplexación Espectral FDM",
    width: int = 500,
    height: int = 200,
) -> str:
    """Generate scalable vector SVG for FDM carrier channels.

    Contract (SIG-GAP-02): each channel is a ``class="data-band"`` triangle
    over the engine's occupied band ``[f_c − B, f_c + B]`` (``[0, B]`` at
    f_c = 0) with ``data-lo``/``data-hi``; frequency axis labelled
    (``tick-x``); every intersecting pair is shaded ``class="overlap"`` and
    the badge reports overlap/no overlap consistently with
    ``check_fdm_spectral_overlap``; names are XML-escaped.
    """
    ml, mr, mt, mb = 45, 20, 34, 28
    pw, ph = width - ml - mr, height - mt - mb
    bands, overlaps = fdm_band_layout(channels)
    if not bands:
        return svg_empty(width, height)

    lo_all = min(b[1] for b in bands)
    hi_all = max(b[2] for b in bands)
    pad = 0.08 * max(1e-9, hi_all - lo_all)
    min_f, max_f = lo_all - pad, hi_all + pad

    def sx(f: float) -> float:
        return ml + (f - min_f) / (max_f - min_f) * pw

    y0 = mt + ph
    badge = f"FDM: {len(bands)} canales | " + ("SOLAPE" if overlaps else "sin solape")
    badge_col = f"{_C.error_ink}" if overlaps else f"{_C.success_ink}"
    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" style="background:{_C.card}; font-family:sans-serif;">',
        svg_clip_def("fdm-clip", ml, mt, pw, ph),
        f'<rect x="0.5" y="0.5" width="{width - 1.0:.1f}" height="{height - 1.0:.1f}" rx="6" fill="{_C.card}" stroke="{_C.hairline}"/>',
        f'<text x="12" y="22" fill="{_C.ink}" font-size="12" font-weight="bold">{svg_text(title)}</text>',
        f'<rect x="{width - 215}" y="8" width="205" height="18" rx="4" fill="{_C.ground}" stroke="{_C.hairline}"/>',
        f'<text class="status" x="{width - 112}" y="21" fill="{badge_col}" font-size="8.5" font-weight="bold" text-anchor="middle">{badge}</text>',
        f'<rect x="{ml}" y="{mt}" width="{pw}" height="{ph}" fill="{_C.ground}" stroke="{_C.hairline}" stroke-width="1"/>',
    ]
    svg += svg_x_ticks(nice_ticks(min_f, max_f, 6), sx, mt, mt + ph, color=_C.secondary, grid_color=_C.hairline)
    svg.append(f'<line x1="{ml}" y1="{y0:.1f}" x2="{ml + pw}" y2="{y0:.1f}" stroke="{_C.secondary}" stroke-width="1.2"/>')

    colors = [f"{_C.accent}", f"{_C.success_ink}", f"{_C.warning_ink}", f"{_C.series2}"]
    svg.append('<g clip-path="url(#fdm-clip)">')
    for lo, hi in overlaps:
        svg.append(f'<rect class="overlap" data-lo="{lo!r}" data-hi="{hi!r}" x="{sx(lo):.1f}" y="{mt:.1f}" width="{sx(hi) - sx(lo):.1f}" height="{ph:.1f}" fill="{_rgba("error_ink", 0.25)}"/>')
    for i, (name, lo, hi, fc) in enumerate(bands):
        c = colors[i % len(colors)]
        peak_x = sx(fc) if lo < fc < hi else sx(lo)
        pts = f"{sx(lo):.1f},{y0:.1f} {peak_x:.1f},{mt + 20:.1f} {sx(hi):.1f},{y0:.1f}"
        svg.append(f'<polygon class="data-band" data-lo="{lo!r}" data-hi="{hi!r}" points="{pts}" fill="{c}" fill-opacity="0.3" stroke="{c}" stroke-width="2"/>')
        svg.append(f'<line x1="{sx(fc):.1f}" y1="{mt + 20:.1f}" x2="{sx(fc):.1f}" y2="{y0:.1f}" stroke="{c}" stroke-dasharray="2,2"/>')
        svg.append(f'<text x="{sx(fc):.1f}" y="{mt + 15:.1f}" fill="{c}" font-size="9" font-weight="bold" text-anchor="middle">{svg_text(name)}</text>')
    svg.append('</g>')
    svg.append(f'<text x="{ml + pw:.1f}" y="{mt + ph + 24:.1f}" fill="{_C.secondary}" font-size="7.5" text-anchor="end">f (unidades de f_c) · banda ocupada [f_c − B, f_c + B]</text>')

    svg.append("</svg>")
    return svg_portable("\n".join(svg))
