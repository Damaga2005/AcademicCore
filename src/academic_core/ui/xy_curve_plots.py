"""Labelled XY curve renderer (widget + SVG) for the SignalsLab §19 curve plots.

SIG-GAP-01 (2026-12-18): the §19 catalogue needs ROC curves, Welch PSD,
LMS/RLS learning curves, group delay, estimator error vs CRB, BER vs SNR and
I/Q traces in time; the tabs drew none of them (tabs 13-17 only had a stem
plot). This module is the one renderer for all of them: a *spec* (title,
axis labels with units, series, reference lines, linear/log axes) is turned
into a **layout** by :func:`xy_curve_layout` and painted either by
:class:`XYCurvePlotWidget` or by :func:`export_xy_curves_svg`. Both use the
same layout, so the label-inversion tests on the SVG also pin the widget's
data mapping.

Contract:

* axis labels carry the unit given by the spec; tick labels are exact
  (``fmt_tick``) or ``10^k`` decades on log axes;
* non-finite samples break the curve; non-positive samples on a log axis
  are dropped; samples outside a fixed range are clipped — every one of
  these is counted in a visible note, never silently coerced;
* series are told apart by colour *and* dash pattern (colour-blind safe),
  with a legend whenever there is more than one series;
* everything is clipped to the plot area (``clip-path`` in SVG).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Callable, List, Optional, Sequence, Tuple

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QWidget

from academic_core.ui.theme import current_tokens
from academic_core.ui.theme import live as _C
from academic_core.ui.signals_plot_common import (
    _tok, svg_text, is_finite, svg_clip_def, nice_ticks, fmt_tick, svg_y_ticks,
    svg_x_ticks, svg_portable,
)

#: dash patterns by series slot (solid, dashed, dotted, dash-dot, long dash)
_DASH_SVG = ("", "6,3", "2,3", "7,3,2,3", "10,4")
_DASH_QT = (None, [6, 3], [2, 3], [7, 3, 2, 3], [10, 4])


@dataclass(frozen=True)
class CurveSeries:
    name: str
    xs: Tuple[float, ...]
    ys: Tuple[float, ...]
    markers: bool = False
    line: bool = True


@dataclass(frozen=True)
class RefLine:
    axis: str          # "x" (vertical line at x=value) or "y" (horizontal)
    value: float
    label: str


@dataclass(frozen=True)
class CurvePlotSpec:
    title: str
    x_label: str       # including the unit, e.g. "f [Hz]"
    y_label: str
    series: Tuple[CurveSeries, ...] = ()
    x_log: bool = False
    y_log: bool = False
    x_range: Optional[Tuple[float, float]] = None
    y_range: Optional[Tuple[float, float]] = None
    ref_lines: Tuple[RefLine, ...] = ()
    status: str = ""
    equal_aspect: bool = False   # same px per unit on both (linear) axes: ellipses stay ellipses


def curve_series(name: str, xs: Sequence[float], ys: Sequence[float], **kw) -> CurveSeries:
    return CurveSeries(name, tuple(float(x) for x in xs), tuple(float(y) for y in ys), **kw)


@dataclass
class CurveLayout:
    width: int
    height: int
    plot: Tuple[float, float, float, float]          # x0, y0, w, h
    x_lo: float
    x_hi: float
    y_lo: float
    y_hi: float
    x_ticks: List[float]
    y_ticks: List[float]
    x_labels: List[str]
    y_labels: List[str]
    runs: List[List[List[Tuple[float, float]]]]      # per series: polyline runs (data units)
    notes: List[str] = field(default_factory=list)
    empty_reason: str = ""

    def _t(self, v: float, log: bool) -> float:
        return math.log10(v) if log else v

    def sx_fn(self, log: bool) -> Callable[[float], float]:
        x0, _, w, _ = self.plot
        a, b = self._t(self.x_lo, log), self._t(self.x_hi, log)
        return lambda v: x0 + (self._t(v, log) - a) / (b - a) * w

    def sy_fn(self, log: bool) -> Callable[[float], float]:
        _, y0, _, h = self.plot
        a, b = self._t(self.y_lo, log), self._t(self.y_hi, log)
        return lambda v: y0 + h - (self._t(v, log) - a) / (b - a) * h


def _decade_ticks(lo: float, hi: float) -> Tuple[List[float], List[str]]:
    k0, k1 = int(math.floor(math.log10(lo) + 1e-9)), int(math.ceil(math.log10(hi) - 1e-9))
    step = max(1, (k1 - k0 + 7) // 8)
    ks = list(range(k0, k1 + 1, step))
    return [10.0 ** k for k in ks], [f"10^{k}" for k in ks]


def _axis(values: List[float], fixed: Optional[Tuple[float, float]], log: bool, pad: float):
    if fixed is not None:
        lo, hi = float(fixed[0]), float(fixed[1])
    elif values:
        lo, hi = min(values), max(values)
        if not log and hi - lo < 1e-6 * max(1.0, abs(lo), abs(hi)):
            hi = lo  # numerically constant (e.g. τ_g = 1.5 ± 1e-9): widen below, not a micro-axis
        if log:
            lo, hi = 10.0 ** math.floor(math.log10(lo) + 1e-12), 10.0 ** math.ceil(math.log10(hi) - 1e-12)
        elif pad:
            span = hi - lo
            lo, hi = lo - pad * span, hi + pad * span
    else:
        lo, hi = (1.0, 10.0) if log else (0.0, 1.0)
    if hi <= lo:
        lo, hi = (lo / 10.0, lo * 10.0) if log else (lo - 1.0, lo + 1.0)
    if log:
        ticks, labels = _decade_ticks(lo, hi)
        lo, hi = min(lo, ticks[0]), max(hi, ticks[-1])
    else:
        ticks = [t for t in nice_ticks(lo, hi, 6) if lo - 1e-9 * (hi - lo) <= t <= hi + 1e-9 * (hi - lo)]
        labels = [fmt_tick(t) for t in ticks]
    return lo, hi, ticks, labels


def xy_curve_layout(spec: CurvePlotSpec, width: int, height: int) -> CurveLayout:
    """Ranges, ticks, maps, polyline runs and notes shared by widget and SVG."""
    ml, mr, mt, mb = 60, 16, 34, 42
    plot = (float(ml), float(mt), float(max(10, width - ml - mr)), float(max(10, height - mt - mb)))
    n_nonfinite = n_nonpos = n_out = 0
    pts_all: List[List[Tuple[float, float]]] = []
    for s in spec.series:
        pts = []
        n = min(len(s.xs), len(s.ys))
        if len(s.xs) != len(s.ys):
            n_out += abs(len(s.xs) - len(s.ys))
        for x, y in zip(s.xs[:n], s.ys[:n]):
            if not (is_finite(x) and is_finite(y)):
                n_nonfinite += 1
                pts.append(None)
                continue
            if (spec.x_log and x <= 0) or (spec.y_log and y <= 0):
                n_nonpos += 1
                pts.append(None)
                continue
            pts.append((x, y))
        pts_all.append(pts)
    xs = [p[0] for pts in pts_all for p in pts if p]
    ys = [p[1] for pts in pts_all for p in pts if p]
    for r in spec.ref_lines:
        if is_finite(r.value) and not ((r.axis == "x" and spec.x_log or r.axis == "y" and spec.y_log) and r.value <= 0):
            (xs if r.axis == "x" else ys).append(float(r.value))
    x_lo, x_hi, xt, xl = _axis(xs, spec.x_range, spec.x_log, 0.0)
    y_lo, y_hi, yt, yl = _axis(ys, spec.y_range, spec.y_log, 0.06)
    if spec.equal_aspect and not (spec.x_log or spec.y_log):
        # widen the axis with fewer px per unit until both scales match
        kx, ky = plot[2] / (x_hi - x_lo), plot[3] / (y_hi - y_lo)
        if kx > ky:
            c, half = (x_lo + x_hi) / 2.0, plot[2] / ky / 2.0
            x_lo, x_hi, xt, xl = _axis([], (c - half, c + half), False, 0.0)
        elif ky > kx:
            c, half = (y_lo + y_hi) / 2.0, plot[3] / kx / 2.0
            y_lo, y_hi, yt, yl = _axis([], (c - half, c + half), False, 0.0)
    runs: List[List[List[Tuple[float, float]]]] = []
    for pts in pts_all:
        cur: List[Tuple[float, float]] = []
        series_runs = []
        for p in pts:
            if p is None:
                if cur:
                    series_runs.append(cur)
                cur = []
                continue
            if not (x_lo <= p[0] <= x_hi and y_lo <= p[1] <= y_hi):
                n_out += 1  # drawn (clipped by the plot area) but announced
            cur.append(p)
        if cur:
            series_runs.append(cur)
        runs.append(series_runs)
    notes = []
    if n_nonfinite:
        notes.append(f"{n_nonfinite} muestra(s) no finitas: curva interrumpida")
    if n_nonpos:
        notes.append(f"{n_nonpos} valor(es) ≤ 0 omitidos en eje logarítmico")
    if n_out:
        notes.append(f"{n_out} muestra(s) fuera del rango mostrado (recortadas)")
    lay = CurveLayout(width, height, plot, x_lo, x_hi, y_lo, y_hi, xt, yt, xl, yl, runs, notes)
    if not any(r for sr in runs for r in sr):
        lay.empty_reason = "Sin datos finitos" if spec.series else "Sin datos"
    return lay


def describe_spec(spec: CurvePlotSpec) -> str:
    """Text alternative of a curve plot for assistive technology: axes,
    scales and, per series, its point count and finite y range."""
    parts = [f"Eje x: {spec.x_label}{' (logarítmico)' if spec.x_log else ''}",
             f"eje y: {spec.y_label}{' (logarítmico)' if spec.y_log else ''}"]
    for s in spec.series:
        ys = [y for y in s.ys if is_finite(y)]
        rng = f"y de {fmt_tick(min(ys))} a {fmt_tick(max(ys))}" if ys else "sin datos finitos"
        parts.append(f"serie «{s.name}»: {len(s.xs)} puntos, {rng}")
    for r in spec.ref_lines:
        parts.append(f"referencia {r.label}")
    if spec.status:
        parts.append(f"parámetros: {spec.status}")
    return "; ".join(parts) + "."


class XYCurvePlotWidget(QWidget):
    """Widget for any :class:`CurvePlotSpec` (ROC, PSD, learning curves, ...)."""

    def __init__(self, title: str = "Curva", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.spec = CurvePlotSpec(title=title, x_label="", y_label="")
        self.setMinimumHeight(200)
        self.setAccessibleName(title)

    def set_spec(self, spec: CurvePlotSpec) -> None:
        self.spec = spec
        self.setAccessibleName(spec.title)
        self.setAccessibleDescription(describe_spec(spec))
        self.setToolTip(spec.status)  # full text when the header badge is elided
        self.update()

    def layout_for_size(self) -> CurveLayout:
        return xy_curve_layout(self.spec, self.width(), self.height())

    def paintEvent(self, _event) -> None:  # noqa: N802
        spec = self.spec
        tk = current_tokens()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        w, h = self.width(), self.height()
        p.fillRect(QRectF(0, 0, w, h), QColor(tk.card))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1.0, h - 1.0), 6.0, 6.0)
        lay = self.layout_for_size()
        x0, y0, pw, ph = lay.plot
        plot = QRectF(x0, y0, pw, ph)

        p.setFont(QFont(p.font().family(), 8, QFont.Weight.Bold))
        fm = p.fontMetrics()
        badge_w = min(w * 0.5, fm.horizontalAdvance(spec.status) + 12) if spec.status else 0.0
        if spec.status:
            p.setPen(QColor(tk.accent_text))
            p.drawText(QRectF(w - 12 - badge_w, 6, badge_w, 22), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter),
                       fm.elidedText(spec.status, Qt.TextElideMode.ElideRight, int(badge_w)))
        p.setFont(QFont(p.font().family(), 9, QFont.Weight.Bold))
        p.setPen(QColor(tk.ink))
        tw = max(10.0, w - 24 - badge_w - 8)
        p.drawText(QRectF(12, 6, tw, 22), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                   p.fontMetrics().elidedText(spec.title, Qt.TextElideMode.ElideRight, int(tw)))

        p.fillRect(plot, QColor(tk.field))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRect(plot)
        if lay.empty_reason:
            p.setPen(QColor(tk.secondary))
            p.drawText(plot, int(Qt.AlignmentFlag.AlignCenter), lay.empty_reason)
            return
        sx, sy = lay.sx_fn(spec.x_log), lay.sy_fn(spec.y_log)

        p.setFont(QFont(p.font().family(), 7))
        for t, lbl in zip(lay.y_ticks, lay.y_labels):
            yp = sy(t)
            p.setPen(QPen(QColor(tk.hairline), 0.7, Qt.PenStyle.DotLine))
            p.drawLine(QPointF(x0, yp), QPointF(x0 + pw, yp))
            p.setPen(QColor(tk.secondary))
            p.drawText(QRectF(0, yp - 7, x0 - 5, 14), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), lbl)
        for t, lbl in zip(lay.x_ticks, lay.x_labels):
            xp = sx(t)
            p.setPen(QPen(QColor(tk.hairline), 0.7, Qt.PenStyle.DotLine))
            p.drawLine(QPointF(xp, y0), QPointF(xp, y0 + ph))
            p.setPen(QColor(tk.secondary))
            p.drawText(QRectF(xp - 32, y0 + ph + 3, 64, 14), int(Qt.AlignmentFlag.AlignCenter), lbl)
        p.setPen(QColor(tk.ink))
        p.drawText(QRectF(x0, h - 16, pw, 14), int(Qt.AlignmentFlag.AlignCenter), spec.x_label)
        p.save()
        p.translate(11, y0 + ph / 2.0)
        p.rotate(-90)
        p.drawText(QRectF(-ph / 2.0, -7, ph, 14), int(Qt.AlignmentFlag.AlignCenter), spec.y_label)
        p.restore()

        p.save()
        p.setClipRect(plot)
        for r in spec.ref_lines:
            if not is_finite(r.value):
                continue
            log = spec.x_log if r.axis == "x" else spec.y_log
            if log and r.value <= 0:
                continue
            p.setPen(QPen(QColor(tk.warning_ink), 1.2, Qt.PenStyle.DashLine))
            p.setFont(QFont(p.font().family(), 7, QFont.Weight.Bold))
            if r.axis == "y":
                yp = sy(r.value)
                p.drawLine(QPointF(x0, yp), QPointF(x0 + pw, yp))
            else:
                xp = sx(r.value)
                p.drawLine(QPointF(xp, y0), QPointF(xp, y0 + ph))
        for k, (s, runs) in enumerate(zip(spec.series, lay.runs)):
            col = _tok(f"series{k % 6}")
            pen = QPen(col, 2.0)
            dash = _DASH_QT[k % len(_DASH_QT)]
            if dash:
                pen.setDashPattern(dash)
            for run in runs:
                pts = [QPointF(sx(x), sy(y)) for x, y in run]
                if s.line and len(pts) >= 2:
                    p.setPen(pen)
                    p.drawPolyline(QPolygonF(pts))
                if s.markers or (s.line and len(pts) == 1):
                    p.setPen(QPen(QColor(tk.card), 1.0))
                    p.setBrush(QBrush(col))
                    for q in pts:
                        p.drawEllipse(q, 3.2, 3.2)
        # Reference labels on top of the curves, on an opaque box (legible over data).
        p.setFont(QFont(p.font().family(), 7, QFont.Weight.Bold))
        fm = p.fontMetrics()
        for r in spec.ref_lines:
            log = spec.x_log if r.axis == "x" else spec.y_log
            if not is_finite(r.value) or (log and r.value <= 0) or not r.label:
                continue
            tw = fm.horizontalAdvance(r.label) + 6
            box = (QRectF(x0 + 4, sy(r.value) - 14, tw, 12) if r.axis == "y"
                   else QRectF(sx(r.value) + 3, y0 + 2, tw, 12))
            p.setPen(QPen(QColor(tk.warning_ink), 0.8))
            p.setBrush(QBrush(QColor(tk.card)))
            p.drawRect(box)
            p.setPen(QColor(tk.warning_ink))
            p.drawText(box, int(Qt.AlignmentFlag.AlignCenter), r.label)
        p.restore()

        if len(spec.series) > 1:
            p.setFont(QFont(p.font().family(), 7))
            fm = p.fontMetrics()
            lw = max(fm.horizontalAdvance(s.name) for s in spec.series) + 36
            lh = 14 * len(spec.series) + 6
            lx, ly = x0 + pw - lw - 6, y0 + 6
            p.setBrush(QBrush(QColor(tk.card)))
            p.setPen(QPen(QColor(tk.hairline), 0.8))
            p.drawRoundedRect(QRectF(lx, ly, lw, lh), 3.0, 3.0)
            for k, s in enumerate(spec.series):
                yy = ly + 10 + 14 * k
                pen = QPen(_tok(f"series{k % 6}"), 2.0)
                dash = _DASH_QT[k % len(_DASH_QT)]
                if dash:
                    pen.setDashPattern(dash)
                p.setPen(pen)
                if s.line:
                    p.drawLine(QPointF(lx + 6, yy), QPointF(lx + 26, yy))
                else:  # markers-only series: a dot, as in the plot
                    p.setBrush(QBrush(_tok(f"series{k % 6}")))
                    p.setPen(QPen(QColor(tk.card), 1.0))
                    p.drawEllipse(QPointF(lx + 16, yy), 3.2, 3.2)
                    p.setBrush(Qt.BrushStyle.NoBrush)
                p.setPen(QColor(tk.ink))
                p.drawText(QRectF(lx + 30, yy - 7, lw - 32, 14), int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft), s.name)
        if lay.notes:
            p.setFont(QFont(p.font().family(), 7))
            p.setPen(QColor(tk.warning_ink))
            p.drawText(QRectF(x0 + 4, y0 + ph - 14, pw - 8, 12), int(Qt.AlignmentFlag.AlignLeft), " · ".join(lay.notes))


def export_xy_curves_svg(spec: CurvePlotSpec, width: int = 560, height: int = 300) -> str:
    """SVG of a :class:`CurvePlotSpec` with the same layout as the widget.

    Marks: ``class="data-curve"`` polylines (``data-name``, ``data-slot``),
    ``class="data-point"`` circles, ``class="ref-line"``, ticks
    ``tick-x``/``tick-y`` (exact values or ``10^k``), axis titles
    ``axis-x``/``axis-y``, legend ``legend-item``, notes ``note``.
    """
    lay = xy_curve_layout(spec, width, height)
    x0, y0, pw, ph = lay.plot
    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" style="background:{_C.card}; font-family:sans-serif;">',
        svg_clip_def("xy-clip", x0, y0, pw, ph),
        f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="6" fill="{_C.card}" stroke="{_C.hairline}"/>',
        f'<text x="12" y="22" fill="{_C.ink}" font-size="11" font-weight="bold">{svg_text(spec.title)}</text>',
    ]
    if spec.status:
        svg.append(f'<text class="status" x="{width - 12}" y="22" fill="{_C.accent_text}" font-size="9" font-weight="bold" text-anchor="end">{svg_text(spec.status)}</text>')
    svg.append(f'<rect x="{x0}" y="{y0}" width="{pw}" height="{ph}" fill="{_C.field}" stroke="{_C.hairline}"/>')
    if lay.empty_reason:
        svg.append(f'<text class="note" x="{x0 + pw / 2:.1f}" y="{y0 + ph / 2:.1f}" fill="{_C.secondary}" font-size="10" text-anchor="middle">{svg_text(lay.empty_reason)}</text>')
        svg.append("</svg>")
        return svg_portable("\n".join(svg))
    sx, sy = lay.sx_fn(spec.x_log), lay.sy_fn(spec.y_log)
    svg += svg_y_ticks(lay.y_ticks, sy, x0, x0 + pw, color=_C.secondary, grid_color=_C.hairline, labels=lay.y_labels)
    svg += svg_x_ticks(lay.x_ticks, sx, y0, y0 + ph, color=_C.secondary, grid_color=_C.hairline, labels=lay.x_labels)
    svg.append(f'<text class="axis-x" x="{x0 + pw / 2:.1f}" y="{height - 6}" fill="{_C.ink}" font-size="9" text-anchor="middle">{svg_text(spec.x_label)}</text>')
    svg.append(f'<text class="axis-y" x="12" y="{y0 + ph / 2:.1f}" fill="{_C.ink}" font-size="9" text-anchor="middle" transform="rotate(-90 12 {y0 + ph / 2:.1f})">{svg_text(spec.y_label)}</text>')
    svg.append('<g clip-path="url(#xy-clip)">')
    for r in spec.ref_lines:
        log = spec.x_log if r.axis == "x" else spec.y_log
        if not is_finite(r.value) or (log and r.value <= 0):
            continue
        if r.axis == "y":
            yp = sy(r.value)
            svg.append(f'<line class="ref-line" data-axis="y" data-value="{r.value:.6g}" x1="{x0}" y1="{yp:.2f}" x2="{x0 + pw}" y2="{yp:.2f}" stroke="{_C.warning_ink}" stroke-dasharray="5,3" stroke-width="1.2"/>')
        else:
            xp = sx(r.value)
            svg.append(f'<line class="ref-line" data-axis="x" data-value="{r.value:.6g}" x1="{xp:.2f}" y1="{y0}" x2="{xp:.2f}" y2="{y0 + ph}" stroke="{_C.warning_ink}" stroke-dasharray="5,3" stroke-width="1.2"/>')
    for k, (s, runs) in enumerate(zip(spec.series, lay.runs)):
        col = getattr(_C, f"series{k % 6}")
        dash = _DASH_SVG[k % len(_DASH_SVG)]
        dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
        for run in runs:
            if s.line and len(run) >= 2:
                pts = " ".join(f"{sx(x):.2f},{sy(y):.2f}" for x, y in run)
                svg.append(f'<polyline class="data-curve" data-name="{svg_text(s.name)}" data-slot="{k}" points="{pts}" fill="none" stroke="{col}" stroke-width="2"{dash_attr}/>')
            if s.markers or (s.line and len(run) == 1):
                for x, y in run:
                    svg.append(f'<circle class="data-point" data-slot="{k}" cx="{sx(x):.2f}" cy="{sy(y):.2f}" r="3.2" fill="{col}" stroke="{_C.card}"/>')
    for r in spec.ref_lines:  # labels above the curves, on an opaque box
        log = spec.x_log if r.axis == "x" else spec.y_log
        if not is_finite(r.value) or (log and r.value <= 0) or not r.label:
            continue
        tw = 5.0 * len(r.label) + 6
        bx, by = (x0 + 4, sy(r.value) - 14) if r.axis == "y" else (sx(r.value) + 3, y0 + 2)
        svg.append(f'<g class="ref-label" data-axis="{r.axis}"><rect x="{bx:.1f}" y="{by:.1f}" width="{tw:.1f}" height="12" fill="{_C.card}" stroke="{_C.warning_ink}" stroke-width="0.8"/>'
                   f'<text x="{bx + 3:.1f}" y="{by + 9:.1f}" fill="{_C.warning_ink}" font-size="8" font-weight="bold">{svg_text(r.label)}</text></g>')
    svg.append("</g>")
    if len(spec.series) > 1:
        lw = 36 + 6 * max(len(s.name) for s in spec.series)
        lx, ly = x0 + pw - lw - 6, y0 + 6
        svg.append(f'<rect x="{lx:.1f}" y="{ly:.1f}" width="{lw:.1f}" height="{14 * len(spec.series) + 6}" rx="3" fill="{_C.card}" stroke="{_C.hairline}"/>')
        for k, s in enumerate(spec.series):
            yy = ly + 10 + 14 * k
            dash = _DASH_SVG[k % len(_DASH_SVG)]
            dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
            mark = (f'<line x1="{lx + 6:.1f}" y1="{yy:.1f}" x2="{lx + 26:.1f}" y2="{yy:.1f}" stroke="{getattr(_C, f"series{k % 6}")}" stroke-width="2"{dash_attr}/>'
                    if s.line else f'<circle cx="{lx + 16:.1f}" cy="{yy:.1f}" r="3.2" fill="{getattr(_C, f"series{k % 6}")}" stroke="{_C.card}"/>')
            svg.append(f'<g class="legend-item" data-slot="{k}">{mark}'
                       f'<text x="{lx + 30:.1f}" y="{yy + 3:.1f}" fill="{_C.ink}" font-size="8">{svg_text(s.name)}</text></g>')
    if lay.notes:
        svg.append(f'<text class="note" x="{x0 + 4}" y="{y0 + ph - 4}" fill="{_C.warning_ink}" font-size="8">{svg_text(" · ".join(lay.notes))}</text>')
    svg.append("</svg>")
    return svg_portable("\n".join(svg))
