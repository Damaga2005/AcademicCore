"""Widget de barridos de parametros S y su exportador SVG."""
from __future__ import annotations
from typing import Any, List, Optional, Sequence, Tuple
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

# ---------------------------------------------------------------------------
# 15b. SParameterPlotWidget (RF: Dual S11/S21 Cartesian dB Response)
# ---------------------------------------------------------------------------

class SParameterPlotWidget(QWidget):
    """Dual Cartesian plot of S-Parameters (|S11| Return Loss & |S21| Insertion Loss) in dB vs Frequency."""

    def __init__(self, title: str = "Paràmetres S (S11 Reflexió & S21 Transmissió)", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.title = title
        self.frequencies_hz: List[float] = []
        self.s11_db: List[float] = []
        self.s21_db: List[float] = []
        self.min_s11_f: float = 0.0
        self.min_s11_val: float = 0.0
        self.bw_10db: Optional[float] = None
        self.setMinimumHeight(240)
        self.setAccessibleName(title)

    def set_data(
        self,
        frequencies_hz: Sequence[float],
        s11_db: Sequence[float],
        s21_db: Sequence[float],
        min_s11_point: Optional[Tuple[float, float]] = None,
        bandwidth_10db: Optional[Tuple[float, float, float]] = None,
    ) -> None:
        """Set frequency response curves in dB."""
        self.frequencies_hz = list(frequencies_hz)
        self.s11_db = list(s11_db)
        self.s21_db = list(s21_db)
        finite_idx = [i for i in range(min(len(self.s11_db), len(self.frequencies_hz)))
                      if is_finite(self.s11_db[i]) and is_finite(self.frequencies_hz[i])]
        if min_s11_point:
            self.min_s11_f, self.min_s11_val = min_s11_point
        elif finite_idx:
            min_idx = min(finite_idx, key=lambda i: self.s11_db[i])
            self.min_s11_f = self.frequencies_hz[min_idx]
            self.min_s11_val = self.s11_db[min_idx]
        else:
            self.min_s11_f, self.min_s11_val = 0.0, 0.0

        # BW comes from the engine (SParameterSweep.bandwidth_below_threshold);
        # without it the badge says "no calculado" instead of a fake 0 Hz.
        if bandwidth_10db:
            _, _, self.bw_10db = bandwidth_10db
        else:
            self.bw_10db = None

        self.update()

    def set_sweep(self, sweep: Any) -> None:
        """Convenience loader accepting an SParameterSweep object."""
        if hasattr(sweep, "frequencies_hz") and hasattr(sweep, "s11_forward_db"):
            self.set_data(
                frequencies_hz=sweep.frequencies_hz,
                s11_db=sweep.s11_forward_db,
                s21_db=sweep.s21_db,
                min_s11_point=sweep.min_s11(),
                bandwidth_10db=sweep.bandwidth_below_threshold(-10.0),
            )

    def set_empty(self) -> None:
        """Clear all plot curves."""
        self.frequencies_hz = []
        self.s11_db = []
        self.s21_db = []
        self.min_s11_f = 0.0
        self.min_s11_val = 0.0
        self.bw_10db = None
        self.update()

    def paintEvent(self, event: Any) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        tk = current_tokens()

        w_full, h_full = self.width(), self.height()
        # Double-bezel outer card framing
        p.fillRect(QRectF(0, 0, w_full, h_full), QColor(tk.card))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(0.5, 0.5, w_full - 1.0, h_full - 1.0), 6.0, 6.0)

        # Header Title
        p.setFont(QFont(p.font().family(), 9, QFont.Weight.Bold))
        p.setPen(QColor(tk.ink))
        p.drawText(QRectF(12, 6, w_full - 24, 22), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), self.title)

        # Header Metrics Badge
        if self.frequencies_hz and is_finite(self.min_s11_val) and self.min_s11_val < 0.0:
            if self.min_s11_f >= 1e9:
                f_str = f"{self.min_s11_f / 1e9:.3f} GHz"
            elif self.min_s11_f >= 1e6:
                f_str = f"{self.min_s11_f / 1e6:.2f} MHz"
            else:
                f_str = f"{self.min_s11_f:.0f} Hz"

            if self.bw_10db is None or not is_finite(self.bw_10db):
                bw_str = "no calculado"
            elif self.bw_10db >= 1e6:
                bw_str = f"{self.bw_10db / 1e6:.1f} MHz"
            elif self.bw_10db >= 1e3:
                bw_str = f"{self.bw_10db / 1e3:.1f} kHz"
            else:
                bw_str = f"{self.bw_10db:.0f} Hz"

            badge_text = f"Dip: {self.min_s11_val:.1f} dB @ {f_str} | BW(-10dB): {bw_str}"
        else:
            badge_text = "Sense dades d'escombrat RF"

        p.setFont(QFont(p.font().family(), 7.5, QFont.Weight.Bold))
        bw = 270.0
        badge_rect = QRectF(w_full - bw - 12, 6, bw, 20)
        p.setBrush(QBrush(QColor(tk.field)))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRoundedRect(badge_rect, 4.0, 4.0)
        p.setPen(QColor(tk.accent))
        p.drawText(badge_rect, int(Qt.AlignmentFlag.AlignCenter), badge_text)

        ml, mr, mt, mb = 55, 20, 36, 28
        pw = max(10, w_full - ml - mr)
        ph = max(10, h_full - mt - mb)

        # Plot background field
        p.fillRect(QRectF(ml, mt, pw, ph), QColor(tk.field))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRect(QRectF(ml, mt, pw, ph))

        if not self.frequencies_hz or not self.s11_db:
            p.setPen(QColor(tk.secondary))
            p.setFont(QFont(p.font().family(), 9))
            p.drawText(QRectF(ml, mt, pw, ph), int(Qt.AlignmentFlag.AlignCenter), "Cap escombrat S carregat o simulat")
            return

        n_common = min(len(self.frequencies_hz), len(self.s11_db), len(self.s21_db) if self.s21_db else len(self.s11_db))
        freqs = self.frequencies_hz[:n_common]
        f_fin = finite_values(freqs)
        if not f_fin:
            p.setPen(QColor(tk.secondary))
            p.drawText(QRectF(ml, mt, pw, ph), int(Qt.AlignmentFlag.AlignCenter), "Sin frecuencias finitas")
            return
        f_min, f_max = min(f_fin), max(f_fin)
        if abs(f_max - f_min) < 1e-6:
            f_max = f_min + 1.0

        # Auto dB range as in the exporter: at least -60..+5 dB, floor -120 dB;
        # gain (S21 > 0 dB) is shown at its value, not clamped to the frame.
        vals = finite_values(list(self.s11_db[:n_common]) + list(self.s21_db[:n_common]))
        y_min_db = max(-120.0, min(-60.0, (min(vals) - 5.0) if vals else -60.0))
        y_max_db = max(5.0, (max(vals) + 3.0) if vals else 5.0)
        n_below = sum(1 for v in vals if v < y_min_db)

        def sx(freq: float) -> float:
            return ml + ((freq - f_min) / (f_max - f_min)) * pw

        def sy(db_val: float) -> float:
            return mt + ph - ((db_val - y_min_db) / (y_max_db - y_min_db)) * ph

        notes = []
        if n_common < max(len(self.frequencies_hz), len(self.s11_db), len(self.s21_db)):
            notes.append(f"longitudes distintas: se usan {n_common} puntos")
        if n_below:
            notes.append(f"{n_below} valor(es) < {y_min_db:.0f} dB recortados")

        # Grid lines in dB (exact labels, always including the -10 dB limit)
        db_levels = sorted(set([float(v) for v in nice_ticks(y_min_db, y_max_db, 6)] + [-10.0]))
        p.setFont(QFont(p.font().family(), 6.5))
        for db_lvl in db_levels:
            yg = sy(db_lvl)
            if db_lvl == -10.0:
                p.setPen(QPen(QColor(tk.error_ink), 1.0, Qt.PenStyle.DashLine))
            elif db_lvl == 0.0:
                p.setPen(QPen(QColor(tk.secondary), 1.0))
            else:
                p.setPen(QPen(QColor(tk.hairline), 0.7, Qt.PenStyle.DotLine))
            p.drawLine(QPointF(ml, yg), QPointF(ml + pw, yg))

            # Y-axis label
            p.setPen(QColor(tk.secondary) if db_lvl != -10.0 else QColor(tk.error_ink))
            p.drawText(QRectF(ml - 48, yg - 6, 42, 12), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), f"{fmt_tick(db_lvl)} dB")

        # Threshold tag "-10 dB (VSWR=1.92)"
        y10 = sy(-10.0)
        p.setFont(QFont(p.font().family(), 6))
        p.setPen(QColor(tk.error_ink))
        p.drawText(QRectF(ml + 6, y10 - 11, 120, 10), int(Qt.AlignmentFlag.AlignLeft), "-10 dB (Límit ROE=1.92)")

        # Frequency unit determination
        if f_max >= 1e9:
            f_unit = "GHz"
            f_div = 1e9
        elif f_max >= 1e6:
            f_unit = "MHz"
            f_div = 1e6
        elif f_max >= 1e3:
            f_unit = "kHz"
            f_div = 1e3
        else:
            f_unit = "Hz"
            f_div = 1.0

        # Frequency ticks on X-axis (5 ticks)
        n_ticks = 5
        p.setFont(QFont(p.font().family(), 6.5))
        for i in range(n_ticks):
            frac = i / (n_ticks - 1)
            f_curr = f_min + frac * (f_max - f_min)
            xg = ml + frac * pw
            p.setPen(QPen(QColor(tk.hairline), 0.6, Qt.PenStyle.DotLine))
            p.drawLine(QPointF(xg, mt), QPointF(xg, mt + ph))
            p.setPen(QColor(tk.secondary))
            p.drawText(QRectF(xg - 30, mt + ph + 4, 60, 14), int(Qt.AlignmentFlag.AlignCenter), f"{f_curr / f_div:.2f} {f_unit}")

        p.save()
        p.setClipRect(QRectF(ml, mt, pw, ph))
        # S21 dashed (distinguishable without colour), S11 solid
        for series, pen in (
            (self.s21_db, QPen(QColor(tk.warning_ink), 1.8, Qt.PenStyle.DashLine)),
            (self.s11_db, QPen(QColor(tk.accent), 2.2)),
        ):
            if not series:
                continue
            p.setPen(pen)
            for run in finite_runs(freqs, series[:n_common]):
                if len(run) >= 2:
                    p.drawPolyline(QPolygonF([QPointF(sx(f), sy(v)) for f, v in run]))

        # Resonant Dip Marker
        if is_finite(self.min_s11_val) and is_finite(self.min_s11_f) and self.min_s11_val < 0.0:
            x_dip = sx(self.min_s11_f)
            y_dip = sy(self.min_s11_val)
            p.setBrush(QBrush(QColor(tk.accent)))
            p.setPen(QPen(QColor(tk.card), 1.5))
            p.drawEllipse(QPointF(x_dip, y_dip), 4.5, 4.5)

            # Dip label badge
            p.setFont(QFont(p.font().family(), 6.5, QFont.Weight.Bold))
            dip_lbl = f"{self.min_s11_val:.1f} dB"
            p.setPen(QColor(tk.accent))
            p.drawText(QRectF(x_dip - 30, y_dip - 16, 60, 14), int(Qt.AlignmentFlag.AlignCenter), dip_lbl)
        p.restore()
        if notes:
            p.setFont(QFont(p.font().family(), 6.5))
            p.setPen(QColor(tk.warning_ink))
            p.drawText(QRectF(ml + 6, mt + ph - 14, pw - 12, 12), int(Qt.AlignmentFlag.AlignLeft), " · ".join(notes))

        # Legend Box (top right inside plot area)
        leg_w, leg_h = 175.0, 22.0
        leg_x = ml + pw - leg_w - 8
        leg_y = mt + 8
        p.setBrush(QBrush(QColor(tk.ground)))
        p.setPen(QPen(QColor(tk.hairline), 0.8))
        p.drawRoundedRect(QRectF(leg_x, leg_y, leg_w, leg_h), 3.0, 3.0)

        # S11 legend item
        p.setPen(QPen(QColor(tk.accent), 2.0))
        p.drawLine(QPointF(leg_x + 8, leg_y + 11), QPointF(leg_x + 22, leg_y + 11))
        p.setFont(QFont(p.font().family(), 6.5, QFont.Weight.Bold))
        p.setPen(QColor(tk.ink))
        p.drawText(QRectF(leg_x + 26, leg_y + 4, 52, 14), int(Qt.AlignmentFlag.AlignVCenter), "S11 (RL)")

        # S21 legend item
        p.setPen(QPen(QColor(tk.warning_ink), 2.0, Qt.PenStyle.DashLine))
        p.drawLine(QPointF(leg_x + 85, leg_y + 11), QPointF(leg_x + 99, leg_y + 11))
        p.setPen(QColor(tk.ink))
        p.drawText(QRectF(leg_x + 103, leg_y + 4, 65, 14), int(Qt.AlignmentFlag.AlignVCenter), "S21 (Transm)")


def export_s_parameters_svg(
    frequencies_hz: Sequence[float],
    s11_db: Sequence[float],
    s21_db: Sequence[float],
    min_s11_point: Optional[Tuple[float, float]] = None,
    width: int = 500,
    height: int = 280,
) -> str:
    """Generate standalone vector SVG for S-Parameters Cartesian response (|S11| and |S21|).

    Contract (SIG-GAP-02): the dB axis auto-ranges over both traces (at
    least −60…+5 dB, floor −120 dB; deeper samples are clipped and counted
    in a note) with labelled ticks (``tick-y``); frequency ticks
    (``tick-x``) are numbers in the unit shown by ``class="axis-unit"``
    (Hz/MHz/GHz); traces are ``class="data-s11"`` / ``"data-s21"``, paired
    point-by-point with the frequencies (a length mismatch uses the common
    prefix and is reported in a note instead of dropping the trace); a
    legend (``class="legend"``) names each trace with a distinct dash
    pattern, so colour is not the only channel.
    """
    ml, mr, mt, mb = 55, 20, 36, 30
    pw = max(10, width - ml - mr)
    ph = max(10, height - mt - mb)
    f_ok = finite_values(frequencies_hz)
    if not f_ok:
        return svg_empty(width, height)
    f_min, f_max = min(f_ok), max(f_ok)
    if abs(f_max - f_min) < 1e-6:
        f_max = f_min + 1.0
    runs11 = finite_runs(frequencies_hz, s11_db or [])
    runs21 = finite_runs(frequencies_hz, s21_db or [])
    vals = [v for r in runs11 + runs21 for _, v in r]
    y_min_db = min(-60.0, (min(vals) - 5.0) if vals else -60.0)
    y_min_db = max(-120.0, y_min_db)
    y_max_db = max(5.0, (max(vals) + 3.0) if vals else 5.0)
    n_below = sum(1 for v in vals if v < y_min_db)
    mismatch = [nm for nm, tr in (("S11", s11_db), ("S21", s21_db)) if tr and len(tr) != len(frequencies_hz)]

    def sx(freq: float) -> float:
        return ml + ((freq - f_min) / (f_max - f_min)) * pw

    def sy(db_val: float) -> float:
        return mt + ph - ((db_val - y_min_db) / (y_max_db - y_min_db)) * ph

    dip_ok = bool(min_s11_point) and all(is_finite(v) for v in min_s11_point)
    dip_text = f"Dip: {min_s11_point[1]:.1f} dB" if dip_ok else ""
    bw = 200
    badge_x = width - bw - 12
    f_div = 1e9 if f_max >= 1e9 else (1e6 if f_max >= 1e6 else 1.0)
    f_unit = "GHz" if f_max >= 1e9 else ("MHz" if f_max >= 1e6 else "Hz")

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" style="background:{_C.card}; font-family:sans-serif;">',
        svg_clip_def("sp-clip", ml, mt, pw, ph),
        f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="6" ry="6" fill="{_C.card}" stroke="{_C.hairline}" stroke-width="1"/>',
        f'<text x="12" y="22" fill="{_C.ink}" font-size="11" font-weight="bold">Paràmetres S (S11 Reflexió &amp; S21 Transmissió)</text>',
        f'<rect x="{badge_x}" y="8" width="{bw}" height="20" rx="4" ry="4" fill="{_C.ground}" stroke="{_C.hairline}" stroke-width="1"/>',
        f'<text x="{badge_x + bw/2.0:.1f}" y="22" fill="{_C.accent}" font-size="9" font-weight="bold" text-anchor="middle">{dip_text}</text>',
        f'<rect x="{ml}" y="{mt}" width="{pw}" height="{ph}" fill="{_C.ground}" stroke="{_C.hairline}" stroke-width="1"/>',
    ]
    svg += svg_y_ticks(nice_ticks(y_min_db, y_max_db, 6), sy, ml, ml + pw, color=_C.secondary, grid_color=_C.hairline)
    if y_min_db <= -10.0 <= y_max_db:
        svg.append(f'<line class="ref-10db" x1="{ml}" y1="{sy(-10.0):.1f}" x2="{ml + pw}" y2="{sy(-10.0):.1f}" stroke="{_C.error_ink}" stroke-dasharray="3,3" stroke-width="0.8"/>')
    f_ticks = nice_ticks(f_min / f_div, f_max / f_div, 5)
    svg += svg_x_ticks(f_ticks, lambda t: sx(t * f_div), mt, mt + ph, color=_C.secondary, grid_color=_C.hairline)
    svg.append(f'<text class="axis-unit" data-scale="{f_div:g}" x="{ml + pw:.1f}" y="{mt + ph + 26:.1f}" fill="{_C.secondary}" font-size="7.5" text-anchor="end">f [{f_unit}]</text>')
    svg.append(f'<text x="{ml - 8}" y="{mt - 4}" fill="{_C.secondary}" font-size="7.5" text-anchor="end">dB</text>')

    svg.append('<g clip-path="url(#sp-clip)">')
    svg += svg_polylines(runs21, sx, sy, f'class="data-s21" fill="none" stroke="{_C.warning_ink}" stroke-width="1.8" stroke-dasharray="6,3"')
    svg += svg_polylines(runs11, sx, sy, f'class="data-s11" fill="none" stroke="{_C.accent}" stroke-width="2.2"')
    if dip_ok:
        svg.append(f'<circle class="dip" cx="{sx(min_s11_point[0]):.1f}" cy="{sy(min_s11_point[1]):.1f}" r="4" fill="{_C.accent}" stroke="{_C.card}" stroke-width="1.5"/>')
    svg.append('</g>')
    lx, ly = ml + 8, mt + 10
    svg.append(f'<g class="legend"><rect x="{lx - 4}" y="{ly - 8}" width="92" height="26" rx="3" fill="{_C.card}" fill-opacity="0.85" stroke="{_C.hairline}"/>'
               f'<line x1="{lx}" y1="{ly - 2}" x2="{lx + 22}" y2="{ly - 2}" stroke="{_C.accent}" stroke-width="2.2"/>'
               f'<text x="{lx + 27}" y="{ly + 1}" fill="{_C.ink}" font-size="8">|S11| [dB]</text>'
               f'<line x1="{lx}" y1="{ly + 9}" x2="{lx + 22}" y2="{ly + 9}" stroke="{_C.warning_ink}" stroke-width="1.8" stroke-dasharray="6,3"/>'
               f'<text x="{lx + 27}" y="{ly + 12}" fill="{_C.ink}" font-size="8">|S21| [dB]</text></g>')
    notes = []
    if n_below:
        notes.append(f"{n_below} muestra(s) &lt; {y_min_db:.0f} dB fuera de escala")
    if mismatch:
        notes.append("longitud distinta de f: " + ", ".join(mismatch) + " (prefijo común)")
    if notes:
        svg.append(f'<text class="note" x="{ml + pw:.1f}" y="{mt - 4}" fill="{_C.error_ink}" font-size="7.5" text-anchor="end">{"; ".join(notes)}</text>')

    svg.append("</svg>")
    return svg_portable("\n".join(svg))
